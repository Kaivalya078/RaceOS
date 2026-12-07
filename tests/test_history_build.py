import pytest

from app.history.build import map_p1_drivers, race_payload, race_slug

RACE = {"id": 1, "year": 1988, "round": 16, "date": "1988-11-13", "gp_full_name": "Australian Grand Prix",
        "circuit_id": "adelaide", "circuit_name": "Adelaide"}


def row(type_, order, pos, driver="alain-prost", **kw):
    return {"type": type_, "position_display_order": order, "position_number": pos, "position_text": str(pos),
            "driver_id": driver, "constructor_id": "mclaren", "engine_manufacturer_id": "honda", **kw}


def test_race_slug_prefers_project1_slug():
    assert race_slug(2026, 7, "Barcelona-Catalunya Grand Prix", {(2026, 7): "07-barcelona"}) == "07-barcelona"


def test_race_slug_from_f1db_name():
    assert race_slug(2026, 16, "Bahrain Grand Prix", {}) == "16-bahrain"
    assert race_slug(2025, 21, "São Paulo Grand Prix", {}) == "21-sao-paulo"


def test_map_p1_drivers_uses_race_entrants_only():
    entrants = [{"driver_id": "bruno-senna", "abbreviation": "SEN"}]
    assert map_p1_drivers(entrants, ["SEN"]) == {"SEN": "bruno-senna"}


def test_map_p1_drivers_raises_on_unmatched():
    with pytest.raises(ValueError):
        map_p1_drivers([{"driver_id": "bruno-senna", "abbreviation": "SEN"}], ["XYZ"])


def test_race_payload_not_run():
    p = race_payload(RACE, [])
    assert p["run"] is False
    assert p["results"] == p["qualifying"] == p["grid"] == p["pit_stops"] == p["sprint"] == []
    assert p["practice"] == {}


def test_race_payload_splits_types():
    rows = [row("RACE_RESULT", 2, 2, "ayrton-senna"), row("RACE_RESULT", 1, 1), row("QUALIFYING_RESULT", 1, 1),
            row("PIT_STOP", 1, None, pit_stop_lap=20), row("PIT_STOP", 2, None, pit_stop_lap=40),
            row("FREE_PRACTICE_2_RESULT", 1, 1)]
    p = race_payload(RACE, rows)
    assert p["run"] is True
    assert [len(p["results"]), len(p["qualifying"]), len(p["pit_stops"]), len(p["practice"]["fp2"])] == [2, 1, 2, 1]
    assert [r["driver"] for r in p["results"]] == ["alain-prost", "ayrton-senna"]


from app.history.build import career_totals, circuit_payload, season_payload  # noqa: E402


def res(race_id, pos, pts=0, text=None, **kw):
    return {"type": "RACE_RESULT", "race_id": race_id, "position_number": pos,
            "position_text": text or (str(pos) if pos else "DNF"), "race_points": pts, **kw}


def test_career_totals_counts_shared_drive_once():
    t = career_totals([res(1, 1, 4), res(1, 5, 0)])
    assert (t["wins"], t["entries"], t["starts"]) == (1, 1, 1)


def test_career_totals_podiums_and_points():
    t = career_totals([res(1, 1, 25), res(2, 3, 15), res(3, 4, 12), res(4, None, 0)])
    assert (t["wins"], t["podiums"], t["points"], t["starts"]) == (1, 2, 52, 4)


def test_career_totals_non_starter_is_an_entry_not_a_start():
    t = career_totals([res(1, None, 0, "DNQ")])
    assert (t["entries"], t["starts"]) == (1, 0)


def test_season_payload_unrun_race_has_no_winner():
    races = [{"id": 10, "round": 1, "slug": "01-a", "name": "A Grand Prix", "date": "2026-03-01",
              "circuit_id": "a", "circuit_name": "A", "winner": "max-verstappen", "run": True},
             {"id": 11, "round": 2, "slug": "02-b", "name": "B Grand Prix", "date": "2026-03-08",
              "circuit_id": "b", "circuit_name": "B", "winner": None, "run": False}]
    drivers = [{"position_number": 1, "position_text": "1", "driver_id": "max-verstappen", "points": 25,
                "championship_won": False}]
    by_race = [{"race_id": 10, "driver_id": "max-verstappen", "points": 25}]
    p = season_payload(2026, races, drivers, [], by_race)
    assert p["calendar"][1]["winner"] is None and p["calendar"][1]["run"] is False
    assert p["drivers"][0]["by_round"] == [25, None]


