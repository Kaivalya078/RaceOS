# Strategy predictor Phase A Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** For every dry 2023–26 race:
- before the race, the fastest legal tyre and pit plans with safety-car odds
- after the race, each driver's plan against the best one

It is trained and back-tested by a CLI, and shown in a race-page Strategy tab plus a `/strategy/` index.

**Architecture:**
- **Python package `app/strategy/`:**
  - `data.py`: loads laps, flags, stints, pit stops
  - `model.py`: per-weekend lap-time fit, pit loss, safety-car rates, prior shrinkage
  - `plans.py`: legal plans, green-race optimum, Monte Carlo over safety cars
  - `train.py`: CLI that prints everything and saves `data/strategy/results.json`
  - `run.py`: export into site JSON
- **Web:** Next.js reads the site JSON.

**Tech Stack:** Python (pandas, numpy, scipy, already installed), Postgres, Next.js static export, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-07-raceos-strategy-a-design.md`

## Global Constraints

- **Commands:** `.venv/Scripts/python.exe -m pytest`, `.venv/Scripts/ruff.exe check .`, `npm --prefix web run build`.
- **Dependencies:** none new.
- **Seeds:** fixed. Monte Carlo is 10,000 timelines, `seed=0`.
- **Dry compounds only:** SOFT, MEDIUM, HARD.
- **Legal plan:** 1–3 stops, at least 2 distinct compounds, every stint at least 5 laps.
- **Wet race:** more than 10% of the race's laps on INTERMEDIATE or WET.
- **Track status:** '4' anywhere in the string = SC. '6' or '7' = VSC. '5' = red flag.
- **Constants:** `PRIOR_LAPS = 40`, `SC_FACTOR = 0.5`, `VSC_FACTOR = 0.7`, `MIN_STINT = 5`.
- **Before-race inputs:** that weekend's practice, plus races at the same `circuit_id` dated before it. Never that race's laps.
- **Results file:** `data/strategy/results.json` (gitignored). The export only reads it.
- **Site:** copy in plain English. Styling uses only the existing tokens and classes in `web/app/globals.css`.

## Review Focus

1. **The first visit to a track has no prior years.** The before-race fit falls back to season-wide averages and the SC rate falls back to the global rate. No crash. (Task 2 test.)
2. **A compound never run in practice** (e.g. Hard untouched on Friday). Its parameters come from the prior alone, or the season-wide default. Plans using it still get scored. (Task 2 test.)
3. **A driver with a drive-through or penalty stop** (pit in/out without a compound change), or a stop under a red flag. A red-flag tyre change is not a stop, so they're excluded from the stop count. The driver gets a verdict or is listed without a delta, never a crash. (Task 1 test.)
4. **A race shortened by a red flag** (laps < scheduled). Use the winner's laps as N. A stint shorter than 5 laps in what actually happened is fine for verdicts, since only the candidate plans need to be legal. (Task 3 test.)
5. **A lapped driver or a DNF.** Excluded from the back-test and shown without "+X s". (Task 4 test.)

---

### Task 1: Lap data, flags, stints, stops

**Files:** Create `app/strategy/__init__.py` and `app/strategy/data.py`; test `tests/test_strategy_data.py`.

**Interfaces (produces):**
- `load_laps(e, session_types: tuple[str, ...]) -> pd.DataFrame`
  - Columns: `year, round, session_type, abbr, lap_number, lap_time, compound, tyre_age, stint_number, is_valid, pit_in_time, pit_out_time, track_status`, for 2022+.
- `lap_flags(status: pd.Series) -> pd.DataFrame` with bool columns `sc, vsc, red`.
- `is_wet(race_laps) -> bool`.
- `race_length(race_laps) -> int`: the max `lap_number` of any driver.
- `stints(race_laps) -> pd.DataFrame`
  - One row per (abbr, stint): `abbr, stint, compound, start_lap, end_lap`.
  - Consecutive stints on the same compound with no pit in between (a red-flag change) are merged.
- `stops(race_laps) -> pd.DataFrame`
  - One row per real stop (a pit-in lap followed by a pit-out on the next lap): `abbr, lap, loss_s, neutral`.
  - `neutral` is `"sc" | "vsc" | None`.
  - `loss_s` = in-lap + out-lap − 2 × the driver's median green lap in that race.

- [ ] **Step 1: Failing tests**
  - `test_lap_flags_parse_combined_codes`: '1' → none; '41' → sc; '671' → vsc; '124' → sc; '5' → red.
  - `test_is_wet_threshold`: 9% INTERMEDIATE → False; 11% → True.
  - `test_stints_merge_red_flag_same_compound` (Review Focus 3): M stint 1 laps 1–10, then M stint 2 laps 11–20 with no pit_in, then H → stints = [M 1–20, H 21–…].
  - `test_stops_loss_and_neutral`: green laps 90 s; in-lap 105, out-lap 107 → `loss_s == 32`. A stop on an SC lap → `neutral == "sc"`.
- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_strategy_data.py -q` → FAIL (import).
- [ ] **Step 3: Implement `data.py`.** `load_laps` follows the SQL pattern of `app/predictor/data.py:load_laps`.
- [ ] **Step 4: Run** → PASS. ruff clean.
- [ ] **Step 5: Commit** `feat(strategy): lap flags, stints, stops`.

