import math

import pandas as pd

from app.predictor.features import FRI, QUALI, SAT, build_features


def row(race, driver, order, team="t1", grid=None, qpos=None, q=None, circuit="c1", classified=True, year=2020):
    return {"race_id": race, "date": f"{year}-01-{race:02d}", "year": year, "round": race, "circuit_id": circuit,
            "driver_id": driver, "abbr": driver.upper()[:3], "constructor_id": team, "grid": grid, "qpos": qpos,
            "qtime_ms": q, "order": order, "classified": classified}


def get(df, race, driver, col):
    return df[(df.race_id == race) & (df.driver_id == driver)][col].iloc[0]


def test_form_uses_only_earlier_races():
    rows = [row(1, "a", 1), row(1, "b", 2), row(2, "a", 3), row(2, "b", 1), row(3, "a", 2), row(3, "b", 1)]
    df = build_features(rows)
    assert math.isnan(get(df, 1, "a", "d_form5"))
    assert get(df, 2, "a", "d_form5") == 1.0
    assert get(df, 3, "a", "d_form5") == 2.0
    later = build_features(rows + [row(4, "a", 20)])
    assert get(later, 3, "a", "d_form5") == 2.0


def test_pit_lane_grid_is_field_plus_one_and_gap_is_against_the_best_time():
    df = build_features([row(1, "a", 1, grid=1, q=80000), row(1, "b", 2, grid=None, q=88000),
                         row(1, "c", 3, grid=2, q=None)])
    assert get(df, 1, "b", "grid") == 4
    assert get(df, 1, "b", "gap_pct") == 10.0
    assert math.isnan(get(df, 1, "c", "gap_pct"))
    assert get(df, 1, "a", "field") == 3


def test_team_form_uses_the_teams_best_car_and_dnf_rates_count_retirements():
    rows = [row(1, "a", 2), row(1, "b", 9, classified=False), row(2, "a", 1), row(2, "b", 5)]
    df = build_features(rows)
    assert get(df, 2, "a", "t_form5") == 2.0
    assert get(df, 2, "b", "d_dnf20") == 1.0
    assert get(df, 2, "a", "t_dnf20") == 0.5


def test_circuit_history_and_upcoming_race_without_result():
    rows = [row(1, "a", 4, circuit="monza"), row(2, "a", 1, circuit="spa"), row(3, "a", None, circuit="monza")]
    df = build_features(rows)
    assert get(df, 3, "a", "d_circuit") == 4.0
    assert math.isnan(get(df, 3, "a", "order"))


def test_friday_has_no_quali_inputs():
    assert set(FRI) & set(QUALI) == set()
    assert set(QUALI) <= set(SAT)


def test_race_own_result_does_not_change_its_inputs():
    rows = [row(r, d, o, team=t, grid=o, qpos=o, q=80000 + o) for r in (1, 2, 3)
            for d, o, t in (("a", 1, "t1"), ("b", 2, "t1"), ("c", 3, "t2"))]
    before = build_features(rows)
    flipped = [{**x, "order": 4 - x["order"]} if x["race_id"] == 3 else x for x in rows]
    after = build_features(flipped)
    cols = sorted(set(FRI + SAT) - {"fp_best_pct", "lr_pace_pct", "lr_deg", "fp_laps_pct"})
    pd.testing.assert_frame_equal(before[before.race_id == 3][cols].reset_index(drop=True),
                                  after[after.race_id == 3][cols].reset_index(drop=True))


def test_tm_gap5_from_previous_races_only():
    rows = [x for r in (1, 2, 3) for x in (row(r, "a", 3), row(r, "b", 1))]
    df = build_features(rows)
    assert math.isnan(get(df, 1, "a", "tm_gap5"))
    assert get(df, 3, "a", "tm_gap5") == 2.0
    assert get(df, 3, "b", "tm_gap5") == -2.0


def test_era_flags():
    df = build_features([row(1, "a", 1, year=2013), row(2, "a", 1, year=2014), row(3, "a", 1, year=2026)])
    assert (get(df, 1, "a", "era"), get(df, 1, "a", "is_new_era_season")) == (1, 0)
    assert (get(df, 2, "a", "era"), get(df, 2, "a", "is_new_era_season")) == (2, 1)
    assert (get(df, 3, "a", "era"), get(df, 3, "a", "is_new_era_season")) == (5, 1)


def test_practice_merged_by_abbr():
    pr = pd.DataFrame([{"year": 2020, "round": 1, "abbr": "VER", "fp_best_pct": 0.0, "lr_pace_pct": 0.1,
                        "lr_deg": 0.0, "fp_laps_pct": 1.0}])
    df = build_features([row(1, "ver", 1), row(1, "nor", 2)], pr)
    assert get(df, 1, "ver", "lr_pace_pct") == 0.1
    assert math.isnan(get(df, 1, "nor", "lr_pace_pct"))


def test_prev_order_is_the_previous_race():
    df = build_features([row(1, "a", 4), row(2, "a", 1)])
    assert math.isnan(get(df, 1, "a", "prev_order"))
    assert get(df, 2, "a", "prev_order") == 4
