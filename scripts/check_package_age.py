"""Fail when a pinned Python package was published less than 7 days ago.

New releases are the riskiest: a compromised or broken one is usually pulled within days.
Dependabot waits 7 days for version updates (cooldown) and uv waits the same when
requirements.txt is compiled ([tool.uv.pip] exclude-newer in pyproject.toml); this check holds
every pin to it, whoever wrote it. RV-64 of the 2026-12-05 audit.

A release that must go in sooner (a security fix) is listed in package-age-allow.txt as
name==version, with a comment on why.

    python scripts/check_package_age.py requirements-dev.txt
"""

import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

MIN_AGE = timedelta(days=7)
ALLOW_FILE = Path(__file__).resolve().parents[1] / "package-age-allow.txt"
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?==([^\s;#]+)")


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def read_pins(path: Path, seen: set[Path] | None = None) -> dict[str, str]:
    """name -> version for every `name==version` line, following `-r other.txt`."""
    seen = seen if seen is not None else set()
    path = path.resolve()
    if path in seen:
        return {}
    seen.add(path)
    pins: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith(("-r ", "--requirement ")):
            pins.update(read_pins(path.parent / line.split(maxsplit=1)[1], seen))
            continue
        match = PIN.match(line)
        if match:
            pins[normalize(match.group(1))] = match.group(2)
    return pins


def read_allowed(path: Path = ALLOW_FILE) -> set[tuple[str, str]]:
    if not path.exists():
        return set()
    allowed = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        match = PIN.match(raw.split("#", 1)[0].strip())
        if match:
            allowed.add((normalize(match.group(1)), match.group(2)))
    return allowed


def pypi_upload_time(name: str, version: str) -> datetime:
    """When the release's first file reached PyPI."""
    url = f"https://pypi.org/pypi/{name}/{version}/json"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=20) as response:  # noqa: S310 (fixed host)
                files = json.load(response)["urls"]
            break
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(5)
    times = [
        datetime.fromisoformat(f["upload_time_iso_8601"].replace("Z", "+00:00")) for f in files
    ]
    if not times:
        raise ValueError(f"{name}=={version} has no files on PyPI")
    return min(times)


def too_young(
    pins: dict[str, str],
    allowed: set[tuple[str, str]],
    upload_time: Callable[[str, str], datetime],
    now: datetime,
) -> list[str]:
    """Pins published less than MIN_AGE before `now` and not allowed, as 'name==version (age)'."""
    young = []
    for name, version in sorted(pins.items()):
        if (name, version) in allowed:
            continue
        age = now - upload_time(name, version)
        if age < MIN_AGE:
            young.append(f"{name}=={version} ({age.total_seconds() / 86400:.1f} days old)")
    return young


def main(argv: list[str] | None = None) -> int:
    files = [Path(p) for p in (argv if argv is not None else sys.argv[1:])] or [
        Path("requirements-dev.txt")
    ]
    pins: dict[str, str] = {}
    for path in files:
        pins.update(read_pins(path))
    young = too_young(pins, read_allowed(), pypi_upload_time, datetime.now(UTC))
    if young:
        print(f"Pinned releases younger than {MIN_AGE.days} days:")
        for line in young:
            print(f"  {line}")
        print("Wait, pin an older release, or list a needed one in package-age-allow.txt.")
        return 1
    print(f"All {len(pins)} pinned releases are at least {MIN_AGE.days} days old.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
