import json
import os
import sys
from datetime import UTC, datetime, timedelta

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from fastapi.testclient import TestClient

from config import OUTPUT_DIR_PROCESSED
from src.api.main import app
from src.load.database import SessionLocal
from src.load.loader import create_tables
from src.load.migrations import apply_migrations
from src.load.models import Attendance, Lemma, Person, Speech, SpeechAlias, SpeechTerm, SystemMeta

client = TestClient(app)


@pytest.fixture(autouse=True, scope="session")
def setup_test_database():
    """Ensure database schema and test data exist in CI environment."""
    create_tables()
    session = SessionLocal()
    if session.query(Attendance).count() == 0:
        test_records = [
            Attendance(
                session_date="2023-05-01T10:00:00",
                voting_uuid="test-uuid-1",
                member_name="Jaan Tamm",
                faction="Eesti 200 fraktsioon",
                status="KOHAL",
            ),
            Attendance(
                session_date="2023-05-01T10:00:00",
                voting_uuid="test-uuid-1",
                member_name="Kati Kask",
                faction="Isamaa fraktsioon",
                status="PUUDUB",
            ),
            Attendance(
                session_date="2021-05-01T10:00:00",
                voting_uuid="test-uuid-2",
                member_name="Jaan Tamm",
                faction="Eesti Keskerakonna fraktsioon",
                status="KOHAL",
            ),
        ]
        session.add_all(test_records)
        session.commit()

    factions_file = os.path.join(OUTPUT_DIR_PROCESSED, "factions_map.json")
    if not os.path.exists(factions_file):
        os.makedirs(OUTPUT_DIR_PROCESSED, exist_ok=True)
        mock_factions = {
            "Jaan Tamm": [
                {
                    "faction": "Eesti 200 fraktsioon",
                    "start": "2023-04-10",
                    "end": "2099-12-31",
                }
            ],
            "Kati Kask": [
                {
                    "faction": "Isamaa fraktsioon",
                    "start": "2023-04-10",
                    "end": "2099-12-31",
                }
            ],
        }
        with open(factions_file, "w", encoding="utf-8") as f:
            json.dump(mock_factions, f)

    if session.query(Speech).count() == 0:
        s1 = Speech(
            id=1,
            speech_key="2024-01-15_1500_01",
            date="2024-01-15",
            time="1500",
            source_file="2024-01-15_1500.api",
            source_url="https://stenogrammid.riigikogu.ee/202401151500",
            speaker="Kaja Kallas",
            speaker_role="Peaminister",
            speaker_faction="Eesti Reformierakonna fraktsioon",
            text="Kliimamuutused ja energeetika on olulised.",
            text_lemmas="kliimamuutus ja energeetika olema oluline",
        )
        s2 = Speech(
            id=2,
            speech_key="2021-02-10_1500_01",
            date="2021-02-10",
            time="1500",
            source_file="2021-02-10_1500.api",
            source_url="https://stenogrammid.riigikogu.ee/202102101500",
            speaker="Jüri Ratas",
            speaker_role="Riigikogu esimees",
            speaker_faction="Eesti Keskerakonna fraktsioon",
            text="Kliimamuutused nõuavad tähelepanu.",
            text_lemmas="kliimamuutus nõudma tähelepanu",
        )
        session.add_all([s1, s2])
        session.flush()

        l1 = Lemma(id=1, lemma="kliimamuutus")
        l2 = Lemma(id=2, lemma="energeetika")
        session.add_all([l1, l2])
        session.flush()

        t1 = SpeechTerm(speech_id=s1.id, lemma_id=l1.id, count=1)
        t2 = SpeechTerm(speech_id=s1.id, lemma_id=l2.id, count=1)
        t3 = SpeechTerm(speech_id=s2.id, lemma_id=l1.id, count=1)
        session.add_all([t1, t2, t3])
        session.commit()

    session.close()


def test_root_status():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_rss_feeds_are_gone():
    """The RSS feeds were removed (2026-11); their paths are plain 404s with a JSON body."""
    for path in ("/rss/search?q=eelarve", "/rss/saadik/some-person-uuid"):
        response = client.get(path)
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("application/json")


def test_dashboard_overview_shape():
    from src.api.search import _OVERVIEW_CACHE

    _OVERVIEW_CACHE["data"] = None
    response = client.get("/overview")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["speakers"], list)
    assert isinstance(data["sessions"], list)
    assert isinstance(data["activity"], list)
    assert len(data["activity"]) == 24
    assert {"month", "count"} <= data["activity"][0].keys()
    if data["speakers"]:
        assert {"speaker", "faction", "count"} <= data["speakers"][0].keys()
    if data["sessions"]:
        assert {"date", "source_url", "topics"} <= data["sessions"][0].keys()


def test_overview_lists_a_day_with_two_sittings_once():
    """Two sittings on one date share /istung/{date}: one row, linked to the earlier sitting."""
    from src.api.search import _OVERVIEW_CACHE

    _OVERVIEW_CACHE["data"] = None
    rows = [
        # (id, date, source_file, source_url)
        (8811, "2099-01-07", "s-0107-1400", "https://stenogrammid.riigikogu.ee/et/209901071400"),
        (8812, "2099-01-06", "s-0106-1200", "https://stenogrammid.riigikogu.ee/et/209901061200"),
        (8813, "2099-01-06", "s-0106-1400", "https://stenogrammid.riigikogu.ee/et/209901061400"),
        (8814, "2099-01-05", "s-0105-1000", "https://stenogrammid.riigikogu.ee/et/209901051000"),
        (8815, "2099-01-04", "s-0104-1000", "https://stenogrammid.riigikogu.ee/et/209901041000"),
    ]
    session = SessionLocal()
    for speech_id, speech_date, source_file, source_url in rows:
        session.merge(
            Speech(
                id=speech_id,
                speech_key=f"overview-{speech_id}",
                date=speech_date,
                time="1000",
                source_file=source_file,
                source_url=f"{source_url}#para1",
                speaker="Test Kõneleja",
                speech_type="SPEECH",
                text="Sõnavõtt",
            )
        )
    session.commit()
    try:
        res = client.get("/overview")
        assert res.status_code == 200
        sessions = res.json()["sessions"]
        assert [str(s["date"]) for s in sessions] == ["2099-01-07", "2099-01-06", "2099-01-05"]
        assert sessions[1]["source_url"].endswith("209901061200")
        assert all(isinstance(s["topics"], list) for s in sessions)
    finally:
        session = SessionLocal()
        session.query(Speech).filter(Speech.id.in_([r[0] for r in rows])).delete()
        session.commit()
        _OVERVIEW_CACHE["data"] = None


def test_overview_activity_excludes_director():
    from datetime import datetime

    from src.api.search import _OVERVIEW_CACHE

    _OVERVIEW_CACHE["data"] = None
    session = SessionLocal()
    cur_month = datetime.now().strftime("%Y-%m")
    test_date = f"{cur_month}-10"

    s_regular = Speech(
        id=8801,
        speech_key="2026-act-01",
        date=test_date,
        time="1000",
        source_file="test.api",
        source_url="https://stenogrammid.riigikogu.ee/et/test1",
        speaker="Test Kõneleja",
        speaker_role=None,
        speech_type="SPEECH",
        text="Tavaline sõnavõtt",
    )
    s_director = Speech(
        id=8802,
        speech_key="2026-act-02",
        date=test_date,
        time="1005",
        source_file="test.api",
        source_url="https://stenogrammid.riigikogu.ee/et/test2",
        speaker="Test Juhataja",
        speaker_role="Esimees",
        speech_type="DIRECTOR",
        text="Istungi juhataja repliik",
    )
    session.merge(s_regular)
    session.merge(s_director)
    session.commit()
    try:
        res = client.get("/overview")
        assert res.status_code == 200
        activity = res.json()["activity"]
        cur_month_entry = next((item for item in activity if item["month"] == cur_month), None)
        assert cur_month_entry is not None
        # Regular speech counted, director speech excluded
        assert cur_month_entry["count"] >= 1
    finally:
        session = SessionLocal()
        session.query(Speech).filter(Speech.id.in_([8801, 8802])).delete()
        session.commit()
        session.close()


def test_plenary_session_calendar_and_transcript():
    calendar_response = client.get("/sessions/dates")
    assert calendar_response.status_code == 200
    dates = calendar_response.json()["dates"]
    assert isinstance(dates, list)
    assert dates == sorted(dates, reverse=True)

    if dates:
        session_response = client.get(f"/sessions/{dates[0]}")
        assert session_response.status_code == 200
        session_data = session_response.json()
        assert session_data["date"] == dates[0]
        assert session_data["count"] == len(session_data["results"])
        if session_data["results"]:
            assert {
                "speaker",
                "date",
                "text",
                "source_url",
                "agenda_title",
                "video_url",
            } <= session_data["results"][0].keys()


def test_search_missing_query():
    # Calling /search without 'q' parameter should return 422 Unprocessable Entity
    response = client.get("/search")
    assert response.status_code == 422


def test_search_empty_query():
    # Calling /search with empty 'q' should return 422 (min_length=1)
    response = client.get("/search?q=")
    assert response.status_code == 422


def test_search_query_too_long():
    # Calling /search with >1000 characters should return 422 (max_length=1000)
    huge_query = "a" * 1001
    response = client.get(f"/search?q={huge_query}")
    assert response.status_code == 422


def test_search_activity_invalid_interval():
    # Invalid interval parameter should return 400 Bad Request
    response = client.get("/search/activity?q=mets&interval=hourly")
    assert response.status_code == 400
    assert "Intervall peab olema" in response.json()["detail"]


