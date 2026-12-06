"""A search whose SQL runs too long is stopped with a 503, and the limit does not stay on the
pooled connection (RV-15 of the 2026-12-05 audit)."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from src.api import search
from src.api.main import app
from src.load.database import SessionLocal
from src.load.loader import create_tables

client = TestClient(app)


@pytest.fixture(autouse=True)
def tables():
    create_tables()


@pytest.mark.parametrize(
    "path", ["/search?q=eelarve", "/search/activity?q=eelarve", "/search/speakers?q=eelarve"]
)
def test_a_search_past_the_time_limit_is_stopped(monkeypatch, path):
    monkeypatch.setattr(search, "SEARCH_TIME_LIMIT", -1.0)
    monkeypatch.setattr(search, "_PROGRESS_STEPS", 1)
    res = client.get(path)
    assert res.status_code == 503
    assert "liiga kaua" in res.json()["detail"]

    # the connection goes back to the pool without the limit
    monkeypatch.undo()
    for _ in range(5):
        session = SessionLocal()
        try:
            assert session.execute(text("select count(*) from speeches")).scalar() >= 0
        finally:
            session.close()
    assert client.get(path).status_code == 200


def test_a_search_within_the_limit_is_not_stopped():
    session = search.time_limited_session(seconds=60)
    try:
        assert session.execute(text("select count(*) from speeches")).scalar() >= 0
    finally:
        search.close_time_limited(session)
