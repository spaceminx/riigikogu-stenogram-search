from fastapi import HTTPException
from sqlalchemy import func, or_

from config import STOPWORDS
from src.api.lru import MISSING, LRUDict
from src.load.data_version import data_version
from src.load.models import Lemma, Speech
from src.transform.lemma_links import get_person_lemmas

_UNSET = object()
_CACHE_MAX_SIZE = 2048
MAX_SUGGESTION_DF_RATIO = 0.20
SUGGEST_EXCLUDE = {"miski", "miks", "kaasa"}

_SUGGEST_CACHE: dict = {
    "data_version": _UNSET,
    "total_speeches": None,
    "person_lemmas": None,
    # LRUDict: a separate check and read raced with an eviction or a clear in another request
    # thread and gave a 500 (RV-49 of the 2026-12-05 audit)
    "prefixes": LRUDict(_CACHE_MAX_SIZE),
}


def clear_suggest_cache() -> None:
    """Clear in-process suggestions cache."""
    _SUGGEST_CACHE["data_version"] = _UNSET
    _SUGGEST_CACHE["total_speeches"] = None
    _SUGGEST_CACHE["person_lemmas"] = None
    _SUGGEST_CACHE["prefixes"].clear()


def get_prefix_next(prefix: str) -> str | None:
    """Calculate upper bound for SQLite B-tree range query.

    The bound is the prefix with its last character raised by one. U+D7FF steps over the
    surrogates (which SQLite cannot encode) to U+E000, and U+10FFFF, the last character,
    carries to the one before it; a prefix of only U+10FFFF has no bound (None). RV-50 of
    the 2026-12-05 audit: either character used to raise and answer HTTP 500.
    """
    if not prefix:
        return ""
    head, last = prefix[:-1], ord(prefix[-1])
    if last == 0x10FFFF:
        return get_prefix_next(head) if head else None
    nxt = last + 1
    if 0xD800 <= nxt <= 0xDFFF:
        nxt = 0xE000
    return head + chr(nxt)


def get_search_suggestions(
    prefix: str,
    limit: int = 8,
    session=None,
) -> list[dict]:
    """Retrieve keyword suggestions for a typed search prefix.

    - Prefix: 2–40 chars, trimmed, lowercased for matching (<2 chars raises 422).
    - Uses SQLite unique B-tree index on lemmas(lemma) with range query (>= p and < p_next).
    - Excludes STOPWORDS, lemmas without letters, df < 3, and df > 20% of all speeches.
    - Orders by df desc, then lemma.
    - Capitalises display form for person names.
    """
    trimmed = prefix.strip()
    if len(trimmed) < 2:
        raise HTTPException(status_code=422, detail="Sisesta vähemalt 2 tähemärki.")
    if len(trimmed) > 40:
        raise HTTPException(status_code=422, detail="Maksimaalne pikkus on 40 tähemärki.")

    p_lower = trimmed.lower()
    clamped_limit = min(max(1, limit), 20)
    cache_key = (p_lower, clamped_limit)

    version = data_version(session)
    if _SUGGEST_CACHE["data_version"] != version:
        clear_suggest_cache()
        _SUGGEST_CACHE["data_version"] = version

    cached = _SUGGEST_CACHE["prefixes"].get(cache_key, MISSING)
    if cached is not MISSING:
        return [dict(item) for item in cached]

    # Read once into locals: a clear in another thread may set the cached value back to None
    total_speeches = _SUGGEST_CACHE["total_speeches"]
    if total_speeches is None:
        total_speeches = session.query(func.count(Speech.id)).scalar() or 0
        _SUGGEST_CACHE["total_speeches"] = total_speeches

    person_lemmas = _SUGGEST_CACHE["person_lemmas"]
    if person_lemmas is None:
        try:
            person_lemmas = get_person_lemmas(conn=session.connection())
        except Exception:
            person_lemmas = set()
        _SUGGEST_CACHE["person_lemmas"] = person_lemmas

    p_next = get_prefix_next(p_lower)

    # Range query on lemmas table unique index
    query = (
        session.query(Lemma.lemma, Lemma.df, Lemma.pos)
        .filter(Lemma.lemma >= p_lower)
        .filter(Lemma.df.isnot(None))
        .filter(Lemma.df >= 3)
        .filter(
            or_(
                Lemma.pos.in_(["S", "H", "A", "Y"]),
                Lemma.pos.is_(None),
            )
        )
    )

    if p_next is not None:
        query = query.filter(Lemma.lemma < p_next)

    if total_speeches > 0:
        max_df = total_speeches * MAX_SUGGESTION_DF_RATIO
        query = query.filter(Lemma.df <= max_df)

    rows = query.all()

    valid_items = []
    stopwords = {w.casefold() for w in STOPWORDS}
    for lemma_text, df, pos in rows:
        lemma_cf = lemma_text.casefold()
        if lemma_cf in stopwords or lemma_cf in SUGGEST_EXCLUDE:
            continue
        if not any(c.isalpha() for c in lemma_text):
            continue
        # For NULL-pos lemmas, only keep if it is a known person name lemma
        if pos is None and lemma_text not in person_lemmas:
            continue
        valid_items.append((lemma_text, int(df)))

    # Order by df desc, then lemma asc
    valid_items.sort(key=lambda r: (-r[1], r[0]))
    top_items = valid_items[:clamped_limit]

    results = []
    for lemma_text, df in top_items:
        is_person = lemma_text in person_lemmas
        display_term = lemma_text.capitalize() if is_person else lemma_text
        results.append(
            {
                "term": display_term,
                "lemma": lemma_text,
                "df": df,
                "is_person": is_person,
            }
        )

    _SUGGEST_CACHE["prefixes"][cache_key] = results  # evicts the oldest past the limit

    return results
