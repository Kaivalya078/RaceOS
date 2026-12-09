from dataclasses import replace

import numpy as np
import pytest

from app.strategy.choose import F1_POINTS, candidates, fictitious_play
from app.strategy.field import Car, Traffic
from app.strategy.plans import MIN_STINT
from tests.test_strategy_plans import fit

N = 50
TRAFFIC = Traffic(dirty_loss=0.3, pass_margin=1.2, pass_p=0.3)


def stints_of(plan):
    edges = [0, *plan[1], N]
    return list(zip(plan[0], np.diff(edges), strict=True))


def test_candidates_legal_and_capped():
    f = fit()
    f = replace(f, tyres={c: replace(t, life=22.0 if c == "HARD" else np.inf) for c, t in f.tyres.items()})
    cands = candidates(f, 15)
    assert 0 < len(cands) <= 15 and len(set(cands)) == len(cands)
    for plan in cands:
        for comp, n in stints_of(plan):
            assert n >= MIN_STINT and n <= f.tyres[comp].life
        assert len(set(plan[0])) >= 2
    no_soft = replace(f, tyres={c: t for c, t in f.tyres.items() if c != "SOFT"})
    assert all("SOFT" not in plan[0] for plan in candidates(no_soft, 15))


def cars(n=6):
    plan = (("MEDIUM", "HARD"), (25,))
    return [Car(f"D{i}", i + 1, 0.15 * i, *plan) for i in range(n)]


def play(f, rounds=3, **kw):
    off = np.zeros((30, N), bool)
    cands = candidates(f, 15)
    p = fictitious_play(f, cars(), TRAFFIC, cands, off, off, np.random.default_rng(0), rounds=rounds, **kw)
    return cands, p


def test_fictitious_play_rows_sum_to_one():
    cands, p = play(fit())
    assert p.shape == (6, len(cands)) and np.allclose(p.sum(1), 1.0) and (p >= 0).all()


def test_fictitious_play_drops_dominated_plans():
    # Soft is a second slower and wears half a second a lap: never worth it
    cands, p = play(fit(soft=(1.0, 0.5)), rounds=8, eta=2.0)
    soft = np.array(["SOFT" in plan[0] for plan in cands])
    assert (p[:, soft].sum(1) < 0.05).all()


def test_f1_points():
    assert F1_POINTS[0] == 25 and sum(F1_POINTS) == 101 and len(F1_POINTS) == 10


def test_score_race():
    from app.strategy.field_backtest import score_race
    mh, sh, mhh = (("MEDIUM", "HARD"), (25,)), (("SOFT", "HARD"), (18,)), (("MEDIUM", "HARD", "HARD"), (15, 35))
    cands = [mh, sh, mhh, (("MEDIUM", "HARD"), (30,))]  # a second MH: probability adds up by compound sequence
    spread = np.array([[0.30, 0.20, 0.10, 0.40],   # car 0 (the winner): MH 0.70, SH 0.20, MHH 0.10
                       [0.25, 0.25, 0.25, 0.25]])
    real = [mh[0], mhh[0]]
    got = score_race(spread, cands, real, 0)
    assert got["top1"] and got["top3"]
    assert got["logp"] == pytest.approx(np.mean([np.log(0.70), np.log(0.25)]))
    assert not score_race(spread, cands, [sh[0], mhh[0]], 0)["top1"]
    assert score_race(spread, cands, [sh[0], mhh[0]], 0)["top3"]  # SH is the winner car's second sequence
    off = score_race(spread, cands, [("HARD", "SOFT"), mhh[0]], 0)  # not a candidate: floored at 1e-3
    assert not off["top3"] and off["logp"] == pytest.approx(np.mean([np.log(1e-3), np.log(0.25)]))
