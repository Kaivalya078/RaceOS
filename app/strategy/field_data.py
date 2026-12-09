"""Inputs for the 20-car simulator: each driver's plan and pace in a real race (replay), and pace before a race."""
from dataclasses import replace

import numpy as np
import pandas as pd

from app.predictor.practice import _long_runs
from app.strategy.data import green, race_length, stints
from app.strategy.field import Car
from app.strategy.model import Fit, lap_time
from app.strategy.train import _neutral, clean_runs

# race pace gap as a share of the qualifying gap to the median: slope through the origin over 1,009 driver-races,
# 2023-26, corr 0.64
QUALI_SHARE = 0.55


def replay_inputs(race_laps: pd.DataFrame, fit: Fit, grid: dict[str, int]) -> tuple[list[Car], np.ndarray, np.ndarray]:
    """Every driver's real plan, real pace and real retirement, plus the race's real safety-car laps, as (1, N)
    masks. Pace = median green-lap residual against `fit`, centred on the field. A driver on a compound the fit
    lacks is left out. Drivers missing from `grid` take the slots after the listed ones."""
    N = race_length(race_laps)
    fit = replace(fit, N=N)
    st = stints(race_laps)
    resid = {}
    g = race_laps[green(race_laps) & race_laps.compound.isin(list(fit.tyres)) & race_laps.tyre_age.notna()]
    for abbr, d in g.groupby("abbr"):
        resid[abbr] = float(np.median([x - lap_time(fit, c, a, n) for x, c, a, n in zip(
            d.lap_time, d.compound, d.tyre_age, d.lap_number, strict=True)]))
    centre = float(np.median(list(resid.values()))) if resid else 0.0
    slot = max(grid.values(), default=0)
    cars = []
    for abbr, s in st.groupby("abbr"):
        comps = tuple(s.compound)
        if not set(comps) <= set(fit.tyres):
            continue
        last = int(race_laps[race_laps.abbr == abbr].lap_number.max())
        if abbr in grid:
            pos = grid[abbr]
        else:
            slot += 1
            pos = slot
        cars.append(Car(abbr, pos, resid.get(abbr, centre) - centre, comps, tuple(int(x) for x in s.end_lap.iloc[:-1]),
                        None if last >= N else last))
    neutral = _neutral(race_laps)
    sc, vsc = np.zeros((1, N), bool), np.zeros((1, N), bool)
    for lap, kind in neutral.items():
        (sc if kind == "sc" else vsc)[0, lap - 1] = True
    return cars, sc, vsc


def weekend_pace(practice: pd.DataFrame, quali_ms: dict[str, float], fit: Fit, drivers: list[str]) -> dict[str, float]:
    """Seconds per lap vs the field's median driver (positive = slower). Practice long runs, fuel-corrected and
    compared with `fit`'s tyres and centred per session; else QUALI_SHARE of the driver's qualifying gap to the
    median; else 0."""
    runs = clean_runs(_long_runs(practice)) if len(practice) else practice
    pace: dict[str, float] = {}
    if len(runs):
        runs = runs[runs.compound.isin(list(fit.tyres)) & runs.tyre_age.notna()]
    if len(runs):
        model = runs.compound.map(lambda c: fit.tyres[c].offset) + runs.compound.map(
            lambda c: fit.tyres[c].deg) * runs.tyre_age
        res = runs["corr"] - model
        res = res - res.groupby(runs.session_type).transform("median")
        pace = res.groupby(runs.abbr).median().to_dict()
        mid = float(np.median(list(pace.values())))
        pace = {a: v - mid for a, v in pace.items()}
    q_mid = float(np.median(list(quali_ms.values()))) if quali_ms else 0.0
    return {a: pace[a] if a in pace else QUALI_SHARE * (quali_ms[a] - q_mid) / 1000 if a in quali_ms else 0.0
            for a in drivers}
