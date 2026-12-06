"""Fetch models package for upstream validation."""

from src.fetch_models.riigikogu import (
    AgendaPlenary,
    DraftsPage,
    MeetingSpeech,
    MemberPhoto,
    MembershipItem,
    PlenaryMember,
    RichMeeting,
    UpstreamSchemaError,
    UserGroupDetail,
    UserGroupItem,
    VerbatimAgendaItem,
    VerbatimEvent,
    VerbatimSitting,
    Voter,
    VotingDetail,
    VotingsSitting,
    validate_response,
)

__all__ = [
    "AgendaPlenary",
    "DraftsPage",
    "MeetingSpeech",
    "MemberPhoto",
    "MembershipItem",
    "PlenaryMember",
    "RichMeeting",
    "UpstreamSchemaError",
    "UserGroupDetail",
    "UserGroupItem",
    "VerbatimAgendaItem",
    "VerbatimEvent",
    "VerbatimSitting",
    "Voter",
    "VotingDetail",
    "VotingsSitting",
    "validate_response",
]


def year_only(date_text: str | None) -> str | None:
    """A member's birth date cut to its year, all the site and the open data use: the full date
    is not kept in persons.json, the database or their backups (RV-45 of the 2026-12-05 audit)."""
    year = (date_text or "")[:4]
    return year if len(year) == 4 and year.isdigit() else None
