# RaceOS strategy predictor, Phase A: design

Date: 2026-12-07 · Branch: `feat/strategy-a` · Phase B (all 20 cars, traffic and overtaking) gets its own brainstorm after A ships.

## Why

This is the second half of Kaivalya's ML showcase, after the race predictor. For any race it answers:
- **Before the race:** what's the fastest tyre and pit-stop plan here?
- **After the race:** how did each driver's actual plan compare with the best one?

The post-race view doubles as the honest test of the model.

The old `app/ml/strategy_predictor.py` was a hard-coded one-stop calculator behind an unused API. It isn't reused.

## Goals

1. **A per-weekend race-time model for one car.** It covers tyre wear per compound (with a cliff), fuel effect, pit loss, and safety-car and VSC rates.
2. **A plan search** over every legal 1–3 stop plan and stop lap. It uses a safety-car Monte Carlo (10,000 runs) and gives "best in X%" plus a ± range per plan.
3. **A training CLI, `python -m app.strategy.train`.** It prints the fitted numbers, the back-test and the plan results, and saves `data/strategy/results.json`. The site export only reads that file.
4. **A "Strategy" tab** on race pages and a small `/strategy/` index.

## Non-goals

- Traffic, overtaking, undercut and overcut between cars. That's Phase B.
- A what-if slider in the browser.
- Wet or mixed-weather plans. Wet races are flagged and skipped.
- Changing the race predictor.

## Anti-goals

- **Leakage in the before-race call.** It may use only practice from that weekend and races at that track from earlier years, never that race's own laps.
- **Numbers on the site that differ from the CLI.**
- **Claiming accuracy we haven't measured.** The back-test error is always shown next to the plans.

## Approaches considered

- **A. One car, lap by lap, plus a plan search. Picked (this phase).** Explainable, quick to run, and it can be tested against real race times.
- **B. All 20 cars with traffic and overtaking.** This is Phase B, built on A's fitted pieces.
- **C. Predict what teams will do.** Rejected: it answers "likely", not "best".

## Data (Postgres, 2022–26)

- **Race laps:** `laps` joined to `sessions` where `session_type='race'`. About 112 races, with compound, tyre age, stint, pit in/out times and track status.
- **Practice laps:** fp1–fp3, the same columns.
- **Track status codes are strings that combine digits:**
  - '4' in the string = safety car
  - '6' or '7' = VSC
  - '5' = red flag
- **Wet race:** more than 10% of the race's laps on INTERMEDIATE or WET. Flagged and skipped. Plans use SOFT, MEDIUM and HARD only.
- **Race length (laps):** the winner's lap count. **Track id:** F1DB `circuit_id` for (year, round), as used by the predictor's data loader.

## Model (per weekend)

For one lap with compound c, tyre age a and lap n:

`lap_time = base + fuel * (N - n) + deg_c * a + cliff_c * max(0, a - L_c)^2 + compound_offset_c`

Here N is the race length; `fuel * (N - n)` is the time cost of the fuel still on board.

**Fitting:**
- **Fuel:** fitted on green, valid race laps, excluding in-laps, out-laps and lap 1. Long runs only.
- **Before-race fit:** that weekend's practice long runs (reuse `app/predictor/practice.py` run detection), shrunk toward a prior from the same track in earlier years. The prior is the per-compound wear, offset and cliff, fitted on those races' laps.
  - The shrinkage weight is the number of practice laps per compound against a constant `PRIOR_LAPS = 40`.
  - First visit to a track (no prior): use the season-wide average.
- **After-race fit:** the race's own laps, used for the verdicts and the back-test.
- **`pit_loss`:** the median of (in-lap + out-lap) minus 2 × the driver's median green lap in that stint, over that track's stops. Prior years plus the race itself for the after-race fit; prior years only for the before-race fit.
- **Safety cars:** `p_sc` and `p_vsc` are the per-lap rates of a new SC or VSC starting, from all earlier races at the track. With fewer than 3 earlier races, use the 2022–25 global rate. A stop made during an SC or VSC costs `pit_loss × SC_FACTOR`, where `SC_FACTOR = 0.5` for SC and `0.7` for VSC (constants, marked `ponytail:`).

