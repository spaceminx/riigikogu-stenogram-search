from sqlalchemy import Column, ForeignKey, Index, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class Speech(Base):
    __tablename__ = "speeches"

    id = Column(Integer, primary_key=True)
    date = Column(Text, nullable=False)
    time = Column(Text, nullable=False)
    source_file = Column(Text, nullable=False)
    source_url = Column(Text, nullable=False)
    agenda_title = Column(Text, nullable=True)
    video_url = Column(Text, nullable=True)
    speaker = Column(Text, nullable=False)
    speaker_role = Column(Text, nullable=True)
    speaker_faction = Column(Text, nullable=True)
    speaker_uuid = Column(Text, nullable=True)
    ems_id = Column(Text, nullable=True)
    speech_type = Column(Text, nullable=True)
    external_id = Column(Integer, nullable=True)
    start_time = Column(Text, nullable=True)
    end_time = Column(Text, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    speech_key = Column(Text, nullable=True)
    text = Column(Text, nullable=False)
    text_lemmas = Column(Text, nullable=True)
    status = Column(Text, nullable=True, default="EDITED")


class SpeechAlias(Base):
    __tablename__ = "speech_aliases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    alias_external_id = Column(Integer, index=True, nullable=True)
    alias_speech_key = Column(Text, index=True, nullable=True)
    speech_id = Column(Integer, ForeignKey("speeches.id"), nullable=False)


class Person(Base):
    __tablename__ = "persons"

    uuid = Column(Text, primary_key=True)
    first_name = Column(Text, nullable=False)
    last_name = Column(Text, nullable=False)
    full_name = Column(Text, nullable=False)
    gender = Column(Text, nullable=True)
    date_of_birth = Column(Text, nullable=True)
    # Not fetched or stored since migration 0009; kept so older databases load unchanged
    email = Column(Text, nullable=True)
    photo_url = Column(Text, nullable=True)
    electoral_district = Column(Text, nullable=True)
    seniority_days = Column(Integer, nullable=True)
    active = Column(Integer, nullable=True, default=1)


class Lemma(Base):
    __tablename__ = "lemmas"

    id = Column(Integer, primary_key=True)
    lemma = Column(Text, unique=True, nullable=False)
    df = Column(Integer, nullable=True)
    pos = Column(Text, nullable=True)


class SpeechTerm(Base):
    __tablename__ = "speech_terms"

    id = Column(Integer, primary_key=True)

    speech_id = Column(Integer, ForeignKey("speeches.id"), nullable=False)

    lemma_id = Column(Integer, ForeignKey("lemmas.id"), nullable=False)

    count = Column(Integer, nullable=False, default=1)

    __table_args__ = (UniqueConstraint("speech_id", "lemma_id", name="uq_speech_lemma"),)


class Attendance(Base):
    __tablename__ = "attendance"

    id = Column(Integer, primary_key=True)
    session_date = Column(Text, nullable=False)
    voting_uuid = Column(Text, nullable=False)
    member_uuid = Column(Text, index=True, nullable=True)
    member_name = Column(Text, nullable=False)
    faction = Column(Text, nullable=True)
    status = Column(Text, nullable=False)

    # One row per member in a check: by member UUID, by name only when it is missing, so two
    # members of the same name in one check both keep their row (RV-51; migration 0012)
    __table_args__ = (
        Index(
            "uq_attendance",
            voting_uuid,
            func.coalesce(member_uuid, member_name),
            unique=True,
        ),
    )


class FactionJoiningWindow(Base):
    """Days on which a member's non-affiliated checks and votes belong to the faction joined.

    Rebuilt from person_factions.json at every sync (src.api.factions.joining_windows).
    """

    __tablename__ = "faction_joining_windows"

    id = Column(Integer, primary_key=True)
    member_uuid = Column(Text, nullable=False)
    start_date = Column(Text, nullable=False)
    end_date = Column(Text, nullable=False)
    faction = Column(Text, nullable=False)

    __table_args__ = (Index("idx_faction_joining_member", "member_uuid", "start_date"),)


class AttendanceCheck(Base):
    __tablename__ = "attendance_checks"

    voting_uuid = Column(Text, primary_key=True)
    sitting_uuid = Column(Text, nullable=True)
    sitting_title = Column(Text, nullable=True)
    sitting_datetime = Column(Text, nullable=True)
    sitting_type = Column(Text, nullable=False)


class SystemMeta(Base):
    __tablename__ = "system_meta"

    key = Column(Text, primary_key=True)
    value = Column(Text, nullable=True)


class Voting(Base):
    __tablename__ = "votings"

    uuid = Column(Text, primary_key=True)
    voting_number = Column(Integer, nullable=True)
    type = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    date = Column(Text, nullable=False)
    start_time = Column(Text, nullable=True)
    end_time = Column(Text, nullable=True)
    sitting_date = Column(Text, nullable=True)
    sitting_datetime = Column(Text, nullable=True)
    membership = Column(Integer, nullable=True)
    sitting_uuid = Column(Text, nullable=True)
    sitting_title = Column(Text, nullable=True)
    related_document_uuid = Column(Text, nullable=True)
    related_document_reference = Column(Text, nullable=True)
    related_document_title = Column(Text, nullable=True)
    related_document_type = Column(Text, nullable=True)
    chairman_uuid = Column(Text, nullable=True)
    present = Column(Integer, nullable=True)
    absent = Column(Integer, nullable=True)
    in_favor = Column(Integer, nullable=True)
    against = Column(Integer, nullable=True)
    neutral = Column(Integer, nullable=True)
    abstained = Column(Integer, nullable=True)


class Vote(Base):
    __tablename__ = "votes"

    voting_uuid = Column(Text, ForeignKey("votings.uuid"), primary_key=True, nullable=False)
    member_uuid = Column(Text, primary_key=True, nullable=False)
    faction = Column(Text, nullable=True)
    decision = Column(Text, nullable=False)


class AgendaItem(Base):
    __tablename__ = "agenda_items"

    agenda_item_uuid = Column(Text, primary_key=True)
    sitting_uuid = Column(Text, nullable=True)
    sitting_date = Column(Text, nullable=True)
    sitting_datetime = Column(Text, nullable=True)
    source_file = Column(Text, nullable=True)
    order = Column(Integer, nullable=True)
    steno_title = Column(Text, nullable=True)
    api_title = Column(Text, nullable=True)
    document_type = Column(Text, nullable=True)
    type_code = Column(Text, nullable=True)
    stage = Column(Text, nullable=True)
    decision_code = Column(Text, nullable=True)
    decision_value = Column(Text, nullable=True)
    draft_uuid = Column(Text, nullable=True)
    draft_mark = Column(Text, nullable=True)
    draft_title = Column(Text, nullable=True)
    voting_uuids = Column(Text, nullable=True)
    match_method = Column(Text, nullable=True)


class Draft(Base):
    __tablename__ = "drafts"

    uuid = Column(Text, primary_key=True)
    membership = Column(Integer, nullable=False)
    mark = Column(Integer, nullable=False)
    type_code = Column(Text, nullable=True)
    title = Column(Text, nullable=False)
    stage = Column(Text, nullable=True)
    status = Column(Text, nullable=True)
    status_date = Column(Text, nullable=True)
    proceeding_status = Column(Text, nullable=True)
    initiated = Column(Text, nullable=True)
    leading_committee_uuid = Column(Text, nullable=True)
    leading_committee = Column(Text, nullable=True)


class LemmaLink(Base):
    __tablename__ = "lemma_links"

    lemma_id = Column(Integer, ForeignKey("lemmas.id"), primary_key=True, nullable=False)
    target_lemma_id = Column(Integer, ForeignKey("lemmas.id"), primary_key=True, nullable=False)
    kind = Column(Text, primary_key=True, nullable=False)
