import numpy as np
import pandas as pd

from app.strategy.train import before_fit, build_history, verdicts
from tests.test_strategy_model import synth
from tests.test_strategy_plans import fit


def race(seed, shift=0.0):
    d = synth(seed)
    d["lap_time"] += shift * (1 + d.tyre_age / 10)  # changes wear too, not just the level
    nxt = d.groupby("abbr").stint_number.shift(-1)
    d.loc[nxt > d.stint_number, "pit_in_time"] = 1.0
    d.loc[d.groupby("abbr").stint_number.diff() > 0, "pit_out_time"] = 2.0
    d.loc[d.pit_in_time.notna() | d.pit_out_time.notna(), "lap_time"] += 11.0
    return d


def setup(shift=0.0):
    keys = [(2022, 1), (2023, 1), (2023, 2), (2024, 1)]
    races = {k: race(i, shift if k == (2024, 1) else 0.0) for i, k in enumerate(keys)}
    meta = {k: {"circuit_id": "x" if k[1] == 1 else "y", "date": f"{k[0]}-0{k[1]}-01", "laps": 50} for k in keys}
    return build_history(races, meta)


def practice():
    p = synth(9)
    p = p[p.lap_number <= 30].assign(year=2024, round=1, session_type="fp2")
    return p


def test_before_fit_ignores_race_laps():
    a = before_fit((2024, 1), practice(), setup())
    b = before_fit((2024, 1), practice(), setup(shift=5.0))
    assert repr(a) == repr(b)
    assert a.N == 50 and not np.isnan(a.pit_loss) and not np.isnan(a.p_sc)


def test_before_fit_first_visit_uses_defaults():
    h = setup()
    h["meta"][(2024, 1)]["circuit_id"] = "new"
    f = before_fit((2024, 1), practice(), h)
    assert set(f.tyres) == {"SOFT", "MEDIUM", "HARD"} and not np.isnan(f.pit_loss)


def drive(abbr, plan, n_laps, t=90.0):
    rows, lap = [], 1
    for comp, st, end in plan:
        age = 1
        while lap <= min(end, n_laps):
            rows.append({"abbr": abbr, "lap_number": lap, "lap_time": t + 0.05 * age, "compound": comp,
                         "tyre_age": age, "stint_number": st, "is_valid": True, "pit_in_time": np.nan,
                         "pit_out_time": np.nan, "track_status": "1"})
            lap, age = lap + 1, age + 1
    d = pd.DataFrame(rows)
    for s in [e for _, _, e in plan[:-1] if e < n_laps]:
        d.loc[d.lap_number == s, "pit_in_time"] = 1.0
        d.loc[d.lap_number == s + 1, "pit_out_time"] = 2.0
    return d


def test_verdicts_skip_lapped_and_dnf():
    plan = (("MEDIUM", 1, 20), ("HARD", 2, 50))
    d = pd.concat([drive("A", plan, 50), drive("B", plan, 49), drive("C", plan, 15)], ignore_index=True)
    v = {x["driver"]: x for x in verdicts(d, fit(), 50)}
    assert v["A"]["lost_s"] is not None and v["A"]["lost_s"] >= 0 and v["A"]["actual_s"] > 0
    assert v["A"]["stop_laps"] == [20] and v["A"]["compounds"] == ["MEDIUM", "HARD"]
    assert v["B"]["lost_s"] is None and v["C"]["lost_s"] is None


def test_verdicts_penalty_stop_not_a_compound_change():
    d = drive("A", (("MEDIUM", 1, 20), ("HARD", 2, 50)), 50)
    d.loc[d.lap_number == 35, "pit_in_time"] = 1.0  # drive-through: in and out, same stint and tyres
    d.loc[d.lap_number == 36, "pit_out_time"] = 2.0
    v = verdicts(d, fit(), 50)[0]
    assert v["stop_laps"] == [20] and v["compounds"] == ["MEDIUM", "HARD"] and v["lost_s"] is not None


def test_verdicts_when_a_compound_was_never_raced():
    f = fit()
    f.tyres.pop("SOFT")
    d = drive("A", (("MEDIUM", 1, 20), ("HARD", 2, 50)), 50)
    assert verdicts(d, f, 50)[0]["lost_s"] is not None


def test_clean_runs_drops_cool_down_laps():
    from app.strategy.train import clean_runs
    r = pd.DataFrame({"run": [1] * 7 + [2] * 5,
                      "lap_time": [90, 90.2, 95, 90.1, 90.3, 90.2, 90.4] + [80, 85, 90, 95, 99]})
    k = clean_runs(r)
    assert k.lap_time.tolist() == [90, 90.2, 90.1, 90.3, 90.2, 90.4]


def test_wear_from_life():
    from dataclasses import replace

    from app.strategy.train import wear_from_life
    f = fit()
    lives = {"SOFT": 15.0, "MEDIUM": 30.0, "HARD": np.inf}
    f = replace(f, tyres={c: replace(t, life=lives[c], cliff_k=0.5) for c, t in f.tyres.items()})
    g = wear_from_life(f)
    assert g.tyres["SOFT"].deg == 2 * g.tyres["MEDIUM"].deg  # half the life, twice the wear
    assert g.tyres["HARD"].deg == f.tyres["HARD"].deg  # no limit: untouched
    assert all(t.cliff_k == 0 for t in g.tyres.values())
    one = replace(f, tyres={c: replace(t, life=np.inf if c != "SOFT" else 15.0) for c, t in f.tyres.items()})
    assert wear_from_life(one) is one  # a single limit says nothing about relative wear


def test_tyre_life_from_track_then_season():
    from app.strategy.train import tyre_life
    st = lambda comp, lens: pd.DataFrame({"compound": [comp] * len(lens), "start_lap": [1] * len(lens),  # noqa: E731
                                          "end_lap": lens})
    track = [(pd.concat([st("SOFT", [10] * 9 + [20]), st("HARD", [30] * 25)]), 50)]
    season = [(st("MEDIUM", [25] * 30), 50)]
    life = tyre_life(track, season, 60)
    assert life["SOFT"] == np.inf  # 10 stints anywhere is too few to set a limit
    assert life["HARD"] == 30  # enough at this track
    assert life["MEDIUM"] == 30  # season: half the race distance x 60 laps
    short = tyre_life([(st("HARD", [5] * 25), 50)], [], 60)
    assert short["HARD"] == 15  # never below a quarter of the race, so a 3-stop plan fits
