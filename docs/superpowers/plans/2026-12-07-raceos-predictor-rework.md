# Predictor rework Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Friday and Saturday race calls, made by an XGBoost ranker plus a Plackett-Luce simulation, trained by a CLI that prints every step, shown on a track-record-first page.

**Architecture:**
- Pipeline: `practice.py` (practice inputs from `laps`) and `features.py` (history inputs) → `model.py` (ranker, metrics, walk-forward) → `sim.py` (scores to probabilities) → `train.py` (CLI that tunes, tests, reports and saves `data/predictor/results.json`).
- `run.py` (called by `export.py`) only converts `results.json` into the site JSON.
- Next.js pages read that JSON.

**Tech Stack:** Python 3 (pandas, numpy, xgboost, scipy, already installed; no new dependencies), Postgres via SQLAlchemy, Next.js (App Router, static export), pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-07-raceos-predictor-rework-design.md`

## Global Constraints

- **Commands:** run Python, pytest and ruff via `.venv/Scripts/python.exe` and `.venv/Scripts/ruff.exe` from the repo root.
- **Dependencies:** none new, in Python or in `web/`.
- **No leakage:** a race's own inputs come only from races dated before it, plus that weekend's practice (Friday) and qualifying (Saturday only).
- **Friday inputs** never include `grid`, `qpos` or `gap_pct`.
- **Seeds:** fixed everywhere (`random_state=0`; simulation seed 0). Two runs on the same data print the same numbers.
- **Test set:** walk-forward over 2025-26 races only. Tuning folds come from 2022-24 only.
- **Simulation:** 10,000 draws; P(win) summed over a race = 1, P(podium) = min(3, n), P(points) = min(10, n).
- **Results file:** `data/predictor/results.json` (gitignored). The site export reads it and never trains.
- **Runtime:** a full `train` run stays under about 15 minutes.
- **Site copy:** plain English, no ML jargon on the page. Show baselines next to every headline number.
- **Styling:** use the existing tokens in `web/app/globals.css` (`--tarmac --pit --rule --paint --gravel --kerb --gain --loss`) and existing classes (`rounds`, `panel`, `bars`, `bar`, `mut`, `on`, `up`, `down`).

## Review Focus

1. **A reserve driver ran FP1 in someone else's car.** The race driver gets no FP1 laps under their own code. Their practice inputs come only from the sessions they drove, or stay NaN. Never crash, never borrow the reserve's laps. (Task 1 test.)
2. **A lap abbreviation is missing from that season's F1DB map.** Skip that driver's practice rows and print one warning line. Every other driver still gets their inputs. (Task 5, `abbr_map` test.)
3. **A wet or red-flagged practice where nobody does a 5-lap stint.** `lr_pace_pct` and `lr_deg` are NaN for everyone. `fp_best_pct` still works. (Task 1 test.)
4. **A race with fewer than 10 starters.** P(points) is 1 for everyone and P(podium) sums to the field size or 3. (Task 3 test.)
5. **The next race has only FP1 ingested, and no qualifying.** Make a Friday call only, mark `calls: ["fri"]`, and show it as a forecast, not a result. (Task 6 test.)

---

### Task 1: Practice inputs

**Files:**
- Create: `app/predictor/practice.py`
- Test: `tests/test_predictor_practice.py`

**Interfaces:**
- Produces: `practice_features(laps: pd.DataFrame) -> pd.DataFrame`
  - Input columns: `year, round, session_type, abbr, lap_number, lap_time, tyre_age, stint_number, is_valid, pit_in_time, pit_out_time, track_status`.
  - Returns one row per `(year, round, abbr)` with `fp_best_pct, lr_pace_pct, lr_deg, fp_laps_pct`.
- Produces: `FUEL_S_PER_LAP = 0.06` and `MIN_STINT = 5`.
- Produces: `PRACTICE = ["fp_best_pct", "lr_pace_pct", "lr_deg", "fp_laps_pct"]`.

**Definitions (from the spec):**
- **Usable lap:** `is_valid`, no pit in or out time, `lap_time` not null, and `track_status` is `"1"` or null.
- **`fp_best_pct`:** for each session, 100 × (driver's best usable lap / session best − 1). Take the driver's minimum over the weekend's sessions.
- **Long run:** a run of at least `MIN_STINT` consecutive usable laps (consecutive `lap_number` within one `stint_number`).
- **Corrected lap:** `lap_time + FUEL_S_PER_LAP * lap_number`. Laps are treated as fuel-heavy early in the session, so later laps get penalised back up to a fair comparison.
- **Stint pace:** the median corrected lap. A driver's long-run pace is their best stint pace on the weekend. `lr_pace_pct` = 100 × (driver pace / best driver pace − 1).
- **`lr_deg`:** the median over the driver's long runs of the `np.polyfit(tyre_age, corrected, 1)` slope, minus the median of that value across drivers that weekend.
- **`fp_laps_pct`:** the driver's usable-and-unusable lap count across sessions, divided by the field maximum.

- [ ] **Step 1: Write the failing tests**
  - `test_fp_best_pct_relative_to_session_best`: two drivers in fp1, best laps 90.0 and 91.8 → `fp_best_pct` 0.0 and 2.0.
  - `test_long_run_needs_five_consecutive_usable_laps`: a 4-lap stint gives `lr_pace_pct` NaN. A 6-lap stint gives a finite value. An in-lap in the middle splits the run.
  - `test_lr_deg_relative_to_field`: driver A's slope is 0.10 s/lap and B's is 0.05 → A's `lr_deg` > 0 > B's, and the field median is centred at 0.
  - `test_wet_session_no_long_runs` (Review Focus 3): all stints have 3 laps → `lr_pace_pct` and `lr_deg` are NaN for every driver, and `fp_best_pct` is finite.
  - `test_reserve_driver_fp1_does_not_leak` (Review Focus 1): "BEA" in fp1 and "HAM" only in fp2 → HAM's row is built from fp2 only, and BEA has their own row.
  - `test_fp_laps_pct_max_is_one`.

- [ ] **Step 2: Run them to verify they fail**
  - Run: `.venv/Scripts/python.exe -m pytest tests/test_predictor_practice.py -v`
  - Expected: FAIL (ModuleNotFoundError).

- [ ] **Step 3: Implement `practice_features` in `app/predictor/practice.py`.** Use pandas `groupby` and numpy only.

- [ ] **Step 4: Run them to verify they pass.** Same command → PASS. Then run `.venv/Scripts/ruff.exe check app/predictor tests` → clean.

- [ ] **Step 5: Commit**
  ```bash
  git add app/predictor/practice.py tests/test_predictor_practice.py
  git commit -m "feat(predictor): practice pace inputs (one-lap, long-run, deg, mileage)"
  ```

### Task 2: Feature table (history + practice + era)

**Files:**
- Modify: `app/predictor/features.py` (whole file)
- Test: `tests/test_predictor_features.py` (update for new columns; keep existing tests passing)

**Interfaces:**
- Consumes: `PRACTICE` from Task 1.
- Produces:
  - `HISTORY = ["d_form5", "t_form5", "d_dnf20", "t_dnf20", "d_circuit", "field", "tm_gap5", "era", "is_new_era_season"]`
  - `QUALI = ["grid", "qpos", "gap_pct"]`
  - `FRI = HISTORY + PRACTICE` and `SAT = HISTORY + PRACTICE + QUALI`
  - `ERAS = [2009, 2014, 2017, 2022, 2026]`
- Produces: `build_features(rows: list[dict], practice: pd.DataFrame | None = None) -> pd.DataFrame`.
  - `rows` is the same shape as today, plus `abbr`.
  - `practice` is Task 1's output, merged on `(year, round, abbr)`. Missing values become NaN.
  - The output keeps `race_id, date, year, round, circuit_id, driver_id, constructor_id, order, classified`.
- `FEATURES` is removed. Its callers get updated in Tasks 4-6.

**Definitions:**
- **`tm_gap5`:** the mean of (driver order − teammate order) over the driver's last 5 races with a classified teammate (same `constructor_id`). History only.
- **`era`:** the index of the last `ERAS` entry ≤ year (0 before 2009).
- **`is_new_era_season`:** 1 when the year is in `ERAS`.

- [ ] **Step 1: Write the failing tests**
  - `test_friday_has_no_quali_inputs`: `set(FRI) & set(QUALI) == set()`.
  - `test_race_own_result_does_not_change_its_inputs` (leakage): build features, change the last race's `order` values, rebuild → that race's `FRI + SAT` columns are identical. Compare with `pd.testing.assert_frame_equal`.
  - `test_tm_gap5_from_previous_races_only`: across 3 races, the teammate finishes 2 places ahead each time → the driver's `tm_gap5` before race 3 is `2.0`. Race 1 is NaN.
  - `test_era_flags`: 2013 → era 1, flag 0. 2014 → era 2, flag 1. 2026 → era 5, flag 1.
  - `test_practice_merged_by_abbr`: one practice row for `("VER", 2025, 1)` lands on the right driver. Others are NaN.

- [ ] **Step 2: Run to verify they fail**
  - Run: `.venv/Scripts/python.exe -m pytest tests/test_predictor_features.py -v`
  - Expected: FAIL on the new tests.

- [ ] **Step 3: Implement the changes in `features.py`.** Extend the existing single chronological pass: add a teammate deque per driver and the era columns, then a final `merge` with practice.

- [ ] **Step 4: Run to verify they pass** → PASS. ruff clean.

- [ ] **Step 5: Commit**
  ```bash
  git add app/predictor/features.py tests/test_predictor_features.py
  git commit -m "feat(predictor): FRI/SAT feature sets, teammate gap, era flags, practice merge"
  ```

### Task 3: Plackett-Luce simulation

**Files:**
- Create: `app/predictor/sim.py`
- Test: `tests/test_predictor_sim.py`

**Interfaces:**
- Produces: `simulate(scores: np.ndarray, T: float, n: int = 10_000, seed: int = 0) -> dict[str, np.ndarray]`
  - Keys: `p_win`, `p_podium`, `p_points`, `exp_pos`. Each has one entry per driver, in input order. A higher score means a stronger driver.
- Produces: `win_prob(scores: np.ndarray, T: float) -> np.ndarray`, the exact softmax of `scores / T`. Used for tuning T, because it's fast.

**Method:** Gumbel trick. Sorting `scores / T + Gumbel noise` in descending order gives one Plackett-Luce draw. Do all `n` draws vectorised in one array (`rng.gumbel(size=(n, k))`, `argsort`), then count positions.

- [ ] **Step 1: Write the failing tests**
  - `test_probabilities_sum`: 20 random scores → `p_win.sum() ≈ 1`, `p_podium.sum() ≈ 3`, `p_points.sum() ≈ 10` (`abs` < 1e-9, because they are exact counts / n).
  - `test_small_field` (Review Focus 4): 6 drivers → `p_points` all 1.0, and `p_podium.sum() == 3`.
  - `test_matches_softmax`: `abs(simulate(s, 1.0)["p_win"] - win_prob(s, 1.0)).max() < 0.02`.
  - `test_temperature`: a larger T flattens → the favourite's `p_win` at T=5 is below its value at T=0.5.
  - `test_exp_pos_ordering`: strictly increasing scores → strictly decreasing `exp_pos`.
  - `test_deterministic`: two calls give identical arrays.

- [ ] **Step 2: Run to verify they fail.** `.venv/Scripts/python.exe -m pytest tests/test_predictor_sim.py -v` → FAIL.
- [ ] **Step 3: Implement `sim.py`.**
- [ ] **Step 4: Run to verify they pass** → PASS. ruff clean.
- [ ] **Step 5: Commit** `git add app/predictor/sim.py tests/test_predictor_sim.py && git commit -m "feat(predictor): Plackett-Luce race simulation"`

### Task 4: Ranker model, metrics, walk-forward

**Files:**
- Modify: `app/predictor/model.py` (rewrite)
- Test: `tests/test_predictor_model.py` (rewrite; keep the `synthetic()` helper idea, now parameterised by a feature list)

**Interfaces:**
- Consumes: `simulate` and `win_prob` (Task 3); `FRI` and `SAT` (Task 2).
- Produces:
  - `@dataclass Config: max_depth: int; learning_rate: float; n_estimators: int; objective: str; half_life: float; T: float = 1.0`
    - `half_life` is in seasons; `math.inf` means no recency weighting.
  - `fit(df: pd.DataFrame, feats: list[str], cfg: Config) -> xgb.XGBRanker`
    - Training rows have `order` not null. Sort by `date, race_id`.
    - `qid` is the race index. The label is `field + 1 - order`, as an int.
    - `sample_weight` is **per race (group)**: `0.5 ** ((max_year - year) / half_life)`.
    - Fixed params: `tree_method="hist"`, `random_state=0`, `n_jobs=4`.
  - `predict(m, df, feats, T) -> pd.DataFrame`. It adds:
    - `score` and `pred_pos` (1..n by `exp_pos`, ties broken by score)
    - `p_win`, `p_podium`, `p_points`, `exp_pos` from `simulate`, per race
    - `why`: a `list[str]` of up to 2 phrases
  - `reasons(m, df, feats) -> list[list[str]]`
    - Uses `pred_contribs=True` and takes the top 2 *positive* contributions.
    - Map each through `PHRASE: dict[str, str]`, which covers every name in `SAT`. E.g. `"qpos": "qualifying position"`, `"lr_pace_pct": "long-run pace in practice"`, `"fp_best_pct": "one-lap pace in practice"`, `"t_form5": "team form"`.
  - `race_metrics(pred: list[str], actual: list[str]) -> dict`: unchanged (`winner`, `podium`, `mae`, `rho`).
  - `prob_metrics(p_win: np.ndarray, won: np.ndarray) -> dict`: `logloss` (clip 1e-6) and `brier` (multi-class Brier over the field, i.e. `sum((p - won)²)`).
  - `calibration(p: np.ndarray, hit: np.ndarray, bins: int = 10) -> list[list]`: rows of `[lo, hi, n, mean_p, rate]`, empty bins skipped.
  - `baseline_order(race, by)`: unchanged, plus `by="fp_best_pct"` (fastest in practice) and `by="prev_order"` (previous-race order; NaN last).
  - `walk_forward(df, years, feats, cfg) -> list[dict]`: as today, `{race_id, date, trained_until, rows}`.
  - `tune_T(scores_by_race: list[np.ndarray], winners: list[int]) -> float`: minimises mean winner log-loss over `np.geomspace(0.1, 10, 41)` using `win_prob`.

- [ ] **Step 1: Write the failing tests**
  - `test_ranker_learns_grid_order`: synthetic data where finish = grid with SAT columns as noise and grid as signal. After training on races 0-34, every test race has `rho > 0.9`, `pred_pos` is a permutation of 1..n, and `p_win` sums to ≈ 1.
  - `test_recency_weight_per_group`: the weights passed have length equal to the number of training races; the newest race has weight 1.0, and with `half_life=1` a race one season older has 0.5. Assert via a small helper `group_weights(df, half_life) -> np.ndarray` exported from `model.py`.
  - `test_reasons_are_phrases`: every `why` entry is a value of `PHRASE`, with at most 2 per row.
  - `test_prob_metrics`: a perfect prediction gives logloss ≈ 0 and brier 0. A uniform prediction over 4 drivers gives logloss = ln 4.
  - `test_calibration_bins`: `p=[.05,.05,.95,.95]`, `hit=[0,0,1,1]` → two bins with rates 0 and 1.
  - `test_tune_T_prefers_sharp_when_scores_right`: scores always rank the winner first by a margin → the result is ≤ 1.
  - Keep `test_race_metrics_*` and the baseline tests from the current file, adapted.

- [ ] **Step 2: Run to verify they fail.** `.venv/Scripts/python.exe -m pytest tests/test_predictor_model.py -v` → FAIL.
- [ ] **Step 3: Implement `model.py`.**
- [ ] **Step 4: Run to verify they pass** → PASS. ruff clean.
- [ ] **Step 5: Commit** `git commit -am "feat(predictor): XGBRanker + simulation, probability metrics, calibration, reasons"`

### Task 5: Training CLI

**Files:**
- Create: `app/predictor/train.py`
- Create: `app/predictor/data.py` (moves the SQL loaders out of `run.py`: `history_rows`, `next_race_rows`, plus new `load_laps` and `abbr_map`)
- Modify: `.gitignore` (add `data/predictor/`)
- Test: `tests/test_predictor_train.py` (pure functions only; the DB run is checked by hand in Step 6)

**Interfaces:**
- Consumes: everything from Tasks 1-4.
- Produces (in `data.py`):
  - `history_rows(e)`: as today, plus `abbr` (join `f1db.driver.abbreviation`).
  - `load_laps(e, years=range(2022, 2100)) -> pd.DataFrame`: the Task 1 input columns, with `abbr = laps.driver_id` and `round = sessions.round_number`, for `session_type in ('fp1','fp2','fp3')`.
  - `abbr_map(rows) -> dict[tuple[int, str], str]`: `(year, abbr) → driver_id`. It's built from `history_rows`; an ambiguous abbreviation in a season is dropped with one warning line.
  - `next_race_rows(e) -> tuple[dict | None, list[dict], list[str]]`
    - The third value is `calls`: `["fri"]` when the next race has at least one FP session in `sessions` and no `q`; `["fri", "sat"]` when it has `q`; `[]` when it has neither.
    - On a Friday-only call, rows have `grid`/`qpos`/`qtime_ms` None, and the driver list comes from the latest F1DB race entries for that year.
- Produces (in `train.py`):
  - `main(argv=None)`, run as `python -m app.predictor.train [--quick]`. `--quick` reuses `best` params from an existing `results.json` and skips tuning.
  - `GRID`: `max_depth [3, 5]`, `learning_rate [0.05, 0.1]`, `n_estimators [200, 400]`, `objective ["rank:pairwise", "rank:ndcg"]`, `half_life [2, 4, inf]`. That's 48 configurations.
  - `FOLDS = [2022, 2023, 2024]`. Each fold trains on races before 1 Jan of that year and validates on that year.
  - The tuning score is mean validation `rho`. Ties are broken by winner log-loss, after tuning T on that fold's scores.
  - Tuning runs separately for `FRI` and `SAT`.
  - `run_report(...)` prints the sections listed in the spec, in order, using plain `print` and aligned f-strings.
  - Saves `data/predictor/results.json` (schema below) and `data/predictor/fri.json` and `sat.json` (`booster.save_model`).

**`results.json` schema** (Task 6 reads it):
```json
{"trained_at": "ISO", "best": {"fri": Config, "sat": Config},
 "summary": {"fri": {"model": M, "fastest": M, "prev": M}, "sat": {"model": M, "grid": M, "quali": M}},
 "prob": {"fri": {"logloss": 0, "brier": 0}, "sat": {...}},
 "calibration": {"fri": [[lo,hi,n,mean_p,rate]], "sat": [...]},
 "ablation": {"fri_no_practice": M, "sat_no_practice": M},
 "races": [{"race_id": 0, "year": 0, "round": 0, "date": "", "rows": [Row]}],
 "next": {"race_id": 0, "year": 0, "round": 0, "date": "", "calls": ["fri"], "rows": [Row]} | null}
