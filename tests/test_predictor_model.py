import numpy as np
import pandas as pd

from app.predictor.features import FEATURES
from app.predictor.model import baseline_order, fit, importance, predict, race_metrics, walk_forward


def synthetic(n_races=40, n=10, seed=0):
    """Finishing order = grid order, plus noise features."""
    rng = np.random.default_rng(seed)
    rows = []
    for r in range(n_races):
        grid = rng.permutation(n) + 1
        for i in range(n):
            rows.append({"race_id": r, "date": f"2020-{1 + r // 28:02d}-{1 + r % 28:02d}", "year": 2020 + r // 30,
                         "round": r, "circuit_id": "c", "driver_id": f"d{i}", "constructor_id": f"t{i // 2}",
                         **{f: rng.normal() for f in FEATURES}, "grid": grid[i], "qpos": grid[i], "field": n,
                         "order": float(grid[i])})
    return pd.DataFrame(rows)


def test_model_learns_finish_equals_grid_and_ranks_within_the_race():
    df = synthetic()
    train, test = df[df.race_id < 35], df[df.race_id >= 35]
    p = predict(fit(train), test)
    for _rid, g in p.groupby("race_id"):
        assert sorted(g.pred_pos) == list(range(1, 11))
        assert race_metrics(list(g.sort_values("pred_pos").driver_id),
                            list(g.sort_values("order").driver_id))["rho"] > 0.9
    assert {"p_podium", "p_points"} <= set(p.columns)


def test_grid_is_the_most_important_input():
    df = synthetic()
    assert importance(fit(df), df)[0][0] in ("grid", "qpos")


def test_walk_forward_never_trains_on_the_race_or_later():
    df = synthetic()
    preds = walk_forward(df, years=[2021])
    assert preds and all(p["trained_until"] < p["date"] for p in preds)
    assert {p["race_id"] for p in preds} == set(df[df.year == 2021].race_id)


def test_metrics_for_a_perfect_prediction_and_the_grid_baseline():
    order = ["a", "b", "c", "d"]
    assert race_metrics(order, order) == {"winner": 1, "podium": 3, "mae": 0.0, "rho": 1.0}
    g = pd.DataFrame({"driver_id": ["a", "b", "c"], "grid": [3, 1, 2], "qpos": [np.nan, 1, 2]})
    assert baseline_order(g, "grid") == ["b", "c", "a"]
    assert baseline_order(g, "qpos") == ["b", "c", "a"]
