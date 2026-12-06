import json
import logging
import re
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError

from config import OUTPUT_DIR_PROCESSED, records_refresh_from
from src.fetch_models import year_only
from src.load.database import SessionLocal, engine
from src.load.models import (
    AgendaItem,
    Attendance,
    AttendanceCheck,
    Draft,
    FactionJoiningWindow,
    Person,
    Speech,
    SpeechAlias,
    SpeechTerm,
    Vote,
    Voting,
)
from src.load.shrink import refuses_shrink

logger = logging.getLogger(__name__)

MAX_PLAUSIBLE_DURATION_SECONDS = 3 * 3600  # 10,800 seconds (3 hours)


def compute_capped_duration_seconds(
    start_time_str: str | None,
    end_time_str: str | None,
    next_start_time_str: str | None = None,
    speech_id: int | str | None = None,
) -> int | None:
    """Calculate duration in seconds capped by next speech start time.

    Rule:
    duration = min(end_time, next_speech.start_time) - start_time.
    If no next speech or next speech does not start later than this speech: end_time - start_time.
    If start_time or end_time is missing: None.
    If duration exceeds 3 hours (10,800 s), store None (unknown) and log speech_id.
    """
    if not start_time_str or not end_time_str:
        return None
    try:
        dt_start = datetime.fromisoformat(start_time_str.replace("Z", "+00:00"))
        dt_end = datetime.fromisoformat(end_time_str.replace("Z", "+00:00"))
    except Exception:
        return None

    effective_end = dt_end
    if next_start_time_str:
        try:
            dt_next_start = datetime.fromisoformat(next_start_time_str.replace("Z", "+00:00"))
            if dt_next_start > dt_start:
                effective_end = min(dt_end, dt_next_start)
        except Exception:
            pass

    raw_duration = max(0, round((effective_end - dt_start).total_seconds()))
    if raw_duration > MAX_PLAUSIBLE_DURATION_SECONDS:
        sp_info = f"id={speech_id}" if speech_id is not None else "id=unknown"
        logger.warning(
            "Implausible duration %s s for speech %s (start=%s, end=%s) exceeds 3h limit, storing None",
            raw_duration,
            sp_info,
            start_time_str,
            end_time_str,
        )
        return None

    return raw_duration


def apply_capped_durations_to_session_speeches(speeches: list) -> None:
    """Sort speeches in a session by start_time and calculate capped duration_seconds."""
    if not speeches:
        return

    def get_attr(obj, attr):
        if isinstance(obj, dict):
            return obj.get(attr)
        return getattr(obj, attr, None)

    def set_attr(obj, attr, val):
        if isinstance(obj, dict):
            obj[attr] = val
        else:
            setattr(obj, attr, val)

    indexed = list(enumerate(speeches))
    indexed.sort(
        key=lambda item: (
            get_attr(item[1], "start_time") is None,
            get_attr(item[1], "start_time") or "",
            item[0],
        )
    )

    for i, (_, cur_sp) in enumerate(indexed):
        cur_start = get_attr(cur_sp, "start_time")
        cur_end = get_attr(cur_sp, "end_time")
        cur_id = get_attr(cur_sp, "id")
        if not cur_start or not cur_end:
            set_attr(cur_sp, "duration_seconds", None)
            continue

        # Find the next speech whose start_time is strictly later than cur_start
        next_start = None
        for j in range(i + 1, len(indexed)):
            cand_start = get_attr(indexed[j][1], "start_time")
            if not cand_start:
                continue
            try:
                dt_cand = datetime.fromisoformat(cand_start.replace("Z", "+00:00"))
                dt_cur = datetime.fromisoformat(cur_start.replace("Z", "+00:00"))
                if dt_cand > dt_cur:
                    next_start = cand_start
                    break
            except Exception:
                if cand_start > cur_start:
                    next_start = cand_start
                    break

        dur = compute_capped_duration_seconds(cur_start, cur_end, next_start, speech_id=cur_id)
        set_attr(cur_sp, "duration_seconds", dur)


