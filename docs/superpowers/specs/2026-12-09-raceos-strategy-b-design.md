# RaceOS strategy predictor, Phase B: design

Date: 2026-12-09 · Status: draft, awaiting approval · Branch: `feat/strategy-b` (stacked on `feat/strategy-a`, which stays unmerged; its Tasks 5-7 — site export, Strategy tab, review — are paused until B has a verdict).

## Why

Phase A times one car alone on a clear track. Back-tested on the 81 dry 2023+ races it predicts race time well (11.4 s mean error vs 15.8 s for a median-lap baseline) but is poor at the question the plan check asks, "what did the winner run?":

| Predicting the winner's exact plan | hits / 81 |
|---|---|
| Phase A model's top plan | 21 |
| Phase A + history prior (tried, not shipped) | 27 (walk-forward) |
| Always guess Medium→Hard | **30** |
| Winner's plan in model's top 3 | 24 |
| Always guess the top 3 plans (MH, MHH, MMH) | **46** |

The two "always guess" baselines were chosen after seeing all 81 winners, so they are slightly flattering to the baseline; beating them is a harder bar than a fair walk-forward guess (earlier races' most common plan scored 29/81 on the exact plan).

The missing piece is track position: a Soft start loses places, a stop drops a car into traffic, an undercut gains one. Teams run to those; a clear-air model can't see them. Phase B models all 20 cars so those effects exist, and lets every car choose its plan given what the others choose.

Kaivalya's decision (2026-12-09): build Phase B first, and only put it on the site if it improves the scoring; no rush to reflect any of this on the site.

## Success bar (my proposal, to be confirmed)

Phase B earns its place on the site only if, on the same 81 races, both beat the naive baselines above:
- the winner's exact plan is the top-ranked plan for the winning driver in more than 30 races, and
- the winner's plan is in that driver's top 3 plans in more than 46 races.

Secondary, broader and less noisy: average log-probability the sim gives each finisher's actual plan (about 1,000 driver-races) vs a history-only prior.

## Goals

- A lap-by-lap 20-car race simulator with dirty air, passing, pit-stop rejoin and safety-car bunching.
- Traffic settings fitted from 2022-25 race data, not hand-set.
- Every car's choice of plan found by fictitious play (below): a probability per plan per car.
- A back-test with the baselines above, run walk-forward.

## Non-goals

- Anything on the site (no export, no Strategy tab) until B has a verdict.
- Wet races, red-flag races in the plan search, mechanical retirements, penalties, weather change.
- Predicting who wins. The sim is given the real grid and each driver's pace; it answers "what should this car run given the field".
- RL or any learned policy.

## Anti-goals (a failure even if it runs)

- Tuning any setting on the race being scored. Traffic settings and the choice temperature use only earlier races.
- A sim that only looks good on the plan check. It must also pass the replay gate (Stage 1), which tests mechanics on their own.
- Using the race's own laps or result in the before-race plan search (only practice, qualifying/grid, earlier races). The one deliberate use of hindsight is Stage 1 replay, which validates mechanics, not predictions.

## Constraints

- Zero cost; runs locally with numpy; the full 81-race back-test should finish in about 30 minutes on this machine (reduce scenarios if not). Python + pytest green + ruff clean.
- Reuse Phase A: `before_fit` (tyre pace, wear-from-life, pit loss, SC rates), `plans.families` / `green_costs` for candidate plans, `timelines` for safety-car scenarios, `stints`/`stops` for real plans.
- Data: `laps` has running `position` for race laps (99.9% filled), lap times (cumulative = each car's race clock, so gaps to the car ahead are computable); `f1db` has the race grid, qualifying times and constructor.

## Approaches considered

Who is simulated: (1) one car against a field replaying typical plans — smaller build, rejected by Kaivalya; (2) **all 20 cars choosing together — picked**.

How the cars choose:
- **A. Fictitious play — picked.** Each car holds a probability spread over about 15 candidate plans. Each round it samples the others' plans from their spreads, scores each of its options by expected points over many safety-car scenarios, and moves its spread toward the better ones (damped); repeat until stable. Output is a probability per plan per car, which is what top-3 and log-probability checks need, and it absorbs safety-car luck.
- B. Best-response loop (each car in turn switches to its single best plan until nobody wants to): simpler, but can cycle and yields no probabilities. Rejected.
- C. Learned policy (RL): heaviest, hardest to explain. Rejected.

## Design

**Stage 1 — simulator and replay gate.** Build the sim and test mechanics before any strategy search.
- Clean-air lap time per car = Phase A lap time (compound, age, fuel) + that driver's pace offset. Driver pace comes from the weekend's practice long runs (fall back to qualifying time, then to the team's recent level).
- Traffic: within a dirty-air gap of the car ahead a car loses a fitted amount per lap; it passes only if its clean-air advantage over that car exceeds a fitted margin (a fitted probability per lap above it); otherwise it holds just behind. A pit stop costs the pit loss and the car rejoins wherever the clock puts it, so gaps and traffic after a stop are emergent. Under a safety car the field bunches and stops cost less (Phase A factors).
- Fit dirty-air loss, pass margin and pass probability from 2022-25 races (lap-time residual vs gap to the car ahead; observed position changes vs pace difference), using only races before the one being replayed.
- Replay: for each race every car plays the compounds and stop laps it really ran, with that race's real safety-car laps and real retirement laps. Compare simulated finishing order to the real one.
- **Gate:** the replay's mean absolute finishing-position error must beat both (a) "everyone keeps their grid slot" and (b) Phase A's one-car-alone ordering. The builder measures those two baselines first and writes the numbers into the plan before running the gate. If the gate fails, stop and report; Stage 2 doesn't start.

**Stage 2 — choosing.**
- Per car, about 15 candidate plans: Phase A's best plan families by green-time delta, each at its best stop window (a few windows for the leading family so undercut timing exists as a choice).
- Utility = expected F1 points over S safety-car scenarios (about 200) with small lap-time noise per scenario. Points, not finish time, so that protecting track position is worth something.
- Fictitious play: spreads start from the Phase A model ranking; each round sample the field, compute each car's expected points per plan, update spread ∝ exp(η · utility) with damping; stop when spreads stop moving or after a round cap. η is chosen walk-forward on earlier races.
- Score (per race, before-race inputs only): the winning driver's top plan vs the winner's real compounds, the winner's plan in that driver's top 3, and the log-probability of every finisher's real plan.

**Outputs.** `data/strategy/field_results.json` (gitignored like Phase A's) with per-race replay error and per-car plan spreads, and a CLI summary in the same style as `python -m app.strategy.train`: baselines printed next to the sim's numbers, always.

## What's left to the builder

Exact formulas and constants, file layout (suggest `app/strategy/field.py` for the sim, `app/strategy/choose.py` for the search, CLI alongside `train.py`), how to treat lap 1 and the start, tie-breaking in passing, damping and round cap, the number of windows per candidate, vectorisation layout, test fixtures, and the pace-offset fallbacks. Retirements in Stage 2: none are simulated (my call). Races with red flags are replayed in Stage 1 with real neutralised laps and skipped in Stage 2 (my call).

## My calls to check

1. Success bar = beat 30/81 and 46/81 (the naive baselines), plus log-probability as a secondary.
2. The winning driver's identity and real grid are given to the sim; it's not asked to predict who wins.
3. Utility is expected points, not race time.
4. Stage 1 gate on finishing-position error against two named baselines, numbers fixed before the run.
5. No mechanical retirements in Stage 2; red-flag races skipped there.
6. Branch `feat/strategy-b` stacked on `feat/strategy-a`.
