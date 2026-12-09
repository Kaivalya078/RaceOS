# RaceOS strategy predictor, Phase B — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Kaivalya's chosen method for this project is **native** (superpowers:executing-plans).

**Goal:** A 20-car lap-by-lap race simulator with traffic, a replay test of it against real races, and a fictitious-play search for each car's plan — judged on whether it beats the naive plan-check baselines.

**Architecture:** `field.py` simulates one race for many scenarios at once (numpy, vectorised over scenarios, loop over laps and ranks). `traffic.py` fits its traffic settings from real races. `replay.py` is the Stage 1 gate. `choose.py` generates candidate plans and runs fictitious play. `field_backtest.py` scores it. Everything reuses Phase A (`before_fit`, `lap_time`, `timelines`, `families`/`green_costs`, `stints`/`stops`).

**Tech Stack:** Python, numpy, pandas, pytest, ruff; run with `.venv/Scripts/python.exe`. DB for CLIs: start Docker Desktop and container `raceos-db` (port 5433).

**Spec:** `docs/superpowers/specs/2026-12-09-raceos-strategy-b-design.md`

**Deviation from spec (needs Kaivalya's OK):** the spec says the choice temperature η is tuned walk-forward. Doing that exactly costs 3× the run time, so: η is tuned on **2023 races only**, and the success bar is scored on **2024+ races** with the naive baselines recomputed on those same races. 2023 results are printed but marked "tuning".

## Global Constraints

- Zero cost; runs locally with numpy; full back-test about 30 minutes on this machine (reduce scenarios, candidates, or optimising cars if not).
- Python + pytest green + ruff clean.
- Reuse Phase A; no second copy of tyre, pit or safety-car logic.
- Before-race inputs only in the plan search (practice, qualifying/grid, earlier races). The one use of hindsight is the Stage 1 replay (real plans, real pace, real safety-car laps, real retirement laps).
- Never tune a setting on the race being scored.
- Dry races only; red-flag races are replayed in Stage 1 and skipped in Stage 2; no mechanical retirements in Stage 2.
- Nothing on the site; no export.
- Results file `data/strategy/field_results.json` (gitignored like Phase A's).
- Ledger: `.superpowers/sdd/2026-12-09-raceos-strategy-b/progress.md` (gitignored); record every ruling and every measured number there.

## Review Focus

- A driver with no practice laps and no qualifying time: pace falls back to the field median; no crash, no NaN clock.
- A compound nobody raced (absent from `fit.tyres`): never appears in a candidate plan.
- Two cars with identical pace and adjacent grid slots, or fewer than 20 cars: still a complete, deterministic result.
- A plan that runs past a compound's `life` limit or has a stint under `MIN_STINT`: never generated.
- A race with no safety car at all (`sc`/`vsc` all False) and one with a safety car on the stop lap: both work.

## File structure

- Create `app/strategy/field.py` — `Car`, `Traffic`, `Race`, `simulate_race`.
- Create `app/strategy/field_data.py` — `replay_inputs`, `weekend_pace`.
- Create `app/strategy/traffic.py` — `fit_traffic`.
- Create `app/strategy/replay.py` — `replay_mae`, CLI (Stage 1 gate).
- Create `app/strategy/choose.py` — `candidates`, `fictitious_play`.
- Create `app/strategy/field_backtest.py` — `score_race`, CLI (Stage 2).
- Tests: `tests/test_strategy_field.py`, `test_strategy_field_data.py`, `test_strategy_traffic.py`, `test_strategy_replay.py`, `test_strategy_choose.py`.
- Shared test helpers: `from tests.test_strategy_plans import fit` (a 50-lap `Fit`), `from tests.test_strategy_train import drive` (one car's laps from a plan).

---

### Task 1: The 20-car simulator

**Files:** Create `app/strategy/field.py`; test `tests/test_strategy_field.py`.

**Interfaces:**
- Consumes: `app.strategy.model.Fit`, `lap_time(fit, compound, age, lap)`; `app.strategy.plans.SC_FACTOR`, `VSC_FACTOR`.
- Produces:
  - `@dataclass(frozen=True) Car(abbr: str, grid: int, pace: float, compounds: tuple[str, ...], stops: tuple[int, ...], retire: int | None = None)` — `pace` is seconds per lap vs the field's typical car (positive = slower); `stops` are in-laps; `retire` is the last lap completed.
  - `@dataclass(frozen=True) Traffic(dirty_loss: float, pass_margin: float, pass_p: float, dirty_gap: float = 1.0, hold_gap: float = 0.5)`.
  - `@dataclass Race(finish: np.ndarray, clock: np.ndarray)` — `finish` (S, C) classified position 1..C per scenario (retired cars after all finishers, later retirement ahead); `clock` (S, N, C) each car's race clock after each lap.
  - `simulate_race(fit: Fit, cars: list[Car], traffic: Traffic, sc: np.ndarray, vsc: np.ndarray, rng: np.random.Generator, noise: float = 0.15) -> Race` — `sc`, `vsc` are (S, N) bool, as returned by `plans.timelines`.

- [ ] **Step 1: Write the failing tests** in `tests/test_strategy_field.py` (three cars, plan `("MEDIUM", "HARD")` stopping lap 25, `fit()` from the plans tests, `S=1`, all-False safety-car masks, `noise=0`):
  - `test_no_traffic_order_is_by_pace`: `Traffic(dirty_loss=0, pass_margin=0, pass_p=1)`, paces 0/0.3/0.6 on grid 3/2/1 → `finish[0]` is `[1, 2, 3]` in the order of the pace-0 car first.
  - `test_slow_leader_holds_up_fast_car`: pole car pace +1.0, fast car pace 0 on grid 2; `Traffic(dirty_loss=0.3, pass_margin=99, pass_p=0)` → the fast car finishes 2nd and its final clock is at least the leader's final clock minus `hold_gap`'s worth; with `pass_margin=0, pass_p=1` the fast car finishes 1st.
  - `test_stop_rejoins_behind_traffic`: car A leads by ~10 s and stops on lap 10 (pit loss 22 s), car B never stops → after lap 11, `clock[0, 10]` ranks B ahead of A.
  - `test_safety_car_bunches_field`: `sc` true on laps 10-13 with cars 8 s apart → after lap 13 every consecutive gap is at most `hold_gap + 1e-6`.
  - `test_retired_car_classified_last`: a leader with `retire=20` finishes last; the order of the rest is unchanged.

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_strategy_field.py -v` — expect FAIL (module missing).

- [ ] **Step 3: Implement `simulate_race`** in `app/strategy/field.py`. Per lap, vectorised over scenarios: clean time = `lap_time(fit, compound, age, lap) + car.pace + rng.normal(0, noise)`; add `fit.pit_loss` (× `SC_FACTOR`/`VSC_FACTOR` if the stop's in- or out-lap is neutralised) on a stop's in-lap; walk cars in current race order from the leader: a car within `dirty_gap` of the car ahead adds `dirty_loss`; if its new clock would beat the car ahead's, it passes only when the clean-time advantage exceeds `pass_margin` and a uniform draw is below `pass_p`, otherwise its clock is `max(own, ahead + hold_gap)`. Under a safety car every car's clock is `max(own, ahead + hold_gap)` and lap times are capped at the safety-car pace (use 1.4 × the car's clean time). Lap 1 starts each car at `grid × 0.2` s behind the pole car (constant `GRID_GAP`). Fuel in `lap_time` already follows `fit.N - lap`.

- [ ] **Step 4: Run the tests** — expect PASS; `.venv/Scripts/python.exe -m ruff check app/strategy tests` clean.

- [ ] **Step 5: Commit** `feat(strategy): 20-car lap simulator with dirty air, passing, stop rejoin, safety-car bunching`.

---

### Task 2: Race inputs (real plans for replay, pace for the sim)

**Files:** Create `app/strategy/field_data.py`; test `tests/test_strategy_field_data.py`.

**Interfaces:**
- Consumes: `Car` (Task 1); `data.stints`, `data.stops`, `data.green`, `race_length`; `train._neutral`; `model.lap_time`; `predictor.practice._long_runs`; `train.clean_runs`.
- Produces:
  - `replay_inputs(race_laps: pd.DataFrame, fit: Fit, grid: dict[str, int]) -> tuple[list[Car], np.ndarray, np.ndarray]` — cars with each driver's real compounds, stop laps, real pace (median green-lap residual against `fit`, minus the field median), `retire` set when the driver didn't finish; `sc` and `vsc` masks of shape (1, N) from the race's real flags. Drivers missing from `grid` get slots after the listed ones.
  - `weekend_pace(practice: pd.DataFrame, quali_ms: dict[str, float], fit: Fit, drivers: list[str]) -> dict[str, float]` — per driver, seconds per lap vs the field median: practice long-run residual against `fit` where the driver has `clean_runs` laps, else `QUALI_SHARE × (their qualifying gap to the median, seconds)`, else 0.0.

- [ ] **Step 1: Write the failing tests**: with `drive("A", (("MEDIUM", 1, 20), ("HARD", 2, 50)), 50)` and a 15-lap driver, `replay_inputs` gives `compounds == ("MEDIUM", "HARD")`, `stops == (20,)`, `retire is None` for the finisher and `retire == 15` for the other, and `sc.shape == (1, 50)`; `test_weekend_pace_fallbacks`: two drivers with practice runs 0.5 s apart come out 0.5 s apart (median-centred), a driver with only a qualifying time gets `QUALI_SHARE ×` their gap, a driver with neither gets 0.0.

- [ ] **Step 2: Run** — expect FAIL.

- [ ] **Step 3: Implement both functions.** `QUALI_SHARE`: measure it once — regress, over 2023-25 races, each driver's real race pace offset (`replay_inputs`) on their qualifying gap to the median (through the origin) — put the rounded value in the module with a one-line comment giving the number of driver-races used, and record it in the ledger.

- [ ] **Step 4: Run tests** — PASS; ruff clean. **Step 5: Commit** `feat(strategy): replay inputs and weekend driver pace`.

---

### Task 3: Fit the traffic settings

**Files:** Create `app/strategy/traffic.py`; test `tests/test_strategy_traffic.py`.

**Interfaces:**
- Consumes: `Traffic`, `simulate_race` (Task 1); `Fit`, `lap_time`; race laps with columns `abbr, lap_number, lap_time, position, compound, tyre_age, track_status, pit_in_time, pit_out_time`.
- Produces: `fit_traffic(races: list[tuple[pd.DataFrame, Fit]]) -> Traffic` — `dirty_gap` stays 1.0 and `hold_gap` 0.5 (constants); fits `dirty_loss`, `pass_margin`, `pass_p`.

- [ ] **Step 1: Write the failing round-trip test.** In the test file, a helper turns `simulate_race` output (clock, finish order per lap) into a laps frame (lap time = clock difference, position = rank by clock, one scenario). Simulate 30 races of 20 cars with spread paces and `Traffic(dirty_loss=0.4, pass_margin=0.3, pass_p=0.25)`, `noise=0.1`; `test_fit_traffic_recovers_settings`: recovered `dirty_loss` within 0.15, `pass_margin` within 0.2, `pass_p` within 0.1.

- [ ] **Step 2: Run** — FAIL.

- [ ] **Step 3: Implement `fit_traffic`.** Race clocks are cumulative lap times; the gap to the car ahead at the start of a green lap is the clock difference to the car one position up. `dirty_loss`: median lap-time residual (against `fit` plus the driver's median green residual) on green laps with gap < `dirty_gap` minus the same on clear laps. `pass_margin`/`pass_p`: over green laps where a car starts within `dirty_gap` behind another, relate the residual pace advantage to whether the two swapped positions by the next lap; `pass_margin` = the smallest advantage (0.1 s bins) where the swap rate exceeds 5%; `pass_p` = swap rate above it. If the estimator can't recover the planted values, change the estimator, not the tolerances.

- [ ] **Step 4: Run tests** — PASS; ruff. **Step 5: Commit** `feat(strategy): fit dirty-air and passing settings from race laps`.

---

### Task 4: Stage 1 replay gate

**Files:** Create `app/strategy/replay.py`; test `tests/test_strategy_replay.py`.

**Interfaces:**
- Consumes: `replay_inputs`, `fit_traffic`, `simulate_race`, `train.before_fit`/`build_history`/`load_laps` pattern from `train.main`, `race_time_errors`' approach for Phase A's one-car ordering.
- Produces: `replay_mae(race_laps: pd.DataFrame, fit: Fit, grid: dict[str, int], traffic: Traffic, S: int = 50, seed: int = 0) -> dict[str, float]` with keys `sim`, `grid`, `alone` — mean absolute finishing-position error over classified finishers for the simulator, for "everyone keeps their grid slot", and for Phase A's one-car-alone ordering (cars ordered by their plan's clear-air race time plus pace). CLI: `python -m app.strategy.replay [--baselines]`.

- [ ] **Step 1: Write the failing test** `test_replay_beats_grid_baseline_on_known_traffic`: build a synthetic race with `simulate_race` using known traffic and paces that differ from the grid order, convert to laps, run `replay_mae` → `sim < grid` and `sim < 1.0`.
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.** `fit` per race is the after-race fit from `build_history(...)["after"]` (hindsight is allowed in the replay); traffic is fitted walk-forward on races earlier than the replayed one (`fit_traffic` over their laps); the race's real (1, N) safety-car masks are tiled to S scenarios. The CLI loops every dry 2023+ race, prints per-race and mean errors for `sim`, `grid`, `alone`, and the line `GATE: PASS` only if `sim` beats both baselines, else `GATE: FAIL`. With `--baselines` it prints only the two baseline means, with no simulation.
- [ ] **Step 4: Run tests** — PASS; ruff.
- [ ] **Step 5: Fix the gate before running it.** Run `python -m app.strategy.replay --baselines`; write both numbers into the ledger, then record them in git with `git commit --allow-empty -m "chore(strategy): Stage 1 baselines grid=<x> alone=<y>"` (the ledger is gitignored, so the commit message is the durable copy).
- [ ] **Step 6: Run the gate** `python -m app.strategy.replay`. Record the output in the ledger. **If `GATE: FAIL`, stop here and report to Kaivalya; Tasks 5-7 don't start.**
- [ ] **Step 7: Commit** `feat(strategy): replay gate for the 20-car simulator`.

---

### Task 5: Candidate plans and fictitious play

**Files:** Create `app/strategy/choose.py`; test `tests/test_strategy_choose.py`.

**Interfaces:**
- Consumes: `Car`, `Traffic`, `simulate_race`; `plans.families`, `green_costs`; `timelines` output masks.
- Produces:
  - `Plan = tuple[tuple[str, ...], tuple[int, ...]]` (compounds, stop laps).
  - `candidates(fit: Fit, k: int = 15) -> list[Plan]` — families ranked by green-time delta, each at its best stop laps; the leading family also at its first stop moved −4 and +4 laps (legal only); at most `k`, all within `life` and `MIN_STINT`, only compounds in `fit.tyres`.
  - `F1_POINTS = (25, 18, 15, 12, 10, 8, 6, 4, 2, 1)`.
  - `fictitious_play(fit: Fit, cars: list[Car], traffic: Traffic, cands: list[Plan], sc: np.ndarray, vsc: np.ndarray, rng: np.random.Generator, rounds: int = 8, eta: float = 0.5, damp: float = 0.3, optimisers: int | None = None) -> np.ndarray` — (C, K) probabilities, rows sum to 1. Initial spread ∝ `exp(-delta_s / 5)` from green-time deltas. Each round: sample every car's plan per scenario from the spreads; for each optimising car and each candidate, simulate with that car forced to the candidate (others as sampled, common random numbers) and take its expected points; spread ← `(1-damp)·spread + damp·softmax(eta·points)`. `optimisers` limits optimising cars to the first N on the grid (others keep their initial spread); default all.

- [ ] **Step 1: Write the failing tests**: `test_candidates_legal_and_capped` (len ≤ 15; every plan's stints ≥ `MIN_STINT` and ≤ the compound's `life`; a fit missing `SOFT` yields no SOFT plan); `test_fictitious_play_rows_sum_to_one`; `test_fictitious_play_drops_dominated_plans` (a fit where SOFT wears 0.5 s/lap: total spread on plans containing SOFT is below 5% for every car).
- [ ] **Step 2: Run** — FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run tests** — PASS; ruff.
- [ ] **Step 5: Time one real race.** Run `fictitious_play` on one 2024 race with S=100, K=15, rounds=8 and note seconds in the ledger. If over 20 s, cut in this order: scenarios, rounds, `optimisers`, `k`, until the 81-race run would be about 30 minutes; record the settings used.
- [ ] **Step 6: Commit** `feat(strategy): candidate plans and fictitious-play plan choice`.

---

### Task 6: Stage 2 back-test and scoring

**Files:** Create `app/strategy/field_backtest.py`; test `tests/test_strategy_choose.py` (append).

**Interfaces:**
- Consumes: Tasks 1-5; `train.before_fit`; `predictor.data.history_rows` (grid, `qtime_ms`, `order`); Phase A baselines logic.
- Produces: `score_race(spread: np.ndarray, cands: list[Plan], real: list[tuple[str, ...]], winner: int) -> dict` with `top1` (winner's top-ranked candidate's compounds equal the winner's real compounds), `top3` (winner's real compounds among his top 3 distinct compound sequences), `logp` (mean log probability of every car's real compound sequence, summed over candidates with that sequence, floored at 1e-3). CLI `python -m app.strategy.field_backtest`: for each dry non-red-flag 2023+ race, `before_fit`, `weekend_pace`, `fit_traffic` on earlier races, `candidates`, `fictitious_play`, `score_race`; tunes `eta` over {0.2, 0.5, 1.0} on 2023 races only (printed as "tuning"); prints the results table for 2024+ races next to the naive baselines recomputed on those same races (always "MH", always top-3 "MH/MHH/MMH", the season-so-far most common plan, and the history-only log-probability); writes `data/strategy/field_results.json`.

- [ ] **Step 1: Write the failing test** `test_score_race`: a hand-made spread where the winner's top candidate is `(("MEDIUM","HARD"), (25,))` → `top1` true when the real plan is MH, false when it is SH; `top3` true when SH is second; `logp` ≈ `log(0.001)` when the real sequence is not among the candidates.
- [ ] **Step 2: Run** — FAIL. **Step 3: Implement `score_race` and the CLI.** **Step 4: Run tests** — PASS; ruff.
- [ ] **Step 5: Commit** `feat(strategy): Stage 2 back-test with naive baselines`.

---

### Task 7: Run, verdict, report

- [ ] **Step 1:** With Docker up, run `python -m app.strategy.field_backtest > .superpowers/sdd/2026-12-09-raceos-strategy-b/backtest.log`; copy the table and run time into the ledger.
- [ ] **Step 2: Verdict, in plain words, to Kaivalya before anything else:** did the winner's exact plan beat always-"MH" and did the top-3 beat the fixed top-3 on the 2024+ races, and the log-probability against history? Say plainly if it didn't. No site work either way; wait for his decision.
- [ ] **Step 3:** Update memory `strategy-predictor.md` and the ledger's NEXT SESSION line with the verdict and the branch state (`feat/strategy-b`, stacked on `feat/strategy-a`, nothing merged or deployed).
