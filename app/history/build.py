"""Pure builders for the history export (F1DB rows in, JSON-ready dicts out). No database access here."""
import re

from app.export.build import event_slug


def race_slug(year: int, rnd: int, gp_full_name: str, p1_slugs: dict[tuple[int, int], str]) -> str:
    """Project 1's slug where it has the round (links must not fork), else one built the same way from F1DB."""
    return p1_slugs.get((year, rnd)) or event_slug(rnd, gp_full_name)


def map_p1_drivers(entrants: list[dict], p1_codes: list[str]) -> dict[str, str]:
    """Project 1 driver code -> F1DB driver id, looking only at this race's entrants (codes repeat across eras)."""
    by_code = {e["abbreviation"]: e["driver_id"] for e in entrants}
    out = {}
    for code in p1_codes:
        if code not in by_code:
            raise ValueError(f"unmatched {code}")
        out[code] = by_code[code]
    return out


def _base(r: dict) -> dict:
    return {"pos": r.get("position_number"), "pos_text": r.get("position_text"), "driver": r["driver_id"],
            "constructor": r.get("constructor_id"), "engine": r.get("engine_manufacturer_id")}


def _result(r: dict) -> dict:
    return {**_base(r), "laps": r.get("race_laps"), "time": r.get("race_time"), "gap": r.get("race_gap"),
            "reason": r.get("race_reason_retired"), "pts": r.get("race_points"),
            "grid": r.get("race_grid_position_number"), "fl": bool(r.get("race_fastest_lap"))}


def _quali(r: dict) -> dict:
    return {**_base(r), "time": r.get("qualifying_time"), "q1": r.get("qualifying_q1"), "q2": r.get("qualifying_q2"),
            "q3": r.get("qualifying_q3"), "gap": r.get("qualifying_gap")}


def _grid(r: dict) -> dict:
    return {**_base(r), "penalty": r.get("starting_grid_position_grid_penalty")}


def _pit(r: dict) -> dict:
    return {"driver": r["driver_id"], "constructor": r.get("constructor_id"), "stop": r.get("pit_stop_stop"),
            "lap": r.get("pit_stop_lap"), "time": r.get("pit_stop_time")}


def _practice(r: dict) -> dict:
    return {**_base(r), "time": r.get("practice_time"), "gap": r.get("practice_gap"), "laps": r.get("practice_laps")}


_TYPES = {"RACE_RESULT": ("results", _result), "SPRINT_RACE_RESULT": ("sprint", _result),
          "QUALIFYING_RESULT": ("qualifying", _quali), "STARTING_GRID_POSITION": ("grid", _grid),
          "PIT_STOP": ("pit_stops", _pit)}
_PRACTICE = re.compile(r"FREE_PRACTICE_(\d)_RESULT")


def race_payload(race: dict, rows: list[dict]) -> dict:
    """One race page's data. Lists are empty when F1DB has no rows of that kind; run=False before the race."""
    out: dict = {"name": race["gp_full_name"], "year": race["year"], "round": race["round"], "date": str(race["date"]),
                 "circuit": {"id": race["circuit_id"], "name": race["circuit_name"]},
                 "results": [], "sprint": [], "qualifying": [], "grid": [], "pit_stops": [], "practice": {}}
    for r in sorted(rows, key=lambda r: r["position_display_order"]):
        if r["type"] in _TYPES:
            key, fn = _TYPES[r["type"]]
            out[key].append(fn(r))
        elif m := _PRACTICE.fullmatch(r["type"]):
            out["practice"].setdefault(f"fp{m.group(1)}", []).append(_practice(r))
    out["run"] = bool(out["results"])
    return out
