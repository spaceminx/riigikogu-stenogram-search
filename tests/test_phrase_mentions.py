"""Mentions of a quoted phrase count the phrase, not each of its words (RV-03 of the 2026-12-05
audit): one who says the phrase once and one of its words often must not outrank one who says the
phrase several times."""

import os
import sys
from collections import Counter

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

from src.api.search import clear_expansion_cache, keyword_top_speakers, search_by_keyword
from src.load.database import SessionLocal, sqlite_phrase_count
from src.load.loader import create_tables
from src.load.models import Lemma, Speech, SpeechTerm
from src.transform.lemmatizer import lemmatize_text

FIRST_ID = 880_001
# A says the phrase once and "kliima" 12 more times; B says the phrase 3 times
TEXTS = {
    "A": "Kliima muutus on päris. " + "Kliima on oluline. " * 12,
    "B": "Kliima muutus on päris. Kliima muutus on kiire. Kliima muutus on meie mure.",
}


@pytest.fixture(scope="module")
def seeded():
    create_tables()
    clear_expansion_cache()
    session = SessionLocal()
    ids = [FIRST_ID + i for i in range(len(TEXTS))]
    try:
        lemma_ids: dict[str, int] = {}
        for i, (who, text) in enumerate(TEXTS.items()):
            lemmas = lemmatize_text(text)
            sid = FIRST_ID + i
            session.add(
                Speech(
                    id=sid,
                    date="2024-04-0" + str(i + 1),
                    time="10:00",
                    source_file=f"2024-04-0{i + 1}_1000.api",
                    source_url="https://stenogrammid.riigikogu.ee/et/x",
                    speaker=f"Kõneleja {who}",
                    speaker_uuid=f"mentions-{who}",
                    speaker_faction="Isamaa fraktsioon",
                    text=text,
                    text_lemmas=lemmas,
                )
            )
            session.flush()
            for lemma, count in Counter(lemmas.split()).items():
                if lemma not in lemma_ids:
                    row = session.query(Lemma).filter_by(lemma=lemma).first()
                    if row is None:
                        row = Lemma(lemma=lemma)
                        session.add(row)
                        session.flush()
                    lemma_ids[lemma] = row.id
                session.add(SpeechTerm(speech_id=sid, lemma_id=lemma_ids[lemma], count=count))
        session.commit()
        yield
    finally:
        session.query(SpeechTerm).filter(SpeechTerm.speech_id.in_(ids)).delete()
        session.query(Speech).filter(Speech.id.in_(ids)).delete()
        session.commit()
        session.close()
        clear_expansion_cache()


def counts(query, **kwargs):
    results, _ = search_by_keyword(query, include_matched_words=False, **kwargs)
    return [(r["speaker"], r["count"]) for r in results]


@pytest.mark.parametrize("expand", [False, True])
def test_a_phrase_is_counted_as_a_whole(seeded, expand):
    q = '"kliima muutus"'
    assert counts(q, sort_by="match_count_desc", expand=expand) == [
        ("Kõneleja B", 3),
        ("Kõneleja A", 1),
    ]
    assert sorted(counts(q, expand=expand)) == [("Kõneleja A", 1), ("Kõneleja B", 3)]
    speakers = keyword_top_speakers(q, expand=expand)
    assert [(s["speaker"], s["count"]) for s in speakers] == [("Kõneleja B", 3), ("Kõneleja A", 1)]


def test_a_word_searched_on_its_own_still_counts_each_time(seeded):
    assert counts("kliima", sort_by="match_count_desc", expand=False) == [
        ("Kõneleja A", 13),
        ("Kõneleja B", 3),
    ]
    # the phrase as a whole, plus every "kliima" asked for besides it
    assert counts('"kliima muutus" kliima', sort_by="match_count_desc", expand=False) == [
        ("Kõneleja A", 14),
        ("Kõneleja B", 6),
    ]
    speakers = keyword_top_speakers('"kliima muutus" kliima', expand=False)
    assert [(s["speaker"], s["count"]) for s in speakers] == [
        ("Kõneleja A", 14),
        ("Kõneleja B", 6),
    ]


def test_a_phrase_said_twice_in_a_row_counts_twice():
    pattern = "(?:^| )(kliima) (muutus)(?: |$)"
    assert sqlite_phrase_count("kliima muutus kliima muutus", pattern) == 2
    assert sqlite_phrase_count("suur kliima muutus on", pattern) == 1
    assert sqlite_phrase_count("kliimamuutus kliima", pattern) == 0
    assert sqlite_phrase_count(None, pattern) == 0