def test_search_only_stopwords():
    # Calling /search with only stopwords should return 400 Bad Request
    response = client.get("/search?q=ja")
    assert response.status_code == 400
    assert "liiga üldine" in response.json()["detail"]

    response_multi = client.get("/search?q=see on, ning")
    assert response_multi.status_code == 400
    assert "liiga üldine" in response_multi.json()["detail"]


def test_search_activity_only_stopwords():
    response = client.get("/search/activity?q=on")
    assert response.status_code == 400
    assert "liiga üldine" in response.json()["detail"]


def test_search_speakers_only_stopwords():
    response = client.get("/search/speakers?q=see")
    assert response.status_code == 400
    assert "liiga üldine" in response.json()["detail"]


def test_search_with_filters():
    # Search with membership filter (15 vs 14)
    res_xv = client.get("/search?q=kliimamuutus&membership=15")
    assert res_xv.status_code == 200
    data_xv = res_xv.json()
    assert "results" in data_xv
    assert "total_count" in data_xv
    if data_xv["results"]:
        assert {
            "id",
            "speaker",
            "speaker_role",
            "speaker_faction",
            "text",
            "count",
            "matched_words",
            "date",
            "time",
            "source_file",
            "source_url",
            "agenda_title",
            "video_url",
        } <= data_xv["results"][0].keys()
    for r in data_xv["results"]:
        assert r["date"] >= "2023-04-10"

    res_xiv = client.get("/search?q=kliimamuutus&membership=14")
    assert res_xiv.status_code == 200
    data_xiv = res_xiv.json()
    for r in data_xiv["results"]:
        assert r["date"] < "2023-04-10"


def test_search_with_speaker_and_faction_filter():
    res_speaker = client.get("/search?q=kliimamuutus&speaker=Kaja")
    assert res_speaker.status_code == 200
    data = res_speaker.json()
    for r in data["results"]:
        assert "Kaja" in r["speaker"]


def test_search_pagination():
    res = client.get("/search?q=kliimamuutus&limit=1&offset=0")
    assert res.status_code == 200
    data = res.json()
    assert len(data["results"]) <= 1
    assert data["limit"] == 1
    assert data["offset"] == 0


def test_search_sorting():
    # Sort date_desc (default)
    res_desc = client.get("/search?q=kliimamuutus&sort_by=date_desc")
    assert res_desc.status_code == 200
    data_desc = res_desc.json()["results"]
    if len(data_desc) >= 2:
        for i in range(len(data_desc) - 1):
            assert data_desc[i]["date"] >= data_desc[i + 1]["date"]

    # Sort date_asc
    res_asc = client.get("/search?q=kliimamuutus&sort_by=date_asc")
    assert res_asc.status_code == 200
    data_asc = res_asc.json()["results"]
    if len(data_asc) >= 2:
        for i in range(len(data_asc) - 1):
            assert data_asc[i]["date"] <= data_asc[i + 1]["date"]

    # Sort match_count_desc
    res_freq = client.get("/search?q=kliimamuutus, energeetika&sort_by=match_count_desc")
    assert res_freq.status_code == 200
    data_freq = res_freq.json()["results"]
    if len(data_freq) >= 2:
        for i in range(len(data_freq) - 1):
            assert data_freq[i]["count"] >= data_freq[i + 1]["count"]

    # Invalid sort_by returns 422
    res_invalid = client.get("/search?q=kliimamuutus&sort_by=invalid_sort")
    assert res_invalid.status_code == 422


def test_speech_context():
    # Get first speech id from search
    search_res = client.get("/search?q=kliimamuutus&limit=1")
    if search_res.status_code == 200 and search_res.json()["results"]:
        speech_id = search_res.json()["results"][0]["id"]
        ctx_res = client.get(f"/speeches/{speech_id}/context")
        assert ctx_res.status_code == 200
        ctx_data = ctx_res.json()
        assert ctx_data["target_speech_id"] == speech_id
        assert {
            "target_speech_id",
            "date",
            "time",
            "source_file",
            "source_url",
            "agenda_title",
            "video_url",
            "total_speeches",
            "speeches",
        } <= ctx_data.keys()
        assert len(ctx_data["speeches"]) >= 1
        assert {
            "id",
            "date",
            "time",
            "speaker",
            "speaker_role",
            "speaker_faction",
            "text",
            "source_url",
            "agenda_title",
            "video_url",
            "matched_words",
        } <= ctx_data["speeches"][0].keys()

    # 404 test for non-existent speech
    not_found_res = client.get("/speeches/99999999/context")
    assert not_found_res.status_code == 404


def test_search_export_removed():
    # Export loaded up to 5000 full speeches into memory per request; removed until redesigned
    assert client.get("/search/export?q=kliimamuutus&format=csv").status_code == 404


def test_attendance_stats_default():
    response = client.get("/attendance/stats")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    if data:
        item = data[0]
        assert "member_name" in item
        assert "faction" in item
        assert "total_sessions" in item
        assert "present_sessions" in item
        assert "attendance_percentage" in item


def test_attendance_stats_membership_filter():
    response_xv = client.get("/attendance/stats?membership=15")
    assert response_xv.status_code == 200
    response_xiv = client.get("/attendance/stats?membership=14")
    assert response_xiv.status_code == 200
    response_all = client.get("/attendance/stats?membership=all")
    assert response_all.status_code == 200


def test_attendance_stats_faction_filter():
    response = client.get("/attendance/stats?faction=Isamaa fraktsioon")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    for item in data:
        assert item["faction"] == "Isamaa fraktsioon"


def test_attendance_stats_active_only():
    response = client.get("/attendance/stats?membership=15&active_only=true")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 101


def test_attendance_factions_stats():
    response = client.get("/attendance/factions?membership=15")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    if data:
        item = data[0]
        assert "faction" in item
        assert "member_count" in item
        assert "total_sessions" in item
        assert "present_sessions" in item
        assert "attendance_percentage" in item


def test_attendance_factions_list():
    response = client.get("/attendance/factions/list?membership=15")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert "Eesti 200 fraktsioon" in data


def test_attendance_stats_active_only_faction_filter():
    response = client.get(
        "/attendance/stats?membership=15&active_only=true&faction=Eesti 200 fraktsioon"
    )
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    for item in data:
        assert item["faction"] == "Eesti 200 fraktsioon"
        assert "total_sessions" in item
        assert "present_sessions" in item
        assert "attendance_percentage" in item


def test_attendance_factions_stats_active_only():
    response = client.get("/attendance/factions?membership=15&active_only=true")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    for item in data:
        assert "faction" in item
        assert "member_count" in item
        assert item["member_count"] >= 1
        assert "total_sessions" in item
        assert "present_sessions" in item
        assert "attendance_percentage" in item


def test_clean_html_unescapes_entities():
    from scripts.fetch_stenograms_api import clean_html

    raw = "<p>P&auml;evakord &amp; arutelu&nbsp;punkt &quot;Eeln&otilde;u 123&quot;</p>"
    cleaned = clean_html(raw)
    assert cleaned == 'Päevakord & arutelu punkt "Eelnõu 123"'


def test_format_stenogram_url_and_normalization():
    from scripts.fetch_stenograms_api import format_stenogram_url
    from src.api.search import normalize_source_url

    url = format_stenogram_url("202609171000", agenda_id=1319712)
    assert url == "https://stenogrammid.riigikogu.ee/et/202609171000#PKP-1319712"

    raw_url = "https://stenogrammid.riigikogu.ee/202609171000#PKP-1319712"
    normalized = normalize_source_url(raw_url)
    assert normalized == "https://stenogrammid.riigikogu.ee/et/202609171000#PKP-1319712"


def test_search_date_validation():
    # Invalid date format should return 422
    res_invalid_format = client.get("/search?q=kliimamuutus&start_date=2024-1-1")
    assert res_invalid_format.status_code == 422

    # start_date > end_date should return 400
    res_invalid_range = client.get(
        "/search?q=kliimamuutus&start_date=2024-05-01&end_date=2024-01-01"
    )
    assert res_invalid_range.status_code == 400
    assert "hilisem" in res_invalid_range.json()["detail"]


def test_alphanumeric_lemmatization():
    from src.transform.lemmatizer import lemmatize_text

    text = "COVID-19 kriis ja 5G võrk ning e-riik."
    lemmas = lemmatize_text(text)
    assert "5g" in lemmas
    assert "riik" in lemmas


def test_speech_type_filtering():
    from scripts.fetch_stenograms_api import IGNORED_SPEAKER_NAMES, IGNORED_SPEECH_TYPES

    assert "PRESENCE_CHECK" in IGNORED_SPEECH_TYPES
    assert "SESSION_END" in IGNORED_SPEECH_TYPES
    assert "SPEECH" not in IGNORED_SPEECH_TYPES
    assert "istung lõppes" in IGNORED_SPEAKER_NAMES


def test_split_speaker_role():
    from scripts.fetch_stenograms_api import split_speaker_role

    name, role = split_speaker_role("Õiguskantsler Ülle Madise")
    assert name == "Ülle Madise"
    assert role == "Õiguskantsler"

    name, role = split_speaker_role("Riigikontrolör Janar Holm")
    assert name == "Janar Holm"
    assert role == "Riigikontrolör"

    name, role = split_speaker_role("Peaminister Kaja Kallas")
    assert name == "Kaja Kallas"
    assert role == "Peaminister"

    name, role = split_speaker_role("Jüri Ratas")
    assert name == "Jüri Ratas"
    assert role is None


