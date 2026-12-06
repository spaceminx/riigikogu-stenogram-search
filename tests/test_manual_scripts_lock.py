"""RV-40 of the 2026-12-05 audit: the manual data scripts wrote the year files the daily
pipeline was writing at the same time."""

import pytest

import src.load.lock as lock
from scripts import backfill_history, remove_ignored_sessions, repair_speaker_uuids


@pytest.mark.parametrize(
    ("main", "argv", "work"),
    [
        (backfill_history.main, ["--year", "2021"], (backfill_history, "run_backfill")),
        (backfill_history.main, ["--upload-only"], (backfill_history, "run_upload_only")),
        (
            remove_ignored_sessions.main,
            ["--year", "2021", "--apply"],
            (remove_ignored_sessions, "remove_ignored_sessions"),
        ),
        (repair_speaker_uuids.main, ["--apply"], (repair_speaker_uuids, "repair_speaker_uuids")),
    ],
)
def test_a_manual_script_stops_while_the_pipeline_holds_the_lock(
    tmp_path, monkeypatch, main, argv, work
):
    monkeypatch.setattr(lock, "DATABASE_DIR", str(tmp_path))
    ran = []
    monkeypatch.setattr(*work, lambda *a, **kw: ran.append(1) or 0)
    with lock.sync_lock(database_dir=str(tmp_path)):  # the pipeline is running
        with pytest.raises(SystemExit) as stopped:
            main(argv)
    assert stopped.value.code == 1 and ran == []
    try:  # free again: the script runs
        main(argv)
    except SystemExit as done:
        assert done.code == 0
    assert ran == [1]
