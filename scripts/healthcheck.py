"""Docker HEALTHCHECK of the API container: GET / on the local server.

Docker only marks a failing container unhealthy, and `restart: unless-stopped` restarts only one
that exited, so a stuck server would keep answering errors. After FAILURES_BEFORE_RESTART failed
checks in a row this stops the server (PID 1), and Docker starts the container again (RV-22 of the
2026-12-05 audit). Only the standard library: the image has no curl.
"""

from __future__ import annotations

import os
import signal
import sys
import urllib.request
from pathlib import Path

URL = "http://localhost:8000/"
FAILURES_BEFORE_RESTART = 3
COUNT_FILE = Path("/tmp/healthcheck_failures")


def _serving_api() -> bool:
    """PID 1 is the API server, not a pipeline job run in the same image."""
    try:
        return b"uvicorn" in Path("/proc/1/cmdline").read_bytes()
    except OSError:
        return False


def _failures_so_far() -> int:
    try:
        return int(COUNT_FILE.read_text())
    except (OSError, ValueError):
        return 0


def main() -> int:
    try:
        urllib.request.urlopen(URL, timeout=4)
    except Exception as exc:  # noqa: BLE001  any failure counts
        failures = _failures_so_far() + 1
        COUNT_FILE.write_text(str(failures))
        print(f"health check failed ({failures} in a row): {exc}")
        if failures >= FAILURES_BEFORE_RESTART and _serving_api():
            print("stopping the server so Docker restarts the container")
            COUNT_FILE.unlink(missing_ok=True)
            os.kill(1, signal.SIGTERM)
        return 1
    COUNT_FILE.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