```
- `M = {winner, podium, mae, rho}`, where `winner` is a % (0-100) as today.
- `Row = {driver, team, grid|null, qpos|null, actual|null, dnf: bool, fri: Call|null, sat: Call|null}`.
- `Call = {pos, p_win, p_podium, p_points, why}`, with probabilities rounded to 3 decimals.

- [ ] **Step 1: Write the failing tests**
  - `test_abbr_map_drops_ambiguous` (Review Focus 2): two drivers with "MSC" in 2012 → no `(2012, "MSC")` key, and the others are present.
  - `test_folds_never_see_validation_year`: a helper `fold_split(df, year)` returns a train set where `max(year) < year` and a validation set where `year == year`.
  - `test_results_rows_shape`: `race_rows(fri_pred, sat_pred) -> list[Row]` merges both calls by driver. `dnf = not classified`. `actual` is the display order.

- [ ] **Step 2: Run to verify they fail.** `.venv/Scripts/python.exe -m pytest tests/test_predictor_train.py -v` → FAIL.
- [ ] **Step 3: Implement `data.py` and `train.py`.** Move the SQL out of `run.py` unchanged where possible.
- [ ] **Step 4: Run the unit tests** → PASS. Run the whole suite: `.venv/Scripts/python.exe -m pytest -q` → all pass. ruff clean.
- [ ] **Step 5: Commit** `git add app/predictor tests/test_predictor_train.py .gitignore && git commit -m "feat(predictor): training CLI with tuning, walk-forward report, ablation, saved results"`
- [ ] **Step 6: Real run (needs Docker Postgres up).**
  - Run: `.venv/Scripts/python.exe -m app.predictor.train`. Expected: every spec section prints, the run takes under about 15 minutes, and `data/predictor/results.json` exists.
  - Paste the report summary to Kaivalya. If the Friday model doesn't beat `fastest`, or practice adds nothing in the ablation, **stop and report before Task 6**. That decides whether 2018-21 laps are worth back-filling.

### Task 6: Site export from saved results

**Files:**
- Modify: `app/predictor/run.py` (rewrite: no training, no SQL)
- Modify: `app/history/export.py:199` (call unchanged: `export_predictions(e, out, by_race)`; `e` is now unused but kept so the call site stays the same)
- Test: `tests/test_predictor_run.py`

**Interfaces:**
- Consumes: the `results.json` schema from Task 5.
- Produces:
  - `export_predictions(e, out: Path, by_race: dict, results: Path = Path("data/predictor/results.json")) -> int`
    - Raises `SystemExit("predictor: no results; run python -m app.predictor.train")` if the file is missing.
  - `site_json(results: dict, by_race: dict) -> tuple[dict, dict[tuple[int, str], dict]]`: returns `predictor.json` and the per-race files keyed `(year, slug)`.
- Site JSON:
  - `predictor.json = {years, summary, prob, calibration, sure: {fri: {n, hit}, sat: {n, hit}}, races: [RaceRef & {date, fri: {driver, p}|null, sat: {driver, p}|null, winner}], next: RaceRef & {calls} | null}`
  - `sure` counts the races where the top P(win) ≥ 0.6 and how many of those were hits.
  - `predictions/<year>/<slug>.json = {race: RaceRef, calls: [...], rows: Row[], metrics?: {fri: M, sat: M, grid: M, fastest: M}}`, with rows sorted by `sat.pos`, else `fri.pos`.

- [ ] **Step 1: Write the failing tests**
  - `test_site_json_counts_sure_calls`: 3 races, top P(win) 0.7 (hit), 0.65 (miss) and 0.4 → `sure.sat == {"n": 2, "hit": 1}`.
  - `test_next_friday_only` (Review Focus 5): `next.calls == ["fri"]` → `predictor["next"]["calls"] == ["fri"]`, rows have `sat` None, and there's no `metrics` key.
  - `test_missing_results_exits`: a temp path → `pytest.raises(SystemExit)`.

- [ ] **Step 2: Run** `.venv/Scripts/python.exe -m pytest tests/test_predictor_run.py -v` → FAIL.
- [ ] **Step 3: Implement it.**
- [ ] **Step 4: Run** → PASS. Then run the full export the usual way (`.venv/Scripts/python.exe export.py`) → it prints `predictor: N races` with no traceback. ruff clean.
- [ ] **Step 5: Commit** `git commit -am "feat(predictor): export reads saved results; Friday/Saturday site JSON"`

### Task 7: Predictor page (layout A)

**Files:**
- Modify: `web/lib/history.ts:106-117` (types `Metrics`, `HCall`, `HRow`, `HPrediction`, `HPredictor` matching Task 6)
- Modify: `web/app/predictor/page.tsx` (rewrite)
- Modify: `web/app/globals.css` (only the new classes `.tiles` and `.tile` if no existing class fits)

**Content, top to bottom:**
1. **Hero:** "Race predictor", with the lede: *"Two calls every race weekend: one after practice, one after qualifying. Each is made by a model that only knew the races before it. Here is every call it made, and how often it was right."*
2. **Three tiles:**
   - Saturday winner calls `X/N` with "pole won Y".
   - Friday winner calls `X/N` with "fastest in practice won Y".
   - "When it was 60%+ sure: right X of N".
3. **Next race panel** (if `next`): "Friday call / Saturday call · forecast" and a link to the race page.
4. **"Every call":** newest first, one line per race: race name (link) · `Fri: <name>` · `Sat: <name> 44%` → `<winner>` ✓/✗ (`.up` / `.down`).
5. **"How it works":** 3 short sentences (inputs in plain words; ranking plus 10,000 simulated races; tested only on races after its training data) and a link to `https://github.com/Kaivalya078/RaceOS/tree/main/app/predictor`.