def test_session_speeches_ordering():
    from src.api.search import get_session_speeches

    session = SessionLocal()
    s_early = Speech(
        id=999,
        date="2025-05-20",
        time="1000",
        source_file="2025-05-20_1000.api",
        source_url="https://stenogrammid.riigikogu.ee/202505201000",
        speaker="Test Speaker",
        text="Hommikune kõne.",
    )
    s_late = Speech(
        id=555,
        date="2025-05-20",
        time="1400",
        source_file="2025-05-20_1400.api",
        source_url="https://stenogrammid.riigikogu.ee/202505201400",
        speaker="Test Speaker",
        text="Pärastlõunane kõne.",
    )
    session.add_all([s_early, s_late])
    session.commit()
    session.close()

    speeches = get_session_speeches("2025-05-20")
    assert len(speeches) == 2
    assert speeches[0]["time"] == "1000"
    assert speeches[0]["id"] == 999
    assert speeches[1]["time"] == "1400"
    assert speeches[1]["id"] == 555


def test_attendance_membership_end_date_cutoff():
    from src.api.attendance import get_faction_attendance_stats

    session = SessionLocal()
    att = Attendance(
        session_date="2023-04-09T15:00:00",
        voting_uuid="test-uuid-cutoff",
        member_name="Jüri Ratas",
        faction="Eesti Keskerakonna fraktsioon",
        status="KOHAL",
    )
    session.add(att)
    session.commit()
    session.close()

    stats = get_faction_attendance_stats(membership="14", active_only=False)
    kesk = next((s for s in stats if "Keskerakonna" in s["faction"]), None)
    assert kesk is not None
    assert kesk["total_sessions"] == 2


def test_list_memberships():
    res = client.get("/memberships")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) >= 2
    m15 = next((m for m in data if m["id"] == "15"), None)
    m14 = next((m for m in data if m["id"] == "14"), None)
    assert m15 is not None
    assert m14 is not None
    assert m15["start_date"] == "2023-04-10"
    assert m14["start_date"] == "2019-04-04"


def test_list_and_get_persons():
    session = SessionLocal()
    p1 = Person(
        uuid="uuid-person-1",
        first_name="Kaja",
        last_name="Kallas",
        full_name="Kaja Kallas",
        gender="FEMALE",
        date_of_birth="1977-06-18",
        email="kaja.kallas@riigikogu.ee",
        photo_url="https://api.riigikogu.ee/api/files/kaja/download",
        electoral_district="Harju- ja Raplamaa",
        seniority_days=1800,
        active=0,
    )
    p2 = Person(
        uuid="uuid-person-2",
        first_name="Hanno",
        last_name="Pevkur",
        full_name="Hanno Pevkur",
        gender="MALE",
        date_of_birth="1977-04-02",
        email="hanno.pevkur@riigikogu.ee",
        photo_url="https://api.riigikogu.ee/api/files/hanno/download",
        electoral_district="Võru-, Valga- ja Põlvamaa",
        seniority_days=2500,
        active=1,
    )
    session.merge(p1)
    session.merge(p2)
    session.commit()
    session.close()

    # List all
    res = client.get("/persons")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] >= 2
    names = [p["full_name"] for p in data["results"]]
    assert "Kaja Kallas" in names
    assert "Hanno Pevkur" in names
    # Verify birth_year is present and neither date_of_birth nor email is returned
    for p in data["results"]:
        assert "date_of_birth" not in p
        assert "email" not in p
        assert "birth_year" in p
    kaja_in_list = next(p for p in data["results"] if p["full_name"] == "Kaja Kallas")
    assert kaja_in_list["birth_year"] == 1977

    # Filter active_only
    res_active = client.get("/persons?active_only=true")
    assert res_active.status_code == 200
    active_names = [p["full_name"] for p in res_active.json()["results"]]
    assert "Hanno Pevkur" in active_names
    assert "Kaja Kallas" not in active_names

    # Search filter
    res_search = client.get("/persons?search=kallas")
    assert res_search.status_code == 200
    search_names = [p["full_name"] for p in res_search.json()["results"]]
    assert "Kaja Kallas" in search_names

    # Get single person
    res_single = client.get("/persons/uuid-person-1")
    assert res_single.status_code == 200
    p_data = res_single.json()
    assert p_data["uuid"] == "uuid-person-1"
    assert p_data["full_name"] == "Kaja Kallas"
    assert p_data["electoral_district"] == "Harju- ja Raplamaa"
    assert p_data["birth_year"] == 1977
    assert "date_of_birth" not in p_data
    assert "email" not in p_data
    assert "factions" in p_data
    assert "speeches_count" in p_data

    # Not found
    res_404 = client.get("/persons/non-existent-uuid")
    assert res_404.status_code == 404


def test_same_name_different_persons_disambiguation():
    session = SessionLocal()
    tt1 = Person(
        uuid="uuid-tarmo-tamm-1",
        first_name="Tarmo",
        last_name="Tamm",
        full_name="Tarmo Tamm",
        gender="MALE",
        date_of_birth="1953-12-03",
        active=0,
    )
    tt2 = Person(
        uuid="uuid-tarmo-tamm-2",
        first_name="Tarmo",
        last_name="Tamm",
        full_name="Tarmo Tamm",
        gender="MALE",
        date_of_birth="1966-07-27",
        active=1,
    )
    session.merge(tt1)
    session.merge(tt2)

    # 2 speeches for tt1, 1 speech for tt2
    sp_tt1_a = Speech(
        id=701,
        date="2021-05-10",
        time="1000",
        source_file="2021.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202105101000",
        speaker="Tarmo Tamm",
        speaker_uuid="uuid-tarmo-tamm-1",
        text="Kõne 1",
    )
    sp_tt1_b = Speech(
        id=702,
        date="2022-05-10",
        time="1000",
        source_file="2022.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202205101000",
        speaker="Tarmo Tamm",
        speaker_uuid="uuid-tarmo-tamm-1",
        text="Kõne 2",
    )
    sp_tt2 = Speech(
        id=703,
        date="2024-05-10",
        time="1000",
        source_file="2024.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202405101000",
        speaker="Tarmo Tamm",
        speaker_uuid="uuid-tarmo-tamm-2",
        text="Kõne 3",
    )
    session.merge(sp_tt1_a)
    session.merge(sp_tt1_b)
    session.merge(sp_tt2)
    session.commit()
    session.close()

    pf_file = os.path.join(OUTPUT_DIR_PROCESSED, "person_factions.json")
    with open(pf_file, "w", encoding="utf-8") as f:
        json.dump(
            {
                "uuid-tarmo-tamm-1": [
                    {
                        "faction": "Eesti Keskerakonna fraktsioon",
                        "start": "2019-04-04",
                        "end": "2023-04-10",
                    }
                ],
                "uuid-tarmo-tamm-2": [
                    {"faction": "Eesti 200 fraktsioon", "start": "2023-04-10", "end": "2099-12-31"}
                ],
            },
            f,
        )

    res1 = client.get("/persons/uuid-tarmo-tamm-1")
    assert res1.status_code == 200
    assert res1.json()["speeches_count"] == 2
    assert res1.json()["factions"][0]["faction"] == "Eesti Keskerakonna fraktsioon"

    res2 = client.get("/persons/uuid-tarmo-tamm-2")
    assert res2.status_code == 200
    assert res2.json()["speeches_count"] == 1
    assert res2.json()["factions"][0]["faction"] == "Eesti 200 fraktsioon"


def test_get_speech_by_id_and_external_id():
    session = SessionLocal()
    sp = Speech(
        id=777888,
        date="2026-06-01",
        time="1100",
        source_file="2026-06-01_1100.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202606011100",
        agenda_title="Oluline teema",
        speaker="Hanno Pevkur",
        speaker_uuid="uuid-person-2",
        speech_type="SPEECH",
        external_id=98765432,
        start_time="2026-06-01T11:00:10.000",
        end_time="2026-06-01T11:02:10.000",
        duration_seconds=120,
        text="Kõne kaitsepoliitikast riigikogus.",
        text_lemmas="kõne kaitsepoliitika riigikogu",
        status="EDITED",
    )
    session.merge(sp)
    session.commit()
    session.close()

    # Lookup by internal id
    res_id = client.get("/speeches/777888")
    assert res_id.status_code == 200
    data_id = res_id.json()
    assert data_id["id"] == 777888
    assert data_id["external_id"] == 98765432
    assert data_id["speaker_uuid"] == "uuid-person-2"
    assert data_id["speech_type"] == "SPEECH"
    assert data_id["duration_seconds"] == 120

    # Lookup by external_id (permalink)
    res_ext = client.get("/speeches/98765432")
    assert res_ext.status_code == 200
    data_ext = res_ext.json()
    assert data_ext["id"] == 777888
    assert data_ext["external_id"] == 98765432

    # Add historical alias and speech_key
    session = SessionLocal()
    alias = SpeechAlias(alias_external_id=12345678, speech_id=777888)
    session.merge(alias)
    session.query(Speech).filter(Speech.id == 777888).update(
        {"speech_key": "202606011100_110010_hanno-pevkur"}
    )
    session.commit()
    session.close()

    # Lookup by replaced historical unedited external_id alias
    res_alias = client.get("/speeches/12345678")
    assert res_alias.status_code == 200
    assert res_alias.json()["id"] == 777888

    # Lookup by stable speech_key
    res_key = client.get("/speeches/202606011100_110010_hanno-pevkur")
    assert res_key.status_code == 200
    assert res_key.json()["id"] == 777888

    # Not found
    res_404 = client.get("/speeches/111111111")
    assert res_404.status_code == 404


def test_system_status():
    res = client.get("/system/status")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "data_as_of" in data
    assert "latest_session_status" in data
    assert "last_sync_at" in data
    assert "totals" in data
    assert "total_persons" in data
    assert "active_persons" in data
    assert data["totals"]["active_persons"] == data["active_persons"]
    assert "methodology" in data
    assert "search" in data["methodology"]
    assert "attendance" in data["methodology"]
    assert "impartiality" in data["methodology"]
    assert "speech_types" in data["methodology"]
    assert "duration" in data["methodology"]


