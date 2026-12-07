import numpy as np

from app.predictor.sim import simulate, win_prob


def test_probabilities_sum():
    s = np.random.default_rng(1).normal(size=20)
    r = simulate(s, 1.0)
    assert abs(r["p_win"].sum() - 1) < 1e-9
    assert abs(r["p_podium"].sum() - 3) < 1e-9
    assert abs(r["p_points"].sum() - 10) < 1e-9


def test_small_field():
    r = simulate(np.arange(6.0), 1.0)
    assert (r["p_points"] == 1.0).all()
    assert abs(r["p_podium"].sum() - 3) < 1e-9


def test_matches_softmax():
    s = np.random.default_rng(2).normal(size=10)
    assert np.abs(simulate(s, 1.0)["p_win"] - win_prob(s, 1.0)).max() < 0.02


def test_temperature():
    s = np.arange(10.0)
    assert simulate(s, 5.0)["p_win"][-1] < simulate(s, 0.5)["p_win"][-1]


def test_exp_pos_ordering():
    e = simulate(np.arange(8.0), 1.0)["exp_pos"]
    assert (np.diff(e) < 0).all()


def test_deterministic():
    s = np.arange(5.0)
    a, b = simulate(s, 1.0), simulate(s, 1.0)
    assert all((a[k] == b[k]).all() for k in a)
