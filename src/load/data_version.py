"""A marker that changes whenever a sync writes data, so the API's in-process caches see it.

`last_sync_at` is written only by a sync with no failed step (it is the "last good sync" shown on
/system/status), but the steps that did succeed have already saved their rows. Caches keyed on it
alone would mix old and new data until the next clean sync (RV-14 of the 2026-12-05 audit).
"""

from __future__ import annotations

from datetime import UTC, datetime

from src.load.models import SystemMeta

DATA_VERSION = "data_version"
LAST_SYNC_AT = "last_sync_at"


def data_version(session) -> str | None:
    """The key the API's caches compare: it changes with every sync step that ran, and with
    `last_sync_at`. None when system_meta cannot be read."""
    try:
        rows = dict(
            session.query(SystemMeta.key, SystemMeta.value)
            .filter(SystemMeta.key.in_([DATA_VERSION, LAST_SYNC_AT]))
            .all()
        )
    except Exception:
        return None
    if not rows:
        return None
    return f"{rows.get(DATA_VERSION) or ''}|{rows.get(LAST_SYNC_AT) or ''}"


def mark_data_changed(session) -> None:
    """Record that data may have changed; commits."""
    stamp = datetime.now(UTC).isoformat()
    row = session.query(SystemMeta).filter_by(key=DATA_VERSION).first()
    if row:
        row.value = stamp
    else:
        session.add(SystemMeta(key=DATA_VERSION, value=stamp))
    session.commit()
