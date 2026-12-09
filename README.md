# RaceOS

RaceOS is a Formula 1 data site. Every session of the 2025 and 2026 seasons gets its own pages: a results
overview with a one-sentence story generated from the data, lap times and sectors, tyre strategy, and a
side-by-side replay of any two drivers' fastest laps.

The public site is fully static. Python ingests data with FastF1 into PostgreSQL, an export step writes the
JSON the site reads, and Next.js builds every page ahead of time. Nothing runs on a server in production.

```text
FastF1 ──ingest──▶ PostgreSQL ──export──▶ web/public/data/*.json ──next build──▶ web/out/ ──▶ Vercel
```

## Pages

| Route | What it shows |
| --- | --- |
| `/` | Every round of each season |
| `/<year>/<round>/` | Weekend hub: all sessions with their stories |
| `/<year>/<round>/<session>/` | Results, running order (races), places gained and lost, key facts |
| `…/laps/` | Lap time per lap, best laps and sectors, theoretical best, driver against driver |
| `…/strategy/` | Tyre stints, pit stops (pit lane time) and tyre wear by compound (races and sprints; practice shows stints) |
| `…/replay/` | Two fastest laps under a chase camera, with gap, minimap, speed and delta traces |

## Repository

```text
app/
  ingestion/fastf1_loader.py   FastF1 → Postgres (one weekend at a time, resumable)
  export/                      Postgres → static JSON (stories, telemetry alignment)
  models/, alembic/            Database schema and migrations
  api/                         The older FastAPI backend, kept for local exploration (not used by the site)
web/                           Next.js static site (app router, static export)
  app/                         Routes
  components/                  Charts, replay (canvas), layout pieces
  lib/                         Data loading and pure analysis code, with vitest tests
ingest.py, ingest_season.py    Ingest one weekend / a whole season
export.py                      Write web/public/data
tests/                         pytest
```

## Running it

Requirements: Python 3.12, Node 22, Docker.

```bash
# 1. Database (Postgres 17 on port 5433) and Python deps
docker run -d --name raceos-db -e POSTGRES_PASSWORD=... -p 5433:5432 postgres:17
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
cp .env.example .env                       # set DATABASE_URL and SYNC_DATABASE_URL
.venv/Scripts/alembic upgrade head

# 2. F1 data. FastF1 needs an F1 TV login; the token lasts about four days.
python -m fastf1 auth f1tv --authenticate
.venv/Scripts/python ingest.py 2025 24       # one weekend (add a session slug and/or --force)
.venv/Scripts/python ingest_season.py 2025   # a whole season; already-ingested sessions are skipped

# 3. Export and build the site
.venv/Scripts/python setup_f1db_loader.py   # once: restricted DB user that loads F1DB (third-party SQL), URL saved to .env
.venv/Scripts/python load_f1db.py          # history: load the pinned F1DB release (version + SHA-256 in app/history/__init__.py)
.venv/Scripts/python export.py --out web/public/data
cd web && npm install && npm run build       # static site in web/out/
npx serve out                                # preview locally
```

Ingest runs one session at a time with pauses between requests and the FastF1 cache on. If the F1 TV token
expires mid-run, the script stops with a message; log in again and re-run it.

## Checks

```bash
.venv/Scripts/pytest && .venv/Scripts/ruff check .
cd web && npm run typecheck && npm test && npm run build
```

## Deploying

The site is deployed as a prebuilt static output. The full data set is several thousand files, so upload it
as one archive to stay within Vercel's daily upload limit:

`vercel-output-config.json` holds the routes (404 page, and `/wx/forecast/` forwarded to Open-Meteo so the weather
works on networks that can't reach it directly). Copy the static export and that file into `.vercel/output`:

```bash
cd web
npm run build
rm -rf .vercel/output && mkdir -p .vercel/output && cp -r out .vercel/output/static
cp vercel-output-config.json .vercel/output/config.json
vercel deploy --prebuilt --archive=tgz          # preview
vercel deploy --prebuilt --archive=tgz --prod   # production
```

### Clean up old deployments

Every deploy stores a full copy of the site (about 270 MB), so deployments pile up fast: 30 of them used about
8 GB of Vercel storage. After each deploy, delete everything except the live production one:

```bash
vercel inspect <production-alias>               # note the live deployment URL
vercel ls raceos                                # all deployments; page with --next <cursor>
vercel rm <old-url-1> <old-url-2> ... --yes     # never include the live URL
```

Also set Deployment Retention in the Vercel project settings so old deployments expire on their own.

Timing data comes from FastF1. RaceOS is not affiliated with Formula 1.
