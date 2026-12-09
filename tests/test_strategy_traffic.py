import numpy as np
import pandas as pd
import pytest

from app.strategy.field import Car, Traffic, simulate_race
from app.strategy.traffic import fit_traffic
from tests.test_strategy_plans import fit

N = 50
TRUE = Traffic(dirty_loss=0.3, pass_margin=1.2, pass_p=0.3)


def sim_laps(seed):
    """One simulated 20-car race as a real-looking laps frame."""
    rng = np.random.default_rng(seed)
    pace = rng.uniform(0, 2.0, 20)
    grid = rng.permutation(20) + 1
    cars = [Car(f"D{i}", int(grid[i]), float(pace[i]), ("MEDIUM", "HARD") if i % 2 else ("HARD", "MEDIUM"),
                (int(rng.integers(18, 33)),)) for i in range(20)]
    off = np.zeros((1, N), bool)
    r = simulate_race(fit(), cars, TRUE, off, off, rng, noise=0.1)
    clock = r.clock[0]  # (N, C)
    lap_time = np.diff(clock, axis=0, prepend=0.0)
    position = clock.argsort(1).argsort(1) + 1
    rows = []
    for i, c in enumerate(cars):
        for n in range(1, N + 1):
            k = int(n > c.stops[0])
            age = n - (c.stops[0] if k else 0)
            rows.append({"abbr": c.abbr, "lap_number": n, "lap_time": lap_time[n - 1, i],
                         "position": position[n - 1, i], "compound": c.compounds[k], "tyre_age": age,
                         "stint_number": k + 1, "is_valid": True,
                         "track_status": "1", "pit_in_time": 1.0 if n == c.stops[0] else np.nan,
                         "pit_out_time": 2.0 if n == c.stops[0] + 1 else np.nan})
    df = pd.DataFrame(rows)
    df.attrs["grid"] = {c.abbr: c.grid for c in cars}
    return df


def test_fit_traffic_recovers_settings():
    got = fit_traffic([(sim_laps(s), fit()) for s in range(30)])
    assert got.dirty_loss == pytest.approx(TRUE.dirty_loss, abs=0.15)
    assert got.pass_margin == pytest.approx(TRUE.pass_margin, abs=0.2)
    assert got.pass_p == pytest.approx(TRUE.pass_p, abs=0.1)
    assert (got.dirty_gap, got.hold_gap) == (1.0, 0.5)


def test_fit_traffic_with_no_pairs_returns_defaults():
    solo = sim_laps(0)
    solo = solo[solo.abbr == "D0"]  # one car: nothing to follow
    got = fit_traffic([(solo, fit())])
    assert np.isfinite([got.dirty_loss, got.pass_margin, got.pass_p]).all()
