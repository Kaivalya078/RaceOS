import json
import math

import numpy as np
import pandas as pd

from app.predictor.features import SAT
from app.predictor.model import (
    PHRASE,
    Config,
    baseline_order,
    calibration,
    fit,
    group_weights,
    pl_nll,
    predict,
    prob_metrics,
    race_metrics,
    tune_T,
    walk_forward,
)

CFG = Config(max_depth=3, learning_rate=0.1, n_estimators=100, objective="rank:pairwise", half_life=math.inf)


def synthetic(n_races=40, n=10, seed=0):
    """Finishing order = grid order; every other input is noise."""
    rng = np.random.default_rng(seed)
    rows = []
    for r in range(n_races):
        grid = rng.permutation(n) + 1
        for i in range(n):
            rows.append({"race_id": r, "date": f"{2020 + r // 30}-{1 + r % 30 // 28:02d}-{1 + r % 28:02d}",
                         "year": 2020 + r // 30, "round": r, "driver_id": f"d{i}", "constructor_id": f"t{i // 2}",
                         **{f: rng.normal() for f in SAT}, "grid": grid[i], "qpos": grid[i], "field": n,
                         "order": float(grid[i])})
    return pd.DataFrame(rows)


def test_ranker_learns_grid_order():
    df = synthetic()
    p = predict(fit(df[df.race_id < 35], SAT, CFG), df[df.race_id >= 35], SAT, 1.0)
    for _rid, g in p.groupby("race_id"):
        assert sorted(g.pred_pos) == list(range(1, 11))
        assert abs(g.p_win.sum() - 1) < 1e-9
        assert race_metrics(list(g.sort_values("pred_pos").driver_id),
                            list(g.sort_values("order").driver_id))["rho"] > 0.9


def test_recency_weight_per_group():
    df = pd.DataFrame({"race_id": [1, 1, 2, 3], "date": ["2020-01-01"] * 2 + ["2020-02-01", "2021-01-01"],
                       "year": [2020, 2020, 2020, 2021]})
    assert list(group_weights(df, 1.0)) == [0.5, 0.5, 1.0]
    assert list(group_weights(df, math.inf)) == [1.0, 1.0, 1.0]


def test_reasons_are_phrases():
    df = synthetic()
    p = predict(fit(df[df.race_id < 35], SAT, CFG), df[df.race_id >= 35], SAT, 1.0)
    assert all(len(w) <= 2 and set(w) <= set(PHRASE.values()) for w in p.why)
    assert set(SAT) <= set(PHRASE)


def test_prob_metrics():
    assert prob_metrics(np.array([1.0, 0, 0]), np.array([1, 0, 0])) == {"logloss": 0.0, "brier": 0.0}
    u = prob_metrics(np.full(4, 0.25), np.array([0, 1, 0, 0]))
    assert abs(u["logloss"] - math.log(4)) < 1e-9


def test_calibration_bins():
    rows = calibration(np.array([.05, .05, .95, .95]), np.array([0, 0, 1, 1]))
    assert [(r[2], r[4]) for r in rows] == [(2, 0.0), (2, 1.0)]


def test_tune_T_prefers_sharp_when_scores_right():
    scores = [np.array([3.0, 0.0, -1.0, -2.0])] * 20
    assert tune_T(scores, [0] * 20) <= 1.0


def test_walk_forward_never_trains_on_the_race_or_later():
    df = synthetic()
    preds = walk_forward(df, [2021], SAT, CFG)
    assert preds and all(p["trained_until"] < p["date"] for p in preds)
    assert {p["race_id"] for p in preds} == set(df[df.year == 2021].race_id)


def test_metrics_for_a_perfect_prediction_and_the_baselines():
    order = ["a", "b", "c", "d"]
    assert race_metrics(order, order) == {"winner": 1, "podium": 3, "mae": 0.0, "rho": 1.0}
    g = pd.DataFrame({"driver_id": ["a", "b", "c"], "grid": [3, 1, 2], "qpos": [np.nan, 1, 2],
                      "fp_best_pct": [0.0, 0.5, np.nan], "prev_order": [2, np.nan, 1]})
    assert baseline_order(g, "grid") == ["b", "c", "a"]
    assert baseline_order(g, "qpos") == ["b", "c", "a"]
    assert baseline_order(g, "fp_best_pct") == ["a", "b", "c"]
    assert baseline_order(g, "prev_order") == ["c", "a", "b"]


LIN = Config(kind="linear", lam=1.0, K=1)


def test_linear_pl_learns_grid_order():
    df = synthetic()
    p = predict(fit(df[df.race_id < 35], SAT, LIN), df[df.race_id >= 35], SAT, 1.0)
    for _rid, g in p.groupby("race_id"):
        assert abs(g.p_win.sum() - 1) < 1e-9
        assert race_metrics(list(g.sort_values("pred_pos").driver_id),
                            list(g.sort_values("order").driver_id))["rho"] > 0.9
    assert all(set(w) <= set(PHRASE.values()) for w in p.why)


def test_linear_pl_gradient_matches_numeric():
    rng = np.random.default_rng(0)
    races = [rng.normal(size=(6, 3)) for _ in range(4)]
    w = rng.normal(size=3)
    f, g = pl_nll(w, races, lam=0.5, K=3)
    eps = 1e-6
    num = [(pl_nll(w + eps * np.eye(3)[i], races, 0.5, 3)[0] - pl_nll(w - eps * np.eye(3)[i], races, 0.5, 3)[0])
           / (2 * eps) for i in range(3)]
    assert np.allclose(g, num, atol=1e-5)


def test_linear_save_model(tmp_path):
    df = synthetic()
    m = fit(df, SAT, LIN)
    m.save_model(tmp_path / "m.json")
    saved = json.loads((tmp_path / "m.json").read_text())
    assert set(saved["weights"]) == set(SAT)


def test_pred_pos_follows_score_exactly_on_near_ties():
    from app.predictor.model import LinearPL
    n = 20
    df = pd.DataFrame({"race_id": 0, "driver_id": [f"d{i}" for i in range(n)], "grid": 1.0,
                       **{f: 0.0 for f in SAT}})
    df["qpos"] = np.arange(n) * 1e-4  # near-tied scores, strictly ordered
    m = LinearPL(1.0, 1)
    m.feats, m.mu, m.sd = SAT, np.zeros(len(SAT)), np.ones(len(SAT))
    m.w = np.array([1.0 if f == "qpos" else 0.0 for f in SAT])
    p = predict(m, df, SAT, 1.0)
    assert list(p.sort_values("pred_pos").driver_id) == list(p.sort_values("score", ascending=False).driver_id)