def test_season_payload_finishes_per_round_use_best_row_of_shared_drive():
    races = [{"id": 10, "round": 1, "slug": "01-a", "name": "A", "date": "1955-01-16", "circuit_id": "a",
              "circuit_name": "A", "winner": "x", "run": True},
             {"id": 11, "round": 2, "slug": "02-b", "name": "B", "date": "1955-05-22", "circuit_id": "b",
              "circuit_name": "B", "winner": "y", "run": True}]
    drivers = [{"position_number": 1, "position_text": "1", "driver_id": "x", "points": 9,
                "championship_won": True}]
    finishes = [{"race_id": 10, "driver_id": "x", "position_number": 4, "position_text": "4"},
                {"race_id": 10, "driver_id": "x", "position_number": 1, "position_text": "1"}]
    p = season_payload(1955, races, drivers, [], [], finishes)
    assert p["drivers"][0]["finishes"] == ["1", None]


def test_circuit_payload_outline_only_when_given():
    c = {"id": "adelaide", "name": "Adelaide", "place_name": "Adelaide", "country": "Australia", "length": 3.78,
         "turns": 16, "type": "STREET", "direction": "CLOCKWISE"}
    assert circuit_payload(c, [], None)["outline"] is None


def test_career_totals_pole_from_any_row_of_a_shared_drive():
    t = career_totals([res(1, 1, 4), res(1, 5, 0, race_pole_position=True)])
    assert t["poles"] == 1


def test_career_totals_dnp_is_not_a_start():
    assert career_totals([res(1, None, 0, "DNP")])["starts"] == 0


def test_constructor_shared_car_counts_one_win_and_podium():
    t = career_totals([res(1, 1, 4, driver_id="a"), res(1, 1, 4, driver_id="b"), res(1, 3, 2)], dedupe=False)
    assert (t["wins"], t["podiums"]) == (1, 2)


from app.history.build import p1_driver_map  # noqa: E402


def test_p1_driver_map_skips_race_f1db_has_not_got_yet():
    payload = {"run": False, "results": []}
    assert p1_driver_map(payload, ["VER", "NOR"], {}) is None


def test_p1_driver_map_maps_run_race():
    payload = {"run": True, "results": [{"driver": "max-verstappen"}]}
    assert p1_driver_map(payload, ["VER"], {"max-verstappen": "VER"}) == {"VER": "max-verstappen"}


from datetime import date  # noqa: E402

from app.history.build import alpha2, session_times  # noqa: E402


def test_session_times_orders_and_skips_missing():
    race = {"free_practice_1_date": date(2026, 12, 4), "free_practice_1_time": "09:30",
            "free_practice_2_date": date(2026, 12, 4), "free_practice_2_time": None,
            "qualifying_date": date(2026, 12, 5), "qualifying_time": "14:00",
            "date": date(2026, 12, 6), "time": "13:00", "sprint_race_date": None}
    assert session_times(race) == [{"kind": "fp1", "start": "2026-12-04T09:30:00Z"},
                                   {"kind": "q", "start": "2026-12-05T14:00:00Z"},
                                   {"kind": "race", "start": "2026-12-06T13:00:00Z"}]


def test_alpha2_lowercases_and_handles_missing():
    assert alpha2({"alpha2_code": "AE"}) == "ae"
    assert alpha2({"alpha2_code": None}) is None


def test_season_payload_carries_team_per_driver():
    races = [{"id": 10, "round": 1, "slug": "01-a", "name": "A", "date": "2026-03-01", "circuit_id": "a",
              "circuit_name": "A", "winner": "x", "run": True},
             {"id": 11, "round": 2, "slug": "02-b", "name": "B", "date": "2026-03-08", "circuit_id": "b",
              "circuit_name": "B", "winner": "x", "run": True}]
    drivers = [{"position_number": 1, "position_text": "1", "driver_id": "x", "points": 50, "championship_won": False}]
    fins = [{"race_id": 11, "driver_id": "x", "position_number": 1, "position_text": "1", "constructor_id": "b"},
            {"race_id": 10, "driver_id": "x", "position_number": 1, "position_text": "1", "constructor_id": "a"}]
    assert season_payload(2026, races, drivers, [], [], fins)["drivers"][0]["team"] == "b"


def test_lineage_groups_and_orders_chain():
    from app.history.build import lineage
    def r(cid, order, other, y0, y1):
        return {"constructor_id": cid, "position_display_order": order, "other_constructor_id": other,
                "year_from": y0, "year_to": y1}

    rows = [r("rb", 2, "toro-rosso", 2006, 2019), r("rb", 1, "minardi", 1985, 2005), r("rb", 3, "rb", 2020, None),
            r("solo", 1, "solo", 1990, None)]
    out = lineage(rows)
    assert out["rb"] == [{"id": "minardi", "from": 1985, "to": 2005}, {"id": "toro-rosso", "from": 2006, "to": 2019},
                         {"id": "rb", "from": 2020, "to": None}]
    assert "solo" not in out  # a team that never changed name has no lineage to show
