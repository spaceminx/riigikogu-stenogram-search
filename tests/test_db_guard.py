import os
import tempfile

from tests.db_guard import unsafe_database


def test_the_tests_refuse_a_database_outside_the_temporary_directory():
    """RV-47 of the 2026-12-05 audit: a run without conftest emptied the real database."""
    temp = os.path.join(tempfile.gettempdir(), "riigikogu_test_x", "t.sqlite")
    assert unsafe_database({"DATABASE_URL": f"sqlite:///{temp}", "DATABASE_PATH": temp}) is None
    assert unsafe_database(dict(os.environ)) is None  # this run, set by conftest
    real = "/srv/riigikogu/database/riigikogu.sqlite"
    assert "DATABASE_URL" in unsafe_database(
        {"DATABASE_URL": f"sqlite:///{real}", "DATABASE_PATH": temp}
    )
    assert "DATABASE_PATH" in unsafe_database(
        {"DATABASE_URL": f"sqlite:///{temp}", "DATABASE_PATH": real}
    )
    assert "not set" in unsafe_database({})
