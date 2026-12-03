# RaceOS Project 2a: History Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every F1 season, race, driver, constructor and circuit since 1950 as pre-rendered pages on the existing RaceOS site, from F1DB.

**Architecture:** A loader puts a pinned F1DB PostgreSQL release into schema `f1db` of `raceos-db`. `export.py` gains a history step that writes build-only JSON to `web/data/history/` (read by Next at build time, **not** deployed — only the rendered pages ship). New Next routes `/[year]`, `/drivers`, `/constructors`, `/circuits` (+ detail pages); `/[year]/[round]` serves every race since 1950, keeping Project 1's session pages for 2025+.

**Tech Stack:** Python 3.12, SQLAlchemy + psycopg2, pandas, pytest, ruff · Next.js 16.4 static export, TypeScript, vitest · F1DB v2026.22.0 (CC BY 4.0).

**Spec:** `docs/superpowers/specs/2026-12-03-raceos-project2a-history-foundation-design.md` (parent: `docs/superpowers/specs/2026-12-02-raceos-rehaul-design.md`)

## Global Constraints

- Zero cost; static export; deploy stays `vercel deploy --prebuilt --archive=tgz` from Kaivalya's machine; production only after his approval.
- Project 1 tables, `web/public/data/` layout and Project 1 pages keep working unchanged (replay, laps, strategy).
- F1DB is the source of truth for results, standings, grid, qualifying, pit stops, practice and every career total, for every year including 2025–26. Project 1 data only for telemetry views and circuit outlines.
- Identity: races match by `(year, round)`; 2025+ drivers match by F1DB `driver.abbreviation` among that race's entrants. A 2025+ Project 1 race or driver with no F1DB match fails the export.
- Round slug: Project 1's slug when Project 1 has that `(year, round)` (e.g. `07-barcelona`), else `event_slug(round, grand_prix.full_name)` from `app/export/build.py` (e.g. `16-bahrain`).
- Entity slugs are F1DB ids (`ayrton-senna`, `mclaren`, `monza`).
- Footer credit, exact copy: `Historical data: F1DB (CC BY 4.0).` linking to https://github.com/f1db/f1db
- Visual language of Project 1: circuit palette, Archivo only, kerb-stripe tabs, no AI-slop tells. Wide tables scroll inside their own box at 390 px, never the page.
- No placeholder or "coming soon" pages for 2b sections (Records, Stats, Trends, Engines, Compare, Teammate path, Nations, On this day, lap times).
- Vercel Hobby limits (ledger, Task 5 of Project 1): 15,000 files per CLI deploy, 100 MB upload, 5,000 uploads/day.

## Review Focus

1. **A scheduled race with no results yet** (F1DB 2026 round 23 Abu Dhabi is in `race` with no `race_data`): its page says "Not run yet", it is absent from standings maths, and nothing crashes.
2. **Shared drives and double entries** (1950s `race_shared_car`, Indy 500 rounds 1950–60): computed wins/podiums/points equal F1DB's own `driver.total_*` columns for every driver.
3. **2026 rounds Project 1 never ingested** (14 Spain, 16 Bahrain): history page exists at the F1DB slug with no session links; neighbouring rounds keep Project 1 slugs.
4. **Abbreviation clashes across eras** (`SEN` = Ayrton and Bruno Senna): 2025+ mapping looks only at that race's entrants, so no cross-era mismatch.
5. **Phone width** on standings and race tables with 20+ columns of season results: table box scrolls, page does not.

---

## File Structure