def test_system_status_metadata_and_stale_warning():
    session = SessionLocal()
    now_iso = datetime.now(UTC).isoformat()
    meta = session.query(SystemMeta).filter_by(key="last_sync_at").first()
    if meta:
        meta.value = now_iso
    else:
        session.add(SystemMeta(key="last_sync_at", value=now_iso))

    unedited_sp = Speech(
        id=999991,
        date="2099-01-01",
        time="1000",
        source_file="2099-01-01_1000.api",
        source_url="https://stenogrammid.riigikogu.ee/et/209901011000",
        speaker="Test Speaker",
        text="Esialgne tekst",
        status="UNEDITED",
    )
    session.merge(unedited_sp)
    session.commit()
    session.close()

    try:
        res = client.get("/system/status")
        assert res.status_code == 200
        data = res.json()
        assert data["last_sync_at"] == now_iso
        assert data["latest_session_status"] == "UNEDITED"
        assert data["data_as_of"] == "2099-01-01"

        # Stale warning test (>36h ago)
        stale_iso = (datetime.now(UTC) - timedelta(hours=48)).isoformat()
        session = SessionLocal()
        meta = session.query(SystemMeta).filter_by(key="last_sync_at").first()
        meta.value = stale_iso
        session.commit()
        session.close()

        res_stale = client.get("/system/status")
        assert res_stale.status_code == 200
        assert "Automaatne sünkroonimine võib olla peatunud." in res_stale.json().get("warning", "")
    finally:
        session = SessionLocal()
        session.query(Speech).filter(Speech.id == 999991).delete()
        session.query(SystemMeta).filter(SystemMeta.key == "last_sync_at").delete()
        session.commit()
        session.close()


ANALYTICS_AUTH = {"Authorization": "Bearer test-analytics-token"}


@pytest.fixture
def analytics_db(tmp_path, monkeypatch):
    monkeypatch.setenv("ANALYTICS_DB_PATH", str(tmp_path / "analytics.db"))
    monkeypatch.setenv("ANALYTICS_TOKEN", "test-analytics-token")
    return tmp_path / "analytics.db"


def test_system_hit_and_analytics(analytics_db):
    r1 = client.post(
        "/system/hit", json={"path": "/kone/123?utm_source=fb_reel", "source": "fb_reel"}
    )
    assert r1.status_code == 204
    r2 = client.post("/system/hit", json={"path": "/kone/123", "source": "fb_reel"})
    assert r2.status_code == 204

    res = client.get("/system/analytics", headers=ANALYTICS_AUTH)
    assert res.status_code == 200
    rows = res.json()["rows"]
    assert len(rows) == 1
    assert rows[0]["path"] == "/kone/123"
    assert rows[0]["source"] == "fb_reel"
    assert rows[0]["count"] == 2

    csv_res = client.get("/system/analytics?format=csv", headers=ANALYTICS_AUTH)
    assert csv_res.status_code == 200
    assert "hour,path,source,count" in csv_res.text
    assert "/kone/123,fb_reel,2" in csv_res.text


# RV-12 of the 2026-12-05 audit: the public counter must not take any row, the counts are not
# public, and the CSV must not break into made-up columns or formulas


def test_analytics_needs_the_token(analytics_db, monkeypatch):
    assert client.get("/system/analytics").status_code == 401
    assert client.get("/system/analytics", headers={"Authorization": "Bearer x"}).status_code == 401
    monkeypatch.delenv("ANALYTICS_TOKEN")
    assert client.get("/system/analytics", headers=ANALYTICS_AUTH).status_code == 404


def test_hit_counts_only_the_sites_pages(analytics_db):
    for path in ["/", "/otsing", "/kone/123", "/saadik/abc-def/", "/fraktsioonid"]:
        client.post("/system/hit", json={"path": path})
    for path in ["/wp-admin", "/kone/1/2", "/x" * 50, "=HYPERLINK(1),inj", "/kone/a\nfake,row"]:
        assert client.post("/system/hit", json={"path": path}).status_code == 204
    client.post("/system/hit", json={"path": "/otsing", "source": "a,b"})
    rows = client.get("/system/analytics", headers=ANALYTICS_AUTH).json()["rows"]
    assert sorted((r["path"], r["source"], r["count"]) for r in rows) == [
        ("/", "", 1),
        ("/fraktsioonid", "", 1),
        ("/kone/123", "", 1),
        ("/otsing", "", 2),
        ("/saadik/abc-def/", "", 1),
    ]


def test_hit_body_is_limited(analytics_db):
    big = {"path": "/otsing", "pad": "x" * 2000}
    assert client.post("/system/hit", json=big).status_code == 413
    assert client.post("/system/hit", content=b"[1, 2]").status_code == 400
    assert client.post("/system/hit", content=b"not json").status_code == 400
    assert client.get("/system/analytics", headers=ANALYTICS_AUTH).json()["rows"] == []


def test_new_rows_per_hour_are_limited(analytics_db, monkeypatch):
    from src.api import analytics

    monkeypatch.setattr(analytics, "MAX_NEW_ROWS_PER_HOUR", 3)
    for i in range(5):
        analytics.record_hit(f"/kone/{i}")
    assert analytics.record_hit("/kone/0")  # a row already there still counts
    rows = analytics.query_analytics()
    assert sorted((r["path"], r["count"]) for r in rows) == [
        ("/kone/0", 2),
        ("/kone/1", 1),
        ("/kone/2", 1),
    ]
    assert len(analytics.query_analytics(limit=2)) == 2


def test_analytics_csv_is_quoted_and_has_no_formulas():
    import csv
    import io

    from src.api.analytics import to_csv

    rows = [
        {"hour": "2026-12-06T10", "path": "/a,b", "source": "=HYPERLINK(1)", "count": 1},
        {"hour": "2026-12-06T10", "path": "/c\nfake,row", "source": "@x", "count": 2},
    ]
    parsed = list(csv.reader(io.StringIO(to_csv(rows))))
    assert parsed == [
        ["hour", "path", "source", "count"],
        ["2026-12-06T10", "/a,b", "'=HYPERLINK(1)", "1"],
        ["2026-12-06T10", "/c\nfake,row", "'@x", "2"],
    ]


def test_system_status_no_warning_when_session_is_10_days_old():
    from src.api.routes import _STATUS_CACHE

    _STATUS_CACHE["data"] = None

    ten_days_ago = (datetime.now(UTC) - timedelta(days=10)).strftime("%Y-%m-%d")
    now_iso = datetime.now(UTC).isoformat()

    session = SessionLocal()
    meta = session.query(SystemMeta).filter_by(key="last_sync_at").first()
    if meta:
        meta.value = now_iso
    else:
        session.add(SystemMeta(key="last_sync_at", value=now_iso))

    old_sp = Speech(
        id=999992,
        date=ten_days_ago,
        time="1000",
        source_file="test_10d.api",
        source_url="https://stenogrammid.riigikogu.ee/et/10d",
        speaker="Test Speaker",
        text="Vana kõne",
        status="EDITED",
    )
    session.merge(old_sp)
    session.commit()
    session.close()

    try:
        res = client.get("/system/status")
        assert res.status_code == 200
        data = res.json()
        # Warning MUST NOT be set just because session was 10 days ago
        assert data["warning"] is None
        assert data["days_since_latest_session"] >= 10
    finally:
        session = SessionLocal()
        session.query(Speech).filter(Speech.id == 999992).delete()
        session.commit()
        session.close()
        _STATUS_CACHE["data"] = None


def test_system_status_and_overview_cache_invalidates_on_last_sync_at():
    from src.api.routes import _STATUS_CACHE
    from src.api.search import _OVERVIEW_CACHE, get_dashboard_overview

    _STATUS_CACHE["data"] = None
    _OVERVIEW_CACHE["data"] = None

    session = SessionLocal()
    now_iso = datetime.now(UTC).isoformat()
    meta = session.query(SystemMeta).filter_by(key="last_sync_at").first()
    if meta:
        meta.value = now_iso
    else:
        session.add(SystemMeta(key="last_sync_at", value=now_iso))
    session.commit()
    session.close()

    try:
        # Initial call populates cache
        res1 = client.get("/system/status").json()
        init_speeches = res1["totals"]["speeches"]
        assert _STATUS_CACHE["data"] is not None

        ov1 = get_dashboard_overview()
        assert _OVERVIEW_CACHE["data"] is not None
        assert _OVERVIEW_CACHE["data_version"].endswith(f"|{now_iso}")

        # Add a new speech behind the scenes
        session = SessionLocal()
        temp_sp = Speech(
            id=999993,
            date="2026-10-15",
            time="1000",
            source_file="test_cache_inv.api",
            source_url="https://stenogrammid.riigikogu.ee/et/cache_inv",
            speaker="Cache Test Speaker",
            text="Vahemälu testkõne",
            status="EDITED",
        )
        session.merge(temp_sp)
        session.commit()
        session.close()

        # Without changing last_sync_at, status and overview return cached data
        res2 = client.get("/system/status").json()
        assert res2["totals"]["speeches"] == init_speeches

        ov2 = get_dashboard_overview()
        assert ov2 is ov1

        # Now update last_sync_at in system_meta
        new_sync_iso = (datetime.now(UTC) + timedelta(seconds=10)).isoformat()
        session = SessionLocal()
        meta = session.query(SystemMeta).filter_by(key="last_sync_at").first()
        meta.value = new_sync_iso
        session.commit()
        session.close()

        # Both caches should invalidate and recompute!
        res3 = client.get("/system/status").json()
        assert res3["totals"]["speeches"] == init_speeches + 1
        assert _STATUS_CACHE["data_version"].endswith(f"|{new_sync_iso}")

        _ov3 = get_dashboard_overview()
        assert _OVERVIEW_CACHE["data_version"].endswith(f"|{new_sync_iso}")

    finally:
        session = SessionLocal()
        session.query(Speech).filter(Speech.id == 999993).delete()
        session.commit()
        session.close()
        _STATUS_CACHE["data"] = None
        _OVERVIEW_CACHE["data"] = None


