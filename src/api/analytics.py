"""Anonymous aggregate page-view counter stored in a separate SQLite database."""

from __future__ import annotations

import csv
import io
import os
import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[2] / "database" / "analytics.db"

# The site's own pages, as in KNOWN_PATH of src/frontend/src/App.jsx; any other path is not counted
KNOWN_PATH = re.compile(
    r"/(otsing|kohalolek|haaletused|fraktsioonid|saadikud|eelnoud|andmed"
    r"|(istung|kone|saadik|haaletus|eelnou)/[^/?#\s]{1,100})?/?",
    re.IGNORECASE,
)
# A utm_source the site's own links use (fb_reel, yt_short, ...); any other is counted without one
SOURCE = re.compile(r"[A-Za-z0-9_.-]{1,64}")
# New (hour, path, source) rows per hour: a flood of made-up paths cannot grow the file for ever
MAX_NEW_ROWS_PER_HOUR = 2000
# Rows one analytics answer may hold
MAX_ROWS = 50_000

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


def record_hit(path: str, source: str = "", db_path: Path | None = None) -> bool:
    """Increment the hourly aggregate counter for a page path and optional source. A path that
    is not one of the site's pages is not counted, nor a new row past the hour's limit."""
    clean_path = (path or "/").split("?")[0]
    if not KNOWN_PATH.fullmatch(clean_path):
        return False
    clean_source = source if source and SOURCE.fullmatch(source) else ""
    hour = datetime.now(UTC).strftime("%Y-%m-%dT%H")
    key = (hour, clean_path, clean_source)
    with closing(_connect(db_path)) as conn:
        conn.execute("begin immediate")
        try:
            done = conn.execute(
                "update hits set count = count + 1 where hour = ? and path = ? and source = ?", key
            ).rowcount
            if not done:
                (rows,) = conn.execute(
                    "select count(*) from hits where hour = ?", (hour,)
                ).fetchone()
                if rows < MAX_NEW_ROWS_PER_HOUR:
                    conn.execute(
                        "insert into hits (hour, path, source, count) values (?, ?, ?, 1)", key
                    )
                    done = 1
            conn.execute("commit")
        except BaseException:
            conn.execute("rollback")
            raise
    return bool(done)


def query_analytics(
    date_from: str | None = None,
    date_to: str | None = None,
    db_path: Path | None = None,
    limit: int = MAX_ROWS,
) -> list[dict]:
    """Return hourly hit aggregates filtered by optional YYYY-MM-DD date bounds, newest first,
    at most `limit` rows."""
    clauses: list[str] = []
    params: list[str | int] = []
    if date_from:
        clauses.append("hour >= ?")
        params.append(f"{date_from}T00")
    if date_to:
        clauses.append("hour <= ?")
        params.append(f"{date_to}T23")
    where = f"where {' and '.join(clauses)}" if clauses else ""
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(
            f"select hour, path, source, count from hits {where} "
            "order by hour desc, count desc limit ?",
            [*params, min(limit, MAX_ROWS)],
        )
        return [dict(r) for r in rows]


def _cell(value) -> str:
    """A CSV cell a spreadsheet shows as text: one that starts like a formula gets a quote."""
    text = str(value)
    return f"'{text}" if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def to_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["hour", "path", "source", "count"])
    for r in rows:
        writer.writerow([_cell(r["hour"]), _cell(r["path"]), _cell(r["source"]), r["count"]])
    return out.getvalue()