Remove the importance bars and the 3-column baseline table. The baselines now live in the tiles.

- [ ] **Step 1:** Update the types; `npm --prefix web run build` fails on the old page usages (expected).
- [ ] **Step 2:** Rewrite the page; `npm --prefix web run build` → success.
- [ ] **Step 3:** Check it in the browser at `/predictor/` (viewport screenshot only): the tiles and every-call list render, and the ✓/✗ counts match `predictor.json`.
- [ ] **Step 4: Commit** `git commit -am "feat(web): predictor page leads with its calls and track record"`

### Task 8: Race page prediction section, and the home teaser

**Files:**
- Modify: `web/components/PredictionTable.tsx` (rewrite)
- Modify: `web/app/page.tsx:51-67` (teaser shows `Win chance` from `sat ?? fri`, top 5)
- Modify: `web/app/[year]/[round]/page.tsx` only if prop types change

**Content:**
- **Headline:**
  - When `actual` exists: "Called **X** → won ✓", or "Called **X** → **Z** won ✗ · X finished P_ (or DNF)".
  - When it doesn't: "Forecast · Friday call: X 31% · Saturday call: Y 44%".
- **Win-chance chart:** the top 6 by `sat.p_win ?? fri.p_win`. Two bars per driver: Saturday in `--kerb`, Friday in `--gravel`, widths as % of the max p_win.
  - Built with the existing `.bars`/`.bar` grid pattern from the old predictor page.
  - Sprint weekends: add the note "Friday call uses FP1 only (sprint weekend)" when the race has a `sprint` session (from `race.sessions`, already passed in).
- **Table** columns: Pred · Driver · Team · Grid · Win · Podium · Points · Why · Actual.
  - Actual shows `DNF` when `dnf` is set, otherwise the position plus the existing ▲▼ delta.
  - "Why" joins `why` with ", ", inside the `mut` class.

- [ ] **Step 1:** Rewrite the component and the teaser; `npm --prefix web run build` → success.
- [ ] **Step 2:** Check in the browser: one 2026 race with a correct call, one with a wrong call, one with a DNF, and a sprint weekend (viewport screenshots only).
- [ ] **Step 3: Commit** `git commit -am "feat(web): race prediction shows Friday vs Saturday chances, reasons, DNF"`

### Task 9: Finish

- [ ] Run `.venv/Scripts/python.exe -m pytest -q` and `.venv/Scripts/ruff.exe check .` → green and clean.
- [ ] Spot-check that the site numbers equal the CLI report: the Saturday winner hits on `/predictor/` match the `summary.sat.model.winner` the CLI printed.
- [ ] Update the memory files `predictor-next-steps.md` and `raceos-rehaul-status.md` with the results, and note that the strategy predictor (with approach C) is the next brainstorm.
- [ ] Offer Kaivalya the push/PR commands ("you run it / I run it").
