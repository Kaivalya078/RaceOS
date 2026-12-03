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
