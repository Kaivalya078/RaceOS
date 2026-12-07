import numpy as np
import pandas as pd
import pytest

from app.export.build import (
    align_distance,
    encode_telemetry,
    event_slug,
    key_facts,
    ordinal,
    practice_rows,
    reference_lap,
    story,
)


def r(code, name, pos, grid, time_s=None, status="Finished", classified=None, **q):
    return {"driver_id": code, "full_name": name, "position": pos, "grid": grid, "time_s": time_s,
            "status": status, "classified_position": classified if classified is not None else str(pos),
            "q1_s": q.get("q1"), "q2_s": q.get("q2"), "q3_s": q.get("q3")}


ABU = [
    r("VER", "Max Verstappen", 1, 1, 5167.469),
    r("PIA", "Oscar Piastri", 2, 3, 12.594),
    r("NOR", "Lando Norris", 3, 2, 16.572),
    r("HAM", "Lewis Hamilton", 8, 16, 72.670),
    r("HUL", "Nico Hülkenberg", 9, 18, 79.014),
    r("HAD", "Isack Hadjar", 17, 9, None, status="Lapped"),
]


def test_ordinal():
    got = [ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 101, 111)]
    assert got == ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "23rd", "101st", "111th"]


def test_event_slug():
    assert event_slug(24, "Abu Dhabi Grand Prix") == "24-abu-dhabi"
    assert event_slug(3, "São Paulo Grand Prix") == "03-sao-paulo"


def test_story_race_from_pole():
    assert story(ABU, "race") == ("Verstappen won from pole, 12.6 seconds clear of Piastri. "
                                  "Hülkenberg made up the most ground, from 18th on the grid to 9th.")


def test_story_race_winner_not_from_pole():
    rows = [r("PIA", "Oscar Piastri", 1, 3, 5000.0), r("VER", "Max Verstappen", 2, 1, 2.5)]
    assert story(rows, "race").startswith("Piastri won from 3rd on the grid, 2.5 seconds clear of Verstappen.")


def test_story_race_no_gains():
    rows = [r("VER", "Max Verstappen", 1, 1, 5000.0), r("NOR", "Lando Norris", 2, 2, 3.0)]
    assert story(rows, "race") == "Verstappen won from pole, 3.0 seconds clear of Norris."


def test_key_facts_pit_lane_start_and_dnf():
    rows = [r(f"D{i:02d}", f"Driver {i:02d}", i, i) for i in range(1, 21)]
    rows[11] = r("PIT", "Pit Lane", 12, 0)                                   # started from pit lane → grid 20
    rows[19] = r("DNF", "Did Notfinish", 20, 4, status="Retired", classified="R")  # would lose 16 if counted
    rows[0] = r("WIN", "Win Ner", 1, 2, 5000.0)
    rows[1] = r("SEC", "Sec Ond", 2, 3, 1.0)
    rows[2] = r("LOS", "Lo Ser", 3, 1, 9.0)
    f = key_facts(rows, "race")
    assert f["most_gained"] == {"code": "PIT", "grid": 20, "pos": 12}
    assert f["most_lost"] == {"code": "LOS", "grid": 1, "pos": 3}


def test_story_qualifying_with_missing_times():
    rows = [r("VER", "Max Verstappen", 1, None, q1=83.0, q2=82.6, q3=82.207),
            r("NOR", "Lando Norris", 2, None, q1=83.1, q2=82.7, q3=82.408),
            r("STR", "Lance Stroll", 20, None)]
    assert story(rows, "q") == "Verstappen took pole, 0.201 seconds ahead of Norris."


def test_story_practice():
    rows = [r("NOR", "Lando Norris", 1, None, 83.5), r("VER", "Max Verstappen", 2, None, 83.75)]
    assert story(rows, "fp2") == "Norris was fastest, 0.250 seconds ahead of Verstappen."


def test_align_distance_hits_corner_anchors():
    x = np.linspace(0, 1000, 401)
    y = np.zeros_like(x)
    d = x / 10 * 1.02
    corners = [{"x": 300.0, "y": 0.0, "d": 30.0}, {"x": 700.0, "y": 0.0, "d": 70.0}]
    out = align_distance(d, x, y, corners, lap_length=100.0)
    assert out[np.argmin(abs(x - 300))] == pytest.approx(30.0, abs=0.6)
    assert out[np.argmin(abs(x - 700))] == pytest.approx(70.0, abs=0.6)
    assert np.all(np.diff(out) >= 0)
    assert out[-1] == pytest.approx(100.0)


def _tel(n, lap_time):
    t = np.linspace(0, lap_time, n)
    return pd.DataFrame({"timestamp": t, "distance": t * 60, "speed": 200.0, "throttle": 100.0, "brake": 0.0,
                         "gear": 7, "rpm": 11000, "drs": 0, "x": t * 600, "y": 0.0})


def test_encode_telemetry_rejects_sparse_lap():
    assert encode_telemetry(_tel(100, 90.0), [], lap_length=5400.0, lap_time=90.0) is None
    enc = encode_telemetry(_tel(400, 90.0), [], lap_length=5400.0, lap_time=90.0)
    assert len({len(v) for v in enc.values()}) == 1 and len(enc["t"]) == 400
    assert enc["d"][-1] == pytest.approx(5400.0)


def test_encode_telemetry_is_slim():
    enc = encode_telemetry(_tel(400, 90.0), [], lap_length=5400.0, lap_time=90.0)
    assert "rpm" not in enc and "drs" not in enc
    assert all(isinstance(v, int) for v in enc["x"][:5] + enc["y"][:5])


def test_key_facts_non_starter_is_not_counted():
    rows = [r(f"D{i:02d}", f"Driver {i:02d}", i, i) for i in range(1, 20)]
    rows[11] = r("PIT", "Pit Lane", 12, 0)                          # pit-lane start among 19 starters → grid 19
    rows.append(r("DNS", "Did Notstart", None, 0, status="Did not start", classified="W"))
    assert key_facts(rows, "race")["most_gained"] == {"code": "PIT", "grid": 19, "pos": 12}


def test_practice_rows_keep_drivers_without_a_timed_lap():
    meta = {c: {"driver_id": c, "full_name": c} for c in ("NOR", "VER", "BEA")}
    rows = practice_rows([("VER", 83.75), ("NOR", 83.5)], meta)
    assert [(x["driver_id"], x["position"], x["time_s"]) for x in rows] == [
        ("NOR", 1, 83.5), ("VER", 2, 83.75), ("BEA", None, None)]


def test_reference_lap_skips_fastest_without_telemetry():
    assert reference_lap([(11, 82.1), (12, 82.2), (13, 82.3)], {12, 13}) == 12
    assert reference_lap([(11, 82.1)], set()) is None


def test_site_sessions_drops_training_seasons():
    from export import site_sessions
    df = pd.DataFrame({"year": [2018, 2024, 2025, 2026]})
    assert site_sessions(df)["year"].tolist() == [2025, 2026]
