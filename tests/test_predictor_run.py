from pathlib import Path

import pytest

from app.predictor.run import export_predictions, site_json

M = {"winner": 50.0, "podium": 2.0, "mae": 3.0, "rho": 0.7}


def call(pos, p):
    return {"pos": pos, "p_win": p, "p_podium": 0.9, "p_points": 1.0, "why": ["team form"]}


def race(rid, p_top, top_wins):
    a_actual, b_actual = (1, 2) if top_wins else (2, 1)
    return {"race_id": rid, "year": 2025, "round": rid, "date": f"2025-0{rid}-01", "rows": [
        {"driver": "a", "team": "t", "grid": 1, "qpos": 1, "actual": a_actual, "dnf": False,
         "fri": call(1, p_top), "sat": call(1, p_top)},
        {"driver": "b", "team": "t", "grid": 2, "qpos": 2, "actual": b_actual, "dnf": False,
         "fri": call(2, 1 - p_top), "sat": call(2, 1 - p_top)}]}


def results(nxt=None):
    return {"summary": {"fri": {"model": M}, "sat": {"model": M}}, "prob": {}, "calibration": {},
            "races": [race(1, 0.7, True), race(2, 0.65, False), race(3, 0.55, True)], "next": nxt}


BY_RACE = {i: {"year": 2025, "slug": f"r{i}", "name": f"Race {i}"} for i in range(1, 5)}


def test_site_json_counts_sure_calls():
    pred, pages = site_json(results(), BY_RACE)
    assert pred["sure"]["sat"] == {"n": 2, "hit": 1}
    assert pred["races"][0]["sat"] == {"driver": "a", "p": 0.7} and pred["races"][0]["winner"] == "a"
    assert pages[(2025, "r2")]["metrics"]["sat"]["winner"] == 0


def test_next_friday_only():
    nxt = {"race_id": 4, "year": 2025, "round": 4, "date": "2025-04-01", "calls": ["fri"], "rows": [
        {"driver": "a", "team": "t", "grid": None, "qpos": None, "actual": None, "dnf": False,
         "fri": call(1, 0.6), "sat": None}]}
    pred, pages = site_json(results(nxt), BY_RACE)
    assert pred["next"] == {"year": 2025, "slug": "r4", "name": "Race 4", "calls": ["fri"]}
    page = pages[(2025, "r4")]
    assert page["calls"] == ["fri"] and page["rows"][0]["sat"] is None and "metrics" not in page


def test_missing_results_exits(tmp_path: Path):
    with pytest.raises(SystemExit):
        export_predictions(None, tmp_path, BY_RACE, results=tmp_path / "nope.json")


def test_called_driver_is_pos_1_not_max_p_win():
    r = race(9, 0.5, True)
    r["rows"][0]["sat"]["p_win"], r["rows"][1]["sat"]["p_win"] = 0.320, 0.324  # pos 1 has slightly lower p_win
    pred, _ = site_json({**results(), "races": [r]}, {**BY_RACE, 9: {"year": 2025, "slug": "r9", "name": "R9"}})
    assert pred["races"][0]["sat"]["driver"] == "a"