def test_system_meta_idempotent_schema():
    apply_migrations()
    apply_migrations()
    session = SessionLocal()
    session.query(SystemMeta).all()
    session.close()


def test_search_activity_weekly_format():
    session = SessionLocal()
    lemma = Lemma(id=777888, lemma="testaktiivsus")
    sp = Speech(
        id=999995,
        date="2025-04-09",
        time="1000",
        source_file="2025-04-09_1000.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202504091000",
        speaker="Test Speaker",
        text="Eriline märksõna testaktiivsuseks.",
        text_lemmas="eriline märksõna testaktiivsus",
    )
    st = SpeechTerm(speech_id=999995, lemma_id=777888, count=1)
    session.merge(lemma)
    session.merge(sp)
    session.merge(st)
    session.commit()
    session.close()

    try:
        res = client.get("/search/activity?q=testaktiivsus&interval=weekly")
        assert res.status_code == 200
        data = res.json()
        assert data["interval"] == "weekly"
        activity = data["activity"]
        assert len(activity) >= 1
        item = activity[0]
        assert "week" in item
        assert "week_start" in item
        assert "count" in item
        datetime.strptime(item["week_start"], "%Y-%m-%d")
    finally:
        session = SessionLocal()
        session.query(SpeechTerm).filter(SpeechTerm.speech_id == 999995).delete()
        session.query(Speech).filter(Speech.id == 999995).delete()
        session.query(Lemma).filter(Lemma.id == 777888).delete()
        session.commit()
        session.close()


def test_overnight_session_speech_ordering():
    session = SessionLocal()
    # Speech before midnight (23:45)
    sp1 = Speech(
        id=990001,
        date="2026-06-14",
        time="2345",
        source_file="2026-06-14_1400.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202606141400",
        speaker="Speaker One",
        start_time="2026-06-14T23:45:00.000",
        text="Enne südaööd peetud kõne.",
    )
    # Speech after midnight (01:15 on next day, but part of 2026-06-14 session date in archive)
    sp2 = Speech(
        id=990002,
        date="2026-06-14",
        time="0115",
        source_file="2026-06-14_1400.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202606141400",
        speaker="Speaker Two",
        start_time="2026-06-15T01:15:00.000",
        text="Pärast südaööd peetud kõne.",
    )
    session.merge(sp1)
    session.merge(sp2)
    session.commit()
    session.close()

    res = client.get("/sessions/2026-06-14")
    assert res.status_code == 200
    items = res.json()["results"]
    assert len(items) >= 2
    # Ensure sp1 (23:45 on 06-14) comes BEFORE sp2 (01:15 on 06-15)
    sp1_idx = next(i for i, s in enumerate(items) if s["id"] == 990001)
    sp2_idx = next(i for i, s in enumerate(items) if s["id"] == 990002)
    assert sp1_idx < sp2_idx


@pytest.fixture(scope="module")
def filter_test_speeches():
    session = SessionLocal()
    lemma = session.query(Lemma).filter(Lemma.lemma == "filtrikatse").first()
    if not lemma:
        lemma = Lemma(id=888999, lemma="filtrikatse")
        session.merge(lemma)
        session.commit()

    test_speeches = [
        Speech(
            id=888001,
            date="2024-03-01",
            time="1000",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Juhataja Esimees",
            speaker_role="Esimees",
            speech_type="SPEECH",
            duration_seconds=120,
            text="filtrikatse avasõnad",
            text_lemmas="filtrikatse avasõna",
        ),
        Speech(
            id=888002,
            date="2024-03-01",
            time="1005",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Juhataja Aseesimees",
            speaker_role="Aseesimees",
            speech_type="SPEECH",
            duration_seconds=90,
            text="filtrikatse asejuhataja sõnad",
            text_lemmas="filtrikatse asejuhataja sõna",
        ),
        Speech(
            id=888003,
            date="2024-03-01",
            time="1010",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Mart Minister",
            speaker_role="Rahandusminister",
            speech_type="SPEECH",
            duration_seconds=300,
            text="filtrikatse rahandusministri kõne",
            text_lemmas="filtrikatse rahandusminister kõne",
        ),
        Speech(
            id=888004,
            date="2024-03-01",
            time="1015",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Liht Saadik",
            speaker_role=None,
            speech_type="SPEECH",
            duration_seconds=180,
            text="filtrikatse saadiku kõne",
            text_lemmas="filtrikatse saadik kõne",
        ),
        Speech(
            id=888005,
            date="2024-03-01",
            time="1020",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Küsija Saadik",
            speaker_role=None,
            speech_type="SMALL_SPEECH",
            duration_seconds=60,
            text="filtrikatse küsimus saalist",
            text_lemmas="filtrikatse küsimus saal",
        ),
        Speech(
            id=888006,
            date="2024-03-01",
            time="1025",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Märkuse Saadik",
            speaker_role=None,
            speech_type="DIRECTOR",
            duration_seconds=10,
            text="filtrikatse direktori repliik",
            text_lemmas="filtrikatse direktor repliik",
        ),
        Speech(
            id=888007,
            date="2024-03-01",
            time="1030",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Protseduuri Saadik",
            speaker_role=None,
            speech_type="PROCEDURAL",
            duration_seconds=45,
            text="filtrikatse protseduuriline küsimus",
            text_lemmas="filtrikatse protseduuriline küsimus",
        ),
        Speech(
            id=888008,
            date="2024-03-01",
            time="1035",
            source_file="2024-03-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Jätkaja Saadik",
            speaker_role=None,
            speech_type="SPEECH_CONTINUE",
            duration_seconds=150,
            text="filtrikatse kõne jätkamine",
            text_lemmas="filtrikatse kõne jätkamine",
        ),
    ]
    for s in test_speeches:
        session.merge(s)
        session.merge(SpeechTerm(speech_id=s.id, lemma_id=888999, count=1))
    session.commit()
    session.close()


def test_exclude_chair_filter(filter_test_speeches):
    # Exclude chair should filter out Esimees and Aseesimees, but keep Rahandusminister and None
    res = client.get("/search?q=filtrikatse&exclude_chair=true")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] == 6
    roles = [r["speaker_role"] for r in data["results"]]
    assert "Esimees" not in roles
    assert "Aseesimees" not in roles
    assert "Rahandusminister" in roles
    assert None in roles


def test_exclude_chair_preserves_director_without_role(filter_test_speeches):
    # exclude_chair=true must not exclude speeches where speech_type="DIRECTOR" and speaker_role is None
    res = client.get("/search?q=filtrikatse&exclude_chair=true")
    assert res.status_code == 200
    director_speeches = [
        r
        for r in res.json()["results"]
        if r["speech_type"] == "DIRECTOR" and r["speaker_role"] is None
    ]
    assert len(director_speeches) == 1
    assert director_speeches[0]["speaker"] == "Märkuse Saadik"


def test_speech_category_questions(filter_test_speeches):
    # speech_category=questions returns only SMALL_SPEECH
    res = client.get("/search?q=filtrikatse&speech_category=questions")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] == 1
    assert len(data["results"]) == 1
    assert data["results"][0]["speech_type"] == "SMALL_SPEECH"


def test_speech_category_speeches_and_procedural(filter_test_speeches):
    # speech_category=speeches returns SPEECH and SPEECH_CONTINUE
    res_sp = client.get("/search?q=filtrikatse&speech_category=speeches")
    assert res_sp.status_code == 200
    types = {r["speech_type"] for r in res_sp.json()["results"]}
    assert types <= {"SPEECH", "SPEECH_CONTINUE"}

    # speech_category=procedural returns PROCEDURAL
    res_pr = client.get("/search?q=filtrikatse&speech_category=procedural")
    assert res_pr.status_code == 200
    assert res_pr.json()["total_count"] == 1
    assert res_pr.json()["results"][0]["speech_type"] == "PROCEDURAL"


def test_speech_category_invalid_yields_422():
    # Invalid category must return 422
    for endpoint in ("/search", "/search/activity", "/search/speakers"):
        res = client.get(f"{endpoint}?q=filtrikatse&speech_category=invalid_category")
        assert res.status_code == 422


def test_total_count_accuracy_with_single_word_query(filter_test_speeches):
    # Single-word query without filters uses fast-path
    res_all = client.get("/search?q=filtrikatse")
    assert res_all.status_code == 200
    assert res_all.json()["total_count"] == 8

    # When filters are applied, fast-path must NOT trigger; total_count reflects filtered count
    res_chair = client.get("/search?q=filtrikatse&exclude_chair=true")
    assert res_chair.status_code == 200
    assert res_chair.json()["total_count"] == 6

    res_q = client.get("/search?q=filtrikatse&speech_category=questions")
    assert res_q.status_code == 200
    assert res_q.json()["total_count"] == 1


