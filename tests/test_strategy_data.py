import numpy as np
import pandas as pd

from app.strategy.data import is_wet, lap_flags, stints, stops


def laps(abbr="VER", plan=(("MEDIUM", 1, 20),), n=None, t=90.0, status="1"):
    """Race laps for one driver: plan = (compound, stint_number, last lap) per stint."""
    rows, lap = [], 1
    for comp, st, end in plan:
        age = 1
        while lap <= end:
            rows.append({"abbr": abbr, "lap_number": lap, "lap_time": t, "compound": comp, "tyre_age": age,
                         "stint_number": st, "is_valid": True, "pit_in_time": np.nan, "pit_out_time": np.nan,
                         "track_status": status})
            lap, age = lap + 1, age + 1
    return pd.DataFrame(rows)


def pit(d, lap, abbr="VER"):
    d.loc[(d.abbr == abbr) & (d.lap_number == lap), "pit_in_time"] = 1.0
    d.loc[(d.abbr == abbr) & (d.lap_number == lap + 1), "pit_out_time"] = 2.0


def test_lap_flags_parse_combined_codes():
    f = lap_flags(pd.Series(["1", "41", "671", "124", "5", None]))
    assert f.sc.tolist() == [False, True, False, True, False, False]
    assert f.vsc.tolist() == [False, False, True, False, False, False]
    assert f.red.tolist() == [False, False, False, False, True, False]


def test_is_wet_threshold():
    d = laps(plan=(("MEDIUM", 1, 100),))
    d.loc[:8, "compound"] = "INTERMEDIATE"
    assert not is_wet(d)
    d.loc[:10, "compound"] = "INTERMEDIATE"
    assert is_wet(d)


def test_stints_merge_red_flag_same_compound():
    d = laps(plan=(("MEDIUM", 1, 10), ("MEDIUM", 2, 20), ("HARD", 3, 40)))
    pit(d, 20)
    s = stints(d)
    assert s[["compound", "start_lap", "end_lap"]].values.tolist() == [["MEDIUM", 1, 20], ["HARD", 21, 40]]


def test_stops_loss_and_neutral():
    d = pd.concat([laps(plan=(("MEDIUM", 1, 20), ("HARD", 2, 40))),
                   laps("HAM", plan=(("MEDIUM", 1, 30), ("HARD", 2, 40)))], ignore_index=True)
    pit(d, 20)
    pit(d, 30, "HAM")
    d.loc[(d.abbr == "VER") & (d.lap_number == 20), "lap_time"] = 105.0
    d.loc[(d.abbr == "VER") & (d.lap_number == 21), "lap_time"] = 107.0
    d.loc[(d.abbr == "HAM") & d.lap_number.isin([29, 30, 31]), "track_status"] = "41"
    s = stops(d).set_index("abbr")
    assert s.loc["VER", "lap"] == 20 and s.loc["VER", "loss_s"] == 32.0 and pd.isna(s.loc["VER", "neutral"])
    assert s.loc["HAM", "neutral"] == "sc"


def test_stops_skip_red_flag_change():
    d = laps(plan=(("MEDIUM", 1, 20), ("HARD", 2, 40)))
    pit(d, 20)
    d.loc[d.lap_number == 20, "track_status"] = "5"
    assert stops(d).empty