| File | Responsibility |
|---|---|
| `app/history/__init__.py` | `F1DB_VERSION = "v2026.22.0"` |
| `app/history/f1db.py` | download + checksum + load release into schema `f1db` |
| `load_f1db.py` | CLI: `python load_f1db.py` |
| `app/history/build.py` | pure functions: slugs, mapping, payloads (no DB) |
| `app/history/export.py` | SQL reads → build.py → JSON files |
| `export.py` | calls `export_history(e, Path("web/data/history"))` after Project 1 export |
| `tests/test_history_build.py`, `tests/test_f1db.py` | pytest on small in-memory fixtures |
| `web/lib/history.ts` | types + build-time readers for `web/data/history` |
| `web/app/[year]/page.tsx` | season page |
| `web/app/[year]/[round]/page.tsx` | weekend hub for every year (modified) |
| `web/components/RaceTabs.tsx` | client tabs: Results · Qualifying · Grid · Pit stops · Practice |
| `web/components/SiteHeader.tsx`, `web/app/layout.tsx` | grouped nav, footer credit |
| `web/app/drivers/…`, `web/app/constructors/…`, `web/app/circuits/…` | index + detail pages |
| `web/components/charts/PointsProgression.tsx`, `FinishChart.tsx` | season points chart, career finishing positions |

JSON layout under `web/data/history/` (git-ignored, build-only):
`seasons.json` · `seasons/<year>.json` · `races/<year>/<slug>.json` · `drivers.json` · `drivers/<id>.json` · `constructors.json` · `constructors/<id>.json` · `circuits.json` · `circuits/<id>.json`

---

### Task 1: Load F1DB into Postgres

**Files:**
- Create: `app/history/__init__.py`, `app/history/f1db.py`, `load_f1db.py`, `tests/test_f1db.py`
- Modify: `.gitignore` (add `cache/f1db/`, `web/data/`)

**Interfaces:**
- Produces: `verify_sha256(path: Path, checksums_txt: str) -> None` (raises `ValueError` on mismatch or missing entry); `download_release(version: str, dest: Path) -> Path` (returns the `.sql` path; skips download when the zip is cached and verified); `load_into_schema(engine, sql_path: Path, schema: str = "f1db") -> None` (drop schema cascade, create, `SET search_path`, execute file, all in one transaction).

- [ ] **Step 1: Write failing tests** in `tests/test_f1db.py`:
  - `test_verify_sha256_accepts_matching_file` — tmp file `b"abc"`, checksums text `"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  f1db-sql-postgresql.zip\n"`, file named `f1db-sql-postgresql.zip` → no exception.
  - `test_verify_sha256_rejects_mismatch` — same file, checksum `"0"*64` → `pytest.raises(ValueError)`.
  - `test_verify_sha256_rejects_missing_entry` — checksums text without that file name → `ValueError`.
- [ ] **Step 2:** `.venv/Scripts/pytest tests/test_f1db.py -q` → 3 failed (import error).
- [ ] **Step 3: Implement** `app/history/f1db.py`. Download with `urllib.request` from `https://github.com/f1db/f1db/releases/download/{version}/f1db-sql-postgresql.zip` and `checksums_sha256.txt` into `cache/f1db/{version}/`; unzip `f1db-sql-postgresql.sql`. Load with a raw psycopg2 connection (`engine.raw_connection()`), one `cursor.execute(file_text)` after `SET search_path TO f1db` — the dump uses unqualified table names. `load_f1db.py` calls both with `F1DB_VERSION` and prints table counts for `race`, `driver`, `race_data`.
- [ ] **Step 4:** pytest → 3 passed; `.venv/Scripts/ruff check .` clean.
- [ ] **Step 5: Run it for real** (`raceos-db` must be up): `.venv/Scripts/python load_f1db.py` → prints `race 1172`, `driver 921`; re-running gives the same counts (idempotent).
- [ ] **Step 6: Coverage check** (spec "verify F1DB covers what this doc assumes"). Query and record in the ledger: first/last year with `PIT_STOP` rows; first/last year with `FREE_PRACTICE_1_RESULT`; count of `season_entrant_engine` rows with null `engine_manufacturer_id`; races with `year=2026` and no `RACE_RESULT` (expect round 23 only). If pit stops or practice start later than 1994 / 1950s-sparse, note it — pages show the tab only when rows exist, so no stop unless something is missing for 2025–26.
- [ ] **Step 7: Commit** `feat(history): load pinned F1DB release into schema f1db`

### Task 2: Slugs, identity mapping and race payloads

**Files:**
- Create: `app/history/build.py`, `tests/test_history_build.py`

