from app.history.stats import nations, on_this_day, records, season_lines, trends


def res(race, year, driver, pos, team="ferrari", grid=None, pole=False, fl=False, pts=0.0, rnd=None, date=None):
    return {"race_id": race, "year": year, "round": rnd or race, "date": date or f"{year}-06-{race:02d}",
            "slug": f"{race:02d}-x", "name": f"GP {race}", "driver_id": driver, "constructor_id": team,
            "position_number": pos, "position_text": str(pos) if pos else "DNF", "race_grid_position_number": grid,
            "race_pole_position": pole, "race_fastest_lap": fl, "race_points": pts}


def test_season_lines_count_a_shared_drive_once():
    rows = [res(1, 1955, "fangio", 1), res(1, 1955, "fangio", 4), res(2, 1955, "fangio", 2)]
    st = [{"year": 1955, "id": "fangio", "points": 40.0, "championship_won": True}]
    assert season_lines(rows, st, dedupe=True) == [[1955, "fangio", 2, 1, 2, 0, 0, 40.0, 1]]


def test_records_youngest_winner_in_days_skips_unknown_birth():
    rows = [res(1, 2016, "max", 1, date="2016-05-15"), res(2, 2016, "ghost", 1, date="2016-06-01")]
    lines = season_lines(rows, [], dedupe=True)
    r = {x["key"]: x for x in records(lines, [], rows, {"max": "1997-09-30"})}
    assert r["youngest-winner"]["rows"] == [{"id": "max", "value": 6802, "race": {"year": 2016, "slug": "01-x",
                                                                                    "name": "GP 1"}}]
    assert r["youngest-winner"]["kind"] == "days"


def test_records_win_streak_counts_only_the_drivers_own_races():
    rows = [res(1, 1952, "ascari", 1), res(3, 1952, "ascari", 1), res(2, 1952, "other", 1)]
    r = {x["key"]: x for x in records(season_lines(rows, [], True), [], rows, {})}
    assert r["win-streak"]["rows"][0] == {"id": "ascari", "value": 2}


def test_trends_running_points_streak_and_since_last_win():
    rows = [res(1, 2026, "lec", 1, pts=25), res(2, 2026, "lec", 12, pts=0), res(3, 2026, "lec", 5, pts=10),
            res(4, 2026, "lec", 4, pts=12)]
    t = trends(rows, last_race_id=4)
    d = t["drivers"][0]
    assert d["id"] == "lec" and d["streaks"]["points"] == 2 and d["streaks"]["finishes"] == 4
    assert d["since"]["win"] == {"n": 3, "race": {"year": 2026, "slug": "01-x", "name": "GP 1"}}
    assert d["since"]["pole"] == {"n": 4, "race": None}
    assert t["teams"][0]["id"] == "ferrari"


def test_nations_home_win():
    drivers = [{"id": "hamilton", "name": "Lewis Hamilton", "country": "united-kingdom", "cc": "gb"}]
    races = [{"year": 2008, "slug": "09-british", "name": "British Grand Prix", "country": "united-kingdom",
              "winner": "hamilton"}]
    countries = {"united-kingdom": {"name": "United Kingdom", "cc": "gb"}}
    index, pages = nations(drivers, [], races, [[2008, "hamilton", 18, 5, 10, 7, 1, 98.0, 1]], countries)
    assert index == [{"id": "united-kingdom", "name": "United Kingdom", "cc": "gb", "drivers": 1, "teams": 0,
                      "wins": 5, "titles": 1}]
    assert pages["united-kingdom"]["home"] == [{"year": 2008, "slug": "09-british", "name": "British Grand Prix",
                                               "winner": "hamilton"}]


def test_on_this_day_keys_by_month_day():
    races = [{"year": 2026, "date": "2026-02-28", "name": "GP", "slug": "01-x", "winner": "a"}]
    ev = on_this_day(races, [{"id": "b", "dob": "1996-02-29"}], [res(1, 2026, "a", 1, date="2026-02-28")], [])
    assert ["02-28", 2026, "race", "GP", "01-x", "a"] in ev
    assert ["02-29", 1996, "born", "b"] in ev
    assert ["02-28", 2026, "win1", "a", "01-x", "GP 1"] in ev


def test_season_lines_add_up_a_teams_standing_rows_when_it_ran_two_engines():  # F1DB's own convention
    rows = [res(1, 1966, "clark", 3, team="lotus")]
    st = [{"year": 1966, "id": "lotus", "points": 21.0, "championship_won": True},
          {"year": 1966, "id": "lotus", "points": 8.0, "championship_won": False}]
    assert season_lines(rows, st, dedupe=False)[0][7:] == [29.0, 1]
