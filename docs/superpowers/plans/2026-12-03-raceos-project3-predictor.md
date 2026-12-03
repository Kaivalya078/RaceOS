# RaceOS Project 3 Predictor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Post-qualifying race predictions, honestly backtested, shown on race pages, a Predictor page and Live.

**Architecture:** New package `app/predictor/` — `features.py` (pure: history rows → one feature row per driver per
race, using only earlier races), `model.py` (XGBoost fit/predict, ranking, SHAP importance), `metrics.py` (model and
baselines), `run.py` (walk-forward over 2025–26 + next race). `export_history` calls `export_predictions`, writing
build-only `web/data/history/predictions/<year>/<slug>.json` and `predictor.json`.

**Spec:** `docs/superpowers/specs/2026-12-03-raceos-project3-predictor-design.md`

## Global Constraints

- No leakage: a race's features and its model use only races dated before it.
- Train from 2000. Predictions only for 2025, 2026 and the next race (if its qualifying is ingested).
- Export adds < 60 s. No new dependencies.

## Review Focus

1. Driver with no history (rookie): NaN form features, still predicted.
2. Pit-lane start / missing grid: grid = field size + 1.
3. Missing qualifying time (no lap set): gap NaN, still predicted.
4. Next race with qualifying ingested but driver code unmapped to F1DB: export warns and skips the prediction.
5. Race with fewer than 10 classified finishers: metrics still defined.

---

### Task 1: features

**Produces** `build_features(rows: list[dict]) -> pd.DataFrame` — input rows: one per driver per race
`{race_id, date, year, round, circuit_id, driver_id, constructor_id, grid, qpos, qtime_ms, order, classified}`
(order = finishing display order; None for an upcoming race). Output columns: keys + `grid, qpos, gap_pct, field,
d_form5, t_form5, d_dnf20, t_dnf20, d_circuit` + target `order`.

- [ ] Tests `tests/test_predictor_features.py`: form uses only earlier races (a later result never changes an earlier
  row); rookie → NaN; pit-lane grid → field+1; gap_pct vs the race's best time; team form uses the team's best car.
  FAIL → implement → PASS → commit.

### Task 2: model + metrics + walk-forward

**Produces** `fit(df) -> Models`, `predict(models, df) -> df[driver_id, pred_pos, p_podium, p_points]`,
`importance(models, df) -> [[feature, value]]`; `race_metrics(pred_order, actual_order) -> {winner, podium, mae,
rho}`; `walk_forward(df, years) -> list[race prediction]`.

- [ ] Tests `tests/test_predictor_model.py`: on a synthetic set where finish = grid, the model ranks by grid and beats
  nothing worse than the grid baseline; predicted positions are 1..N within a race; walk-forward never trains on the
  race it predicts or later (assert max training date < race date); metrics on a perfect prediction = (1, 3, 0, 1).
  FAIL → implement → PASS → commit.

### Task 3: export

- [ ] `export_predictions(e, out, by_race, p1)` in `app/predictor/run.py`: F1DB rows → features → walk-forward 2025–26
  → per-race JSON `{race, rows: [{driver, team, grid, pred, p_podium, p_points, actual}], metrics, baselines}` and
  `predictor.json {trained_from, races, summary: {model, grid, quali}, importance, next}`; the next race from Project 1's
  `q` session when F1DB has no result yet. Wire into `export_history`; DB smoke test: 2026 has predictions for every run
  race and model summary metrics are numbers. Run export, time it (< 60 s). Commit.

### Task 4: site

- [ ] `lib/history.ts` getters; `RaceTabs` gets a "Prediction" tab when the race has one; `app/predictor/page.tsx`
  (metrics vs baselines table, importance bars, race list); Live page card when `next` exists; sidebar link.
- [ ] typecheck, eslint, vitest, build, link check, browser 1440/390, commit, push, preview, PR.