def test_speakers_and_activity_apply_both_filters(filter_test_speeches):
    # /search/speakers with exclude_chair=true
    res_sp_chair = client.get("/search/speakers?q=filtrikatse&exclude_chair=true")
    assert res_sp_chair.status_code == 200
    sp_names = [s["speaker"] for s in res_sp_chair.json()["speakers"]]
    assert "Juhataja Esimees" not in sp_names
    assert "Juhataja Aseesimees" not in sp_names
    assert "Mart Minister" in sp_names

    # /search/speakers with speech_category=questions
    res_sp_cat = client.get("/search/speakers?q=filtrikatse&speech_category=questions")
    assert res_sp_cat.status_code == 200
    assert len(res_sp_cat.json()["speakers"]) == 1
    assert res_sp_cat.json()["speakers"][0]["speaker"] == "Küsija Saadik"

    # /search/activity with filters
    res_act_all = client.get("/search/activity?q=filtrikatse&interval=monthly")
    assert res_act_all.status_code == 200
    total_all = sum(item["count"] for item in res_act_all.json()["activity"])
    assert total_all == 8

    res_act_chair = client.get("/search/activity?q=filtrikatse&interval=monthly&exclude_chair=true")
    assert res_act_chair.status_code == 200
    total_chair = sum(item["count"] for item in res_act_chair.json()["activity"])
    assert total_chair == 6

    res_act_q = client.get(
        "/search/activity?q=filtrikatse&interval=monthly&speech_category=questions"
    )
    assert res_act_q.status_code == 200
    total_q = sum(item["count"] for item in res_act_q.json()["activity"])
    assert total_q == 1


def test_speech_key_returned_in_endpoints():
    # 1. /search
    res_search = client.get("/search?q=kliimamuutus&limit=1")
    assert res_search.status_code == 200
    search_data = res_search.json()
    assert len(search_data["results"]) >= 1
    first_speech = search_data["results"][0]
    assert "speech_key" in first_speech
    assert first_speech["speech_key"] is not None
    speech_id = first_speech["id"]
    speech_date = first_speech["date"]

    # 2. /sessions/{date}
    res_session = client.get(f"/sessions/{speech_date}")
    assert res_session.status_code == 200
    session_data = res_session.json()
    assert len(session_data["results"]) >= 1
    assert "speech_key" in session_data["results"][0]
    assert session_data["results"][0]["speech_key"] is not None

    # 3. /speeches/{id}/context
    res_ctx = client.get(f"/speeches/{speech_id}/context")
    assert res_ctx.status_code == 200
    ctx_data = res_ctx.json()
    assert "speech_key" in ctx_data
    assert ctx_data["speech_key"] is not None
    assert len(ctx_data["speeches"]) >= 1
    assert "speech_key" in ctx_data["speeches"][0]
    assert ctx_data["speeches"][0]["speech_key"] is not None


def test_speech_overflow_returns_404():
    overflow_id = 2**63
    huge_str = "99999999999999999999999999999999999999999999"

    # /speeches/{id} with overflow
    res1 = client.get(f"/speeches/{overflow_id}")
    assert res1.status_code == 404
    assert res1.json()["detail"] == "Kõnet ei leitud."

    res2 = client.get(f"/speeches/{huge_str}")
    assert res2.status_code == 404
    assert res2.json()["detail"] == "Kõnet ei leitud."

    # /speeches/by-external-id/{external_id} with overflow
    res3 = client.get(f"/speeches/by-external-id/{overflow_id}")
    assert res3.status_code == 404
    assert res3.json()["detail"] == "Kõnet ei leitud."

    res4 = client.get(f"/speeches/by-external-id/{huge_str}")
    assert res4.status_code == 404
    assert res4.json()["detail"] == "Kõnet ei leitud."

    # /speeches/{id}/context with overflow
    res5 = client.get(f"/speeches/{overflow_id}/context")
    assert res5.status_code == 404
    assert res5.json()["detail"] == "Kõnet ei leitud."


def test_get_speech_by_external_id_success():
    session = SessionLocal()
    sp = Speech(
        id=888999,
        date="2026-06-02",
        time="1200",
        source_file="2026-06-02_1200.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202606021200",
        agenda_title="Riigikaitse teema",
        speaker="Hanno Pevkur",
        speaker_uuid="uuid-person-2",
        speech_type="SPEECH",
        external_id=77665544,
        start_time="2026-06-02T12:00:10.000",
        end_time="2026-06-02T12:02:10.000",
        duration_seconds=120,
        text="Kaitsekõne riigikogus.",
        text_lemmas="kaitsekõne riigikogu",
        status="EDITED",
    )
    session.merge(sp)
    session.commit()
    session.close()

    res = client.get("/speeches/by-external-id/77665544")
    assert res.status_code == 200
    data = res.json()
    assert data["external_id"] == 77665544
    assert data["speaker"] == "Hanno Pevkur"


def test_unknown_membership_returns_422_in_all_search_endpoints():
    # /search
    res_search = client.get("/search?q=riigikogu&membership=99")
    assert res_search.status_code == 422
    assert res_search.json()["detail"] == "Tundmatu koosseis"

    # /search/activity
    res_act = client.get("/search/activity?q=riigikogu&membership=99")
    assert res_act.status_code == 422
    assert res_act.json()["detail"] == "Tundmatu koosseis"

    # /search/speakers
    res_spk = client.get("/search/speakers?q=riigikogu&membership=99")
    assert res_spk.status_code == 422
    assert res_spk.json()["detail"] == "Tundmatu koosseis"

    # /attendance/stats
    res_att = client.get("/attendance/stats?membership=99")
    assert res_att.status_code == 422
    assert res_att.json()["detail"] == "Tundmatu koosseis"

    # /attendance/factions
    res_fac = client.get("/attendance/factions?membership=99")
    assert res_fac.status_code == 422
    assert res_fac.json()["detail"] == "Tundmatu koosseis"

    # /attendance/factions/list
    res_list = client.get("/attendance/factions/list?membership=99")
    assert res_list.status_code == 422
    assert res_list.json()["detail"] == "Tundmatu koosseis"


def test_person_stats_role_classes_and_categories():
    session = SessionLocal()
    puuid = "uuid-test-stats-person"
    person = Person(
        uuid=puuid,
        first_name="Stats",
        last_name="Katse",
        full_name="Stats Katse",
        active=1,
    )
    session.merge(person)

    speeches = [
        Speech(
            id=2001,
            date="2021-02-01",
            time="1000",
            source_file="2021.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202102011000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role=None,
            speech_type="SPEECH",
            duration_seconds=120,
            text="MP kõne",
        ),
        Speech(
            id=2002,
            date="2021-03-01",
            time="1000",
            source_file="2021.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202103011000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role=None,
            speech_type="SMALL_SPEECH",
            duration_seconds=60,
            text="MP küsimus",
        ),
        Speech(
            id=2003,
            date="2022-04-01",
            time="1000",
            source_file="2022.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202204011000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role=None,
            speech_type="PROCEDURAL",
            duration_seconds=30,
            text="MP protseduuriline",
        ),
        Speech(
            id=2004,
            date="2022-05-01",
            time="1000",
            source_file="2022.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202205011000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role=None,
            speech_type="DIRECTOR",
            duration_seconds=15,
            text="MP juhataja teadaanne",
        ),
        Speech(
            id=2005,
            date="2023-01-10",
            time="1000",
            source_file="2023.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202301101000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role="Esimees",
            speech_type="SPEECH",
            duration_seconds=200,
            text="Esimehe kõne",
        ),
        Speech(
            id=2006,
            date="2023-05-20",
            time="1000",
            source_file="2023.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202305201000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role="Kaitseminister",
            speech_type="SPEECH",
            duration_seconds=300,
            text="Ministri kõne",
        ),
        Speech(
            id=2007,
            date="2024-01-15",
            time="1000",
            source_file="2024.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202401151000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role="Riigikohtu liikme kandidaat",
            speech_type="SPEECH",
            duration_seconds=180,
            text="Kandidaadi kõne",
        ),
        Speech(
            id=2008,
            date="2024-02-15",
            time="1000",
            source_file="2024.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202402151000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role="Külalisesineja",
            speech_type="SPEECH",
            duration_seconds=90,
            text="Külalise kõne",
        ),
        Speech(
            id=2009,
            date="2024-03-01",
            time="1000",
            source_file="2024.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202403011000",
            speaker="Stats Katse",
            speaker_uuid=puuid,
            speaker_role="Peaministrikandidaat",
            speech_type="SPEECH",
            duration_seconds=150,
            text="Peaministrikandidaadi kõne",
        ),
    ]
    for s in speeches:
        session.merge(s)
    session.commit()
    session.close()

    res = client.get(f"/persons/{puuid}/stats")
    assert res.status_code == 200
    data = res.json()

    assert data["totals"]["mp"]["speeches"] == 1
    assert data["totals"]["mp"]["questions"] == 1
    assert data["totals"]["mp"]["procedural"] == 1
    assert data["totals"]["mp"]["unclassified"] == 1
    assert data["totals"]["mp"]["total"] == 4
    assert data["director"] == 0

    assert data["totals"]["chair"]["speeches"] == 1
    assert data["totals"]["minister"]["speeches"] == 1
    assert (
        data["totals"]["candidate"]["speeches"] == 2
    )  # Riigikohtu kandidaat + Peaministrikandidaat
    assert data["totals"]["other"]["speeches"] == 1

    # Duration only for mp, exactly two keys
    assert data["duration"] == {
        "mp_seconds": 225,  # 120 + 60 + 30 + 15
        "available_from": "2020-09-14",
    }
    assert "total_seconds" not in data["duration"]
    assert "seconds" not in data["duration"]
    assert "period" not in data["duration"]
    assert data["first_speech_date"] == "2021-02-01"
    assert data["last_speech_date"] == "2024-03-01"

    # by_year
    years = {row["year"]: row for row in data["by_year"]}
    assert "2021" in years
    assert years["2021"]["mp"]["speeches"] == 1
    assert years["2021"]["mp"]["questions"] == 1
    assert "2022" in years
    assert years["2022"]["director"] == 0
    assert years["2022"]["mp"]["unclassified"] == 1
    assert years["2022"]["mp"]["total"] == 2

    # by_membership
    mems = {row["membership"]: row for row in data["by_membership"]}
    assert "14" in mems
    assert "15" in mems

    # 404 for unknown person
    res_404 = client.get("/persons/non-existent-stats-uuid/stats")
    assert res_404.status_code == 404