**Plans:**
- Legal plan: 1–3 stops, at least two different dry compounds, every stint at least 5 laps.
- Enumerate every compound sequence and stop lap. The search is pruned with a coarse 2-lap grid, then refined ±2 laps around the best.

**Monte Carlo:**
- 10,000 SC and VSC timelines, fixed seed. For each timeline, take each plan's total time *adjusted* by any stop that falls during a neutralisation.
- **Report per plan family** (compound sequence and number of stops):
  - "best in X%": the share of timelines where it wins, with each family at its best stop laps for that timeline
  - median total time vs the best family
  - the stop window: stop laps within 1 s of that family's optimum on a green race

## Back-test and CLI report

`python -m app.strategy.train` prints, in order:
1. **Data:** races and laps per year, and the races skipped (wet or missing laps).
2. **Fitted numbers per track:** wear and offset per compound, cliff age, fuel, pit loss, SC and VSC rates, with lap counts.
3. **Race-time back-test** over every dry 2023–26 race (prior years needed). For each driver who finished on the lead lap, compare the predicted total time of the plan they actually ran with their actual race time. Two versions:
   - **(a) After-race fit,** with that race's real SC laps applied. This tests the race-time model.
   - **(b) Before-race fit.** This tests the forecast.

   It reports mean absolute error in seconds and % of race time.
   - **Baseline:** the driver's median green lap × laps, plus the median pit loss × stops.
4. **Plan check:** how often the before-race best family matches the family used by the race winner, and by any of the top 3.
5. **Next race:** the plans, if practice for it is in.
6. **Saved file path.**

**Saved `data/strategy/results.json`:** one entry per race with:
- `fit` (the numbers above)
- `plans`: a list of `{stops, compounds, window: [[lo, hi], ...], best_pct, delta_s}`
- `drivers`: a list of `{driver, compounds, stop_laps, actual_s, best_s, lost_s}`
- `wet`: bool

Plus the back-test summary and `next`.

## Site

**Race page, new "Strategy" tab** (only for races in `results.json`):
1. **Headline:** "Fastest plan: 1 stop, Medium → Hard, pit lap 22–28 (best in 54% of simulated races)".
2. **Plan list:** up to 4 families. Each has a stint bar using compound colours (Soft red, Medium yellow, Hard white; muted versions of the site tokens), the window, best %, and +s against the best.
3. **"How the drivers did":**
   - for each classified driver: their stints as bars, stop laps, and "+X s against the best plan"
   - DNFs listed without a delta
4. **Small print:**
   - the race-time model's back-test error: "the model's race-time estimates are off by about N s on average"
   - "Before-race plans use practice and past years at this track"

**`/strategy/` index:** one line per race: the best plan family, whether the winner used it (✓/✗), and a link. In the sidebar under the predictor.

Wet races show "Wet race: dry-tyre plans don't apply" instead of the tab content.

## Success

- The CLI runs end to end in under about 10 minutes, and Kaivalya can explain each section.
- The site's numbers equal `results.json`.
- No leakage. There's a test that the before-race fit for a race is unchanged when that race's own laps are altered.
- Back-test targets:
  - the race-time model's after-race MAE beats the baseline
  - the before-race MAE is reported honestly
  - the plan check is reported, not promised

## Left to the builder

- How to fit the cliff (a grid over L_c is fine).
- The exact pruning steps, as long as results match a full search on one test race.
- Copy wording and bar styling, within the site tokens.
- Tests: pytest for the model fit on synthetic laps, the legal-plan enumeration, the Monte Carlo sums, and the leakage check. ruff clean.
