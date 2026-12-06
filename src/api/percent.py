"""Percentages for the API, rounded to one decimal place."""


def percent(part: float, total: float) -> float:
    """`part` of `total` (> 0) as a percentage with one decimal.

    Plain rounding shows one vote missed of 2500 as 100.0 and one speech of 3000 as 0.0, the
    same as none missed and none at all. A share that is not whole or nothing stays off 100.0
    and 0.0: 99.9 and 0.1 at most (RV-55 of the 2026-12-05 audit).
    """
    value = round(part / total * 100, 1)
    if value >= 100.0 and part < total:
        return 99.9
    if value <= 0.0 and part > 0:
        return 0.1
    return value
