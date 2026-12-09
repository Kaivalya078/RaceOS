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


def race_world():
    """A 20-car synthetic race: safety car on laps 10-12, D5 retires on lap 20, D6 finishes a lap down (47 of 50),
    D19 has no driver id."""
    from tests.test_strategy_traffic import TRUE, sim_laps
    laps = sim_laps(3)
    grid = laps.attrs["grid"]
    laps.loc[laps.lap_number.between(10, 12), "track_status"] = "4"
    laps = laps[~((laps.abbr == "D5") & (laps.lap_number > 20))]
    laps = laps[~((laps.abbr == "D6") & (laps.lap_number > 47))].reset_index(drop=True)  # a lapped finisher
    ids = {f"D{i}": f"id{i}" for i in range(19)}
    return laps, grid, TRUE, ids


def test_build_race_shape():
    from app.strategy.whatif import build_race
    laps, grid, traffic, ids = race_world()
    got = build_race(laps, fit(), grid, traffic, ids, S=20)
    assert got["laps"] == N and got["sc_laps"] == [10, 11, 12] and got["vsc_laps"] == []
    assert set(got["replay"]) == {"sim", "grid", "alone", "n"}
    by = {d["abbr"]: d for d in got["drivers"]}
    assert len(by) == 19 and "D19" not in by and by["D0"]["driver"] == "id0"
    for d in got["drivers"]:
        assert {"driver", "abbr", "grid", "actual", "retired_lap", "sim_place", "plans"} <= set(d)
        if d["abbr"] != "D5":  # everyone else, including the lapped D6, finished
            assert sum(p["real"] for p in d["plans"]) == 1 and d["retired_lap"] is None and d["actual"] >= 1
            assert all({"compounds", "stops", "place", "points", "real"} == set(p) for p in d["plans"])
    assert by["D5"]["plans"] == [] and by["D5"]["retired_lap"] == 20 and by["D5"]["actual"] is None


def test_driver_without_id_is_dropped():
    from app.strategy.whatif import build_race
    laps, grid, traffic, ids = race_world()
    got = build_race(laps, fit(), grid, traffic, {"D0": "id0"}, S=20)
    assert [d["abbr"] for d in got["drivers"]] == ["D0"]


def test_lapped_finisher_is_not_a_retirement():
    from app.strategy.whatif import build_race
    laps, grid, traffic, ids = race_world()
    d6 = next(d for d in build_race(laps, fit(), grid, traffic, ids, S=20)["drivers"] if d["abbr"] == "D6")
    assert d6["retired_lap"] is None and d6["actual"] is not None and len(d6["plans"]) >= 2
