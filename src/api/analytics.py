"""Anonymous aggregate page-view counter stored in a separate SQLite database."""

from __future__ import annotations

import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[2] / "database" / "analytics.db"

SCHEMA = """
create table if not exists hits (
  hour text not null,
  path text not null,
  source text not null default '',
  count integer not null default 0,
  primary key (hour, path, source)
);
create index if not exists hits_hour on hits (hour);
"""


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or Path(os.environ.get("ANALYTICS_DB_PATH", str(DEFAULT_DB)))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("pragma journal_mode=wal")
    conn.executescript(SCHEMA)
    return conn


def record_hit(path: str, source: str = "", db_path: Path | None = None) -> None:
    """Increment the hourly aggregate counter for a page path and optional source."""
    clean_path = (path or "/").split("?")[0][:200]
    clean_source = (source or "")[:64]
    hour = datetime.now(UTC).strftime("%Y-%m-%dT%H")
    with _connect(db_path) as conn:
        conn.execute(
            "insert into hits (hour, path, source, count) values (?, ?, ?, 1) "
            "on conflict(hour, path, source) do update set count = count + 1",
            (hour, clean_path, clean_source),
        )


def query_analytics(
    date_from: str | None = None,
    date_to: str | None = None,
    db_path: Path | None = None,
) -> list[dict]:
    """Return hourly hit aggregates filtered by optional YYYY-MM-DD date bounds."""
    clauses: list[str] = []
    params: list[str] = []
    if date_from:
        clauses.append("hour >= ?")
        params.append(f"{date_from}T00")
    if date_to:
        clauses.append("hour <= ?")
        params.append(f"{date_to}T23")
    where = f"where {' and '.join(clauses)}" if clauses else ""
    with _connect(db_path) as conn:
        rows = conn.execute(
            f"select hour, path, source, count from hits {where} order by hour desc, count desc",
            params,
        )
        return [dict(r) for r in rows]
