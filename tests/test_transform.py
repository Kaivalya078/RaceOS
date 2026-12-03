import numpy as np
import pandas as pd
import pytest

from app.ingestion.transform import (
    corner_rows,
    fastest_lap_numbers,
    lap_rows,
    result_rows,
    session_slug,
    telemetry_rows,
)

td = pd.Timedelta


def _laps(rows):
    base = {"LapTime": pd.NaT, "Sector1Time": pd.NaT, "Sector2Time": pd.NaT, "Sector3Time": pd.NaT,
            "Compound": "SOFT", "TyreLife": 1.0, "Stint": 1.0, "PitInTime": pd.NaT, "PitOutTime": pd.NaT,
            "TrackStatus": "1", "Deleted": False, "Position": np.nan}
    return pd.DataFrame([{**base, **r} for r in rows])


def test_session_slug_sprint_names():
    assert session_slug("Sprint Shootout") == session_slug("Sprint Qualifying") == "sq"
    assert session_slug("Race") == "race"
    with pytest.raises(ValueError):
        session_slug("Testing")


def test_fastest_lap_skips_drivers_without_timed_laps():
    laps = _laps([
        {"Driver": "VER", "LapNumber": 1, "LapTime": td(seconds=90.0)},
        {"Driver": "VER", "LapNumber": 2, "LapTime": td(seconds=89.5)},
        {"Driver": "NOR", "LapNumber": 1},
        {"Driver": "LEC", "LapNumber": 2, "LapTime": td(seconds=88.0), "Deleted": True},
        {"Driver": "LEC", "LapNumber": 3, "LapTime": td(seconds=89.9)},
    ])
    assert fastest_lap_numbers(laps) == {"VER": 2, "LEC": 3}


def test_lap_rows_converts_times_and_position():
    laps = _laps([
        {"Driver": "VER", "LapNumber": 1, "LapTime": td(seconds=91.0), "Position": 1.0},
        {"Driver": "VER", "LapNumber": 2, "LapTime": td(seconds=90.123)},
    ])
    rows = lap_rows(laps, session_id=7)
    assert rows[1]["lap_time"] == pytest.approx(90.123)
    assert rows[0]["position"] == 1 and rows[1]["position"] is None
    assert rows[1]["is_fastest"] is True and rows[0]["is_fastest"] is False
    assert rows[0]["session_id"] == 7 and rows[0]["driver_id"] == "VER"


def test_result_rows_gap_and_color():
    res = pd.DataFrame([
        {"Abbreviation": "VER", "FullName": "Max Verstappen", "TeamName": "Red Bull Racing", "TeamColor": "4781D7",
         "Position": 1.0, "ClassifiedPosition": "1", "GridPosition": 1.0, "Status": "Finished", "Points": 25.0,
         "Time": td(hours=1, minutes=26, seconds=7.469), "Q1": pd.NaT, "Q2": pd.NaT, "Q3": pd.NaT},
        {"Abbreviation": "PIA", "FullName": "Oscar Piastri", "TeamName": "McLaren", "TeamColor": "",
         "Position": 2.0, "ClassifiedPosition": "2", "GridPosition": 3.0, "Status": "Finished", "Points": 18.0,
         "Time": td(seconds=12.594), "Q1": pd.NaT, "Q2": pd.NaT, "Q3": pd.NaT},
    ])
    rows = result_rows(res, session_id=3)
    assert rows[0]["time_s"] == pytest.approx(5167.469)
    assert rows[1]["time_s"] == pytest.approx(12.594)
    assert rows[0]["team_color"] == "#4781D7"
    assert rows[1]["team_color"] == "#8b8f94"
    assert rows[1]["grid"] == 3 and rows[1]["position"] == 2


def test_telemetry_rows_drops_nan_positions():
    tel = pd.DataFrame({
        "Time": [td(seconds=i * 0.25) for i in range(10)],
        "Distance": np.arange(10) * 10.0, "Speed": 200.0, "Throttle": 100.0, "Brake": False,
        "nGear": 7, "RPM": 11000, "DRS": 0,
        "X": [0, 1, np.nan, 3, 4, np.nan, 6, 7, np.nan, 9], "Y": 0.0,
    })
    out = telemetry_rows(tel, lap_id=42)
    assert len(out) == 7
    assert (out["lap_id"] == 42).all()
    assert out["timestamp"].iloc[1] == pytest.approx(0.25)


def test_corner_rows_distance_from_nearest_sample():
    xs = np.arange(0, 1001, 10.0)
    ref = pd.DataFrame({"X": xs, "Y": 0.0, "Distance": xs / 10})
    corners = pd.DataFrame([{"Number": 1, "Letter": "", "X": 505.0, "Y": 3.0}])
    rows = corner_rows(corners, ref)
    assert rows[0]["n"] == "1"
    assert rows[0]["d"] in (50.0, 51.0)


def test_lap_validity_is_timed_and_not_deleted_whatever_the_flags():
    # FastF1 concatenates every track status seen in a lap ("12" = green then yellow)
    laps = _laps([
        {"Driver": "VER", "LapNumber": 1, "LapTime": td(seconds=77.7), "TrackStatus": "12"},
        {"Driver": "VER", "LapNumber": 2, "LapTime": td(seconds=78.3), "TrackStatus": "1"},
        {"Driver": "VER", "LapNumber": 3, "LapTime": td(seconds=77.0), "Deleted": True},
        {"Driver": "VER", "LapNumber": 4},
    ])
    assert [r["is_valid"] for r in lap_rows(laps, 1)] == [True, True, False, False]
