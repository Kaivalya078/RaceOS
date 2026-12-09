from dataclasses import replace

import numpy as np

from app.strategy.choose import candidates
from app.strategy.field import Car, Traffic
from app.strategy.plans import plan_time
from app.strategy.whatif import alternatives, what_if
from tests.test_strategy_plans import fit

N = 50
TRAFFIC = Traffic(dirty_loss=0.3, pass_margin=1.2, pass_p=0.3)
MH = (("MEDIUM", "HARD"), (25,))
ODD = (("HARD", "MEDIUM", "HARD"), (12, 33))  # a three-stopper the search would not list


def cars(swap: dict[int, Car] | None = None, n=6):
    """Six evenly spaced cars on Medium-Hard; `swap` maps an index to a replacement Car."""
    out = [Car(f"D{i}", i + 1, 0.15 * i, *MH) for i in range(n)]
    for i, c in (swap or {}).items():
        out[i] = c
    return out


def masks():
    return np.zeros((1, N), bool), np.zeros((1, N), bool)


def run(f, cs, **kw):
    sc, vsc = masks()
    return what_if(f, cs, TRAFFIC, sc, vsc, S=60, **kw)


def test_real_plan_present_once_and_capped():
    f = fit()
    assert ODD not in candidates(f, 6)
    odd = Car("D2", 3, 0.3, *ODD)
    rows = run(f, cars({2: odd}))["D2"]
    assert sum(r.real for r in rows) == 1 and len(rows) <= 7
    assert len({(r.compounds, r.stops) for r in rows}) == len(rows)
    # a real plan that is already a candidate adds no extra row
    best = candidates(f, 6)[0]
    on_best = Car("D2", 3, 0.3, *best)
    rows = run(f, cars({2: on_best}))["D2"]
    assert len(rows) == len(candidates(f, 6)) and sum(r.real for r in rows) == 1
    assert len(alternatives(f, on_best)) == len(candidates(f, 6))


def test_clearly_worse_real_plan_finishes_lower():
    f = fit(soft=(1.0, 0.5))
    bad = (("SOFT", "HARD"), (40,))
    car = Car("D3", 4, 0.45, *bad)
    rows = run(f, cars({3: car}))["D3"]
    real = next(r for r in rows if r.real)
    best = min(rows, key=lambda r: plan_time(f, r.compounds, r.stops))
    assert plan_time(f, real.compounds, real.stops) - plan_time(f, best.compounds, best.stops) > 10
    assert best.place < real.place


def test_retired_car_has_no_rows():
    f = fit()
    out = run(f, cars({1: replace(cars()[1], retire=20)}))
    assert out["D1"] == [] and all(len(out[a]) > 0 for a in out if a != "D1")
    assert set(out) == {f"D{i}" for i in range(6)}


def test_same_seed_same_answer():
    f = fit()
    a, b = run(f, cars(), seed=3), run(f, cars(), seed=3)
    assert a == b
    assert all(r.place >= 1 for rows in a.values() for r in rows)
    assert all(rows == sorted(rows, key=lambda r: r.place) for rows in a.values())
