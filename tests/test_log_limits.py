"""Logs are bounded (RV-67 of the 2026-12-05 audit)."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_every_service_has_a_log_limit_and_no_access_log_is_kept():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert 'max-size: "10m"' in compose and 'max-file: "3"' in compose
    assert compose.count("logging: *logging") == 2  # backend and pipeline
    assert '"--no-access-log"' in (ROOT / "Dockerfile").read_text(encoding="utf-8")


def test_a_log_past_its_size_moves_aside(tmp_path):
    log = tmp_path / "job.log"
    log.write_text("x" * 20, encoding="utf-8")
    script = str(ROOT / "scripts" / "rotate_log.sh")
    subprocess.run(["sh", script, str(log), "100"], check=True)
    assert log.exists() and not (tmp_path / "job.log.1").exists()  # under the size: kept
    subprocess.run(["sh", script, str(log), "10"], check=True)
    assert not log.exists() and (tmp_path / "job.log.1").read_text(encoding="utf-8") == "x" * 20
    subprocess.run(["sh", script, str(tmp_path / "none.log")], check=True)  # no log yet: fine
