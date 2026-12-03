import math

from app.predictor.features import build_features


def row(race, driver, order, team="t1", grid=None, qpos=None, q=None, circuit="c1", classified=True):
    return {"race_id": race, "date": f"2020-01-{race:02d}", "year": 2020, "round": race, "circuit_id": circuit,
            "driver_id": driver, "constructor_id": team, "grid": grid, "qpos": qpos, "qtime_ms": q, "order": order,
            "classified": classified}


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
