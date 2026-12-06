"""Government periods and coalition/opposition role resolution."""

import json
from pathlib import Path
from typing import Any

from sqlalchemy import and_, case, or_

_GOVERNMENTS_FILE = Path(__file__).resolve().parent.parent / "data" / "governments.json"
_GOVERNMENTS_CACHE: list[dict[str, Any]] | None = None

NO_FACTION = "Fraktsiooni mittekuuluvad Riigikogu liikmed"

# Factions that went on under a new name: {earlier name: later name}. The data keeps the name
# used at the time (and governments.json lists it), while lists, filters and totals show the
# faction once under its later name. Upstream moved the IRL members to Isamaa on 2018-07-31.
FACTION_RENAMES = {"Isamaa ja Res Publica Liidu fraktsioon": "Isamaa fraktsioon"}


def canonical_faction(faction: str | None) -> str | None:
    """Return the later name of a renamed faction, or the name itself."""
    return FACTION_RENAMES.get(faction, faction)


def faction_names(faction: str) -> list[str]:
    """Return every name a faction has had, for filtering rows saved under an earlier name."""
    canonical = canonical_faction(faction)
    return [canonical, *(old for old, new in FACTION_RENAMES.items() if new == canonical)]


def canonical_faction_expression(faction_col):
    """SQL counterpart of canonical_faction(), for grouping rows by faction."""
    return case(
        *((faction_col == old, new) for old, new in FACTION_RENAMES.items()),
        else_=faction_col,
    )


def load_governments() -> list[dict[str, Any]]:
    """Load government periods from governments.json with memory caching."""
    global _GOVERNMENTS_CACHE
    if _GOVERNMENTS_CACHE is None:
        with open(_GOVERNMENTS_FILE, encoding="utf-8") as f:
            _GOVERNMENTS_CACHE = json.load(f)
    return _GOVERNMENTS_CACHE


def government_at(date: str) -> dict[str, Any] | None:
    """Return the government period in office on the given date, or None before the first one."""
    d = date[:10]
    for period in load_governments():
        p_to = period.get("to")
        if period["from"] <= d and (p_to is None or d < p_to):
            return period
    return None


def role(faction: str | None, date: str | None) -> str:
    """Determine role ("coalition", "opposition", "none" or "unknown") for a faction on a date.

    - "none" for empty faction or "Fraktsiooni mittekuuluvad Riigikogu liikmed".
    - "unknown" for a date outside every government period in governments.json (before the
      first): who governed is not recorded, so neither side is claimed (RV-91 of the 2026-12-05
      audit).
    - "coalition" if the faction was part of the government coalition on that date.
    - "opposition" otherwise.
    """
    if not faction or faction == NO_FACTION or not date:
        return "none"

    d = date[:10]
    governments = load_governments()
    for period in governments:
        p_from = period["from"]
        p_to = period.get("to")
        if p_to:
            in_period = p_from <= d < p_to
        else:
            in_period = d >= p_from

        if in_period:
            if faction in period.get("coalition", []):
                return "coalition"
            return "opposition"

    return "unknown"


def role_expression(faction_col, date_col):
    """Return a SQLAlchemy CASE expression that evaluates to 'coalition', 'opposition', 'none' or
    'unknown' (no date, or one outside every government period), as role() does.

    date_col can be a date string column (e.g. Voting.sitting_date) or func.substr(datetime_col, 1, 10).
    """
    governments = load_governments()
    coalition_whens = []
    in_a_period = []
    for p in governments:
        p_from = p["from"]
        p_to = p.get("to")
        if p_to:
            date_cond = and_(date_col >= p_from, date_col < p_to)
        else:
            date_cond = date_col >= p_from

        coalition_whens.append((and_(date_cond, faction_col.in_(p["coalition"])), "coalition"))
        in_a_period.append(date_cond)

    return case(
        (
            or_(
                faction_col.is_(None),
                faction_col == "",
                faction_col == NO_FACTION,
            ),
            "none",
        ),
        (or_(date_col.is_(None), ~or_(*in_a_period)), "unknown"),
        *coalition_whens,
        else_="opposition",
    )


def role_condition(faction_col, date_col, target_role: str):
    """Return a SQLAlchemy filter condition for matching target_role ('coalition' or 'opposition')."""
    return role_expression(faction_col, date_col) == target_role
