# RaceOS predictor rework: design

Date: 2026-12-07 · Branch: `feat/predictor-rework` · Replaces the model and page from
`2026-12-03-raceos-project3-predictor-design.md`.

## Why

Kaivalya says the predictor "looks like a demo":
- The numbers lose to the grid on winners (59.6% vs 66% over 47 races, 2025-26).
- The page doesn't make its purpose clear. There's no "it called X to win, and X won".
- There's no training you can watch. It runs hidden inside the site export.

It's his ML showcase. He has to be able to run it, explain it and defend the numbers.

## Goals

1. **Two calls per race weekend.**
   - **Friday call**: after practice, before qualifying.
   - **Saturday call**: after qualifying.
   - On sprint weekends the Friday call uses FP1 only, and the page says so.
2. **More inputs**, practice pace in particular, built from the laps loaded for 2022-26.
3. **A ranking model plus a race simulation.** Win, podium and points chances must add up correctly: win chances total 100% and podium chances total 300%.
4. **Training in the terminal.** `python -m app.predictor.train` prints every step and saves the results. The site export only reads the saved file and never trains.
5. **A page that shows its calls.** The track record comes first, and each race shows its Friday and Saturday chances with a reason for each pick.

## Non-goals

- The optimal strategy predictor. That's a separate project, brainstormed next. The lap-by-lap race simulation ("approach C") is part of that project.
- Showing training on the site.
- Live, during-race predictions.
- Back-filling 2018-21 laps. Revisit only if the ablation shows practice pace helps a lot.

## Anti-goals (failure even if it works)

- **Leakage.** A prediction must never use data from its own race or later. A Friday call must not use qualifying.
- **Numbers on the site that differ from the CLI report.**
- **Hiding weak results.** Each call is always shown next to its baseline, even when the baseline wins.

## Approaches considered

- **A. Same model, more inputs.** Keep the XGBoost finishing-position regressor and add a winner classifier. Cheapest, but the chances still don't add up, and the winner still isn't what the model is trained for.
- **B. Ranking model plus a race simulation. Picked.** An XGBoost ranker scores each driver within a race. A Plackett-Luce simulation turns the scores into consistent win, podium and points chances.
- **C. Lap-by-lap race simulation.** Deferred to the strategy predictor. It needs tyre and pit modelling, and four seasons of laps is thin data for it.

## Data

- **Results history:** F1DB, 2000 onwards, as now (`history_rows` in `app/predictor/run.py`).
- **Practice laps:** Postgres `laps` joined to `sessions` (`session_type` is fp1/fp2/fp3).
  - Laps-only data for 2022-24, full data for 2025-26.
  - Laps identify drivers by abbreviation. Map them to F1DB driver ids per season, the same way `next_race_rows` does today.
- **Missing sessions:** inputs are left blank (NaN), and XGBoost handles blanks.
  - Known gaps: 2026 R21 FP1, plus the sprint sessions the F1 archive lacks.

## Inputs

Everything is relative to the session or the field, so it still means something under the 2026 rules.

**Kept:**
- Saturday only: `grid`, `qpos` and `gap_pct` (gap to pole, in qualifying).
- Both calls: `d_form5`, `t_form5`, `d_dnf20`, `t_dnf20`, `d_circuit` and `field`.