**Interfaces:**
- Consumes: `event_slug(rnd: int, event_name: str) -> str` from `app/export/build.py`
- Produces:
  - `race_slug(year: int, rnd: int, gp_full_name: str, p1_slugs: dict[tuple[int, int], str]) -> str`
  - `map_p1_drivers(entrants: list[dict], p1_codes: list[str]) -> dict[str, str]` — `entrants` rows `{driver_id, abbreviation}`; returns code → F1DB driver id; raises `ValueError(f"unmatched {code}")`.
  - `race_payload(race: dict, rows: list[dict]) -> dict` — `rows` are `f1db.race_data` rows of one race. Returns `{"name","year","round","date","circuit":{id,name},"run": bool, "results":[...], "qualifying":[...], "grid":[...], "pit_stops":[...], "practice": {"fp1":[...],...}, "sprint": [...]}`; a list is `[]` when the race has no rows of that type; `run` is False when there are no `RACE_RESULT` rows.
  - Result row shape: `{"pos": int|None, "pos_text": str, "driver": id, "constructor": id, "engine": id, "laps": int|None, "time": str|None, "gap": str|None, "reason": str|None, "pts": float|None, "grid": int|None}`.

- [ ] **Step 1: Failing tests:**
  - `test_race_slug_prefers_project1_slug` — `race_slug(2026, 7, "Barcelona-Catalunya Grand Prix", {(2026, 7): "07-barcelona"}) == "07-barcelona"`.
  - `test_race_slug_from_f1db_name` — `race_slug(2026, 16, "Bahrain Grand Prix", {}) == "16-bahrain"`; `race_slug(2025, 21, "São Paulo Grand Prix", {}) == "21-sao-paulo"`.
  - `test_map_p1_drivers_uses_race_entrants_only` — entrants `[{"driver_id":"bruno-senna","abbreviation":"SEN"}]`, codes `["SEN"]` → `{"SEN":"bruno-senna"}` (no global lookup can return Ayrton).
  - `test_map_p1_drivers_raises_on_unmatched` — codes `["XYZ"]` → `ValueError`.
  - `test_race_payload_not_run` — race with zero rows → `run is False`, all lists empty.
  - `test_race_payload_splits_types` — fixture of 2 `RACE_RESULT`, 1 `QUALIFYING_RESULT`, 2 `PIT_STOP`, 1 `FREE_PRACTICE_2_RESULT` rows → lengths 2/1/2/1 under `results`/`qualifying`/`pit_stops`/`practice["fp2"]`, results ordered by `position_display_order`.
- [ ] **Step 2:** run → fail.
- [ ] **Step 3: Implement** in `app/history/build.py`. Type → key map: `RACE_RESULT→results, QUALIFYING_RESULT→qualifying, STARTING_GRID_POSITION→grid, PIT_STOP→pit_stops, SPRINT_RACE_RESULT→sprint, FREE_PRACTICE_n_RESULT→practice["fpn"]`; other types ignored.
- [ ] **Step 4:** pytest → pass; ruff clean.
- [ ] **Step 5: Commit** `feat(history): race slugs, 2025+ driver mapping, race payloads`

### Task 3: Season, driver, constructor and circuit payloads

**Files:**
- Modify: `app/history/build.py`, `tests/test_history_build.py`

**Interfaces:**
- Produces:
  - `season_payload(year: int, races: list[dict], driver_standing_rows: list[dict], constructor_standing_rows: list[dict], race_driver_standing_rows: list[dict]) -> dict` → `{"year", "calendar":[{round, slug, name, date, circuit, winner|None, run}], "drivers":[{pos, driver, pts, by_round: [cum_pts|None per round]}], "constructors":[{pos, constructor, pts}]}`. Uses F1DB's `season_driver_standing`, `season_constructor_standing` and `race_driver_standing` tables as given; does not recompute points.
  - `career_totals(rows: list[dict]) -> dict` → `{"entries","starts","wins","podiums","poles","fastest_laps","points"}` from one driver's (or constructor's) `RACE_RESULT` + `FASTEST_LAP` rows.
  - `driver_payload(driver: dict, seasons: list[dict], totals: dict, results: list[dict]) -> dict` → `{"id","name","full_name","nationality","born","died","totals","titles","seasons":[{year, teams:[constructor ids], pos, pts}],"results":[{year, round, slug, pos, pos_text}]}`.
  - `constructor_payload(constructor: dict, seasons: list[dict], totals: dict) -> dict` → seasons carry `engine` (manufacturer id) and `pos`, `pts`.
  - `circuit_payload(circuit: dict, races: list[dict], outline_from: dict|None) -> dict` → `{"id","name","place","country","length","turns","type","races":[{year, round, slug, winner}], "outline": {year, slug, session}|None}`.
