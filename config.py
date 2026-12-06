import json
import os
from datetime import date, datetime, timedelta

UNEDITED_REFETCH_DAYS = 60
# Votings and attendance checks this recent are downloaded again on every run and replace what
# was saved, so Riigikogu's corrections reach the site (RV-46 of the 2026-12-05 audit)
RECORDS_REFRESH_DAYS = 7


def records_refresh_from(now=None) -> str:
    """First sitting date (YYYY-MM-DD) whose votings and attendance checks are refreshed."""
    return ((now or datetime.now()) - timedelta(days=RECORDS_REFRESH_DAYS)).strftime("%Y-%m-%d")


def active_years(now: datetime | None = None) -> list[str]:
    """Jooksev aasta ja aasta, kuhu jääb kuupäev UNEDITED_REFETCH_DAYS päeva tagasi."""
    now = now or datetime.now()
    return sorted({str(now.year), str((now - timedelta(days=UNEDITED_REFETCH_DAYS)).year)})


PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

OUTPUT_DIR_PROCESSED = os.environ.get(
    "OUTPUT_DIR_PROCESSED", os.path.join(PROJECT_ROOT, "data", "processed")
)

DATABASE_DIR = os.environ.get("DATABASE_DIR", os.path.join(PROJECT_ROOT, "database"))
DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(DATABASE_DIR, "riigikogu.sqlite"))
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{DATABASE_PATH}")

# The daily pipeline counts consecutive failures of its warning-only fetch steps in this file
# (under DATABASE_DIR); the run fails, and /system/status warns, from this many on
WARNING_STEP_FAILURES_FILE = "warning_step_failures.json"
STALE_AFTER_FAILURES = 3

B2_ENDPOINT_URL = os.environ.get("B2_ENDPOINT_URL", "https://s3.eu-central-003.backblazeb2.com")
B2_BUCKET_NAME = os.environ.get("B2_BUCKET_NAME", "riigikogu-stenograms")

# First day of the XIII Riigikogu; the archive covers every membership from it on
START_DATE = "2015-03-30"

IGNORED_VERBATIMS: dict[str, str] = {
    "202103250048": "Duplicate night verbatim of 2021-03-24 14:00 session",
}

DEFAULT_MEMBERSHIP_DATES: dict[str, tuple[str, str]] = {
    "13": ("2015-03-30", "2019-04-03"),
    "14": ("2019-04-04", "2023-04-09"),
    "15": ("2023-04-10", "2099-12-31"),
}


def load_membership_dates() -> dict[str, tuple[str, str]]:
    """Load membership dates from memberships.json cache, or fallback to defaults."""
    cache_path = os.path.join(OUTPUT_DIR_PROCESSED, "memberships.json")
    if os.path.exists(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as f:
                data = json.load(f)
            dates = {}
            for k, v in data.items():
                if isinstance(v, dict) and "startDate" in v and "endDate" in v:
                    dates[str(k)] = (v["startDate"], v["endDate"])
            if dates:
                return dates
        except Exception:
            pass
    return DEFAULT_MEMBERSHIP_DATES


class _DynamicMembershipDates(dict):
    """Dynamic mapping that reloads from memberships.json cache on access."""

    def _get_current(self) -> dict[str, tuple[str, str]]:
        return load_membership_dates()

    def __contains__(self, key: object) -> bool:
        return key in self._get_current()

    def __getitem__(self, key: str) -> tuple[str, str]:
        return self._get_current()[key]

    def get(self, key: str, default=None):
        return self._get_current().get(key, default)

    def items(self):
        return self._get_current().items()

    def keys(self):
        return self._get_current().keys()

    def values(self):
        return self._get_current().values()

    def __iter__(self):
        return iter(self._get_current())

    def __len__(self) -> int:
        return len(self._get_current())

    def copy(self) -> dict[str, tuple[str, str]]:
        return dict(self._get_current())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, dict):
            return dict(self._get_current()) == other
        return False

    def __repr__(self) -> str:
        return repr(self._get_current())


MEMBERSHIP_DATES: dict[str, tuple[str, str]] = _DynamicMembershipDates()


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def latest_membership(today: str | date | datetime | None = None) -> str:
    """Return the newest membership number whose start date <= today (fallback to highest number)."""
    dates = MEMBERSHIP_DATES
    if not dates:
        dates = DEFAULT_MEMBERSHIP_DATES
    if today is None:
        today_str = _today_str()
    elif isinstance(today, (datetime, date)):
        today_str = today.strftime("%Y-%m-%d")
    else:
        today_str = str(today)

    started = [k for k, (start, _end) in dates.items() if start <= today_str]
    if started:
        return str(max(started, key=lambda x: int(x)))
    return str(max(dates.keys(), key=lambda x: int(x)))


STOPWORDS = {
    "ja",
    "ning",
    "ega",
    "ehk",
    "nii",
    "või",
    "et",
    "olema",
    "see",
    "siis",
    "ka",
    "kui",
    "tema",
    "nad",
    "meie",
    "teie",
    "mina",
    "sina",
    "nemad",
    "aga",
    "kas",
    "mis",
    "kes",
    "ei",
    "mitte",
    "oma",
    "kuid",
    "sest",
    "nagu",
    "kus",
}
