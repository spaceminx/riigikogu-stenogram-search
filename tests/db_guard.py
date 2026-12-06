"""A pytest plugin (loaded by pyproject's addopts) that refuses to run the tests against a
database outside the temporary directory. tests/conftest.py points DATABASE_URL and
DATABASE_PATH there; a run that skips it (--noconftest, another rootdir) would otherwise let
fixtures such as test_phrase_search's reset_search_state empty the developer's real database
(RV-47 of the 2026-12-05 audit)."""

import os
import tempfile
from pathlib import Path

import pytest


def unsafe_database(environ: dict[str, str]) -> str | None:
    """Why the database the tests would use is not a throwaway one, or None when it is."""
    url = environ.get("DATABASE_URL", "")
    if not url.startswith("sqlite:///"):
        return f"DATABASE_URL is {url or 'not set'}, not a temporary SQLite file"
    temp = Path(tempfile.gettempdir()).resolve()
    for name, value in (
        ("DATABASE_URL", url.removeprefix("sqlite:///")),
        ("DATABASE_PATH", environ.get("DATABASE_PATH", "")),
    ):
        if not value or not Path(value).resolve().is_relative_to(temp):
            return f"{name} points to {value or 'nothing'}, outside {temp}"
    return None


def pytest_sessionstart(session):
    problem = unsafe_database(dict(os.environ))
    if problem:
        pytest.exit(
            f"Refusing to run the tests: {problem}. Run pytest from the repository root, with "
            "tests/conftest.py, which sets a temporary database.",
            returncode=2,
        )
