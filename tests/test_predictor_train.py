import numpy as np
import pandas as pd

from app.predictor.data import abbr_map
from app.predictor.train import fold_split, race_rows


def test_abbr_map_drops_ambiguous(capsys):
    rows = [{"year": 2012, "abbr": "MSC", "driver_id": "michael-schumacher"},
            {"year": 2012, "abbr": "MSC", "driver_id": "mick-schumacher"},
            {"year": 2012, "abbr": "VET", "driver_id": "sebastian-vettel"},
            {"year": 2012, "abbr": "VET", "driver_id": "sebastian-vettel"}]
    m = abbr_map(rows)
    assert (2012, "MSC") not in m
    assert m[(2012, "VET")] == "sebastian-vettel"
    assert "MSC" in capsys.readouterr().out


def test_folds_never_see_validation_year():
    df = pd.DataFrame({"year": [2021, 2022, 2023, 2023], "race_id": [1, 2, 3, 4]})
    train, val = fold_split(df, 2023)
    assert train.year.max() < 2023 and set(val.year) == {2023}


def _pred(pos, p):
    return pd.DataFrame({"driver_id": ["a", "b"], "constructor_id": ["t", "t"], "grid": [2, 1], "qpos": [2, np.nan],
                         "order": [1.0, 2.0], "classified": [True, False], "pred_pos": pos, "p_win": p,
                         "p_podium": [1.0, 1.0], "p_points": [1.0, 1.0], "why": [["team form"], []]})


def test_results_rows_shape():
    rows = race_rows(_pred([2, 1], [0.4, 0.6]), _pred([1, 2], [0.7, 0.3]))
    a = next(r for r in rows if r["driver"] == "a")
    assert a == {"driver": "a", "team": "t", "grid": 2, "qpos": 2, "actual": 1, "dnf": False,
                 "fri": {"pos": 2, "p_win": 0.4, "p_podium": 1.0, "p_points": 1.0, "why": ["team form"]},
                 "sat": {"pos": 1, "p_win": 0.7, "p_podium": 1.0, "p_points": 1.0, "why": ["team form"]}}
    b = next(r for r in rows if r["driver"] == "b")
    assert b["dnf"] is True and b["qpos"] is None


def test_results_rows_friday_only_upcoming():
    fri = _pred([1, 2], [0.6, 0.4]).assign(order=np.nan, classified=None, grid=np.nan, qpos=np.nan)
    rows = race_rows(fri, None)
    assert all(r["sat"] is None and r["actual"] is None and r["dnf"] is False and r["grid"] is None for r in rows)
