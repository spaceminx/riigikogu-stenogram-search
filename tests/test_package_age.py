"""RV-64 of the 2026-12-05 audit: the 7-day wait on new packages is checked, not only claimed."""

from datetime import UTC, datetime, timedelta

from scripts.check_package_age import read_allowed, read_pins, too_young

NOW = datetime(2026, 12, 6, tzinfo=UTC)


def test_pins_follow_included_files_and_normalize_names(tmp_path):
    (tmp_path / "base.txt").write_text(
        "Foo_Bar==1.0\n    # via x\nbaz[extra]==2.0 ; python_version>'3'\n"
    )
    (tmp_path / "dev.txt").write_text("-r base.txt\nqux==3.0\n# comment\n")
    assert read_pins(tmp_path / "dev.txt") == {"foo-bar": "1.0", "baz": "2.0", "qux": "3.0"}


def test_a_release_younger_than_a_week_fails_unless_allowed(tmp_path):
    ages = {"old": 30, "young": 2, "fixed": 1}

    def uploaded(name, version):
        return NOW - timedelta(days=ages[name])

    allow = tmp_path / "allow.txt"
    allow.write_text("# why\nfixed==1.0  # security fix\n")
    pins = {"old": "1.0", "young": "1.0", "fixed": "1.0"}
    young = too_young(pins, read_allowed(allow), uploaded, NOW)
    assert young == ["young==1.0 (2.0 days old)"]
    assert too_young({"old": "1.0"}, set(), uploaded, NOW) == []
