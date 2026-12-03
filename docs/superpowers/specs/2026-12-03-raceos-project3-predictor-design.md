# RaceOS Project 3: pre-race predictor

Date: 2026-12-03 · Approved by Kaivalya ("after qualifying only, write the plan"). Replaces the old race-outcome
model, which trained on the current standings copied 20× with noise.

## What it does

After qualifying, before the race: each driver's predicted finishing position, and their chance of a podium and
of scoring points. Shown three ways:

1. **Race pages:** a "Prediction" tab on every race the model predicted, predicted vs actual, side by side.
2. **Predictor page** `/predictor/` (sidebar, under Season tools): how accurate it has been against two simple
   baselines (finish = grid order; finish = qualifying order), which inputs matter most, and a list of predicted races.
3. **Live page:** once qualifying for the next race is ingested and the site rebuilt, the predicted top 10.

## Decisions

- **After qualifying only** (Kaivalya). No pre-weekend prediction.
- **Data:** F1DB history (already loaded), 2000 onwards, for training and form features. The next race's qualifying
  is not in F1DB until after the race, so for it the qualifying comes from Project 1's ingested FastF1 session.
- **Inputs (all known before the race):** grid position (the qualifying position when the grid isn't known yet),
  qualifying position, gap to pole in %, field size, driver's and team's average finish over their last 5 races,
  driver's and team's retirement rate over their last 20, the driver's average finish at this circuit.
- **Model:** XGBoost (already installed): a regressor for finishing order and two classifiers (podium, points).
  Finishing order is F1DB's display order (retirements at the back). Predicted positions are the regressor's scores
  ranked within the race.
- **Honest testing (walk-forward):** every 2025 and 2026 race is predicted by a model trained only on races before
  it. Those are the predictions the site shows and the accuracy it reports. No older races get predictions.
- **Metrics:** winner right (%), podium hits (of 3), mean position error, rank correlation; for the model and both
  baselines.
- **Importance:** mean absolute SHAP value per input, from XGBoost's built-in contributions (no new dependency).
- All computed at export time; the browser only reads JSON.

## Not in v1 (my calls; Kaivalya may overrule)

- Practice pace inputs (FastF1, 2025+ only): a later improvement once the base model is measured.
- The old strategy and lap-time models: separate tools, later.
- The FastAPI backend and old `app/ml` files stay untouched; the site does not use them.

## Constraints

Static export; predictions refresh on rebuild (after qualifying, run ingest + export + deploy). Train time at export
must stay under a minute.
