# Strategy lab (what-if tab + honest write-up) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put the 20-car simulator on the site as a per-race "What-if" tab, and a `/strategy/` page that reports the plan-choice back-test result honestly.

**Architecture:** `app/strategy/whatif.py` replays each covered race with every car on its real plan, then swaps one car at a time onto up to 7 plans and records mean finishing place and points; its CLI writes `data/strategy/whatif.json`. `app/strategy/run.py` turns that (and `field_results.json`) into site JSON during `python export.py`. Next.js reads it at build time; everything is precomputed.

**Tech Stack:** Python (numpy, pandas), Postgres (CLI only), pytest, ruff; Next.js static export, vitest.

**Spec:** `docs/superpowers/specs/2026-12-09-raceos-strategy-whatif-design.md` (also read the simulator's design, `docs/superpowers/specs/2026-12-09-raceos-strategy-b-design.md`).

**Setup (before Task 1):** `git switch -c feat/strategy-whatif feat/strategy-b` (carry the untracked spec and plan files over and commit them as the first commit). Docker container `raceos-db` must be running for Task 2's real run only.

## Global Constraints

- **Commands:** `.venv/Scripts/python.exe -m pytest`, `.venv/Scripts/ruff.exe check .`, `npm --prefix web test`, `npm --prefix web run typecheck`, `npm --prefix web run lint`, `npm --prefix web run build`.
- **Web is not the Next.js you know:** read the relevant guide in `web/node_modules/next/dist/docs/` before writing page code (`web/AGENTS.md`).
- **Dependencies:** none new.
- **Seeds:** fixed. `S = 100` scenarios per plan, `seed = year * 100 + round`.
- **Covered races:** dry, no red flag (`lap_flags(...).red.any()` false), 2023-26, in `after` history and `grids`. Anything else gets no What-if tab.
- **Plans per driver:** `candidates(fit, 6)` plus the driver's real plan if absent: at most 7 rows. Real plan is always a row, marked `real`.
- **"About the same":** a place difference under `SAME = 0.5` places is shown as "about the same".
- **Retired drivers:** no plan rows; shown with the lap they retired on.
- **Site optional:** missing `data/strategy/whatif.json` or `field_results.json` means a warning, no files written, no tab/page/sidebar link, site still builds.
- **Copy:** plain English; it is a replay model, never "predicts the best strategy". Styling uses only existing classes and tokens in `web/app/globals.css`.
- **No merge, push or deploy without asking.**

## Review Focus

1. **A driver who retired** has no plan table and no crash anywhere (engine, export, tab). (Tasks 1, 3, 5.)
2. **A real plan outside the six alternatives** (odd 3-stopper) still appears, marked, and rows never exceed 7 or repeat. (Task 1.)
3. **A race with no what-if file** (wet, red flag, pre-2023, or files missing): no tab, no broken link from `/strategy/`. (Tasks 3, 5.)
4. **Missing `field_results.json`**: the page still renders replay accuracy, and omits the back-test section. (Tasks 3, 5.)
5. **Noise read as signal**: a one-place gap between plans is within the simulator's own error (0.98 places), so deltas under 0.5 say "about the same" and the page says what the numbers can and cannot support. (Tasks 4, 5.)

---

### Task 1: What-if engine

**Files:** Create `app/strategy/whatif.py`; test `tests/test_strategy_whatif.py` (reuse the `fit()` helper from `tests/test_strategy_plans.py` and the car/traffic helpers in `tests/test_strategy_choose.py`).

**Interfaces:**
- Consumes: `candidates(fit, k) -> list[Plan]`, `F1_POINTS`, `Plan` (`app/strategy/choose.py`); `Car`, `Traffic`, `plan_laps`, `run_field` (`app/strategy/field.py`); `Fit`.
- Produces:
  - `@dataclass(frozen=True) PlanResult(compounds: tuple[str, ...], stops: tuple[int, ...], place: float, points: float, real: bool)`
  - `alternatives(fit: Fit, car: Car, k: int = 6) -> list[Plan]`: `candidates(fit, k)` plus `(car.compounds, car.stops)` when not already present; no duplicates.
  - `what_if(fit: Fit, cars: list[Car], traffic: Traffic, sc: np.ndarray, vsc: np.ndarray, S: int = 100, k: int = 6, seed: int = 0) -> dict[str, list[PlanResult]]`: abbr to rows sorted by `place`; `[]` for a car with `retire` set. `sc`, `vsc` are `(1, N)` masks; each is repeated `S` times per plan.

- [ ] **Step 1: Failing tests**
  - `test_real_plan_present_once_and_capped`: a car whose real plan is not in `candidates(fit, 6)` gets exactly one `real=True` row, at most 7 rows, no duplicate `(compounds, stops)`; a car whose real plan is already a candidate gets no extra row.
  - `test_clearly_worse_real_plan_finishes_lower`: give a mid-grid car a real plan at least 10 s slower than the best candidate by `plan_time`; its best-by-`plan_time` row has a lower mean `place` than its `real` row.
  - `test_retired_car_has_no_rows`: a car with `retire=20` maps to `[]` while the others still have rows.
  - `test_same_seed_same_answer`.
- [ ] **Step 2:** Run `.venv/Scripts/python.exe -m pytest tests/test_strategy_whatif.py -q` → FAIL (module missing).
- [ ] **Step 3: Implement `alternatives` and `what_if`.** For each non-retired car `i`: one batch of `K*S` scenarios built as in `choose.fictitious_play` (every other car on its real plan via `plan_laps`, car `i` forced onto plan `k`; `run_field` with `retire` from the cars); place = mean of `race.finish[:, i]` per plan, points = mean of `F1_POINTS` padded with 0 (place > 10 scores 0).
- [ ] **Step 4:** Run the file → PASS; `ruff check app tests` clean.
- [ ] **Step 5: Commit** `feat(strategy): what-if engine`.

### Task 2: Per-race payload and CLI

**Files:** extend `app/strategy/whatif.py` (`build_race`, `main`); extend `tests/test_strategy_whatif.py` (reuse the synthetic race and fit setup in `tests/test_strategy_replay.py`).

**Interfaces:**
- Consumes: `replay_inputs`, `replay_mae`, `what_if`, `fit_pairs`, `race_pairs`, `build_history`, `load_laps`, `is_wet`, `lap_flags`, `history_rows`, `_grids` (all as `app/strategy/replay.py` main uses them).
- Produces:
  - `build_race(race_laps: pd.DataFrame, fit: Fit, grid: dict[str, int], traffic: Traffic, driver_ids: dict[str, str], S: int = 100, seed: int = 0) -> dict` with keys `laps`, `sc_laps`, `vsc_laps` (1-based lap lists), `replay` (`{sim, grid, alone, n}` from `replay_mae`) and `drivers`: one per car that has an id in `driver_ids`, each `{driver, abbr, grid, actual (last-lap position or None), retired_lap (int or None), sim_place (mean finishing place with everyone on real plans, float), plans: [{compounds, stops, place, points, real}]}` (`plans` empty when retired).
  - CLI `python -m app.strategy.whatif` writes `data/strategy/whatif.json` = `{trained_at, settings: {S, k}, races: [{race_id, year, round, circuit, **build_race(...)}]}`; prints one line per race and a total time. Setup mirrors `replay.main` (history fits from `build_history`, traffic fitted walk-forward from earlier races only, `driver_ids` from `history_rows` by `(race_id, abbr)`).

- [ ] **Step 1: Failing tests**
  - `test_build_race_shape`: every driver has the keys above; exactly one `real` plan row per non-retired driver; `plans == []` and `retired_lap` set for a retired driver; `sc_laps` equals the synthetic race's safety-car laps.
  - `test_driver_without_id_is_dropped`.
- [ ] **Step 2:** RED.
- [ ] **Step 3:** Implement `build_race` and `main`. `sim_place` comes from one extra baseline sim of the real plans (`simulate_race` with `S` scenarios).
- [ ] **Step 4:** GREEN; `ruff check app tests`.
- [ ] **Step 5: Real run:** `.venv/Scripts/python.exe -m app.strategy.whatif > .superpowers/sdd/2026-12-09-raceos-strategy-whatif/whatif.log 2>&1` (background; about 5-10 minutes, Docker must be up). Read the tail. Expected: about 80-100 races written, no crash. Spot-check one race: its real-plan `place` is close to the driver's `sim_place`.
- [ ] **Step 6: Commit** `feat(strategy): per-race what-if payload and CLI`.

### Task 3: Site export

**Files:** Create `app/strategy/run.py`; modify `app/history/export.py` (call `export_strategy(out, by_race)` right after `export_predictions(e, out, by_race)`); test `tests/test_strategy_run.py`.

**Interfaces:**
- Produces: `export_strategy(out: Path, by_race: dict, whatif: Path = Path("data/strategy/whatif.json"), field: Path = Path("data/strategy/field_results.json")) -> int` (races written). If `whatif` is missing: print one warning, write nothing, return 0.
- Writes:
  - `out/whatif/<year>/<slug>.json` = `{race: {year, slug, name}, laps, sc_laps, vsc_laps, replay, drivers}` (drivers as in Task 2). A `race_id` not in `by_race` is skipped.
  - `out/strategy.json` = `{races: [{year, round, slug, name, sim_error}], replay: {sim, grid, alone, n}, verdict}`; `replay` is the `n`-weighted mean over races; `sim_error` is that race's `replay.sim`; `verdict` is `null` when `field` is missing, else `{n, eta, sim: {top1, top3, logp}, phase_a, mh, top3_fixed, mode, hist_logp}` summed (counts) or averaged (log-probs) over `field`'s races.

- [ ] **Step 1: Failing tests:** `test_writes_pages_and_index`; `test_missing_whatif_warns_not_exits` (returns 0, no files); `test_verdict_summed_from_field_results` (two fake races, known counts); `test_missing_field_results_gives_null_verdict`; `test_unknown_race_id_skipped`.
- [ ] **Steps 2-4:** RED, implement (`_write` as in `app/predictor/run.py`; do not import from it, copy the 3 lines), GREEN, ruff.
- [ ] **Step 5:** Run `.venv/Scripts/python.exe export.py` → prints a strategy line; `web/data/history/strategy.json` and a sample `whatif/2024/<slug>.json` exist; the verdict in `strategy.json` reads sim top1 4 of 56, top3 20 of 56 (matches the back-test log).
- [ ] **Step 6: Commit** `feat(strategy): export what-if and back-test summary to site JSON`.

### Task 4: Web types, loaders and helpers

**Files:** Modify `web/lib/history.ts` (types `HWhatIf`, `HStrategyIndex`; `getWhatIf(year: number, slug: string): HWhatIf | null` and `getStrategyIndex(): HStrategyIndex | null`, both null when the file is missing, same style as `getPrediction`); create `web/lib/whatif.ts` and `web/lib/whatif.test.ts`.

**Interfaces (pure, no fs, safe in client components):**
- `SAME = 0.5`
- `planName(compounds: string[]): string` → `"Medium → Hard"`
- `stopsText(stops: number[]): string` → `"stop on lap 22"` / `"stops on laps 18, 37"`
- `compare(place: number, realPlace: number): { text: string; tone: "up" | "down" | "flat" }`: `|diff| < SAME` → `"about the same"`, `"flat"`; fewer places (lower number) → `"1.2 places better"`, `"up"`; more → `"1.2 places worse"`, `"down"`; one decimal, and `"1.0 place"` is singular.

- [ ] **Step 1: Failing vitest cases** for each helper, including exactly 0.5 (counts as a difference), singular "place", and a one-stop and two-stop `stopsText`.
- [ ] **Step 2:** `npm --prefix web test` → FAIL. **Step 3:** implement. **Step 4:** PASS; `npm --prefix web run typecheck` clean.
- [ ] **Step 5: Commit** `feat(web): what-if types, loaders and helpers`.

### Task 5: Web What-if tab, /strategy/ page, sidebar

**Files:** Create `web/components/WhatIfTab.tsx` and `web/app/strategy/page.tsx`; modify `web/components/RaceTabs.tsx` (prop `whatIf?: HWhatIf | null`, tab `{ id: "what-if", label: "What-if" }` after Prediction), `web/app/[year]/[round]/page.tsx` (load with `getWhatIf(y, round)`, pass it, and add its drivers to `namesFor`/`flagsFor`), `web/components/SideNav.tsx` (link `/strategy/`, `data-s="strategy"`, after Predictor, only when `getStrategyIndex()` is non-null).

**WhatIfTab** (client component): driver picker defaulting to the race winner (the driver with `actual === 1`, else the first); a table of the picked driver's plans: plan name and stop laps, expected finish (one decimal), points, and `compare(...)` against the `real` row; the `real` row is labelled "ran this". A retired driver shows "Retired on lap N, nothing to compare". A footer line: the race's replay error ("On this race the replay was off by X places per finisher on average") and one sentence that gaps under half a place are within the model's error. Compound chips use colours defined once in the component: SOFT `var(--kerb)`, MEDIUM `#e8c547`, HARD `var(--paint)`.

**/strategy/ page** (`data-section="strategy"`): hero ("Strategy lab"); `dl.facts` with the three replay errors (sim, one-car-alone, grid; places per finisher, `n` finishers); a "Can it pick the winning strategy? No." section stating, in plain words, the verdict table (simulator vs always Medium-Hard vs most common plan so far vs history-only, winner's exact plan and top-3 columns plus log-prob) and why (safety cars and team calls are not in the data; Medium-Hard wins about 4 races in 10); a "How the what-if works" section (replay, swap one car, noise caveat, link to `app/strategy` source); a table of covered races linking to `/<year>/<slug>/#what-if` with each race's `sim_error`. If `verdict` is null the verdict section is omitted.

- [ ] **Step 1:** Components and pages; `npm --prefix web run typecheck`, `npm --prefix web run lint` clean.
- [ ] **Step 2:** `npm --prefix web run build` → success. A covered race page has the tab; a wet or older race has none.
- [ ] **Step 3: Browser check** (lean: one viewport screenshot each): a dry 2024 race What-if tab, one retired driver, an uncovered race with no tab, and `/strategy/`. Numbers equal `web/data/history/whatif/...json` and `strategy.json`; no console errors; layout fine at phone width on `/strategy/`.
- [ ] **Step 4: Commit** `feat(web): what-if tab, strategy lab page and sidebar link`.

### Task 6: Finish

- [ ] Full `pytest`, `ruff check .`, `npm --prefix web test`, typecheck, lint and build all green; list any failure by name, including ones not caused here.
- [ ] Whole-branch review (self-review if no subagents; say so), covering Review Focus 1-5. Fix Critical and Important findings test-first; ledger the rest.
- [ ] Update memory `strategy-predictor.md` and the ledger NEXT SESSION with the result and branch state.
- [ ] Ask Kaivalya before merge, push or deploy. Note for that question: `feat/strategy-whatif` is stacked on `feat/strategy-b` on `feat/strategy-a`, all unmerged, so a PR carries all three; also whether to keep the Phase A model code shipped but unused on the site.
