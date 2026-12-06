"""The guard against a truncated fetch replacing a stored sitting.

A sitting of GUARDED_FROM speeches or more is not replaced by a version with fewer than
SHRINK_LIMIT of them, whether the
new version is unedited or edited: a version that much shorter is more likely a truncated answer
from the Riigikogu API than speeches removed upstream, and an edited sitting is final, so a short
one would stay. The old version is kept and a warning printed; the next run fetches it again.

When the shrink is known to be real, name the sitting in ALLOW_SHRINK (source_file keys,
comma-separated, e.g. ALLOW_SHRINK=2026-11-18_1000.api) for one run.
"""

import os

SHRINK_LIMIT = 0.8
# A sitting of fewer speeches is replaced freely: an edit merging two of them is a real shrink
GUARDED_FROM = 5


def allowed_shrinks() -> set[str]:
    return {s.strip() for s in os.environ.get("ALLOW_SHRINK", "").split(",") if s.strip()}


def refuses_shrink(src_file: str, old_count: int, new_count: int, where: str) -> bool:
    """True (and a warning printed) when `new_count` speeches would replace `old_count` in
    `where` with too few; False when the new version may replace the old one."""
    if old_count < GUARDED_FROM or new_count >= old_count * SHRINK_LIMIT:
        return False
    if src_file in allowed_shrinks():
        print(
            f"Notice: Replacing {src_file} in {where}: {new_count} speeches for {old_count} "
            "(ALLOW_SHRINK)."
        )
        return False
    print(
        f"Warning: Not replacing {src_file} in {where}: new version has {new_count} speeches, "
        f"stored {old_count}. Set ALLOW_SHRINK={src_file} if the shrink is real."
    )
    return True