### Task 2: Race-time model and priors

**Files:** Create `app/strategy/model.py`; test `tests/test_strategy_model.py`.

**Interfaces:**
- Consumes: Task 1 frames.
- Produces:
  - `@dataclass Tyre: offset: float; deg: float; cliff_age: float; cliff_k: float; laps: int`
  - `@dataclass Fit: base: float; fuel: float; tyres: dict[str, Tyre]; pit_loss: float; p_sc: float; p_vsc: float; N: int`
  - `lap_time(fit, compound, age, lap) -> float`: `base + fuel*(N-lap) + offset + deg*age + cliff_k*max(0, age-cliff_age)**2`. MEDIUM has offset 0 by definition.
  - `fit_laps(laps, N) -> Fit`: least squares on green, valid laps that are not in or out laps and not lap 1, with per-driver intercepts removed (subtract each driver's median). `cliff_age` comes from a grid over 10..50 per compound, picking the best SSE. `pit_loss`, `p_sc` and `p_vsc` are left NaN, for callers to set.
  - `sc_rates(race_laps_list) -> tuple[float, float]`: new SC (VSC) starts per race lap.
  - `shrink(prior: Fit | None, weekend: Fit | None, default: Fit) -> Fit`: blends each compound by `w = laps / (laps + PRIOR_LAPS)`. A missing side falls back to the other, then to `default`.
  - `DEFAULT`: a `Fit` with season-wide averages computed in Task 4 and passed in. Tests use a hand-made one.

- [ ] **Step 1: Failing tests**
  - `test_fit_recovers_synthetic_params`: generate laps from known `fuel=0.05`, `deg_S=0.10`, `deg_H=0.03`, `offset_S=-0.6`, `offset_H=0.5`, `cliff_S` at 18 with `k=0.05`, plus noise σ=0.1 → recovered within 20%.
  - `test_shrink_weights_by_laps` (Review Focus 2): weekend H has 0 laps → H equals the prior's H. Weekend S has 40 laps → halfway between.
  - `test_shrink_no_prior_uses_weekend_then_default` (Review Focus 1).
  - `test_sc_rates_counts_starts_not_laps`: one SC lasting 5 laps in a 50-lap race → `p_sc == 1/50`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS, ruff clean.
- [ ] **Step 5: Commit** `feat(strategy): lap-time model, SC rates, prior shrinkage`.

### Task 3: Plans and safety-car Monte Carlo

**Files:** Create `app/strategy/plans.py`; test `tests/test_strategy_plans.py`.

**Interfaces:**
- Consumes: `Fit` and `lap_time` (Task 2).
- Produces:
  - `families(N) -> list[tuple[str, ...]]`: compound sequences for 1–3 stops with at least 2 distinct compounds. Repeats are allowed, e.g. M-H-M.
  - `green_costs(fit, fam) -> tuple[np.ndarray, np.ndarray]`
    - Returns `(stop_laps, cost)` for every legal stop-lap combination: an (M, k) int array and an (M,) total race time including `k * pit_loss`.
    - Search a 2-lap grid, then refine ±2 around the best 20.
    - Keep combinations within 30 s of the family best (`ponytail:` prune cap).
  - `timelines(N, p_sc, p_vsc, n=10_000, seed=0) -> tuple[np.ndarray, np.ndarray]`: bool masks of neutralised laps (SC lasts 4 laps, VSC 2: constants).
  - `simulate(fit, N, n=10_000, seed=0) -> list[dict]`
    - Each family: `{stops, compounds, window, best_pct, delta_s}`.
    - For each timeline, a family's cost = `min over combos of (green cost − Σ saving for stops on neutralised laps)`, where saving = `pit_loss*(1-SC_FACTOR)` or `pit_loss*(1-VSC_FACTOR)`.
    - `best_pct` = share of timelines where the family is fastest. `delta_s` = median of (family − fastest).
    - `window`: per stop, the [min, max] stop lap over combos within 1 s of the family's green best.
    - Sorted by `best_pct`, then `delta_s`. Return the top 4.
  - `plan_time(fit, compounds, stop_laps, neutral_laps=frozenset()) -> float`: a specific plan's total time. Used for driver verdicts and the back-test.

- [ ] **Step 1: Failing tests**
  - `test_families_legal`: no family has a single compound; at most 3 stops; ("SOFT", "MEDIUM") is present.
  - `test_green_optimum_simple`: with zero wear on HARD and huge wear on SOFT → the best 1-stop is short SOFT then HARD, and the window contains the brute-force best.
  - `test_pruned_equals_full_search`: on N=30 with a synthetic fit, the minimum of `green_costs` equals a brute-force full enumeration for every family.
  - `test_best_pct_sums_to_100`.
  - `test_sc_favours_more_stops`: with `p_sc=0` the 1-stop wins; with a very high `p_sc`, the 2-stop's `best_pct` rises.
  - `test_short_race` (Review Focus 4): N=19 → every plan has stints of at least 5 laps, and no 3-stop family has combos (19 < 4×5).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS, ruff clean.
- [ ] **Step 5: Commit** `feat(strategy): legal plans, stop-window search, SC Monte Carlo`.

### Task 4: Training CLI with back-test

**Files:** Create `app/strategy/train.py`; modify `.gitignore` (`data/strategy/`); test `tests/test_strategy_train.py`.

**Interfaces:**
- Consumes: Tasks 1–3. Also `abbr_map` and `history_rows` from `app/predictor/data.py`, for F1DB driver ids and `circuit_id` per (year, round).
- Produces:
  - `before_fit(race_key, practice, history: dict) -> Fit`
    - Prior = `fit_laps` over earlier races at the same circuit.
    - Weekend = `fit_laps` over that weekend's practice long runs. Reuse `app/predictor/practice.py:_long_runs`, with N set to the race length.
    - Combined with `shrink(prior, weekend, DEFAULT)`. `pit_loss` and SC rates come from earlier races only.
  - `verdicts(race_laps, fit, N) -> list[dict]`
    - One per driver: `{driver, compounds, stop_laps, actual_s, best_s, lost_s}`.
    - `lost_s` is None for DNF or lapped drivers.
    - `best_s` = `plan_time` of the best green plan, with the race's real neutralised laps applied.
  - `main(argv=None)`: run as `python -m app.strategy.train`. It prints the spec's sections 1–6 in order and saves `results.json` with the schema below.

**`results.json` schema:**
```json
{"trained_at": "", "backtest": {"after": {"mae_s": 0, "mae_pct": 0, "n": 0},
 "before": {...}, "baseline": {...}}, "plan_check": {"winner": 0, "top3": 0, "n": 0},
 "races": [{"race_id": 0, "year": 0, "round": 0, "wet": false, "fit": {...}, "plans": [...], "drivers": [...]}],
 "next": {"race_id": 0, "year": 0, "round": 0, "plans": [...]} | null}
```

- [ ] **Step 1: Failing tests**
  - `test_before_fit_ignores_race_laps` (leakage): change every lap time of the target race → `before_fit` returns an identical `Fit`.
  - `test_verdicts_skip_lapped_and_dnf` (Review Focus 5): `lost_s is None` for both.
  - `test_verdicts_penalty_stop_not_a_compound_change` (Review Focus 3): a pit with the same compound in and out counts as a stop with no new stint, and the verdict still computes.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS. Full suite and ruff clean.
- [ ] **Step 5: Commit** `feat(strategy): training CLI with back-test and plan check`.
- [ ] **Step 6: Real run.** `.venv/Scripts/python.exe -m app.strategy.train` → all sections print in under about 10 minutes, and `results.json` exists. **Report the back-test to Kaivalya before Task 5.**

### Task 5: Site export

**Files:** Create `app/strategy/run.py`; modify `app/history/export.py` (call `export_strategy(out, by_race)` next to `export_predictions`); test `tests/test_strategy_run.py`.

**Interfaces:**
- Produces: `export_strategy(out: Path, by_race: dict, results: Path = Path("data/strategy/results.json")) -> int`. If the file is missing, print one warning and write nothing. The site treats Strategy as optional.
- Writes:
  - `strategy/<year>/<slug>.json` = `{race: RaceRef, wet, plans, drivers, backtest_mae_s}`
  - `strategy.json` = `{races: [RaceRef & {best: {stops, compounds}, winner_used: bool | null}], backtest, plan_check}`
- [ ] **Step 1: Failing tests**
  - `test_index_marks_winner_used_best_family`.
  - `test_missing_results_warns_not_exits`.
- [ ] **Steps 2–4:** RED, implement, GREEN; then run the export → it prints a `strategy: N races` line.
- [ ] **Step 5: Commit** `feat(strategy): export to site JSON`.

### Task 6: Web — Strategy tab, index page, sidebar

**Files:**
- Modify `web/lib/history.ts` (types `HStrategy` and `HStrategyIndex`, plus `getStrategy(year, slug)` and `getStrategyIndex()`, both returning null when missing).
- Create `web/components/StrategyTab.tsx`.
- Modify `web/components/RaceTabs.tsx` (a `strategy` prop and a "Strategy" tab) and `web/app/[year]/[round]/page.tsx` (load and pass it).
- Create `web/app/strategy/page.tsx`.
- Modify `web/components/SideNav.tsx` (add `<a href="/strategy/" data-s="strategy">Strategy</a>` after Predictor).

**Content:** as in the spec's Site section.
- Stint bars: a flex row with widths proportional to laps.
- Compound colours, defined once in `StrategyTab.tsx`: SOFT `var(--kerb)`, MEDIUM `#e8c547`, HARD `var(--paint)`.

- [ ] **Step 1:** Types and loaders; `npx tsc --noEmit -p web` → clean.
- [ ] **Step 2:** Components and pages; `npm --prefix web run build` → success.
- [ ] **Step 3:** Browser check (viewport screenshots): one dry race tab, one wet race message, and `/strategy/`. The numbers equal `results.json`.
- [ ] **Step 4: Commit** `feat(web): strategy tab and index`.

### Task 7: Finish

- [ ] Full pytest and ruff green. One fresh whole-branch review (Opus), then fix Critical and Important findings test-first.
- [ ] Update memory. Ask Kaivalya before merge and deploy.
