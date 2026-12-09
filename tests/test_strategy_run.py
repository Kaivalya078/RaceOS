import json

from app.strategy.run import export_strategy


def _race(rid, year, rnd, sim, n):
    return {"race_id": rid, "year": year, "round": rnd, "circuit": "x", "laps": 50, "sc_laps": [3], "vsc_laps": [],
            "replay": {"sim": sim, "grid": 2.0, "alone": 1.0, "n": n},
            "drivers": [{"driver": "max-verstappen", "abbr": "VER", "grid": 1, "actual": 1, "retired_lap": None,
                         "sim_place": 1.2, "plans": []}]}


def _field(*flags):
    return {"eta": 0.5, "races": [{"top1": a, "top3": b, "logp": lp, "mh": c, "top3_fixed": d, "mode": e,
                                   "hist_logp": h, "phase_a": f} for a, b, lp, c, d, e, h, f in flags]}


def _files(tmp_path, races, field=None):
    w, f = tmp_path / "whatif.json", tmp_path / "field.json"
    w.write_text(json.dumps({"races": races}), encoding="utf-8")
    if field is not None:
        f.write_text(json.dumps(field), encoding="utf-8")
    return w, f


BY_RACE = {"r1": {"year": 2024, "round": 2, "slug": "2-bahrain", "name": "Bahrain GP"},
           "r2": {"year": 2024, "round": 1, "slug": "1-melbourne", "name": "Australian GP"}}


def test_writes_pages_and_index(tmp_path):
    w, f = _files(tmp_path, [_race("r1", 2024, 2, 1.0, 10), _race("r2", 2024, 1, 2.0, 30)])
    out = tmp_path / "out"
    assert export_strategy(out, BY_RACE, w, f) == 2
    page = json.loads((out / "whatif" / "2024" / "2-bahrain.json").read_text(encoding="utf-8"))
    assert page["race"] == {"year": 2024, "slug": "2-bahrain", "name": "Bahrain GP"}
    assert page["laps"] == 50 and page["sc_laps"] == [3] and page["drivers"][0]["driver"] == "max-verstappen"
    idx = json.loads((out / "strategy.json").read_text(encoding="utf-8"))
    assert [r["slug"] for r in idx["races"]] == ["1-melbourne", "2-bahrain"]  # by round
    assert idx["races"][1]["sim_error"] == 1.0
    assert idx["replay"]["sim"] == 1.75 and idx["replay"]["n"] == 40  # (1.0*10 + 2.0*30) / 40


def test_missing_whatif_warns_not_exits(tmp_path, capsys):
    out = tmp_path / "out"
    assert export_strategy(out, BY_RACE, tmp_path / "nope.json", tmp_path / "nope2.json") == 0
    assert not out.exists() and "strategy" in capsys.readouterr().out


def test_verdict_summed_from_field_results(tmp_path):
    field = _field((True, True, -4.0, True, False, True, -3.0, False),
                   (False, True, -5.0, False, True, False, -4.0, True))
    w, f = _files(tmp_path, [_race("r1", 2024, 2, 1.0, 10)], field)
    export_strategy(tmp_path / "out", BY_RACE, w, f)
    v = json.loads((tmp_path / "out" / "strategy.json").read_text(encoding="utf-8"))["verdict"]
    assert v == {"n": 2, "eta": 0.5, "sim": {"top1": 1, "top3": 2, "logp": -4.5}, "phase_a": 1, "mh": 1,
                 "top3_fixed": 1, "mode": 1, "hist_logp": -3.5}


def test_missing_field_results_gives_null_verdict(tmp_path):
    w, f = _files(tmp_path, [_race("r1", 2024, 2, 1.0, 10)])
    export_strategy(tmp_path / "out", BY_RACE, w, f)
    assert json.loads((tmp_path / "out" / "strategy.json").read_text(encoding="utf-8"))["verdict"] is None


def test_unknown_race_id_skipped(tmp_path):
    w, f = _files(tmp_path, [_race("r1", 2024, 2, 1.0, 10), _race("zz", 2024, 9, 1.0, 10)])
    assert export_strategy(tmp_path / "out", BY_RACE, w, f) == 1
    assert len(json.loads((tmp_path / "out" / "strategy.json").read_text(encoding="utf-8"))["races"]) == 1


def test_race_with_no_finishers_does_not_break_totals(tmp_path):
    bad = _race("r1", 2024, 2, None, 0)
    bad["replay"] = {"sim": None, "grid": None, "alone": None, "n": 0}
    w, f = _files(tmp_path, [bad, _race("r2", 2024, 1, 2.0, 30)])
    export_strategy(tmp_path / "out", BY_RACE, w, f)
    idx = json.loads((tmp_path / "out" / "strategy.json").read_text(encoding="utf-8"))
    assert idx["replay"]["sim"] == 2.0 and idx["races"][1]["sim_error"] is None
