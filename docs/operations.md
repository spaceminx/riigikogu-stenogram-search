# Deployment & Operations

Production deployments run automatically on push to `master` (after CI succeeds) or via manual trigger (`workflow_dispatch`) through `.github/workflows/deploy.yml`.

An automatic deploy checks out exactly the commit its CI run tested. If `master` has moved on by then, it deploys nothing and leaves it to the newer commit's CI run, so a commit whose CI is still running or has failed never reaches the server. A manual run deploys the current `origin/master` only if that commit's push CI run succeeded (the `ci-gate` job; RV-63 of the 2026-12-05 audit).

The deploy builds the new image (three attempts, a minute apart) before it replaces the running container. It waits for a running database sync only after the build, right before the swap, so the new container does not migrate a database a sync started during the build holds; its health check then allows five minutes for a held-up migration to be retried (RV-62). If the build fails, or a database sync holds the lock for more than 45 minutes, the old container keeps running and the checkout is reset to the commit it was built from, so the working directory never names code that is not running; the failed run is mailed by GitHub to the repository owner (RV-61 of the 2026-12-05 audit).

## Deployment Configuration
The self-hosted deployment runner requires the repository secret `DEPLOY_DIR` to be configured in GitHub:
- Go to repository **Settings** -> **Secrets and variables** -> **Actions** -> **Secrets**.
- Add secret `DEPLOY_DIR` pointing to the repository clone path on the deployment host.

## Schema Changes
Database schema changes are managed via numbered migrations recorded in the `schema_migrations` table:
- Add a new numbered migration tuple `(version, name, up(conn), verify(conn))` in `src/load/migrations.py`.
- Never edit an applied migration; always add a new numbered migration.
- Database indexes stay outside migrations for bulk-load performance; add or drop indexes in `INDEXES` and `REDUNDANT_INDEXES` in `src/load/indexes.py`.
- Migrations run automatically and idempotently at API startup and during daily database sync (`apply_migrations()`).

## Production Database Migration
When deploying updates with schema additions, the backend applies pending migrations on startup (`apply_migrations()`). Indexes are not made then: `create_indexes()` runs in `scripts/sync_database.py` (the daily pipeline) and `scripts/build_full_database.py`, so a new index exists after the next daily sync, and a query that needs it may be slow until then. To make it at once: `docker compose run --rm pipeline python scripts/sync_database.py` (RV-90 of the 2026-12-05 audit).

## Server Daily Pipeline
The daily pipeline runs on the server under a single sync lock (`database/.sync.lock`, a kernel `flock` that is released if the process dies, so a leftover file never blocks the next run) inside a dedicated, one-off `pipeline` container:
`B2 download → fetch API data → integrity verification → B2 upload → in-process DB sync`.