- [ ] **Step 1: Failing tests:**
  - `test_career_totals_counts_shared_drive_once` — two `RACE_RESULT` rows same race, same driver (shared car, pos 1 and pos 5) → `wins == 1`, `entries == 1`.
  - `test_career_totals_podiums_and_points` — positions 1, 3, 4, None (DNF) with points 25, 15, 12, 0 → `wins 1`, `podiums 2`, `points 52`, `starts 4`.
  - `test_season_payload_unrun_race_has_no_winner` — 2 races, second with no results → calendar[1] `winner is None and run is False`; standings `by_round[1] is None`.
  - `test_circuit_payload_outline_only_when_given` — `outline_from=None` → `"outline": None`.
- [ ] **Step 2:** run → fail.
- [ ] **Step 3: Implement.** Shared drive rule: a driver's result in a race is their best-placed row; points summed across rows (F1DB splits shared points). Entries = distinct races with any `RACE_RESULT` row; starts = distinct races where some row has `position_text` not in `{"DNS","DNQ","DNPQ","EX"}`. Task 4's consistency test against F1DB's own totals is the judge; adjust the rule there, not by guessing.
- [ ] **Step 4:** pytest → pass; ruff clean.
- [ ] **Step 5: Commit** `feat(history): season, career, constructor and circuit payloads`

### Task 4: Export wiring and consistency check against F1DB

**Files:**
- Create: `app/history/export.py`
- Modify: `export.py` (call at end of `main`), `README.md` (history steps: `load_f1db.py`, then `export.py`)

**Interfaces:**
- Consumes: Task 2–3 functions; Project 1 `sessions` table (for `p1_slugs`, outline source) and `results` table (for 2025+ codes).
- Produces: `export_history(e, out: Path, p1_slugs: dict[tuple[int,int], str]) -> dict[str, int]` (counts written per kind). Writes the JSON layout in File Structure. `export.py main()` builds `p1_slugs` from the `seasons` dict it already makes, wipes `web/data/history`, calls `export_history`.

- [ ] **Step 1: Implement** with plain SQL against `f1db.*` (`race`, `race_data`, `grand_prix`, `circuit`, `driver`, `constructor`, `season_*_standing`, `race_driver_standing`, `season_entrant_engine`, `season_entrant_driver`, `country`). For each 2025+ race in `p1_slugs`, call `map_p1_drivers` with that race's entrants and the Project 1 result codes (fails loudly). `drivers.json` rows: `{id, name, nat, from, to, starts, wins, titles}`; `constructors.json` and `circuits.json` likewise minimal.
- [ ] **Step 2: Consistency test on the real DB** — add `tests/test_history_db.py` marked `@pytest.mark.skipif(not DB reachable)`: for every driver, `career_totals(...)["wins"] == driver.total_race_wins` and `podiums == total_podiums`; for every constructor, wins match `constructor.total_race_wins`. Run `.venv/Scripts/pytest tests/test_history_db.py -q` → pass. Fix Task 3 rules until it does; record any F1DB definition you had to adopt in the ledger.
- [ ] **Step 3: Run** `.venv/Scripts/python export.py --out web/public/data` → Project 1 output unchanged (same file count as before ± 0: 4,926) and history counts print: `races 1172`, `drivers 921`, seasons `1950–2026`.
- [ ] **Step 4:** full `.venv/Scripts/pytest -q` and ruff clean.
- [ ] **Step 5: Commit** `feat(history): export F1DB history to build-only JSON`

### Task 5: Web data layer, season page and navigation