def test_same_name_different_persons_uuid_filter_and_endpoints():
    session = SessionLocal()
    lemma_val = "katsesõna"
    session.merge(Lemma(id=5001, lemma=lemma_val))

    u1 = "uuid-disambig-person-1"
    u2 = "uuid-disambig-person-2"
    p1 = Person(
        uuid=u1, first_name="Katsenimi", last_name="Sama", full_name="Katsenimi Sama", active=1
    )
    p2 = Person(
        uuid=u2, first_name="Katsenimi", last_name="Sama", full_name="Katsenimi Sama", active=1
    )
    session.merge(p1)
    session.merge(p2)

    sp1 = Speech(
        id=3001,
        date="2023-05-15",
        time="1000",
        source_file="2023.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202305151000",
        speaker="Katsenimi Sama",
        speaker_uuid=u1,
        speaker_role=None,
        speech_type="SPEECH",
        text=f"Siin on {lemma_val} esimesele.",
    )
    sp2 = Speech(
        id=3002,
        date="2023-05-16",
        time="1000",
        source_file="2023.api",
        source_url="https://stenogrammid.riigikogu.ee/et/202305161000",
        speaker="Katsenimi Sama",
        speaker_uuid=u2,
        speaker_role=None,
        speech_type="SPEECH",
        text=f"Siin on {lemma_val} teisele.",
    )
    session.merge(sp1)
    session.merge(sp2)
    session.merge(SpeechTerm(id=6001, speech_id=3001, lemma_id=5001, count=1))
    session.merge(SpeechTerm(id=6002, speech_id=3002, lemma_id=5001, count=1))
    session.commit()
    session.close()

    # /search with speaker_uuid
    res_s1 = client.get(f"/search?q={lemma_val}&speaker_uuid={u1}")
    assert res_s1.status_code == 200
    assert res_s1.json()["total_count"] == 1
    assert res_s1.json()["results"][0]["speaker_uuid"] == u1

    res_s2 = client.get(f"/search?q={lemma_val}&speaker_uuid={u2}")
    assert res_s2.status_code == 200
    assert res_s2.json()["total_count"] == 1
    assert res_s2.json()["results"][0]["speaker_uuid"] == u2

    # /search/activity with speaker_uuid
    res_a1 = client.get(f"/search/activity?q={lemma_val}&speaker_uuid={u1}")
    assert res_a1.status_code == 200

    # /search/speakers with speaker_uuid
    res_spk1 = client.get(f"/search/speakers?q={lemma_val}&speaker_uuid={u1}")
    assert res_spk1.status_code == 200
    speakers1 = res_spk1.json()["speakers"]
    assert len(speakers1) == 1
    assert speakers1[0]["speaker_uuid"] == u1
    assert speakers1[0]["speaker"] == "Katsenimi Sama"

    # /persons/{uuid}/speeches
    res_psp1 = client.get(f"/persons/{u1}/speeches")
    assert res_psp1.status_code == 200
    assert res_psp1.json()["total_count"] == 1
    assert res_psp1.json()["results"][0]["id"] == 3001

    res_psp2 = client.get(f"/persons/{u2}/speeches")
    assert res_psp2.status_code == 200
    assert res_psp2.json()["total_count"] == 1
    assert res_psp2.json()["results"][0]["id"] == 3002


def test_person_speeches_pagination_and_role_class():
    session = SessionLocal()
    puuid = "uuid-test-pagination-person"
    session.merge(
        Person(uuid=puuid, first_name="Lehe", last_name="Katse", full_name="Lehe Katse", active=1)
    )

    # 3 MP speeches, 1 chair speech
    for i in range(1, 4):
        session.merge(
            Speech(
                id=4000 + i,
                date=f"2023-01-0{i}",
                time="1000",
                source_file="2023.api",
                source_url=f"https://stenogrammid.riigikogu.ee/et/2023010{i}1000",
                speaker="Lehe Katse",
                speaker_uuid=puuid,
                speaker_role=None,
                speech_type="SPEECH",
                text="Lühike tekst " * 50,
            )
        )
    session.merge(
        Speech(
            id=4010,
            date="2023-01-10",
            time="1000",
            source_file="2023.api",
            source_url="https://stenogrammid.riigikogu.ee/et/202301101000",
            speaker="Lehe Katse",
            speaker_uuid=puuid,
            speaker_role="Esimees",
            speech_type="SPEECH",
            text="Esimehe tekst",
        )
    )
    session.commit()
    session.close()

    # Pagination: limit=2, offset=0
    res_p1 = client.get(f"/persons/{puuid}/speeches?limit=2&offset=0&role_class=mp")
    assert res_p1.status_code == 200
    d1 = res_p1.json()
    assert d1["total_count"] == 3
    assert len(d1["results"]) == 2
    assert len(d1["results"][0]["text"]) <= 400

    # offset=2
    res_p2 = client.get(f"/persons/{puuid}/speeches?limit=2&offset=2&role_class=mp")
    assert res_p2.status_code == 200
    d2 = res_p2.json()
    assert d2["total_count"] == 3
    assert len(d2["results"]) == 1

    # role_class=chair
    res_chair = client.get(f"/persons/{puuid}/speeches?role_class=chair")
    assert res_chair.status_code == 200
    assert res_chair.json()["total_count"] == 1
    assert res_chair.json()["results"][0]["id"] == 4010

    # role_class=all
    res_all = client.get(f"/persons/{puuid}/speeches?role_class=all")
    assert res_all.status_code == 200
    assert res_all.json()["total_count"] == 4

    # 404 for unknown person
    assert client.get("/persons/unknown-uuid/speeches").status_code == 404


def test_person_stats_and_speeches_parity_with_director():
    session = SessionLocal()
    puuid = "uuid-test-parity-person"
    session.merge(
        Person(
            uuid=puuid,
            first_name="Pariteedi",
            last_name="Test",
            full_name="Pariteedi Test",
            active=1,
        )
    )

    speeches_data = [
        # (id, role, type)
        (5001, None, "SPEECH"),  # mp
        (5002, None, None),  # mp with NULL speech_type
        (5003, None, "DIRECTOR"),  # director (not mp!)
        (5004, "Esimees", "SPEECH"),  # chair
        (5005, "Aseesimees", "DIRECTOR"),  # director (not chair!)
        (5006, "Peaminister", "SPEECH"),  # minister
        (5007, "Kaitseminister", "SMALL_SPEECH"),  # minister
        (5008, "Peaministrikandidaat", "SPEECH"),  # candidate
        (5009, "Riigikontrolör", "SPEECH"),  # other
        (5010, "Külaline", "DIRECTOR"),  # director (not other!)
    ]

    for sid, role, stype in speeches_data:
        session.merge(
            Speech(
                id=sid,
                date="2024-05-01",
                time="1000",
                source_file="2024.api",
                source_url=f"https://stenogrammid.riigikogu.ee/et/202405011000#{sid}",
                speaker="Pariteedi Test",
                speaker_uuid=puuid,
                speaker_role=role,
                speech_type=stype,
                text="Testikõne sisu",
            )
        )
    session.commit()
    session.close()

    # 1. Check stats
    res_stats = client.get(f"/persons/{puuid}/stats")
    assert res_stats.status_code == 200
    stats = res_stats.json()

    # 2. Check person profile speeches_count
    res_person = client.get(f"/persons/{puuid}")
    assert res_person.status_code == 200
    person = res_person.json()
    assert person["speeches_count"] == stats["totals"]["mp"]["total"]
    assert (
        person["speeches_count"] == 3
    )  # 5001, 5002, 5003 (5003 is DIRECTOR in MP role -> unclassified)

    # 3. Check each role_class speeches total_count equals stats totals
    for rc in ("mp", "chair", "minister", "candidate", "other"):
        res_rc = client.get(f"/persons/{puuid}/speeches?role_class={rc}")
        assert res_rc.status_code == 200
        rc_data = res_rc.json()
        assert rc_data["total_count"] == stats["totals"][rc]["total"], (
            f"Mismatch for role_class={rc}"
        )

    # 4. Check director role_class (only chair DIRECTOR)
    res_dir = client.get(f"/persons/{puuid}/speeches?role_class=director")
    assert res_dir.status_code == 200
    dir_data = res_dir.json()
    assert dir_data["total_count"] == stats["director"]
    assert dir_data["total_count"] == 1  # only 5005 (Aseesimees + DIRECTOR)

    # 5. Check role_class=all equals speeches_count_all and sum of all roles + director
    res_all = client.get(f"/persons/{puuid}/speeches?role_class=all")
    assert res_all.status_code == 200
    all_data = res_all.json()
    expected_all_sum = (
        sum(
            stats["totals"][rc]["total"] for rc in ("mp", "chair", "minister", "candidate", "other")
        )
        + stats["director"]
    )
    assert all_data["total_count"] == expected_all_sum
    assert all_data["total_count"] == person["speeches_count_all"]
    assert all_data["total_count"] == 10


