"""RV-46 of the 2026-12-05 audit: votings, attendance checks and agenda items were never
refreshed after their first download, so Riigikogu's corrections never reached the site."""

import json
from unittest.mock import patch

from scripts.fetch_agenda import drop_unlisted
from scripts.fetch_votes import fetch_votes
from src.load.database import SessionLocal
from src.load.loader import (
    load_agenda_items_to_database,
    load_attendance_to_database,
    load_votes_to_database,
)
from src.load.models import AgendaItem, Attendance, Vote, Voting

DAY = "2026-09-29"


def voting_list(uuid="v-refresh"):
    return [
        {
            "membership": 15,
            "votings": [
                {
                    "uuid": uuid,
                    "votingNumber": 1,
                    "type": {"code": "AVALIK"},
                    "description": "Eelnõu",
                    "startDateTime": f"{DAY}T10:00:00",
                }
            ],
        }
    ]


def detail(in_favor, uuid="v-refresh"):
    return {
        "uuid": uuid,
        "votingNumber": 1,
        "type": {"code": "AVALIK"},
        "description": "Eelnõu",
        "startDateTime": f"{DAY}T10:00:00",
        "inFavor": in_favor,
        "against": 1 - in_favor,
        "neutral": 0,
        "abstained": 0,
        "present": 1,
        "absent": 0,
        "voters": [{"uuid": "m1", "decision": {"code": "POOLT" if in_favor else "VASTU"}}],
    }


