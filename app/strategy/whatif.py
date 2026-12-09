"""What-if: replay a real race, then swap one car at a time onto other tyre plans.

Everyone else keeps their real plan, pace, retirement and the race's real safety-car laps; the swapped car's mean
finishing place and F1 points come from S scenarios per plan. The car's real plan is always one of the rows, so a
difference against it comes from the same batch of scenarios."""
from dataclasses import dataclass

import numpy as np

from app.strategy.choose import F1_POINTS, Plan, candidates
from app.strategy.field import Car, Traffic, plan_laps, run_field
from app.strategy.model import Fit


@dataclass(frozen=True)
class PlanResult:
    compounds: tuple[str, ...]
    stops: tuple[int, ...]
    place: float
    points: float
    real: bool


def alternatives(fit: Fit, car: Car, k: int = 6) -> list[Plan]:
    """The k best plans by green-flag time, plus the car's real plan when it is not among them."""
    plans = candidates(fit, k)
    real = (car.compounds, car.stops)
    return plans if real in plans else [*plans, real]


def what_if(fit: Fit, cars: list[Car], traffic: Traffic, sc: np.ndarray, vsc: np.ndarray, S: int = 100, k: int = 6,
            seed: int = 0) -> dict[str, list[PlanResult]]:
    """abbr -> plan rows sorted by mean finishing place; [] for a car that retired. sc, vsc are (1, N) masks."""
    N = fit.N
    rng = np.random.default_rng(seed)
    grid, pace = np.array([c.grid for c in cars]), np.array([c.pace for c in cars])
    retire = np.array([N if c.retire is None else c.retire for c in cars])
    real = [plan_laps(fit, c.compounds, c.stops) for c in cars]
    real_tyre, real_pit = np.stack([t for t, _ in real]), np.stack([p for _, p in real])  # (C, N)
    pts = np.array([*F1_POINTS, 0.0])
    out: dict[str, list[PlanResult]] = {}
    for i, car in enumerate(cars):
        if car.retire is not None:
            out[car.abbr] = []
            continue
        plans = alternatives(fit, car, k)
        laps = [plan_laps(fit, *p) for p in plans]
        K = len(plans)
        tyre = np.tile(real_tyre, (K * S, 1, 1))  # row p*S+s: scenario s with car i on plan p
        pit = np.tile(real_pit, (K * S, 1, 1))
        tyre[:, i] = np.repeat(np.stack([t for t, _ in laps]), S, axis=0)
        pit[:, i] = np.repeat(np.stack([p for _, p in laps]), S, axis=0)
        race = run_field(fit, grid, pace, retire, tyre, pit, traffic, np.tile(sc, (K * S, 1)),
                         np.tile(vsc, (K * S, 1)), rng)
        place = race.finish[:, i].reshape(K, S)
        points = pts[np.minimum(place, 11) - 1].mean(1)
        rows = [PlanResult(tuple(p[0]), tuple(p[1]), float(place[j].mean()), float(points[j]),
                           p == (car.compounds, car.stops)) for j, p in enumerate(plans)]
        out[car.abbr] = sorted(rows, key=lambda r: r.place)
    return out