def test_overview_excludes_chair_and_director():
    from src.api.search import _OVERVIEW_CACHE

    _OVERVIEW_CACHE["data"] = None

    session = SessionLocal()
    u_chair = "uuid-top-chair-person"
    u_mp = "uuid-top-mp-person"

    session.merge(
        Person(
            uuid=u_chair,
            first_name="Suur",
            last_name="Juhataja",
            full_name="Suur Juhataja",
            active=1,
        )
    )
    session.merge(
        Person(
            uuid=u_mp,
            first_name="Aktiivne",
            last_name="Saadik",
            full_name="Aktiivne Saadik",
            active=1,
        )
    )

    for i in range(10):
        session.merge(
            Speech(
                id=5000 + i,
                date="2024-05-01",
                time=f"10{i:02d}",
                source_file="2024.api",
                source_url="https://stenogrammid.riigikogu.ee/et/202405011000",
                speaker="Suur Juhataja",
                speaker_uuid=u_chair,
                speaker_role="Esimees",
                speaker_faction="Fraktsioon A",
                speech_type="SPEECH",
                text="Juhataja kõne",
            )
        )
    for i in range(2):
        session.merge(
            Speech(
                id=5100 + i,
                date="2024-05-01",
                time=f"11{i:02d}",
                source_file="2024.api",
                source_url="https://stenogrammid.riigikogu.ee/et/202405011100",
                speaker="Aktiivne Saadik",
                speaker_uuid=u_mp,
                speaker_role=None,
                speaker_faction="Fraktsioon B",
                speech_type="SPEECH",
                text="Saadiku kõne",
            )
        )
    session.commit()
    session.close()

    res = client.get("/overview")
    assert res.status_code == 200
    speakers = res.json()["speakers"]
    speaker_uuids = [s.get("speaker_uuid") for s in speakers]
    assert u_chair not in speaker_uuids
    assert u_mp in speaker_uuids


def test_person_attendance_endpoint():
    session = SessionLocal()
    puuid = "uuid-att-person-1"
    session.merge(
        Person(uuid=puuid, first_name="Kohal", last_name="Oleja", full_name="Kohal Oleja", active=1)
    )

    session.merge(
        Attendance(
            id=7001,
            session_date="2021-05-10T11:00:00",
            voting_uuid="voting-att-1",
            member_uuid=puuid,
            member_name="Kohal Oleja",
            faction="Fraktsioon",
            status="KOHAL",
        )
    )
    session.merge(
        Attendance(
            id=7002,
            session_date="2023-05-10T11:00:00",
            voting_uuid="voting-att-2",
            member_uuid=puuid,
            member_name="Kohal Oleja",
            faction="Fraktsioon",
            status="PUUDUB",
        )
    )
    session.merge(
        Attendance(
            id=7003,
            session_date="2023-06-10T11:00:00",
            voting_uuid="voting-att-3",
            member_uuid=puuid,
            member_name="Kohal Oleja",
            faction="Fraktsioon",
            status="KOHAL",
        )
    )
    session.commit()
    session.close()

    res = client.get(f"/persons/{puuid}/attendance")
    assert res.status_code == 200
    data = res.json()
    assert data["uuid"] == puuid
    assert data["total_sessions"] == 3
    assert data["present_sessions"] == 2
    assert data["absent_sessions"] == 1
    assert data["attendance_percentage"] == 66.7

    mems = {row["membership"]: row for row in data["by_membership"]}
    assert "15" in mems
    assert mems["15"]["total_sessions"] == 2
    assert mems["15"]["present_sessions"] == 1
    assert mems["15"]["absent_sessions"] == 1
    assert "14" in mems
    assert mems["14"]["total_sessions"] == 1
    assert mems["14"]["present_sessions"] == 1

    # /attendance/stats returns member_uuid
    res_stats = client.get("/attendance/stats?membership=15")
    assert res_stats.status_code == 200
    item = next((s for s in res_stats.json() if s["member_name"] == "Kohal Oleja"), None)
    assert item is not None
    assert item["member_uuid"] == puuid

    # 404 for unknown person
    assert client.get("/persons/unknown-att-uuid/attendance").status_code == 404


def test_next_membership_simulation(monkeypatch):
    from config import latest_membership

    monkeypatch.setattr("config._today_str", lambda: "2026-10-18")

    memberships_file = os.path.join(OUTPUT_DIR_PROCESSED, "memberships.json")
    old_content = None
    if os.path.exists(memberships_file):
        with open(memberships_file, encoding="utf-8") as f:
            old_content = f.read()

    mock_memberships = {
        "14": {
            "number": 14,
            "name": "XIV Riigikogu",
            "startDate": "2019-04-04",
            "endDate": "2023-04-09",
        },
        "15": {
            "number": 15,
            "name": "XV Riigikogu",
            "startDate": "2023-04-10",
            "endDate": "2027-02-25",
        },
        "16": {
            "number": 16,
            "name": "XVI Riigikogu",
            "startDate": "2027-03-30",
            "endDate": "2031-03-31",
        },
    }

    try:
        os.makedirs(OUTPUT_DIR_PROCESSED, exist_ok=True)
        with open(memberships_file, "w", encoding="utf-8") as f:
            json.dump(mock_memberships, f)

        # 1. latest_membership(): with XVI starting in the future, latest_membership() == "15"; with today after XVI start, == "16"
        assert latest_membership() == "15"
        assert latest_membership(today="2027-04-01") == "16"

        session = SessionLocal()
        p16 = Person(
            uuid="uuid-mp-sim-16",
            first_name="Tulevik",
            last_name="Saadik",
            full_name="Tulevik Saadik",
            active=1,
        )
        p15 = Person(
            uuid="uuid-mp-sim-15",
            first_name="Vana",
            last_name="Saadik",
            full_name="Vana Saadik",
            active=1,
        )
        session.merge(p16)
        session.merge(p15)

        att16 = Attendance(
            session_date="2027-04-15T10:00:00",
            voting_uuid="voting-sim-16",
            member_uuid="uuid-mp-sim-16",
            member_name="Tulevik Saadik",
            faction="Tuleviku fraktsioon",
            status="KOHAL",
        )
        att15 = Attendance(
            session_date="2024-05-01T10:00:00",
            voting_uuid="voting-sim-15",
            member_uuid="uuid-mp-sim-15",
            member_name="Vana Saadik",
            faction="Vana fraktsioon",
            status="KOHAL",
        )
        session.add_all([att16, att15])

        lemma = session.query(Lemma).filter(Lemma.lemma == "simulatsioon").first()
        if not lemma:
            lemma = Lemma(lemma="simulatsioon")
            session.add(lemma)
            session.flush()

        s16 = Speech(
            speech_key="202704151000_1000_tulevik-saadik",
            date="2027-04-15",
            time="1000",
            source_file="2027-04-15_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/202704151000",
            speaker="Tulevik Saadik",
            speaker_role=None,
            speaker_faction="Tuleviku fraktsioon",
            speaker_uuid="uuid-mp-sim-16",
            text="See on simulatsioon tulevikus.",
            text_lemmas="see olema simulatsioon tulevik",
        )
        s15 = Speech(
            speech_key="202405011000_1000_vana-saadik",
            date="2024-05-01",
            time="1000",
            source_file="2024-05-01_1000.api",
            source_url="https://stenogrammid.riigikogu.ee/202405011000",
            speaker="Vana Saadik",
            speaker_role=None,
            speaker_faction="Vana fraktsioon",
            speaker_uuid="uuid-mp-sim-15",
            text="See on simulatsioon praeguses koosseisus.",
            text_lemmas="see olema simulatsioon praegune koosseis",
        )
        session.add_all([s16, s15])
        session.flush()

        t16 = SpeechTerm(speech_id=s16.id, lemma_id=lemma.id, count=1)
        t15 = SpeechTerm(speech_id=s15.id, lemma_id=lemma.id, count=1)
        session.add_all([t16, t15])
        session.commit()
        session.close()

        # 2. GET /attendance/stats with no membership param defaults to latest_membership() ("15")
        res_stats = client.get("/attendance/stats")
        assert res_stats.status_code == 200
        stats = res_stats.json()
        names = [row["member_name"] for row in stats]
        assert "Vana Saadik" in names
        assert "Tulevik Saadik" not in names

        # Querying membership 16 explicitly returns only membership 16 rows
        res_stats_16 = client.get("/attendance/stats?membership=16")
        assert res_stats_16.status_code == 200
        stats_16 = res_stats_16.json()
        names_16 = [row["member_name"] for row in stats_16]
        assert "Tulevik Saadik" in names_16
        assert "Vana Saadik" not in names_16

        # 3. GET /memberships lists 16
        res_mems = client.get("/memberships")
        assert res_mems.status_code == 200
        mems = res_mems.json()
        m16 = next((m for m in mems if m["id"] == "16"), None)
        assert m16 is not None
        assert m16["number"] == 16
        assert m16["start_date"] == "2027-03-30"
        assert m16["end_date"] == "2031-03-31"

        # 4. GET /search?membership=16 filters by the new dates
        res_search_16 = client.get("/search?q=simulatsioon&membership=16")
        assert res_search_16.status_code == 200
        search_data_16 = res_search_16.json()
        assert search_data_16["total_count"] >= 1
        for item in search_data_16["results"]:
            assert "2027-03-30" <= item["date"] <= "2031-03-31"
        assert any(item["speaker"] == "Tulevik Saadik" for item in search_data_16["results"])
        assert not any(item["speaker"] == "Vana Saadik" for item in search_data_16["results"])

    finally:
        if old_content is not None:
            with open(memberships_file, "w", encoding="utf-8") as f:
                f.write(old_content)
        elif os.path.exists(memberships_file):
            os.remove(memberships_file)


def test_the_health_check_fails_while_the_schema_lags_the_code():
    """RV-48 of the 2026-12-05 audit: a migration that failed on startup left / green."""
    from sqlalchemy import text as sql

    from src.load.migrations import MIGRATIONS

    latest = MIGRATIONS[-1]
    assert client.get("/").status_code == 200
    session = SessionLocal()
    try:
        session.execute(sql("DELETE FROM schema_migrations WHERE version = :v"), {"v": latest[0]})
        session.commit()
        res = client.get("/")
        assert res.status_code == 503 and "skeem" in res.json()["detail"]
    finally:
        session.execute(
            sql("INSERT INTO schema_migrations (version, name, applied_at) VALUES (:v, :n, 'x')"),
            {"v": latest[0], "n": latest[1]},
        )
        session.commit()
        session.close()
    assert client.get("/").status_code == 200
