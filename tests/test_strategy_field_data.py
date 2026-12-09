import numpy as np
import pandas as pd
import pytest

from app.strategy.field_data import QUALI_SHARE, replay_inputs, weekend_pace
from tests.test_strategy_plans import fit
from tests.test_strategy_train import drive


def race():
    a = drive("A", (("MEDIUM", 1, 20), ("HARD", 2, 50)), 50)
    c = drive("C", (("MEDIUM", 1, 15),), 15)
    d = pd.concat([a, c], ignore_index=True)
    d.loc[(d.abbr == "A") & (d.lap_number == 10), "track_status"] = "4"  # safety car
    d.loc[(d.abbr == "A") & (d.lap_number == 30), "track_status"] = "6"  # virtual safety car
    return d


def test_replay_inputs_real_plans_and_flags():
    cars, sc, vsc = replay_inputs(race(), fit(), {"A": 1})
    a, c = {x.abbr: x for x in cars}["A"], {x.abbr: x for x in cars}["C"]
    assert a.compounds == ("MEDIUM", "HARD") and a.stops == (20,) and a.retire is None and a.grid == 1
    assert c.compounds == ("MEDIUM",) and c.stops == () and c.retire == 15
    assert c.grid == 2  # not on the grid list: slotted after the listed drivers
    assert sc.shape == vsc.shape == (1, 50) and sc[0, 9] and vsc[0, 29] and sc.sum() == 1 and vsc.sum() == 1


def test_replay_pace_is_median_centred():
    cars, _, _ = replay_inputs(race(), fit(), {"A": 1, "C": 2})
    assert sum(x.pace for x in cars) == pytest.approx(0.0, abs=1e-9)


def practice(offsets):
    rows = []
    for abbr, off in offsets.items():
        for lap in range(5, 17):
            age = lap - 4
            rows.append({"year": 2024, "round": 1, "session_type": "fp2", "abbr": abbr, "lap_number": lap,
                         "lap_time": 90 + off + fit().tyres["MEDIUM"].deg * age - 0.06 * lap, "compound": "MEDIUM",
                         "tyre_age": age, "stint_number": 1, "is_valid": True, "pit_in_time": np.nan,
                         "pit_out_time": np.nan, "track_status": "1"})
    return pd.DataFrame(rows)


def test_weekend_pace_fallbacks():
    q = {"D0": 80000.0, "D1": 80400.0, "D2": 81000.0}
    p = weekend_pace(practice({"D0": 0.0, "D1": 0.5}), q, fit(), ["D0", "D1", "D2", "D3"])
    assert p["D1"] - p["D0"] == pytest.approx(0.5, abs=0.05)  # practice long runs, 0.5 s apart
    assert p["D0"] + p["D1"] == pytest.approx(0.0, abs=0.05)  # centred on the field median
    assert p["D2"] == pytest.approx(QUALI_SHARE * 0.6)  # qualifying only: share of the gap to the median
    assert p["D3"] == 0.0  # neither