**Files:**
- Create: `web/lib/history.ts`, `web/lib/history.test.ts`, `web/app/[year]/page.tsx`, `web/components/charts/PointsProgression.tsx`
- Modify: `web/components/SiteHeader.tsx`, `web/app/layout.tsx` (footer), `web/app/page.tsx` (season links → `/[year]/`)

**Interfaces:**
- Produces (`web/lib/history.ts`): types `HSeasonIndex`, `HSeason`, `HRace`, `HDriver`, `HDriverRow`, `HConstructor`, `HCircuit` mirroring Task 2–3 payloads; readers `getSeasons()`, `getSeason(year)`, `getRace(year, slug)`, `getDriver(id)`, `getDrivers()`, `getConstructor(id)`, `getConstructors()`, `getCircuit(id)`, `getCircuits()` reading `process.cwd()/data/history`; `seasonParams()`, `historyRoundParams()`; helper `standingsTable(season: HSeason): {driver, cells: (number|null)[]}[]` (points per round, not cumulative).
- [ ] **Step 1: Failing vitest** `history.test.ts`: `standingsTable` on a 3-round fixture with by_round `[25, 43, null]` → cells `[25, 18, null]`.
- [ ] **Step 2:** `cd web && npm test` → fails; implement; passes.
- [ ] **Step 3: Season page** `/[year]`: hero (year, champion, constructors' champion), calendar table (round, date, GP link to `/[year]/[slug]/`, circuit link, winner link or "Not run yet"), driver standings with per-round cells (scrolls inside box), constructor standings, `PointsProgression` (top 10 drivers, cumulative, same chart style as Project 1's BumpChart). `generateStaticParams = seasonParams`, `dynamicParams = false`; `pageMeta("{year} Formula 1 season – RaceOS", "{champion} won the {year} title …")`.
- [ ] **Step 4: Nav + footer:** header nav becomes `Seasons · Races · Drivers · Constructors · Circuits` (Seasons → latest season page; Races → home). Drop the per-year links from the header. Footer appends the exact credit from Global Constraints.
- [ ] **Step 5: Check:** `npm run typecheck`, `npm run build`; open `/1988/` and `/2026/` in the browser at 1440 and 390 px (one screenshot each width); 2026 shows round 23 as "Not run yet".
- [ ] **Step 6: Commit** `feat(web): season pages, grouped nav, F1DB credit`

### Task 6: Race pages for every year

**Files:**
- Create: `web/components/RaceTabs.tsx`
- Modify: `web/app/[year]/[round]/page.tsx`, `web/lib/data.ts` (`roundParams` = union of Project 1 rounds and `historyRoundParams()`)

**Interfaces:**
- Consumes: `getRace`, `historyRoundParams` (Task 5); Project 1 `getRound`, `getSummary`.
- Produces: `RaceTabs({race}: {race: HRace})` — client component; tabs shown only for non-empty lists, order Results · Sprint · Qualifying · Grid · Pit stops · Practice; selected tab mirrored in `location.hash` (`#qualifying`) so links can open a tab.
- [ ] **Step 1: Page logic:** if Project 1 has the round, keep its hero + Sessions list and add `RaceTabs` below; otherwise hero from F1DB (name, circuit link, date, winner line) + `RaceTabs`; `run === false` → "Not run yet" and no tabs. Driver/constructor names link to their pages. Metadata: `pageMeta("{GP} {year} – RaceOS", "{winner} won the {year} {GP} for {constructor}.")` for history-only rounds.
- [ ] **Step 2:** `npm run typecheck && npm run build` pass; `/2025/24-abu-dhabi/` still lists 5 sessions and replay works; `/1988/16-australian/` shows Prost winning; `/2026/16-bahrain/` exists; `/2026/23-abu-dhabi/` says "Not run yet".
- [ ] **Step 3: Commit** `feat(web): race archive pages for every season since 1950`

### Task 7: Size checkpoint (stop point)

