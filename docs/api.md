# API

API documentation is available at:
- Swagger UI: `http://127.0.0.1:8000/docs`
- Redoc: `http://127.0.0.1:8000/redoc`

## Endpoints
The list below covers every route (RV-90 of the 2026-12-05 audit); Swagger (`/docs`) is the authority on parameters.

- **Search & Analytics:**
  - `GET /search?q={query}` — Full-text keyword search across speeches (filters: `speaker_uuid`, `speaker` (name), `membership` (default the current one in the site, `all` in the API), `faction`, `start_date`, `end_date`, `exclude_chair`, `speech_category`; `limit` 1–200, default 50, and `offset`; `sort_by` `date_desc` (default), `date_asc` or `match_count_desc`; `expand=false` searches the word forms only, without compounds and name forms).
  - `GET /search/activity?q={query}` — Keyword frequency grouped by day, week, or month (supports `speaker_uuid`).
  - `GET /search/speakers?q={query}` — Most active speakers for a topic (supports `speaker_uuid`).
  - `GET /suggest?prefix={start}` — Search words starting with `prefix` (1–40 characters), at most `limit` (1–20, default 8), for the search box.
  - The SQL of these three is stopped after 5 seconds (`SEARCH_TIME_LIMIT` in `src/api/search.py`); the answer is then 503 with a detail asking for a narrower query.
- **MP Profiles & Statistics:**
  - `GET /persons` — List parliament members with optional name search and active status filter.
  - `GET /persons/{uuid}` — Individual MP profile, metadata, and faction history.
  - `GET /persons/{uuid}/stats` — Activity breakdown, speech durations, and counts by term and year.
  - `GET /persons/{uuid}/speeches` — Speeches by MP with pagination and `role_class` filter (`all`, `mp`, `chair`, `minister`, `candidate`, `director`, `other`).
  - `GET /persons/{uuid}/attendance` — MP attendance statistics and voting breakdown.
  - `GET /persons/{uuid}/votes` — Voting history for an individual MP.
  - `GET /persons/{uuid}/faction-alignment` — How often the MP voted with their faction's majority (`membership`, default `all`).
  - `GET /persons/{uuid}/faction-alignment/differences` — The votings where they did not, newest first (`membership`, `limit` up to 200, `offset`).
- **Attendance & Factions:**
  - `GET /attendance/stats` — Attendance statistics aggregated by member.
  - `GET /attendance/factions` — Attendance statistics aggregated by faction.
  - `GET /attendance/factions/list` — Distinct faction names for a parliamentary term.
  - `GET /factions?membership={n}` — Members of each faction during a parliamentary term with their faction periods, chair and vice-chair roles, and the faction's government role (`active_only` keeps current members).
- **Transcripts, Sessions & Voting:**
  - `GET /speeches/{id}` and `GET /speeches/{id}/context` — Specific speech and session context.
  - `GET /speeches/by-external-id/{id}` — Retrieve speech by Riigikogu verbatim external ID.
  - `GET /sessions/dates` — Dates with recorded parliamentary sessions.
  - `GET /sessions/{date}` — Speeches and agenda items for a specific date session.
  - `GET /votings` — List parliamentary votings with filters.
  - `GET /votings/{uuid}` — Specific voting details and individual member votes.
- **Drafts (eelnõud):**
  - `GET /drafts` — Drafts of every membership with their stage, leading committee and plenary activity (readings, votings, speeches). Filters: `membership`, `type` (`SE`, `OE`, …), `status` (`in_process`, `adopted`, `rejected`, `withdrawn`, `lapsed`, `other`), `committee` (UUID) and `q` (title words or a mark such as `919 SE`); `sort=recent|initiated`. `facets` counts each filter's values under the other filters.
  - `GET /drafts/{uuid}` and `GET /drafts/{uuid}/speeches` — A draft's readings, votings and speeches; also drafts that have not reached the plenary. The summary fields (`mark` as a number, `type_code`, `membership`, stage and committee) are the same as in `GET /drafts`.
- **System Info & Overview:**
  - `GET /` — Health: 200 with the API's name, 503 while the database's migrations are behind the code's (the health check uses it).
  - `GET /overview` — Platform summary metrics, active MPs, and recent speech count.
  - `GET /governments` — The verified government periods and their coalition factions (`src/data/governments.json`).
  - `GET /system/status` and `GET /memberships` — System health, data bounds, and parliamentary memberships.
  - `POST /system/hit` — The site's anonymous page-view count: `{"path", "source"}`, at most 1 KB. Only the site's own page paths are counted, a `source` (utm_source) only of letters, digits and `_.-`, and at most 2000 new (hour, path, source) rows an hour.
  - `GET /system/analytics` — Those hourly counts as JSON or `format=csv`, newest first, at most `limit` rows (default 10 000, at most 50 000), filtered by `from`/`to` (YYYY-MM-DD). Needs `Authorization: Bearer <ANALYTICS_TOKEN>` from the API's `.env`; without the setting the endpoint answers 404. Internal: for the site's owner, not a public endpoint.
  - `GET /sitemap.xml` and `GET /robots.txt` — For search engines: the site's pages, and the reads crawlers may make.