def _ensure_schema(conn) -> None:
    """Private schema baseline helper for 0001_baseline migration."""
    tables = {
        row[0] for row in conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
    }
    if "votings" in tables:
        v_cols = {row[1] for row in conn.execute(text("PRAGMA table_info(votings)"))}
        if "sitting_date" not in v_cols:
            conn.execute(text("ALTER TABLE votings ADD COLUMN sitting_date TEXT;"))
        if "sitting_datetime" not in v_cols:
            conn.execute(text("ALTER TABLE votings ADD COLUMN sitting_datetime TEXT;"))

    if "attendance" in tables:
        cols = {row[1] for row in conn.execute(text("PRAGMA table_info(attendance)"))}
        if "member_uuid" not in cols:
            conn.execute(text("ALTER TABLE attendance ADD COLUMN member_uuid TEXT;"))


def create_tables(target_engine=None) -> list[str]:
    """Create all database tables and apply schema migrations."""
    from src.load.migrations import apply_migrations

    return apply_migrations(target_engine or engine)


def load_attendance_to_database(batch_size: int = 2000) -> None:
    """Load attendance voting records from attendance.jsonl into the attendance table."""
    attendance_file = Path(OUTPUT_DIR_PROCESSED) / "attendance.jsonl"
    if not attendance_file.exists():
        return

    print(f"Loading attendance records from {attendance_file.name}...")
    session = SessionLocal()

    # A check is complete when the database has as many rows for it as the file. A load
    # that died between two commits can leave a check part-loaded; only those are re-read.
    file_counts: dict[str, int] = {}
    refresh_from = records_refresh_from()
    recent: set[str] = set()  # refreshed by the fetch: replaced, not only completed (RV-46)
    with open(attendance_file, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            v_uuid = row.get("voting_uuid")
            file_counts[v_uuid] = file_counts.get(v_uuid, 0) + 1
            if (row.get("session_date") or "")[:10] >= refresh_from:
                recent.add(v_uuid)

    recent_uuids = sorted(recent)
    for i in range(0, len(recent_uuids), 500):
        session.query(Attendance).filter(
            Attendance.voting_uuid.in_(recent_uuids[i : i + 500])
        ).delete(synchronize_session=False)
    db_counts = dict(
        session.query(Attendance.voting_uuid, func.count(Attendance.id))
        .group_by(Attendance.voting_uuid)
        .all()
    )
    complete_uuids = {u for u, n in db_counts.items() if n >= file_counts.get(u, 0)}
    partial_uuids = [u for u in db_counts if u not in complete_uuids]
    # A row's key is the member UUID, the name only when the UUID is missing (RV-51)
    existing_rows: set[tuple[str, str]] = set()
    for i in range(0, len(partial_uuids), 500):
        existing_rows.update(
            (v, m_uuid or name)
            for v, m_uuid, name in session.query(
                Attendance.voting_uuid, Attendance.member_uuid, Attendance.member_name
            )
            .filter(Attendance.voting_uuid.in_(partial_uuids[i : i + 500]))
            .all()
        )
    if partial_uuids:
        print(f"Completing {len(partial_uuids)} part-loaded attendance check(s)...")

    batch = []
    total_loaded = 0

    with open(attendance_file, encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            if not line.strip():
                continue

            try:
                data = json.loads(line)
            except json.JSONDecodeError as e:
                print(
                    f"Warning: Corrupted JSON on line {line_num} in attendance.jsonl: {e}. Skipping."
                )
                continue

            v_uuid = data.get("voting_uuid")
            member_uuid = data.get("member_uuid") or None
            key = (v_uuid, member_uuid or data.get("member_name"))
            if v_uuid in complete_uuids or key in existing_rows:
                continue

            try:
                record = Attendance(
                    session_date=data["session_date"],
                    voting_uuid=v_uuid,
                    member_uuid=member_uuid,
                    member_name=data["member_name"],
                    faction=data.get("faction", ""),
                    status=data.get("status", ""),
                )
                batch.append(record)
            except KeyError as e:
                print(
                    f"Warning: Missing required field {e} on line {line_num} in attendance.jsonl. Skipping."
                )
                continue

            if len(batch) >= batch_size:
                try:
                    session.bulk_save_objects(batch)
                    session.commit()
                    total_loaded += len(batch)
                except IntegrityError:
                    session.rollback()
                    for item in batch:
                        try:
                            session.add(item)
                            session.commit()
                            total_loaded += 1
                        except IntegrityError:
                            session.rollback()
                batch.clear()

        if batch:
            try:
                session.bulk_save_objects(batch)
                session.commit()
                total_loaded += len(batch)
            except IntegrityError:
                session.rollback()
                for item in batch:
                    try:
                        session.add(item)
                        session.commit()
                        total_loaded += 1
                    except IntegrityError:
                        session.rollback()
            batch.clear()

    session.close()
    print(f"Done loading attendance ({total_loaded} records added).")


def load_faction_joining_windows() -> int:
    """Rebuild faction_joining_windows from person_factions.json; returns the row count.

    Keeps the table as it is when the file is missing or unreadable.
    """
    from src.api.factions import joining_windows

    pf_file = Path(OUTPUT_DIR_PROCESSED) / "person_factions.json"
    if not pf_file.exists():
        return 0
    try:
        with open(pf_file, encoding="utf-8") as f:
            periods_by_uuid = json.load(f)
    except (OSError, ValueError) as e:
        print(f"Warning: Could not read {pf_file.name}: {e}")
        return 0
    if not isinstance(periods_by_uuid, dict):
        return 0

    rows = [
        {"member_uuid": uuid, "start_date": start, "end_date": end, "faction": faction}
        for uuid, periods in sorted(periods_by_uuid.items())
        if isinstance(periods, list)
        for start, end, faction in joining_windows(periods)
    ]
    session = SessionLocal()
    try:
        session.query(FactionJoiningWindow).delete()
        if rows:
            session.execute(FactionJoiningWindow.__table__.insert(), rows)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    print(f"Faction joining windows: {len(rows)}")
    return len(rows)


def load_persons_to_database() -> None:
    """Load person profiles from persons.json into the persons table."""
    persons_file = Path(OUTPUT_DIR_PROCESSED) / "persons.json"
    if not persons_file.exists():
        return

    print(f"Loading persons from {persons_file.name}...")
    session = SessionLocal()
    try:
        with open(persons_file, encoding="utf-8") as f:
            persons_data = json.load(f)

        existing_uuids = set(r[0] for r in session.query(Person.uuid).all())
        new_objects = []
        for p in persons_data:
            uuid_val = p.get("uuid")
            if not uuid_val:
                continue
            is_active = 1 if p.get("active") else 0
            if uuid_val in existing_uuids:
                session.query(Person).filter(Person.uuid == uuid_val).update(
                    {
                        "first_name": p.get("first_name", ""),
                        "last_name": p.get("last_name", ""),
                        "full_name": p.get("full_name", ""),
                        "gender": p.get("gender"),
                        "date_of_birth": year_only(p.get("date_of_birth")),
                        "photo_url": p.get("photo_url"),
                        "electoral_district": p.get("electoral_district"),
                        "seniority_days": p.get("seniority_days"),
                        "active": is_active,
                    }
                )
            else:
                new_objects.append(
                    Person(
                        uuid=uuid_val,
                        first_name=p.get("first_name", ""),
                        last_name=p.get("last_name", ""),
                        full_name=p.get("full_name", ""),
                        gender=p.get("gender"),
                        date_of_birth=year_only(p.get("date_of_birth")),
                        photo_url=p.get("photo_url"),
                        electoral_district=p.get("electoral_district"),
                        seniority_days=p.get("seniority_days"),
                        active=is_active,
                    )
                )

        if new_objects:
            session.bulk_save_objects(new_objects)
        session.commit()
        print(f"Done loading persons ({len(new_objects)} added, {len(existing_uuids)} updated).")
    except Exception as e:
        session.rollback()
        print(f"Notice: Error loading persons: {e}")
        raise
    finally:
        session.close()

    load_faction_joining_windows()

    # Check for missing speaker_uuid on speeches (read-only audit)
    matchable = backfill_speaker_uuids()
    if matchable > 0:
        print(f"Audit notice: {matchable} speeches have missing speaker_uuid in database.")


def backfill_speaker_uuids() -> int:
    """Count speeches with missing speaker_uuid that match unique MP names in persons table.

    Read-only audit: does NOT modify the database to preserve JSONL as the source of truth.
    Logs a recommendation to run repair_speaker_uuids.py if matches are found.
    """
    with engine.connect() as conn:
        res = (
            conn.execute(
                text(
                    "SELECT count(*) FROM speeches "
                    "WHERE speaker_uuid IS NULL "
                    "  AND speaker IN ("
                    "    SELECT full_name FROM persons GROUP BY full_name HAVING count(*) = 1"
                    ");"
                )
            ).scalar()
            or 0
        )
        res_tt1 = (
            conn.execute(
                text(
                    "SELECT count(*) FROM speeches "
                    "WHERE speaker = 'Tarmo Tamm' "
                    "  AND speaker_uuid IS NULL "
                    "  AND date < '2023-04-10';"
                )
            ).scalar()
            or 0
        )
        res_tt2 = (
            conn.execute(
                text(
                    "SELECT count(*) FROM speeches "
                    "WHERE speaker = 'Tarmo Tamm' "
                    "  AND speaker_uuid IS NULL "
                    "  AND date >= '2023-04-10';"
                )
            ).scalar()
            or 0
        )
        total_matchable = res + res_tt1 + res_tt2
        if total_matchable > 0:
            print(
                f"Notice: Found {total_matchable} speeches in database with missing speaker_uuid matching MP names. "
                "Database was not modified. Run 'python scripts/repair_speaker_uuids.py' to resolve them in JSONL."
            )
        return total_matchable


def load_jsonl_to_database(batch_size: int = 2000) -> None:
    """Load processed speech JSONL files into the speeches table in SQLite database."""
    with engine.connect() as conn:
        conn.execute(text("PRAGMA journal_mode=WAL;"))
        conn.execute(text("PRAGMA synchronous=NORMAL;"))
        conn.commit()

    processed_dir = Path(OUTPUT_DIR_PROCESSED)
    session = SessionLocal()

    existing_source_files = set(r[0] for r in session.query(Speech.source_file).distinct().all())
    unedited_db_files = set(
        r[0]
        for r in session.query(Speech.source_file)
        .filter(Speech.status == "UNEDITED")
        .distinct()
        .all()
    )

    jsonl_files = [f for f in processed_dir.glob("*.jsonl") if re.match(r"^\d{4}\.jsonl$", f.name)]
    if not jsonl_files:
        print(f"No speech .jsonl files found in {OUTPUT_DIR_PROCESSED}")
    else:
        for input_file in sorted(jsonl_files):
            print(f"Processing {input_file.name}...")
            speeches_by_session: dict[str, list[Speech]] = {}
            with open(input_file, encoding="utf-8") as f:
                for line_num, line in enumerate(f, 1):
                    if not line.strip():
                        continue

                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError as e:
                        print(
                            f"Warning: Corrupted JSON on line {line_num} in {input_file.name}: {e}. Skipping."
                        )
                        continue

                    src_file = data.get("source_file", f"{input_file.name}:{line_num}")
                    rec_status = data.get("status", "EDITED")
                    if src_file in existing_source_files and not (
                        src_file in unedited_db_files and rec_status == "EDITED"
                    ):
                        continue

                    if src_file not in speeches_by_session:
                        speeches_by_session[src_file] = []

                    try:
                        speech = Speech(
                            date=data["date"],
                            time=data["time"],
                            source_file=src_file,
                            source_url=data.get("source_url"),
                            agenda_title=data.get("agenda_title"),
                            video_url=data.get("video_url"),
                            speaker=data.get("speaker", "Tundmatu"),
                            speaker_role=data.get("speaker_role"),
                            speaker_faction=data.get("speaker_faction"),
                            speaker_uuid=data.get("speaker_uuid"),
                            ems_id=data.get("ems_id"),
                            speech_type=data.get("speech_type"),
                            external_id=data.get("external_id"),
                            start_time=data.get("start_time"),
                            end_time=data.get("end_time"),
                            duration_seconds=data.get("duration_seconds"),
                            speech_key=data.get("speech_key"),
                            text=data["text"],
                            text_lemmas=data.get("text_lemmas"),
                            status=rec_status,
                        )
                        speech._prev_ext_ids = data.get("previous_external_ids", [])
                        speech._prev_keys = data.get("previous_speech_keys", [])
                        speeches_by_session[src_file].append(speech)
                    except KeyError as e:
                        print(
                            f"Warning: Missing required field {e} on line {line_num} in {input_file.name}. Skipping."
                        )
                        continue

            for src_file, speeches_list in speeches_by_session.items():
                apply_capped_durations_to_session_speeches(speeches_list)
                try:
                    if src_file in unedited_db_files:
                        old_ids = [
                            r[0]
                            for r in session.query(Speech.id)
                            .filter(Speech.source_file == src_file)
                            .all()
                        ]
                        if refuses_shrink(
                            src_file, len(old_ids), len(speeches_list), "the database"
                        ):
                            continue
                        if old_ids:
                            session.query(SpeechTerm).filter(
                                SpeechTerm.speech_id.in_(old_ids)
                            ).delete(synchronize_session=False)
                            session.query(SpeechAlias).filter(
                                SpeechAlias.speech_id.in_(old_ids)
                            ).delete(synchronize_session=False)
                            session.query(Speech).filter(Speech.source_file == src_file).delete(
                                synchronize_session=False
                            )

                    session.add_all(speeches_list)
                    session.flush()

                    aliases = []
                    for sp in speeches_list:
                        prev_exts = getattr(sp, "_prev_ext_ids", [])
                        prev_keys = getattr(sp, "_prev_keys", [])
                        for p_ext in prev_exts:
                            aliases.append(SpeechAlias(alias_external_id=p_ext, speech_id=sp.id))
                        for p_key in prev_keys:
                            aliases.append(SpeechAlias(alias_speech_key=p_key, speech_id=sp.id))

                    if aliases:
                        session.add_all(aliases)

                    session.commit()
                    existing_source_files.add(src_file)
                    unedited_db_files.discard(src_file)
                except Exception as e:
                    session.rollback()
                    print(f"Notice: Error loading session {src_file}: {e}")

        print("Done loading speech JSONL files to database.")

    session.close()

    # Also load attendance, persons, votes, agenda items and drafts if files are present
    load_attendance_to_database(batch_size=batch_size)
    load_persons_to_database()
    load_votes_to_database(batch_size=batch_size)
    load_agenda_items_to_database(batch_size=batch_size)
    load_drafts_to_database()


def load_votes_to_database(years: list[int | str] | None = None, batch_size: int = 2000) -> int:
    """Load voting records and individual votes from votes_{YYYY}.jsonl files into the database."""
    from src.load.migrations import apply_migrations

    apply_migrations()
    processed_dir = Path(OUTPUT_DIR_PROCESSED)
    if not processed_dir.exists():
        return 0

    target_years = {str(y) for y in years} if years else None
    vote_files = []
    for f in sorted(processed_dir.glob("votes_*.jsonl")):
        m = re.match(r"^votes_(\d{4})\.jsonl$", f.name)
        if m:
            yr = m.group(1)
            if target_years is None or yr in target_years:
                vote_files.append(f)

    if not vote_files:
        return 0

    session = SessionLocal()
    total_votings_loaded = 0
    total_votings_updated = 0
    try:
        existing_votings = {
            r[0]: (r[1], r[2], r[3], r[4])
            for r in session.query(
                Voting.uuid,
                Voting.sitting_date,
                Voting.sitting_datetime,
                Voting.sitting_uuid,
                Voting.sitting_title,
            ).all()
        }
        voting_batch = []
        vote_batch = []
        refresh_from = records_refresh_from()

        for vfile in vote_files:
            print(f"Loading votes from {vfile.name}...")
            with open(vfile, encoding="utf-8") as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError as err:
                        raise ValueError(
                            f"Corrupted JSON on line {line_num} in {vfile.name}: {err}"
                        ) from err

                    v_uuid = record.get("voting_uuid")
                    if not v_uuid:
                        continue

                    if (
                        v_uuid in existing_votings
                        and (record.get("sitting_date") or "") >= refresh_from
                    ):
                        # Refreshed by the fetch: the saved voting and its votes are replaced,
                        # so a correction by Riigikogu reaches the site (RV-46)
                        session.query(Vote).filter(Vote.voting_uuid == v_uuid).delete()
                        session.query(Voting).filter(Voting.uuid == v_uuid).delete()
                        del existing_votings[v_uuid]
                        total_votings_updated += 1

                    if v_uuid in existing_votings:
                        db_s_date, db_s_dt, db_s_uuid, db_s_title = existing_votings[v_uuid]
                        rec_s_date = record.get("sitting_date")
                        rec_s_dt = record.get("sitting_datetime")
                        rec_s_uuid = record.get("sitting_uuid")
                        rec_s_title = record.get("sitting_title")

                        update_data = {}
                        if rec_s_date and rec_s_date != db_s_date:
                            update_data["sitting_date"] = rec_s_date
                        if rec_s_dt and rec_s_dt != db_s_dt:
                            update_data["sitting_datetime"] = rec_s_dt
                        if rec_s_uuid and rec_s_uuid != db_s_uuid:
                            update_data["sitting_uuid"] = rec_s_uuid
                        if rec_s_title and rec_s_title != db_s_title:
                            update_data["sitting_title"] = rec_s_title

                        if update_data:
                            session.query(Voting).filter(Voting.uuid == v_uuid).update(update_data)
                            total_votings_updated += 1
                            existing_votings[v_uuid] = (
                                update_data.get("sitting_date", db_s_date),
                                update_data.get("sitting_datetime", db_s_dt),
                                update_data.get("sitting_uuid", db_s_uuid),
                                update_data.get("sitting_title", db_s_title),
                            )
                            if total_votings_updated % 100 == 0:
                                session.commit()
                        continue

                    rel_doc = record.get("related_document") or {}
                    totals = record.get("totals") or {}

                    voting_obj = Voting(
                        uuid=v_uuid,
                        voting_number=record.get("voting_number"),
                        type=record.get("type"),
                        description=record.get("description"),
                        date=record.get("date"),
                        start_time=record.get("start_time"),
                        end_time=record.get("end_time"),
                        sitting_date=record.get("sitting_date"),
                        sitting_datetime=record.get("sitting_datetime"),
                        membership=record.get("membership"),
                        sitting_uuid=record.get("sitting_uuid"),
                        sitting_title=record.get("sitting_title"),
                        related_document_uuid=rel_doc.get("uuid"),
                        related_document_reference=rel_doc.get("reference"),
                        related_document_title=rel_doc.get("title"),
                        related_document_type=rel_doc.get("type"),
                        chairman_uuid=record.get("chairman_uuid"),
                        present=totals.get("present"),
                        absent=totals.get("absent"),
                        in_favor=totals.get("in_favor"),
                        against=totals.get("against"),
                        neutral=totals.get("neutral"),
                        abstained=totals.get("abstained"),
                    )
                    voting_batch.append(voting_obj)

                    seen_members = set()
                    for v in record.get("votes", []):
                        if not isinstance(v, (list, tuple)) or len(v) < 2:
                            continue
                        m_uuid, decision = v[0], v[1]
                        faction = v[2] if len(v) > 2 else None
                        if not m_uuid or m_uuid in seen_members:
                            continue
                        seen_members.add(m_uuid)
                        vote_batch.append(
                            Vote(
                                voting_uuid=v_uuid,
                                member_uuid=m_uuid,
                                faction=faction,
                                decision=decision,
                            )
                        )

                    existing_votings[v_uuid] = (
                        record.get("sitting_date"),
                        record.get("sitting_datetime"),
                        record.get("sitting_uuid"),
                        record.get("sitting_title"),
                    )
                    total_votings_loaded += 1

                    if len(voting_batch) >= 100 or len(vote_batch) >= batch_size:
                        session.bulk_save_objects(voting_batch)
                        session.bulk_save_objects(vote_batch)
                        session.commit()
                        voting_batch.clear()
                        vote_batch.clear()

        if voting_batch or vote_batch or total_votings_updated:
            if voting_batch:
                session.bulk_save_objects(voting_batch)
            if vote_batch:
                session.bulk_save_objects(vote_batch)
            session.commit()
            voting_batch.clear()
            vote_batch.clear()

        print(
            f"Done loading votes ({total_votings_loaded} votings added, {total_votings_updated} votings updated)."
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    return total_votings_loaded


def load_agenda_items_to_database(batch_size: int = 2000) -> int:
    """Load agenda items from data/processed/agenda_items.jsonl into the database."""
    from src.load.migrations import apply_migrations

    apply_migrations()
    processed_dir = Path(OUTPUT_DIR_PROCESSED)
    fpath = processed_dir / "agenda_items.jsonl"
    if not fpath.exists():
        print(f"Warning: {fpath} does not exist. Skipping agenda items loading.")
        return 0

    session = SessionLocal()
    total_added = 0
    total_updated = 0
    try:
        existing_uuids = set(r[0] for r in session.query(AgendaItem.agenda_item_uuid).all())
        in_file: set[str] = set()
        new_objects = []

        with open(fpath, encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as err:
                    raise ValueError(
                        f"Corrupted JSON on line {line_num} in agenda_items.jsonl: {err}"
                    ) from err

                u = record.get("agenda_item_uuid")
                if not u:
                    continue
                in_file.add(u)

                v_uuids = record.get("voting_uuids")
                v_uuids_json = (
                    json.dumps(v_uuids) if isinstance(v_uuids, list) else (v_uuids or "[]")
                )
                mark_val = (
                    str(record.get("draft_mark")) if record.get("draft_mark") is not None else None
                )

                item_data = {
                    "sitting_uuid": record.get("sitting_uuid"),
                    "sitting_date": record.get("sitting_date"),
                    "sitting_datetime": record.get("sitting_datetime"),
                    "source_file": record.get("source_file"),
                    "order": record.get("order"),
                    "steno_title": record.get("steno_title"),
                    "api_title": record.get("api_title"),
                    "document_type": record.get("document_type"),
                    "type_code": record.get("type_code"),
                    "stage": record.get("stage"),
                    "decision_code": record.get("decision_code"),
                    "decision_value": record.get("decision_value"),
                    "draft_uuid": record.get("draft_uuid"),
                    "draft_mark": mark_val,
                    "draft_title": record.get("draft_title"),
                    "voting_uuids": v_uuids_json,
                    "match_method": record.get("match_method"),
                }

                if u in existing_uuids:
                    session.query(AgendaItem).filter(AgendaItem.agenda_item_uuid == u).update(
                        item_data
                    )
                    total_updated += 1
                else:
                    new_objects.append(AgendaItem(agenda_item_uuid=u, **item_data))
                    existing_uuids.add(u)
                    total_added += 1

                if len(new_objects) >= batch_size:
                    session.bulk_save_objects(new_objects)
                    session.commit()
                    new_objects.clear()

        if new_objects:
            session.bulk_save_objects(new_objects)
            new_objects.clear()
        # The file is the whole history: an item fetch_agenda dropped (Riigikogu no longer lists
        # it) goes from the database too (RV-46)
        gone = sorted(existing_uuids - in_file) if in_file else []
        for i in range(0, len(gone), 500):
            session.query(AgendaItem).filter(
                AgendaItem.agenda_item_uuid.in_(gone[i : i + 500])
            ).delete(synchronize_session=False)
        session.commit()
        print(
            f"Done loading agenda items ({total_added} added, {total_updated} updated, "
            f"{len(gone)} removed)."
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    return total_added


def load_drafts_to_database() -> int:
    """Replace the drafts table with data/processed/drafts.json.

    The file is a full snapshot of the upstream draft list, so drafts missing from it are removed.
    """
    from src.load.migrations import DRAFTS_COLUMNS, apply_migrations

    apply_migrations()
    fpath = Path(OUTPUT_DIR_PROCESSED) / "drafts.json"
    if not fpath.exists():
        print(f"Warning: {fpath} does not exist. Skipping drafts loading.")
        return 0

    with open(fpath, encoding="utf-8") as f:
        records = json.load(f)
    if not isinstance(records, list) or not records:
        raise ValueError(f"{fpath.name} has no drafts")

    rows = [{col: record.get(col) for col in DRAFTS_COLUMNS} for record in records]
    session = SessionLocal()
    try:
        session.query(Draft).delete(synchronize_session=False)
        session.bulk_insert_mappings(Draft, rows)
        session.commit()
        print(f"Done loading drafts ({len(rows)} drafts).")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    return len(rows)


def classify_sitting_type(title: str | None) -> str:
    """Classify sitting title into standard sitting type.

    Rules:
    - "infotund" if title starts with "Infotund" (case-insensitive)
    - "korraline" for "Täiskogu korraline istung"
    - "täiendav" if "täiendav istung" is in title
    - "lisaistung" if "lisaistung" is in title
    - "erakorraline" if "erakorraline" is in title
    - "muu" otherwise
    """
    if not title:
        return "muu"
    clean = title.strip()
    clean_lower = clean.lower()
    if clean_lower.startswith("infotund"):
        return "infotund"
    if clean.startswith("Täiskogu korraline istung") or clean_lower.startswith(
        "täiskogu korraline istung"
    ):
        return "korraline"
    if "täiendav istung" in clean_lower:
        return "täiendav"
    if "lisaistung" in clean_lower:
        return "lisaistung"
    if "erakorraline" in clean_lower:
        return "erakorraline"
    return "muu"


def upsert_attendance_checks_jsonl(records: list[dict], filepath: Path | str | None = None) -> int:
    """Upsert attendance check records into attendance_checks.jsonl by voting_uuid."""
    if not records:
        return 0
    fpath = Path(filepath or (Path(OUTPUT_DIR_PROCESSED) / "attendance_checks.jsonl"))
    fpath.parent.mkdir(parents=True, exist_ok=True)

    existing: dict[str, dict] = {}
    if fpath.exists():
        with open(fpath, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        row = json.loads(line)
                        if "voting_uuid" in row:
                            existing[row["voting_uuid"]] = row
                    except json.JSONDecodeError:
                        continue

    for r in records:
        vu = r.get("voting_uuid")
        if vu:
            existing[vu] = r

    tmp_path = fpath.with_suffix(".jsonl.tmp")
    with open(tmp_path, "w", encoding="utf-8") as f:
        for r in existing.values():
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp_path.replace(fpath)
    return len(existing)


def load_attendance_checks_to_database(batch_size: int = 2000) -> int:
    """Load attendance checks from data/processed/attendance_checks.jsonl into database."""
    from src.load.migrations import apply_migrations

    apply_migrations()
    processed_dir = Path(OUTPUT_DIR_PROCESSED)
    fpath = processed_dir / "attendance_checks.jsonl"
    if not fpath.exists():
        print(f"Warning: {fpath} does not exist. Skipping attendance checks loading.")
        return 0

    print(f"Loading attendance checks from {fpath.name}...")
    session = SessionLocal()
    total_added = 0
    total_updated = 0
    try:
        existing_uuids = set(r[0] for r in session.query(AttendanceCheck.voting_uuid).all())
        new_objects = []

        with open(fpath, encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as err:
                    raise ValueError(
                        f"Corrupted JSON on line {line_num} in attendance_checks.jsonl: {err}"
                    ) from err

                u = record.get("voting_uuid")
                if not u:
                    continue

                stitle = record.get("sitting_title")
                item_data = {
                    "sitting_uuid": record.get("sitting_uuid"),
                    "sitting_title": stitle,
                    "sitting_datetime": record.get("sitting_datetime"),
                    "sitting_type": classify_sitting_type(stitle),
                }

                if u in existing_uuids:
                    session.query(AttendanceCheck).filter(AttendanceCheck.voting_uuid == u).update(
                        item_data
                    )
                    total_updated += 1
                else:
                    new_objects.append(AttendanceCheck(voting_uuid=u, **item_data))
                    existing_uuids.add(u)
                    total_added += 1

                if len(new_objects) >= batch_size:
                    session.bulk_save_objects(new_objects)
                    session.commit()
                    new_objects.clear()

        if new_objects:
            session.bulk_save_objects(new_objects)
            new_objects.clear()
        session.commit()
        print(f"Done loading attendance checks ({total_added} added, {total_updated} updated).")
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    return total_added + total_updated
