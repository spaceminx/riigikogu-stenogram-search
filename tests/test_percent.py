from src.api.percent import percent


def test_a_share_that_is_not_whole_or_nothing_stays_off_100_and_0():
    """RV-55 of the 2026-12-05 audit: 2499 of 2500 was 100.0, 1 of 3000 was 0.0."""
    assert percent(2499, 2500) == 99.9
    assert percent(1, 3000) == 0.1
    assert percent(2500, 2500) == 100.0
    assert percent(0, 2500) == 0.0
    assert percent(203, 328) == 61.9