**New, practice:**
- `fp_best_pct`: the driver's best valid practice lap, as % off the fastest lap of that session. Take the driver's best value over the weekend's sessions.
- `lr_pace_pct`: long-run pace.
  - Stints of 5 or more consecutive valid laps, excluding in- and out-laps and laps under a yellow flag or safety car.
  - Each lap is fuel-corrected (a constant seconds-per-lap, builder's call, default 0.06 s).
  - Stint pace is the median corrected lap. Take the driver's best stint pace, as % off the best car's.
- `lr_deg`: the median slope of lap time against tyre age across the driver's long runs, relative to the field median.
- `fp_laps_pct`: laps completed in practice, as a share of the most any driver completed.

**New, other:**
- `tm_gap5`: the mean finishing-place gap to the teammate over the last 5 races.
- `era`: a rules-era index (2009, 2014, 2017, 2022, 2026 boundaries), plus `is_new_era_season` (the first season of an era).

**Recency weighting:** each race gets a training weight that halves every *h* seasons. *h* is tuned.

## Model

- **Two models with the same pipeline:**
  - Friday: no qualifying inputs.
  - Saturday: everything.
  - Both train on 2000+ races. Practice inputs are blank before 2022.
- **Ranker:** `xgboost.XGBRanker`, grouped by race. The label is relevance derived from finishing order (for example, field size minus position). The objective (`rank:pairwise` or `rank:ndcg`) is chosen in tuning.
- **Simulation (Plackett-Luce):**
  - Driver *i*'s strength is `exp(score_i / T)`.
  - Sample 10,000 finishing orders, fixed seed.
  - Output P(win), P(podium), P(points) and expected position.
  - *T* is tuned on validation by minimising winner log-loss.
- **Predicted order:** by expected position. The called winner is the driver with the highest P(win).
- **Reason for each pick:** XGBoost per-input contributions (`pred_contribs`) for each driver. The top two positive contributions become a short phrase, e.g. "pole position, best long-run pace in FP2". Phrase templates live in one table.

## Validation and the CLI report

**Test set:** walk-forward over every 2025-26 race (47 so far). Each race is predicted by models trained only on races dated before it. The test set is never used for tuning.

**Tuning:** expanding-window, time-ordered validation by season over 2022-24.
- Tuned: tree depth, learning rate, number of trees, objective, *T* and *h*.
- A small grid or random search with a fixed seed. Its size is the builder's call; keep a full run under about 15 minutes on his laptop.

**`python -m app.predictor.train` prints, in order:**
1. Data loaded: seasons, races and driver-rows, input coverage (% of rows with practice inputs), and any sessions missing.
2. The tuning table: each configuration and its validation score. Best one marked.
3. Walk-forward progress, one line per test race: Friday call, Saturday call, actual winner, ✓/✗.
4. The report, Friday and Saturday shown separately:
   - winner hit rate, podium hits (of 3), mean position error and order correlation
   - winner log-loss and Brier score
   - a calibration table: deciles of predicted P(win) against the observed win rate
5. Baselines:
   - Saturday: finish = grid, finish = qualifying.
   - Friday: finish = fastest-practice-lap order, finish = previous-race order.
6. Ablation: the Friday and Saturday models without the practice inputs, with the same metrics.
7. Where the saved file was written.

**Saved output:** one JSON file, `data/predictor/results.json`, gitignored. It holds the per-race predictions for both calls, the summary, the calibration table and the ablation. It is generated locally; the export only reads it. The path is the builder's call; this is the default.

## Next race

- **Friday call:** made when practice has been ingested for the next race but qualifying hasn't.
- **Saturday call:** made once qualifying is in.
- This extends `next_race_rows`. The final models are fit on all completed races and saved with the results.

## Site

**Predictor page (layout A):**
- Three tiles at the top:
  - Saturday winner calls against how often pole won
  - Friday winner calls against how often the fastest-practice driver won
  - "When it said 60%+, it came true X%"
- Below the tiles, every race as one line: Fri: X · Sat: Y (P(win)) → actual winner ✓/✗.
- A short "how it works" paragraph that links to the GitHub source.
- There is no training section on the site.

**Race page, prediction section (layout B):**
- Headline: "Called X → won ✓" (or "→ Z won ✗, X finished P_").
- A win-chance chart: Saturday and Friday bars for each driver, top 6 or so.
- The table: predicted position, driver, team, grid, P(win), P(podium), P(points), the reason, and the actual result.
- Drivers who retired show "DNF" instead of their display order. This fixes the known bug.

The visual style follows the existing site tokens in `web/app/globals.css`. The JSON shapes and the types in `web/lib/history.ts` are updated to match.

## Success

- The CLI runs end to end and prints everything listed above. Kaivalya can explain each section.
- The site's numbers exactly match the saved results.
- No leakage. There's a test that perturbing a race's own result does not change its own prediction.
- Model quality is reported honestly whatever it turns out to be.
  - Target: the Saturday model beats grid on mean error, order correlation and winner log-loss.
  - The winner hit rate vs pole is reported, not promised. Beating pole at picking winners over 47 races is a coin-flip-sized difference.
  - The Friday call should clearly beat the practice-order baseline.

## Left to the builder

- The fuel-correction constant and the long-run stint filters, within the definitions above.
- Tuning grid size, as long as a run stays under about 15 minutes.
- The reason-phrase wording.
- Exact chart styling.
- Whether to keep `app/ml/` (the old, unused API models). Don't touch it in this project.
- Tests: pytest for the practice-input functions on a small hand-made lap set, the Plackett-Luce probability sums, and the leakage check. ruff clean.
