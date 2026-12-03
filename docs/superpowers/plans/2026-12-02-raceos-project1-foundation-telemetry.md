# RaceOS Project 1 (Foundation + Telemetry) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the local CRA dashboard with a public, static Next.js site (race overview, lap times, strategy, and the lap replay) fed by a FastF1 → Postgres → JSON pipeline covering every session of 2025 and 2026.

**Architecture:** FastF1 (with Kaivalya's F1TV token) ingests each session into local Postgres. `export.py` turns Postgres into compact JSON under `web/public/data/`. A Next.js App Router site with `output: 'export'` pre-renders every page from those files at build time. The replay loads per-driver telemetry JSON client-side and draws on a `<canvas>`. Deploy is `vercel build` + `vercel deploy --prebuilt` from Kaivalya's machine.

**Tech Stack:** Python 3.11+, FastF1 ≥ 3.10, pandas, NumPy, SQLAlchemy, Alembic, PostgreSQL 17 (local), pytest, ruff; Next.js (App Router, TypeScript, static export), Vitest, `next/font/google` (Archivo), GSAP (one moment only), Vercel CLI.

**Spec:** `docs/superpowers/specs/2026-12-02-raceos-rehaul-design.md`

## Global Constraints

- Zero cost. Vercel Hobby only; site URL is `*.vercel.app`. Nothing paid without Kaivalya's approval.
- **Protect Kaivalya's F1 account:** one FastF1 process at a time; sessions one after another with `PAUSE_S = 10` seconds between them; FastF1 cache always on (`FASTF1_CACHE_PATH`, default `./cache/fastf1`); never automate the login; never read, store or print the token/credentials. On an auth error, stop the whole run and print: `F1TV login expired or missing. Run: python -m fastf1 auth f1tv --authenticate`.
- Never read `.env`. Its contents come from Kaivalya; the code reads it via `python-dotenv`.
- Local DB is dropped and rebuilt from scratch (approved).
- Telemetry is stored and exported **only for each driver's fastest lap per session**.
- Seasons: 2025 and 2026. All sessions: slugs `fp1 fp2 fp3 sq sprint q race`.
- Visual language exactly as the spec's *Visual language* section: palette `#1a1d21 #22262b #31363c #e8e4da #8b8f94 #cf2e2e`, Archivo only, kerb-stripe active tabs, anti-slop rules (no uppercase micro-labels, no monospace labels, no `·`-joined meta strings, no `→` on links, no card grids, no gradients), sentence case.
- No driver headshots, liveries, F1 logos or fonts. Team colours from FastF1 `TeamColor`.
- No placeholder/"coming soon" pages for projects 2–3; nav shows only sections that exist. Do not create routes `/drivers`, `/teams`, `/circuits`, `/records`, `/trends`, `/standings`, `/history`.
- GSAP at most one orchestrated moment per page; respect `prefers-reduced-motion`. No Lenis, ReactBits or Vanta.
- Every page: `<title>`, description, Open Graph tags; one shared OG image.
- `pytest` green and `ruff check .` clean; `npm run build`, `npm run typecheck` and `npm test` pass in `web/`.
- Generated story sentences come from data only, never hand-written per race.

## Review Focus

1. **Incomplete sessions** (red-flagged quali where a driver set no time; a driver with 0 laps in practice; a cancelled session): pages still build, the driver shows with "No time", and is left out of the replay picker. Tests: Task 2 `test_fastest_lap_skips_drivers_without_timed_laps`, Task 4 `test_story_qualifying_with_missing_times`.
2. **Sprint weekends and naming** ("Sprint Qualifying" vs "Sprint Shootout"): both map to `sq`; weekend session list comes from the event, not a fixed list. Test: Task 2 `test_session_slug_sprint_names`.
3. **Pit-lane starts and non-finishers** in gained/lost (grid `0` or missing, DNF/DSQ): pit-lane start counts as starting last (grid = number of starters); unclassified drivers are excluded from "most places gained/lost". Test: Task 4 `test_key_facts_pit_lane_start_and_dnf`.
4. **Ordinals and story edge cases** (11th/12th/13th, winner not from pole, nobody gained places): copy reads correctly. Tests: Task 4 `test_ordinal`, `test_story_race_winner_not_from_pole`, `test_story_race_no_gains`.
5. **Gaps in position data** (NaN x/y samples inside a lap): samples are dropped at ingestion; a lap keeping < 50% of its samples is not exported for the replay. Tests: Task 2 `test_telemetry_rows_drops_nan_positions`, Task 4 `test_encode_telemetry_rejects_sparse_lap`.

---

### Task 0: Environment and tooling

**Files:**
- Create: `pyproject.toml` (ruff + pytest config only)
- Modify: `requirements.txt` (pin `fastf1>=3.10`, add `pytest`, `ruff`)
- Modify: `.env.example` (add `FASTF1_CACHE_PATH=./cache/fastf1`)
- Create: `tests/__init__.py`

- [ ] **Step 1:** Create `.venv` with Python ≥ 3.11 and install `requirements.txt`. Run: `.venv/Scripts/python -c "import fastf1; print(fastf1.__version__)"`. Expected: `3.10` or later.
- [ ] **Step 2:** `pyproject.toml`: `[tool.ruff] line-length = 110`, `[tool.ruff.lint] select = ["E","F","I","B"]`, `[tool.pytest.ini_options] testpaths = ["tests"]`. Run `ruff check app tests *.py`; fix findings in existing files only where ruff fails (no behaviour changes).
- [ ] **Step 3:** Check Postgres and `.env`: run `.venv/Scripts/python -c "import os,dotenv,sqlalchemy as s;dotenv.load_dotenv();s.create_engine(os.environ['SYNC_DATABASE_URL']).connect().close();print('db ok')"`. Expected: `db ok`. If it fails, stop and ask Kaivalya to create `.env` from `.env.example` with his local Postgres credentials (do not ask for or handle the password yourself).
- [ ] **Step 4:** Commit: `chore: python tooling (ruff, pytest), fastf1>=3.10`.

### Task 1: New schema and database reset

**Files:**
- Modify: `app/models/session.py`, `app/models/lap.py`, `app/models/telemetry.py`, `app/models/weather.py`, `app/models/__init__.py`
- Create: `app/models/result.py`
- Delete: `alembic/versions/34234dc587a8_initial_schema.py`; Create: new single initial migration via autogenerate
- Modify: `alembic/env.py` (import `Result`)

**Interfaces:**
- Produces tables:
  - `sessions`: `session_id` PK, `year`, `round_number`, `event_name`, `location`, `country`, `session_type` (now holds the slug), `session_name`, `session_date`, `rotation` FLOAT, `corners` JSON (`[{"n":"6","x":..,"y":..,"d":..}]`), unique (`year`,`round_number`,`session_type`).
  - `results` (new): `result_id` PK, `session_id` FK, `driver_id`, `full_name`, `team`, `team_color`, `position` INT NULL, `classified_position` STR, `grid` INT NULL, `status`, `points` FLOAT, `time_s` FLOAT NULL, `q1_s`/`q2_s`/`q3_s` FLOAT NULL.
  - `laps`: add `position` INT NULL and `is_fastest` BOOLEAN default false.
  - All child FKs (`results`, `laps`, `weather`, `telemetry`→`laps`) `ondelete="CASCADE"`.
- Keep `drivers` table as is (code-keyed, used by the old API).

- [ ] **Step 1:** Update models as above. Keep column name `session_type` so the old `/sessions` router still works.
- [ ] **Step 2:** Reset the DB: run (via `.venv` python, `SYNC_DATABASE_URL`) `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` — approved by Kaivalya.
- [ ] **Step 3:** Delete the old migration, run `alembic revision --autogenerate -m "schema v2"`, review it, then `alembic upgrade head`. Expected: no errors; `\dt` (or SQLAlchemy inspect) lists `sessions results drivers laps telemetry weather predictions`.
- [ ] **Step 4:** Run `.venv/Scripts/python -c "import app.api.main"`. Expected: no error.
- [ ] **Step 5:** Commit: `feat(db): schema v2 with results, lap position, circuit info, cascades`.

### Task 2: Pure ingestion transforms

**Files:**
- Create: `app/ingestion/transform.py`
- Test: `tests/test_transform.py`

**Interfaces:**
- Produces (all pure, take pandas frames shaped like FastF1's):
  - `SESSION_SLUGS: dict[str, str]` = `{"Practice 1":"fp1","Practice 2":"fp2","Practice 3":"fp3","Sprint Qualifying":"sq","Sprint Shootout":"sq","Sprint":"sprint","Qualifying":"q","Race":"race"}`
  - `session_slug(name: str) -> str` (raises `ValueError` on unknown)
  - `lap_rows(laps: pd.DataFrame, session_id: int) -> list[dict]` (keys match `laps` columns incl. `position`, `is_fastest`; times in seconds; NaN → `None`)
  - `fastest_lap_numbers(laps: pd.DataFrame) -> dict[str, int]` (driver code → lap number; only laps with a `LapTime` and not `Deleted`; drivers with none are absent)
  - `result_rows(results: pd.DataFrame, session_id: int) -> list[dict]` (`time_s` = winner's total time, others' gap in seconds; `team_color` prefixed `#`, default `#8b8f94`)
  - `telemetry_rows(tel: pd.DataFrame, lap_id: int) -> pd.DataFrame` (columns of `telemetry` table; rows with NaN `X`/`Y` dropped)
  - `corner_rows(corners: pd.DataFrame, ref_tel: pd.DataFrame) -> list[dict]` (`d` = `Distance` of the ref-lap sample nearest each corner's X/Y; `n` = number + letter)

- [ ] **Step 1: Write failing tests** in `tests/test_transform.py` using small hand-built DataFrames:
  - `test_session_slug_sprint_names`: `session_slug("Sprint Shootout") == session_slug("Sprint Qualifying") == "sq"`; `session_slug("Race") == "race"`; `pytest.raises(ValueError)` for `"Testing"`.
  - `test_fastest_lap_skips_drivers_without_timed_laps`: VER laps 1:30.0 / 1:29.5 (lap 2), NOR all `LapTime` NaN, LEC fastest lap `Deleted=True` and second-fastest lap 3 → `{"VER": 2, "LEC": 3}`.
  - `test_lap_rows_converts_times_and_position`: `LapTime=pd.Timedelta(seconds=90.123)` → `lap_time == 90.123`; `Position=NaN` → `None`; fastest lap row has `is_fastest is True`.
  - `test_result_rows_gap_and_color`: P1 `Time=1:26:07.469` → `time_s == 5167.469`; P2 `Time=+12.594s` → `12.594`; `TeamColor=""` → `"#8b8f94"`.
  - `test_telemetry_rows_drops_nan_positions`: 10 rows, 3 with NaN `X` → 7 rows, `lap_id` set on all.
  - `test_corner_rows_distance_from_nearest_sample`: ref lap along x-axis (X=0..1000 step 10, Distance = X/10); corner at X=505,Y=3 → `d == 50.0` or `51.0` (nearest sample), `n == "1"`.
- [ ] **Step 2:** Run `pytest tests/test_transform.py -v`. Expected: FAIL (module missing).
- [ ] **Step 3:** Implement the functions in `app/ingestion/transform.py` (move `_nan_to_none` / `_to_seconds` here from the loader).
- [ ] **Step 4:** Run `pytest tests/test_transform.py -v && ruff check app tests`. Expected: all pass, clean.
- [ ] **Step 5:** Commit: `feat(ingest): pure transforms for laps, results, telemetry, corners`.

### Task 3: Loader rewrite — every session, idempotent, account-safe

**Files:**
- Modify (rewrite): `app/ingestion/fastf1_loader.py`, `ingest.py`, `ingest_season.py`
- Test: `tests/test_loader.py`

**Interfaces:**
- Consumes: Task 2 functions; Task 1 tables.
- Produces:
  - `PAUSE_S = 10`
  - `is_auth_error(exc: BaseException) -> bool` (true for FastF1's auth error classes — look them up in `fastf1/internals/f1account` — and for any exception whose message contains `"No F1 account credentials"`)
  - `sessions_to_ingest(event: pd.Series, now: datetime, done: set[str], force: bool) -> list[str]` → slugs, in weekend order, of sessions that exist on the event (`Session1..Session5` names), have started before `now - 3h`, and are not in `done` unless `force`
  - `ingest_session(year: int, rnd: int, session_name: str) -> int` (deletes any existing row for (year, round, slug) — cascades — then inserts session, drivers, results, weather, all laps, and telemetry for `fastest_lap_numbers` only; one transaction for laps+telemetry; returns `session_id`)
  - `ingest_weekend(year: int, rnd: int, force: bool = False) -> None` (sleeps `PAUSE_S` between sessions; re-raises auth errors; logs and continues on other errors)
  - CLIs: `python ingest.py <year> <round> [slug] [--force]`, `python ingest_season.py <year> [--force]` (season aborts on auth error with the exact message from Global Constraints; exit code 2)
  - `load_session(..., telemetry=True, weather=True, messages=False, laps=True)`; circuit info from `session.get_circuit_info()` stored as `rotation` + `corners` (via `corner_rows` against the session's overall fastest lap).

- [ ] **Step 1: Failing tests** in `tests/test_loader.py`:
  - `test_sessions_to_ingest_skips_future_and_done`: event with sessions FP1/FP2/FP3/Q/Race dated Fri–Sun, `now` = Saturday 20:00 → with `done={"fp1"}` returns `["fp2","fp3","q"]`; with `force=True` returns `["fp1","fp2","fp3","q"]`.
  - `test_sessions_to_ingest_sprint_weekend`: FP1/Sprint Qualifying/Sprint/Qualifying/Race all past → `["fp1","sq","sprint","q","race"]`.
  - `test_is_auth_error`: `RuntimeError("No F1 account credentials entered")` → True; `ValueError("boom")` → False.
- [ ] **Step 2:** Run `pytest tests/test_loader.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement the interfaces above.
- [ ] **Step 4:** Run `pytest -v && ruff check .`. Expected: pass, clean.
- [ ] **Step 5: Live check (uses Kaivalya's token; single process):** `python ingest.py 2025 24`. Expected: 5 sessions ingested with 10 s pauses. Then verify with SQL: per session, `results` has 20 rows; `laps.is_fastest` count ≤ 20; every fastest lap has > 300 telemetry rows; `sessions.corners` non-empty. If auth fails, stop and ask Kaivalya to log in.
- [ ] **Step 6:** Re-run `python ingest.py 2025 24 race --force`; verify row counts are unchanged (idempotent).
- [ ] **Step 7:** Commit: `feat(ingest): all sessions, idempotent, fastest-lap telemetry, account-safe pacing`.

### Task 4: Export to JSON

**Files:**
- Create: `app/export/__init__.py`, `app/export/build.py`, `export.py`
- Test: `tests/test_export_build.py`
- Modify: `.gitignore` (add `web/public/data/`)

**Interfaces:**
- Consumes: Task 1 tables.
- Produces (pure, in `app/export/build.py`):
  - `ordinal(n: int) -> str`
  - `event_slug(rnd: int, event_name: str) -> str` → `"24-abu-dhabi"` (drop " Grand Prix", lowercase, non-alnum → `-`, round zero-padded to 2)
  - `key_facts(results: list[dict], slug: str) -> dict` → race/sprint: `{"winner","pole","margin_s","most_gained":{code,grid,pos}|None,"most_lost":…|None}`; q/sq: `{"pole","gap_s"}`; practice: `{"fastest","gap_s"}`
  - `story(results: list[dict], slug: str) -> str`, exact copy:
    - race/sprint: `"{W} won from pole, {m:.1f} seconds clear of {P2}."` or `"{W} won from {ordinal(grid)} on the grid, {m:.1f} seconds clear of {P2}."`; plus, if most_gained exists: `" {C} made up the most ground, from {ordinal(g)} on the grid to {ordinal(p)}."` (family names; P2 without a time → `"{W} won from pole ahead of {P2}."`)
    - q/sq: `"{P1} took pole, {gap:.3f} seconds ahead of {P2}."`
    - practice: `"{P1} was fastest, {gap:.3f} seconds ahead of {P2}."`
  - `align_distance(d, x, y, corners: list[dict]) -> np.ndarray`: piecewise-linear remap of a lap's own distance so that, at the sample nearest each corner's x/y, it equals that corner's `d`, with 0 and the session lap length as end anchors; output monotonic. (Fixes the prototype's lap-start misalignment and braking-zone delta spikes.)
  - `encode_telemetry(rows: pd.DataFrame, corners: list[dict]) -> dict | None`: column arrays `t,x,y,d,speed,throttle,brake,gear,rpm,drs` (t from lap start, 3 dp; x/y 1 dp; d aligned, 1 dp; ints for the rest); `None` if fewer than 50% of the lap's expected samples (lap time × 4 Hz) remain.
- Produces files under `web/public/data/` (`export.py --out web/public/data`):
  - `index.json`: `{"seasons":[{"year":2025,"rounds":[{"round":24,"slug":"24-abu-dhabi","name":"Abu Dhabi Grand Prix","location":"Yas Marina","country":"UAE","date":"2025-12-07","sessions":["fp1","fp2","fp3","q","race"]}]}]}`
  - `<year>/<slug>/<session>/summary.json`: `{"name","session","date","story","facts","results":[…],"circuit":{"rotation","corners","outline":{"x":[],"y":[]}},"drivers":[{"code","name","team","color","fastest":true|false}]}` (outline = session fastest lap x/y, every 4th sample)
  - `<year>/<slug>/<session>/laps.json`: column arrays `driver,lap,time,s1,s2,s3,compound,tyre_age,stint,pit_in,pit_out,position,track_status,valid`
  - `<year>/<slug>/<session>/tel/<CODE>.json`: `encode_telemetry` output + `{"lap","lap_time"}`

- [ ] **Step 1: Failing tests** in `tests/test_export_build.py` (results as lists of dicts in the `results` table shape; use the real 2025 Abu Dhabi race top 3 + HUL/HAD/HAM rows: VER grid 1 → 1, PIA 3 → 2 gap 12.594, NOR 2 → 3, HAM 16 → 8, HUL 18 → 9, HAD 9 → 17):
  - `test_ordinal`: `1st 2nd 3rd 4th 11th 12th 13th 21st 22nd 23rd 101st 111th`.
  - `test_event_slug`: `(24,"Abu Dhabi Grand Prix") == "24-abu-dhabi"`, `(3,"São Paulo Grand Prix") == "03-sao-paulo"`.
  - `test_story_race_from_pole`: `== "Verstappen won from pole, 12.6 seconds clear of Piastri. Hülkenberg made up the most ground, from 18th on the grid to 9th."`
  - `test_story_race_winner_not_from_pole`: winner grid 3 → starts `"Piastri won from 3rd on the grid, "`.
  - `test_story_race_no_gains`: everyone finishes where they started → no second sentence.
  - `test_key_facts_pit_lane_start_and_dnf`: 20 starters, driver with `grid=0` finishing 12th counts as `grid=20` (gained 8); a `status="Retired"` driver with `position=None` is never most_gained/most_lost.
  - `test_story_qualifying_with_missing_times`: P1 `q3_s=82.207`, P2 `q3_s=82.408`, a driver with all Q times `None` is ignored → `"Verstappen took pole, 0.201 seconds ahead of Norris."`
  - `test_align_distance_hits_corner_anchors`: straight lap x = 0..1000 (Y=0), raw d = x/10 * 1.02, corners at x=300 (d=30) and x=700 (d=70), lap length 100 → aligned d ≈ 30.0 and 70.0 at those samples (abs tol 0.6), monotonic, last value == 100.
  - `test_encode_telemetry_rejects_sparse_lap`: 90 s lap with 100 samples → `None`; with 400 samples → dict with equal-length arrays.
- [ ] **Step 2:** Run `pytest tests/test_export_build.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `build.py`, then `export.py` (reads DB with SQLAlchemy sync engine; writes compact JSON with `separators=(",",":")`; overwrites the output dir).
- [ ] **Step 4:** Run `pytest -v && ruff check .`. Expected: pass, clean.
- [ ] **Step 5:** Run `python export.py --out web/public/data` on the Task 3 data. Check: `index.json` lists 2025 round 24 with 5 sessions; `race/summary.json` story equals the test sentence; `tel/` has ≤ 20 files per session, each 20–80 KB raw.
- [ ] **Step 6:** Commit: `feat(export): static JSON export with generated stories and aligned telemetry`.

### Task 5: Size checkpoint (stop and report)

- [ ] **Step 1:** Ingest two more weekends, one of them a sprint weekend: `python ingest.py 2025 1` and the first 2025 sprint round (look up via `fastf1.get_event_schedule(2025)`), single process.
- [ ] **Step 2:** Export, then measure: file count and total bytes of `web/public/data/`, and gzip size of a typical `tel/*.json`. Extrapolate to ~48 weekends.
- [ ] **Step 3:** Report numbers to Kaivalya together with the current Vercel Hobby deploy limits (look them up in Vercel docs at that time). **Stop** if the extrapolation exceeds any limit; otherwise continue.

### Task 6: Next.js scaffold, design tokens, data layer

**Files:**
- Create: `web/` via `npx create-next-app@latest web --ts --app --eslint --no-tailwind --no-src-dir --import-alias "@/*"`
- Modify: `web/next.config.ts` (`output: 'export'`, `trailingSlash: true`, `images: { unoptimized: true }`)
- Create: `web/app/globals.css` (tokens + base type), `web/app/layout.tsx`, `web/components/SiteHeader.tsx`, `web/lib/data.ts`, `web/lib/format.ts`, `web/lib/format.test.ts`, `web/vitest.config.ts`
- Create: `web/app/page.tsx` (latest weekend + season list), `web/app/[year]/[round]/page.tsx` (weekend hub)
- Modify: `web/package.json` scripts: `typecheck` = `tsc --noEmit`, `test` = `vitest run`

**Interfaces:**
- Produces:
  - `web/lib/data.ts` (build-time only, reads `public/data` with `fs`): types `Index`, `RoundInfo`, `SessionSlug = 'fp1'|'fp2'|'fp3'|'sq'|'sprint'|'q'|'race'`, `Summary`, `Laps`, `Telemetry`; functions `getIndex(): Index`, `getRound(year: number, slug: string): RoundInfo`, `getSummary(year: number, slug: string, s: SessionSlug): Summary`, `getLaps(year: number, slug: string, s: SessionSlug): Laps`; `SESSION_LABEL: Record<SessionSlug,string>` = `{fp1:'Practice 1',fp2:'Practice 2',fp3:'Practice 3',sq:'Sprint qualifying',sprint:'Sprint',q:'Qualifying',race:'Race'}`
  - `web/lib/format.ts`: `fmtLap(seconds: number): string` (`82.207 → "1:22.207"`), `fmtGap(seconds: number): string` (`12.594 → "+12.594"`), `ordinal(n: number): string`
  - CSS variables `--tarmac --pit --rule --paint --gravel --kerb --gain:#5cc48a --loss:#e0706a`; utility class `.kerb-tab` (active underline: `repeating-linear-gradient(90deg,var(--kerb) 0 10px,#f2f0ea 10px 20px)`, 4 px)
  - `SiteHeader`: red slanted italic "RACEOS" tag (as mockup), nav with only "Races", season selector.
  - Route segment params: `year` (e.g. `2025`), `round` (event slug), `session` (SessionSlug); every dynamic route exports `generateStaticParams` from `getIndex()` and `dynamicParams = false`.
- Archivo via `next/font/google` with `axes: ['wdth']`; type scale per spec (titles `font-stretch:125%` ~850, section titles 112% ~750, body 100%).

- [ ] **Step 1:** Scaffold; add Vitest; write `web/lib/format.test.ts`: `fmtLap(82.207)==="1:22.207"`, `fmtLap(59.9)==="59.900"`, `fmtGap(12.594)==="+12.594"`, `ordinal(13)==="13th"`, `ordinal(22)==="22nd"`.
- [ ] **Step 2:** `cd web && npm test`. Expected: FAIL. Implement `format.ts`. Expected: PASS.
- [ ] **Step 3:** Implement tokens, layout, header, data layer, home + weekend hub (hub: race name in hero type, generated race story, circuit outline SVG from `summary.circuit.outline` rotated by `rotation`, list of sessions with their one-line stories).
- [ ] **Step 4:** `npm run typecheck && npm run build`. Expected: success; `out/2025/24-abu-dhabi/index.html` exists.
- [ ] **Step 5:** Serve `out/` (`npx serve out`), screenshot home and hub at 1440 px and 390 px with Playwright; check against the anti-slop rules and the mockup `.superpowers/brainstorm/281-1796206208/content/overview-refined-v2.html`. Fix what deviates.
- [ ] **Step 6:** Commit: `feat(web): Next.js static site scaffold, design tokens, data layer`.

### Task 7: Session overview page

**Files:**
- Create: `web/app/[year]/[round]/[session]/page.tsx`, `web/components/SessionNav.tsx`, `web/components/Facts.tsx`, `web/components/charts/BumpChart.tsx`, `web/components/charts/GainedLost.tsx`, `web/components/ResultsTable.tsx`, `web/lib/positions.ts`, `web/lib/positions.test.ts`

**Interfaces:**
- Consumes: Task 6 data layer and format helpers.
- Produces: `SessionNav({year, round, session, view})` with session tabs (from `RoundInfo.sessions`) + view tabs `Overview | Replay | Lap times | Strategy` using `.kerb-tab`; `positionsByLap(laps: Laps): Record<string, number[]>`; `gainedLost(results): {code,color,delta}[]` sorted desc (pit-lane start = last).
- Layout follows the mockup: hero (race name, story, circuit outline), session/view nav, facts `<dl>` row, then race/sprint: bump chart (hover highlights one driver, dashed = second driver of team, top-10 labelled) + classification table + gained/lost bars; qualifying: classification with Q1/Q2/Q3 and gap to pole; practice: fastest-lap table with gap, compound, laps run.

- [ ] **Step 1:** Test `positions.test.ts`: `positionsByLap` keeps lap order per driver; `gainedLost` with a `grid: 0` driver among 20 starters uses grid 20.
- [ ] **Step 2:** Run `npm test` → FAIL; implement `positions.ts` → PASS.
- [ ] **Step 3:** Implement components and page (SVG charts, no chart library).
- [ ] **Step 4:** `npm run typecheck && npm run build`; screenshot race, qualifying and practice overview pages at 1440 px and 390 px; verify the Abu Dhabi race story text and that HUL tops gained/lost.
- [ ] **Step 5:** Commit: `feat(web): session overview with running order, classification, gained/lost`.

### Task 8: Lap times page

**Files:**
- Create: `web/app/[year]/[round]/[session]/laps/page.tsx`, `web/components/charts/PaceChart.tsx`, `web/components/LapDelta.tsx`, `web/lib/laps.ts`, `web/lib/laps.test.ts`

**Interfaces:**
- Produces: `bestLaps(laps): {code, best, s1, s2, s3, theoretical}[]` (theoretical = sum of each driver's best sectors among valid laps); `lapDelta(laps, a, b): {lap, delta}[]` (b − a, laps both completed).
- Page: pace chart (lap time per lap per selected drivers; pit laps hollow; laps under SC/VSC — `track_status` containing `4` or `6`/`7` — shaded), best-laps table with sectors (purple-free: best sector in `--paint` bold, others normal), driver-vs-driver delta chart with two pickers (client component, defaults P1 vs P2).

- [ ] **Step 1:** Tests: `bestLaps` theoretical for a driver with best sectors from different laps (30.1+31.2+20.3 = 81.6); invalid laps ignored. `lapDelta` skips laps missing for either driver.
- [ ] **Step 2:** FAIL → implement → PASS.
- [ ] **Step 3:** Implement page and charts; build; screenshot qualifying and race at 1440/390.
- [ ] **Step 4:** Commit: `feat(web): lap times page with pace, sectors, theoretical best, driver delta`.

### Task 9: Strategy page

**Files:**
- Create: `web/app/[year]/[round]/[session]/strategy/page.tsx`, `web/components/charts/StintTimeline.tsx`, `web/components/charts/Degradation.tsx`, `web/lib/stints.ts`, `web/lib/stints.test.ts`

**Interfaces:**
- Produces: `stints(laps): {code, stint, compound, from, to}[]`; `pitStops(laps): {code, lap, duration_s|null}[]` (duration = next lap pit_out − pit_in when both present); `degradation(laps, compound): {tyreAge, median}[]` (valid, non-pit, green-flag laps).
- Compound colours: SOFT `#e0483e`, MEDIUM `#f2c94c`, HARD `#e8e4da`, INTERMEDIATE `#43b047`, WET `#2f80ed`, UNKNOWN `--gravel`.
- Shown for race/sprint (full) and practice (stint timeline only); qualifying links here are hidden.

- [ ] **Step 1:** Tests: three stints S→M→H split correctly; pit stop duration from pit_in/pit_out; degradation excludes pit laps.
- [ ] **Step 2:** FAIL → implement → PASS.
- [ ] **Step 3:** Page + charts; build; screenshots.
- [ ] **Step 4:** Commit: `feat(web): strategy page with stints, pit stops, degradation`.

### Task 10: Replay engine (pure TypeScript)

**Files:**
- Create: `web/lib/replay/math.ts`, `web/lib/replay/track.ts`, `web/lib/replay/math.test.ts`, `web/lib/replay/track.test.ts`

**Interfaces:**
- Consumes: `Telemetry` type (Task 6) whose `d` is already aligned to the session's corner distances (Task 4).
- Produces (ported from `.superpowers/brainstorm/281-1796206208/reference/replay_template.html`):
  - `prepareLap(t: Telemetry): Lap` (flip y; Gaussian-smooth x/y radius 4 σ 2; arc length `s` scaled to final `d`)
  - `idx(arr: number[], v: number): number`, `sampleAt(lap: Lap, key: 'd'|'speed'|'throttle', t: number): number`, `stepAt(lap: Lap, key: 'gear'|'brake', t: number): number`
  - `posAt(lap: Lap, t: number): [number, number]` (distance driven → own line, Catmull-Rom)
  - `headingAt(lap: Lap, t: number): number`
  - `tAtDist(lap: Lap, d: number): number`
  - `gapAt(a: Lap, b: Lap, t: number): { lead: 'a'|'b'; gap: number }`
  - `miniSectorWinners(a: Lap, b: Lap, n = 25): ('a'|'b')[]`
  - `buildTrack(ref: Lap, corners: {n:string;x:number;y:number;d:number}[], halfW = 55): Track` with `pts, normals, curv, oc` (out-in-out offset: apex −side·AMP·g(ds,28), exit +side·AMP·0.8·g(ds−85,35), AMP = halfW−12, then smoothed) and `kerbs: [from,to,offset][]` (apex ±30 m inside; exit +50…+120 m outside)

- [ ] **Step 1: Tests:**
  - `posAt` smoothness: for a synthetic lap with uneven timestamps, implied speed change between consecutive 1/60 s frames averages < 5 km/h (prototype measured ~2.8 vs ~57 raw).
  - `gapAt`: lap b identical to a but 0.2 s slower uniformly → at mid-lap `lead === 'a'` and `gap ≈ 0.2` (±0.02).
  - `tAtDist` inverse of `sampleAt(…,'d',…)` within 1 ms.
  - `buildTrack`: for a right-hand corner, the apex kerb offset sign equals the inside (`side`) and the exit kerb the opposite; `oc` at the apex index is negative × side with |oc| ≤ AMP.
- [ ] **Step 2:** FAIL → implement → PASS (`npm test`).
- [ ] **Step 3:** Commit: `feat(replay): pure replay math and track geometry with tests`.

### Task 11: Replay page

**Files:**
- Create: `web/app/[year]/[round]/[session]/replay/page.tsx` (server shell), `web/components/replay/Replay.tsx` (client), `web/components/replay/Hud.tsx`, `web/components/replay/MiniMap.tsx`, `web/components/replay/Traces.tsx`, `web/components/replay/draw.ts` (canvas drawing: track, kerbs, turn labels, cars, trails)
- Modify: `web/package.json` (add `gsap`)

**Interfaces:**
- Consumes: Task 10 functions; `Summary.drivers` (only `fastest: true` drivers are pickable); fetch `/data/<year>/<round>/<session>/tel/<CODE>.json`.
- Behaviour (spec *Replay* section, prototype v7 as reference):
  - Query params `?a=VER&b=NOR`; defaults: P1 and P2 of the session; invalid codes fall back to defaults; pickers update the URL with `history.replaceState`.
  - Chase camera locked to the midpoint (no positional easing), heading eased `1−e^(−5dt)`, zoom eased `1−e^(−0.8dt)`, zoom = clamp(H/(sep·2.4+380), H/2600, H/520).
  - Cars 1.7× scale; 6 s fading trails; "Full lines" toggle; boxed turn labels (bold italic 15 px, red edge) on the outside of corners; kerbs from `buildTrack`.
  - HUD: gap panel (A vs B, lap times + lap numbers, lap clock, big condensed bold-italic gap in leader colour, "VER ahead"), minimap with 25 mini-sector colours, driver cards (speed, gear, throttle and brake bars).
  - Traces: speed (both) + delta, corner ticks, cursor; click to seek.
  - Controls: play/pause button and Space, rates 0.25/0.5/1/2, scrubber; all buttons labelled; visible focus.
  - **The one GSAP moment:** on first play, five red lights fill then go out (≈1.2 s) before the cars start; skipped when `prefers-reduced-motion`.
  - < 900 px wide: canvas full width, HUD panels stack below.
  - Telemetry fetch error → message in the canvas area: `Telemetry for {CODE} isn't available for this session.` with the picker still usable.
- [ ] **Step 1:** Implement the page and components.
- [ ] **Step 2:** `npm run typecheck && npm run build`.
- [ ] **Step 3:** Serve `out/`; with Playwright open `/2025/24-abu-dhabi/q/replay/?a=VER&b=NOR`, scrub to ~37% (T6 hairpin) and ~8%; screenshot; verify kerbs at apex/exit, turn labels readable, trails visible, the car drawn ahead matches the "ahead" readout at gaps < 0.1 s (lap-start alignment fixed), delta trace has no spike at T6. Repeat at 390 px width.
- [ ] **Step 4:** In the browser, run the frame-smoothness probe from the prototype session (average speed jump per frame < 5 km/h for both cars).
- [ ] **Step 5:** Commit: `feat(web): lap replay with chase camera, HUD, traces, lights-out start`.

### Task 12: Metadata, OG image, cleanup

**Files:**
- Create: `web/app/opengraph-image.png` (one static 1200×630 image: tarmac background, RACEOS tag, a circuit outline line drawing; made once, committed), `web/app/not-found.tsx`
- Modify: every page's `generateMetadata` (title pattern `"{Event} {Session label} – RaceOS"`, description = the session's story sentence); `web/app/layout.tsx` `metadataBase` = `https://<project>.vercel.app` (confirm name in Task 13)
- Delete: `frontend/` (old CRA app)
- Modify: `README.md` (new architecture, ingest/export/build/deploy commands, F1TV login note), `.gitignore` (`web/out/`, `.vercel/`)

- [ ] **Step 1:** Implement; build; check `out/2025/24-abu-dhabi/race/index.html` contains `og:title`, `og:description` with the story, `og:image`.
- [ ] **Step 2:** `pytest && ruff check . && cd web && npm run typecheck && npm test && npm run build`. Expected: all green.
- [ ] **Step 3:** Commit: `chore: metadata and OG image, remove old CRA frontend, update README`.

### Task 13: Full ingestion, export and deploy

- [ ] **Step 1:** Give Kaivalya the season commands to run in his own terminal if background jobs risk being killed (`.venv\Scripts\python ingest_season.py 2025`, then `2026`); otherwise run them in the background yourself, one at a time. Both are resumable (already-ingested sessions are skipped). Watch for the auth-expired message (token lasts ~4 days) and ask him to log in again if it appears.
- [ ] **Step 2:** `python export.py --out web/public/data`; `cd web && npm run build`. Expected: success; report page count and `out/` size.
- [ ] **Step 3:** Ask Kaivalya to confirm the Vercel project name and that he's logged in to the Vercel CLI (`vercel login` himself). Then `vercel build` and `vercel deploy --prebuilt` (preview). Share the preview URL.
- [ ] **Step 4:** Only after Kaivalya approves the preview: `vercel deploy --prebuilt --prod`.
- [ ] **Step 5:** Smoke-check the production URL with Playwright: home, one race overview, one replay (plays, no console errors).