def saved(tmp_path):
    lines = (tmp_path / "votes_2026.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def test_a_recent_voting_is_downloaded_again_and_replaced(tmp_path):
    calls = []
    with (
        patch("scripts.fetch_votes.OUTPUT_DIR_PROCESSED", str(tmp_path)),
        patch("scripts.fetch_votes.fetch_votings_list", return_value=voting_list()),
        patch("scripts.fetch_votes.fetch_voting_detail") as mock_detail,
        patch("scripts.fetch_votes.records_refresh_from", return_value="2026-09-25"),
    ):
        mock_detail.side_effect = lambda u: calls.append(u) or detail(1)
        assert fetch_votes(start_date=DAY, end_date=DAY)
        assert saved(tmp_path)[0]["totals"]["in_favor"] == 1
        mock_detail.side_effect = lambda u: calls.append(u) or detail(0)  # corrected
        assert fetch_votes(start_date=DAY, end_date=DAY)
        assert saved(tmp_path)[0]["totals"]["in_favor"] == 0
        mock_detail.side_effect = lambda u: calls.append(u)  # a failed refresh keeps it
        assert fetch_votes(start_date=DAY, end_date=DAY)
        assert saved(tmp_path)[0]["totals"]["in_favor"] == 0
    assert calls == ["v-refresh"] * 3
    with (
        patch("scripts.fetch_votes.OUTPUT_DIR_PROCESSED", str(tmp_path)),
        patch("scripts.fetch_votes.fetch_votings_list", return_value=voting_list()),
        patch("scripts.fetch_votes.fetch_voting_detail") as mock_detail,
        patch("scripts.fetch_votes.records_refresh_from", return_value="2026-10-07"),
    ):
        assert fetch_votes(start_date=DAY, end_date=DAY)
        assert not mock_detail.called  # older than the window: kept as saved


def test_the_loader_replaces_a_recent_voting_and_its_votes(tmp_path):
    record = {
        "voting_uuid": "v-load-refresh",
        "date": f"{DAY}T10:00:00",
        "sitting_date": DAY,
        "description": "Eelnõu",
        "totals": {"in_favor": 1, "against": 0},
        "votes": [["m1", "POOLT", "F"]],
    }
    vfile = tmp_path / "votes_2026.jsonl"
    session = SessionLocal()
    try:
        with patch("src.load.loader.OUTPUT_DIR_PROCESSED", str(tmp_path)):
            vfile.write_text(json.dumps(record) + "\n", encoding="utf-8")
            load_votes_to_database(years=[2026])
            record["totals"] = {"in_favor": 0, "against": 1}
            record["votes"] = [["m1", "VASTU", "F"]]
            vfile.write_text(json.dumps(record) + "\n", encoding="utf-8")
            with patch("src.load.loader.records_refresh_from", return_value="2026-10-07"):
                load_votes_to_database(years=[2026])  # outside the window: kept
            assert session.get(Voting, "v-load-refresh").in_favor == 1
            with patch("src.load.loader.records_refresh_from", return_value="2026-09-25"):
                load_votes_to_database(years=[2026])
        session.expire_all()
        assert session.get(Voting, "v-load-refresh").in_favor == 0
        votes = session.query(Vote).filter_by(voting_uuid="v-load-refresh").all()
        assert [(v.member_uuid, v.decision) for v in votes] == [("m1", "VASTU")]
    finally:
        session.query(Vote).filter_by(voting_uuid="v-load-refresh").delete()
        session.query(Voting).filter_by(uuid="v-load-refresh").delete()
        session.commit()
        session.close()


def test_the_loader_replaces_a_recent_attendance_check(tmp_path):
    def row(status):
        return {
            "session_date": f"{DAY}T10:00:00",
            "voting_uuid": "check-refresh",
            "member_uuid": "m1",
            "member_name": "Mari Maasikas",
            "faction": "F",
            "status": status,
        }

    afile = tmp_path / "attendance.jsonl"
    session = SessionLocal()
    try:
        with patch("src.load.loader.OUTPUT_DIR_PROCESSED", str(tmp_path)):
            afile.write_text(json.dumps(row("PUUDUB")) + "\n", encoding="utf-8")
            load_attendance_to_database()
            afile.write_text(json.dumps(row("KOHAL")) + "\n", encoding="utf-8")
            with patch("src.load.loader.records_refresh_from", return_value="2026-09-25"):
                load_attendance_to_database()
        rows = session.query(Attendance).filter_by(voting_uuid="check-refresh").all()
        assert [r.status for r in rows] == ["KOHAL"]
    finally:
        session.query(Attendance).filter_by(voting_uuid="check-refresh").delete()
        session.commit()
        session.close()


def test_an_agenda_item_riigikogu_no_longer_lists_is_removed(tmp_path):
    records = {
        "a-1": {"agenda_item_uuid": "a-1", "sitting_date": "2026-11-03"},
        "a-2": {"agenda_item_uuid": "a-2", "sitting_date": "2026-11-03"},
        "a-old": {"agenda_item_uuid": "a-old", "sitting_date": "2026-10-20"},
    }
    agenda = {"sittings": [{"agendaItems": [{"uuid": "a-1"}]}]}
    assert drop_unlisted(dict(records), {"sittings": []}, "2026-11-01", "2026-11-30") == 0
    assert drop_unlisted(records, agenda, "2026-11-01", "2026-11-30") == 1
    assert sorted(records) == ["a-1", "a-old"]  # a-old is outside the range asked

    afile = tmp_path / "agenda_items.jsonl"
    session = SessionLocal()
    try:
        with patch("src.load.loader.OUTPUT_DIR_PROCESSED", str(tmp_path)):
            afile.write_text(
                "".join(
                    json.dumps(r) + "\n" for r in [*records.values(), {"agenda_item_uuid": "a-2"}]
                ),
                encoding="utf-8",
            )
            load_agenda_items_to_database()
            assert session.get(AgendaItem, "a-2") is not None
            afile.write_text(
                "".join(json.dumps(r) + "\n" for r in records.values()), encoding="utf-8"
            )
            load_agenda_items_to_database()
        session.expire_all()
        assert session.get(AgendaItem, "a-2") is None and session.get(AgendaItem, "a-1")
    finally:
        session.query(AgendaItem).filter(
            AgendaItem.agenda_item_uuid.in_(["a-1", "a-2", "a-old"])
        ).delete()
        session.commit()
        session.close()


def test_a_refreshed_attendance_check_replaces_its_saved_rows(tmp_path):
    from scripts.fetch_attendance import append_attendance_atomic

    afile = tmp_path / "attendance.jsonl"
    old = [{"voting_uuid": "c-1", "status": "PUUDUB"}, {"voting_uuid": "c-2", "status": "KOHAL"}]
    afile.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in old), "utf-8")
    append_attendance_atomic(str(afile), [{"voting_uuid": "c-1", "status": "KOHAL"}], "c-1")
    rows = [json.loads(line) for line in afile.read_text("utf-8").splitlines()]
    assert rows == [
        {"voting_uuid": "c-2", "status": "KOHAL"},
        {"voting_uuid": "c-1", "status": "KOHAL"},
    ]
