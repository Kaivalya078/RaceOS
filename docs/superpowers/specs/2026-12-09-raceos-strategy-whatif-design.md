# RaceOS strategy lab: what-if tab and honest write-up, design

Date: 2026-12-09 · Status: draft, awaiting approval · Branch to create: `feat/strategy-whatif`, cut from `feat/strategy-b` (which is stacked on the unmerged `feat/strategy-a`).

## Why

The strategy work was meant to show ML: a model that picks the winning tyre plan. The back-test said it cannot. On 56 dry 2024+ races (eta chosen on 2023 only):

| | Winner's exact plan | Winner's plan in top 3 | Mean log-prob |
|---|---|---|---|
| 20-car simulator | 4/56 | 20/56 | -4.645 |
| Phase A one-car model | 15/56 | | |
| Always Medium-Hard | 24/56 | | |
| Always MH / MHH / MMH | | 35/56 | |
| History-only prior | | | -3.378 |

What does work is the simulator itself: replaying a real race with every car on its real plan, real pace and real safety cars, it predicts finishing places with a mean error of 0.976 places (Phase A one-car ordering 1.072, grid order 2.547). That is a good base for a "what if this car had run another plan" tool, and the negative result is worth showing plainly: it is the part most portfolios leave out.

Kaivalya's decision (2026-12-09): ship the what-if tab and the honest write-up; park the plan-choice model (no more tuning of it).

## Goals

- A **What-if** tab on each replayable race page: pick a driver; see where the simulator says they would have finished on each of several plans (their real plan marked), with the difference from what they really ran.
- A **/strategy/** page that states the back-test result in plain words, with the baselines next to it, the replay accuracy, and a list of races linking to their What-if tab.
- Honest wording everywhere: it is a replay model, not a predictor of the best plan.

## Non-goals / anti-goals

- No pre-race "best plan" forecast, no safety-car-odds table, no stint-bar "winner vs best plan" verdicts (Phase A Tasks 5-6 are dropped, not shipped).
- No claim that a what-if delta is a causal truth. It is a model's answer; differences under half a place are shown as "about the same".
- No further tuning of fictitious play or the traffic estimator.
- No live (in-browser) simulation: the site is a static export, so all numbers are precomputed.
- Anti-goal: a page that reads like the model works when the numbers say it does not.

## Constraints

- Static Next.js export; data read at build time from `web/data/history` (gitignored), written by `python export.py`.
- Strategy is optional on the site: if the results files are missing the export warns and the site builds without the tab, page and sidebar link.
- Races covered: dry, no red flag, 2023-26 (the set the simulator was gated on). Other races show no tab.
- No new dependencies. Site copy in plain English, existing CSS classes and tokens only.
- Ask before any merge, push or deploy.

## Approaches considered

1. **Precomputed what-if (chosen).** Python simulates, for every driver in every covered race, swapping only that driver onto each of up to 7 plans (the 6 cheapest by green-flag time, plus the real one if it is not among them) with everyone else on their real plan; the site shows the tables. Cheap (about 2 s a race), static-site friendly, and reuses the tested simulator.
2. Port the simulator to TypeScript for live what-ifs. Free-form plans, but a second implementation to keep in step and test, and it needs the fitted per-race inputs shipped to the browser. Rejected: too much for the gain.
3. Park strategy completely. Cheapest, but throws away the one result that held up and the honest write-up. Rejected by the decision above.

## Design

**Engine (`app/strategy/whatif.py`).** For a race: fit and traffic are the ones the replay gate used (fit after the race, traffic fitted walk-forward on earlier races only); `replay_inputs` gives every car's real plan, pace, retirement and the race's real safety-car laps. Plans: `candidates(fit, 6)` plus the real plan. For each car that did not retire, one batch of (plans x S=100) scenarios: everyone else on their real plan, this car on plan k; result = mean finishing place and mean F1 points per plan. The real plan is one of the rows, so the delta against it comes from the same batch. Per race also: sim-vs-actual error from `replay_mae`.

**Data.** `data/strategy/whatif.json` (gitignored) from `python -m app.strategy.whatif`. The export (`app/strategy/run.py`) turns it into `whatif/<year>/<slug>.json` per race and `strategy.json` (index, replay totals, back-test verdict summed from `data/strategy/field_results.json`).

**Site.** What-if tab in `RaceTabs` (hash `#what-if`), `/strategy/` page, sidebar link after Predictor.

## Left to the builder

Exact table markup, chip colours (SOFT `var(--kerb)`, MEDIUM `#e8c547`, HARD `var(--paint)` as planned in Phase A), and the plain-English copy, within the goals above.