- [ ] **Step 1:** Full build with drivers/constructors/circuits routes still absent: count `find web/out -type f | wc -l`, `du -sh web/out`, and `tar czf - web/out | wc -c`.
- [ ] **Step 2:** Estimate the final total by adding (drivers 921 + constructors + circuits + 3 index pages) × measured files-per-page.
- [ ] **Step 3: If the estimate exceeds 15,000 files or 100 MB compressed, STOP and report to Kaivalya** with numbers and two fallbacks: (a) delete per-page `__next.*.txt` prefetch files after build (Link falls back to full page loads; verify no console 404s), (b) one client-loaded shell for drivers/constructors with fewer than N starts. He decides. Otherwise record the numbers in the ledger and continue.

### Task 8: Drivers

**Files:**
- Create: `web/app/drivers/page.tsx`, `web/app/drivers/[id]/page.tsx`, `web/components/DriverFilter.tsx`, `web/components/charts/FinishChart.tsx`

**Interfaces:**
- Consumes: `getDrivers`, `getDriver` (Task 5).
- Produces: `DriverFilter({rows}: {rows: HDriverRow[]})` — client: text search on name (accent-insensitive), decade select (1950s…2020s by any season raced), nationality select; renders the filtered A–Z table.
- [ ] **Step 1: Failing vitest** for the filter's pure helper `matchDriver(row, {q, decade, nat})` in `web/lib/history.test.ts`: `q: "raikkonen"` matches `"Kimi Räikkönen"`; decade `1980` matches a row with `from 1978, to 1982`.
- [ ] **Step 2:** implement helper in `web/lib/history.ts`; vitest passes.
- [ ] **Step 3: Pages.** `/drivers`: all drivers via `DriverFilter`. `/drivers/[id]`: hero (name, nationality, born/died), totals cards (starts, wins, podiums, poles, fastest laps, points, titles), season table (year link, teams, position, points), `FinishChart` (finishing position per race, DNF marked), latest 2025+ races link to their replay. `pageMeta("{name} – F1 career – RaceOS", "{starts} starts, {wins} wins, {titles} titles.")`.
- [ ] **Step 4:** typecheck, build; check `/drivers/ayrton-senna/` totals = 161 starts / 41 wins (F1DB values; confirm against `f1db.driver`), search "raikkonen" finds him, 390 px.
- [ ] **Step 5: Commit** `feat(web): driver index with search and driver career pages`

### Task 9: Constructors and circuits

**Files:**
- Create: `web/app/constructors/page.tsx`, `web/app/constructors/[id]/page.tsx`, `web/app/circuits/page.tsx`, `web/app/circuits/[id]/page.tsx`

**Interfaces:**
- Consumes: Task 5 readers; `CircuitOutline` and `getSummary` from Project 1 for circuits with `outline` set.
- [ ] **Step 1: Constructors:** index (name, nationality, years, starts, wins, titles; sortable by column via client state or plain links); detail: totals, season table with engine column (manufacturer name), drivers per season.
- [ ] **Step 2: Circuits:** index (name, place, country, races held, last held); detail: facts (length, turns, type, direction), outline from the newest 2025+ Project 1 session at that circuit if any, table of every race held with winner.
- [ ] **Step 3:** typecheck, build; check `/constructors/ferrari/` engine column says Ferrari for 2025, `/circuits/monza/` lists 1950 onward and shows the outline, `/circuits/adelaide/` shows no outline and no empty frame.
- [ ] **Step 4: Commit** `feat(web): constructor and circuit pages`

### Task 10: Full checks, deploy, merge

- [ ] **Step 1:** `.venv/Scripts/pytest -q`, `.venv/Scripts/ruff check .`, `cd web && npm test && npm run typecheck && npm run build` — all pass; report page count, files, compressed size.
- [ ] **Step 2:** Browser pass at 1440 and 390 px on one page per new route, plus `/2025/24-abu-dhabi/race/replay/` (still plays). No console errors.
- [ ] **Step 3:** Package and deploy a preview per the memory recipe (`web/.vercel/output/static` + `config.json`), share the URL, wait for Kaivalya's approval, then `vercel promote`.
- [ ] **Step 4:** Push `rehaul/project2a`, open the PR into `main`; merge only when Kaivalya says so.
