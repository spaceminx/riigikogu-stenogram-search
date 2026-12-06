"""The container health check restarts a stuck server, never a pipeline job (RV-22)."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def hc(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("healthcheck", ROOT / "scripts/healthcheck.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "COUNT_FILE", tmp_path / "failures")
    kills = []
    monkeypatch.setattr(module.os, "kill", lambda pid, sig: kills.append(pid))
    module.kills = kills
    return module


def answer(hc, monkeypatch, ok):
    def urlopen(url, timeout):
        if not ok:
            raise OSError("connection refused")

    monkeypatch.setattr(hc.urllib.request, "urlopen", urlopen)


def test_three_failures_in_a_row_stop_the_server(hc, monkeypatch):
    monkeypatch.setattr(hc, "_serving_api", lambda: True)
    answer(hc, monkeypatch, ok=False)
    assert [hc.main(), hc.main()] == [1, 1] and hc.kills == []
    answer(hc, monkeypatch, ok=True)
    assert hc.main() == 0  # a success starts the count again
    answer(hc, monkeypatch, ok=False)
    assert [hc.main(), hc.main(), hc.main()] == [1, 1, 1]
    assert hc.kills == [1]


def test_a_pipeline_job_in_the_same_image_is_never_stopped(hc, monkeypatch):
    monkeypatch.setattr(hc, "_serving_api", lambda: False)
    answer(hc, monkeypatch, ok=False)
    assert [hc.main() for _ in range(5)] == [1] * 5
    assert hc.kills == []
