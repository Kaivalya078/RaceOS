import itertools

import numpy as np
import pytest

from app.strategy.model import Fit, Tyre
from app.strategy.plans import MIN_STINT, families, green_costs, plan_time, simulate, timelines


def fit(N=50, p_sc=0.0, soft=(-1.0, 0.25), hard=(0.6, 0.02), pit=22.0):
    return Fit(base=90, fuel=0.05, N=N, pit_loss=pit, p_sc=p_sc, p_vsc=0.0, tyres={
        "SOFT": Tyre(soft[0], soft[1], 99, 0, 100), "MEDIUM": Tyre(0, 0.08, 30, 0.01, 100),
        "HARD": Tyre(hard[0], hard[1], 99, 0, 100)})


def test_families_legal():
    fams = families(60)
    assert all(len(set(f)) >= 2 and 2 <= len(f) <= 4 for f in fams)
    assert ("SOFT", "MEDIUM") in fams and ("MEDIUM", "HARD", "MEDIUM") in fams


def test_green_optimum_simple():
    f = fit(soft=(-3.0, 0.5), hard=(0.0, 0.0))
    stops, cost = green_costs(f, ("SOFT", "HARD"))
    best = stops[np.argmin(cost)][0]
    brute = min(range(MIN_STINT, 50 - MIN_STINT + 1),
                key=lambda s: plan_time(f, ("SOFT", "HARD"), [s]))
    assert best == brute and best < 15


def test_search_equals_brute_force():
    f = fit(N=30)
    for fam in [("SOFT", "HARD"), ("MEDIUM", "SOFT", "HARD"), ("SOFT", "MEDIUM", "SOFT", "HARD")]:
        stops, cost = green_costs(f, fam)
        k = len(fam) - 1
        brute = min(plan_time(f, fam, list(s)) for s in itertools.combinations(range(1, 30), k)
                    if all(b - a >= MIN_STINT for a, b in zip((0, *s), (*s, 30), strict=True)))
        assert cost.min() == pytest.approx(brute)


def test_timelines_shape_and_length():
    sc, vsc = timelines(50, 0.02, 0.01, n=2000)
    assert sc.shape == (2000, 50) and vsc.shape == (2000, 50)
    assert not (sc & vsc).any()
    assert 0 < sc.mean() < 0.2


def test_best_pct_sums_to_100():
    res = simulate(fit(p_sc=0.03), 50, n=2000)
    assert len(res) <= 4
    assert sum(r["best_pct"] for r in res) <= 100.0 + 1e-6
    assert res[0]["delta_s"] == 0 or res[0]["best_pct"] > 0


def test_sc_favours_more_stops():
    calm = {(r["stops"]): r["best_pct"] for r in simulate(fit(p_sc=0.0, soft=(-0.6, 0.06)), 50, n=2000)}
    wild = {(r["stops"]): r["best_pct"] for r in simulate(fit(p_sc=0.15, soft=(-0.6, 0.06)), 50, n=2000)}
    assert max(calm, key=calm.get) == 1
    assert wild.get(2, 0) + wild.get(3, 0) > calm.get(2, 0) + calm.get(3, 0)


def test_short_race():
    f = fit(N=19)
    for fam in families(19):
        stops, _ = green_costs(f, fam)
        assert len(fam) <= 3
        for s in stops:
            edges = (0, *s, 19)
            assert all(b - a >= MIN_STINT for a, b in zip(edges, edges[1:], strict=False))
    assert simulate(f, 19, n=500)


def test_plan_time_sc_stop_is_cheaper():
    f = fit()
    green = plan_time(f, ("MEDIUM", "HARD"), [20])
    assert plan_time(f, ("MEDIUM", "HARD"), [20], {20: "sc"}) == pytest.approx(green - 11.0)
    assert plan_time(f, ("MEDIUM", "HARD"), [20], {21: "vsc"}) == pytest.approx(green - 22 * 0.3)


def test_tyre_life_caps_stints():
    f = fit(soft=(-3.0, 0.0), hard=(0.0, 0.0))
    f.tyres["SOFT"].life = 12
    stops, _ = green_costs(f, ("SOFT", "HARD"))
    assert len(stops) and stops[:, 0].max() <= 12
    stops, _ = green_costs(f, ("HARD", "SOFT"))
    assert (50 - stops[:, 0]).max() <= 12