B2 is the source for full rebuilds, so only a run without failures uploads. If a required step fails (the stenogram, attendance or votes fetch, or the integrity check, which exits 1 for missing or truncated sessions and 3 when it cannot reach the Riigikogu API or compare a sitting's speech count), the run is marked failed and the B2 upload is skipped, while the DB sync still runs. The files the check blocks are put back from the snapshot taken before the fetch; when the check writes no report at all (it crashed, timed out or stopped before comparing), nothing was checked, so every active-year speech file is put back and the sync writes only what was already there. The local changes are not lost: the next B2 download keeps local files that changed since the last sync while B2 did not, and the next green run uploads them. An upstream schema change (exit code 2) fails the run and skips the upload in every fetch step, including the otherwise warning-only memberships, factions, faction leaders, drafts and agenda steps; their other failures are warnings only, until the same step has failed 3 runs in a row. Then the run is marked failed (Healthchecks alerts) but the B2 upload still runs, since the other datasets are fine. The counts are kept in `database/warning_step_failures.json`, and `/system/status` lists such datasets under `stale_datasets` and in `warning`. The integrity check compares the speech count with stenogrammid.riigikogu.ee for the 3 newest sittings and for every sitting of the period whose count changed since it was last compared (`.integrity_verified.json` in the processed folder, not uploaded). A stored sitting of 5 speeches or more is never replaced by a version with fewer than 80 % of them, edited or not (`src/load/shrink.py`): the fetch, the database sync and the full load keep the old version and warn, and the next run fetches it again. When the shrink is real, run once with `ALLOW_SHRINK=<source_file>` (comma-separated for several). When the sessions are complete, the integrity check also compares the last 60 days of votings and attendance checks with `votes_{YYYY}.jsonl` and `attendance.jsonl`. One older than two days that is missing, or a votings list it cannot read after retries, makes it exit 4: the run is marked failed, but the upload and the sync still run. The fetchers only look back 7 (votes) and 30 (attendance) days, so a gap older than that needs a manual backfill. Votings and attendance checks of the last 7 days (`RECORDS_REFRESH_DAYS` in `config.py`) are downloaded again on every run and replace what was saved, in the files and the database, so Riigikogu's corrections reach the site; a refresh that fails keeps the saved record. An agenda item Riigikogu no longer lists for a date range the run re-read is removed from `agenda_items.jsonl` and the database (an answer with no items at all removes nothing).

This replaces the previous standalone `docker exec … sync_database.py` cron job.

### Configuration (`.env.pipeline`)
The `pipeline` service loads `.env` for baseline configuration and overrides credentials using `.env.pipeline`:
- `B2_KEY_ID`
- `B2_APP_KEY`

Because the pipeline runs in a separate one-off container (`profiles: ["jobs"]`), Backblaze B2 write credentials stay out of the long-running API backend container, as long as they are only in `.env.pipeline`: the backend loads `.env`, so `B2_KEY_ID` and `B2_APP_KEY` must not be there (check on the server with `grep -c '^B2_' .env`, which should print 0). The backend also mounts `data/` read-only; only `database/` is writable for it (RV-60 of the 2026-12-05 audit).

### Health and uptime
The backend container's health check (`scripts/healthcheck.py`) calls `GET /` every 30 seconds; after 3 failures in a row it stops the server, and `restart: unless-stopped` starts the container again. `GET /` answers 503 while the database's newest migration is older than the code's (a migration that failed on startup, e.g. on a database locked by a sync), so the restart tries the migration again; the deploy's health check fails the same way. From outside, `.github/workflows/uptime.yml` checks `https://api.riigivaade.me/` and `https://www.riigivaade.me/` every 30 minutes; GitHub mails a failed run to the repository owner.

### Scheduled Cron Job
The intended server cron command (replacing the old `sync_database.py` cron line):
```bash
cd <DEPLOY_DIR> && sh scripts/rotate_log.sh logs/daily_pipeline.log; docker compose run --rm -T pipeline python scripts/daily_pipeline.py >> logs/daily_pipeline.log 2>&1; curl -fsS -m 10 --retry 3 https://hc-ping.com/<uuid>/$? >> logs/daily_pipeline.log 2>&1
```

### Logs and Retention
- The backend's and the pipeline's container logs: Docker's json-file driver, at most 3 files of 10 MB a container (`x-logging` in `docker-compose.yml`), some weeks of output. uvicorn runs with `--no-access-log`, so requests and their query strings (search words) are not logged; errors and warnings are.
- The cron jobs' logs in `logs/` (`daily_pipeline.log`, `backup.log`, `monthly_release.log`): `scripts/rotate_log.sh` moves a log past 5 MB to `<log>.1` before the job appends, so each keeps at most about 10 MB, months of runs.
- Page views are counted by `/system/hit` per hour, page and `utm_source` tag (see `/andmed`), not from logs.

An existing container takes the log limits when it is created again (`docker compose up -d` after the deploy). The crontab lines above and in `docs/open-data.md` need the `rotate_log.sh` call added by hand on the server (RV-67 of the 2026-12-05 audit).

### Running by Hand
To run the full pipeline manually on the server:
```bash
cd <DEPLOY_DIR>
docker compose run --rm pipeline python scripts/daily_pipeline.py
```
To run locally or without uploading to Backblaze B2:
```bash
docker compose run --rm pipeline python scripts/daily_pipeline.py --no-upload
```

### Manual GitHub Actions Fallback
The GitHub Actions workflow (`.github/workflows/daily_pipeline.yml`) remains available as a manual fallback (`workflow_dispatch`). It runs the same `daily_pipeline.py` with `--no-sync` (there is no database in Actions), so it fails and skips the upload in the same cases as the server. Any data uploaded by a manual GitHub run is automatically picked up by the server on its next scheduled run during the initial B2 download step.

## Database Backup
A rebuild from B2 is limited by the 1 GB/day download cap, so the database is also backed up weekly outside the WSL disk. `scripts/backup_database.py` uses only the standard library and runs with the host's `python3`: it copies the database with the SQLite online backup API, runs `PRAGMA quick_check` on the copy, writes `riigikogu-YYYY-MM-DD.sqlite.gz` and keeps the newest `--keep` files.

Root crontab (Sunday 05:00, away from the 07:00 pipeline):
```cron
0 5 * * 0 sh <DEPLOY_DIR>/scripts/rotate_log.sh <DEPLOY_DIR>/logs/backup.log; python3 <DEPLOY_DIR>/scripts/backup_database.py --dest /mnt/c/Users/<user>/RiigivaadeBackups --keep 4 >> <DEPLOY_DIR>/logs/backup.log 2>&1; curl -fsS -m 10 --retry 3 https://hc-ping.com/<uuid>/$? >> <DEPLOY_DIR>/logs/backup.log 2>&1
```

Restore:
```bash
cd <DEPLOY_DIR>
docker compose stop backend
gunzip -c /mnt/c/Users/<user>/RiigivaadeBackups/riigikogu-YYYY-MM-DD.sqlite.gz > database/riigikogu.sqlite.restore
mv database/riigikogu.sqlite database/riigikogu.sqlite.old
rm -f database/riigikogu.sqlite-wal database/riigikogu.sqlite-shm
mv database/riigikogu.sqlite.restore database/riigikogu.sqlite
chown 999:999 database/riigikogu.sqlite
docker compose start backend
```
The next daily run then fetches anything newer than the backup.
