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


def p1_driver_map(payload: dict, p1_codes: list[str], abbr: dict[str, str]) -> dict[str, str] | None:
    """Code → F1DB id for a race Project 1 has. None when the pinned F1DB release has no results for it yet
    (Project 1 ingested a race newer than the F1DB release): the export must not fail on that."""
    if not payload["run"] or not p1_codes:
        return None
    entrants = [{"driver_id": x["driver"], "abbreviation": abbr[x["driver"]]} for x in payload["results"]]
    return map_p1_drivers(entrants, sorted(set(p1_codes)))


_SESSIONS = (("fp1", "free_practice_1"), ("fp2", "free_practice_2"), ("fp3", "free_practice_3"),
             ("sq", "sprint_qualifying"), ("sprint", "sprint_race"), ("q", "qualifying"), ("race", None))


def session_times(race: dict) -> list[dict]:
    """Every session with both a date and a UTC time, in time order, as ISO strings ending in Z."""
    out = []
    for kind, col in _SESSIONS:
        dk, tk = ("date", "time") if col is None else (f"{col}_date", f"{col}_time")
        d, t = race.get(dk), race.get(tk)
        if d and t:
            out.append({"kind": kind, "start": f"{str(d)[:10]}T{str(t)[:5]}:00Z"})
    return sorted(out, key=lambda x: x["start"])


def alpha2(country: dict) -> str | None:
    c = country.get("alpha2_code")
    return c.lower() if c else None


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


_NOT_STARTED = {"DNS", "DNQ", "DNPQ", "DNP", "EX"}


def _num(v) -> float:
    return float(v) if v is not None else 0.0


def career_totals(rows: list[dict], dedupe: bool = True) -> dict:
    """Totals from RACE_RESULT rows (other types are ignored), counted the way F1DB counts them
    (tests/test_history_db.py checks every driver and constructor against F1DB's own totals).
    dedupe=True (drivers): a shared drive counts once per race, at its best-placed row; a pole or fastest lap on any
    of that race's rows counts. dedupe=False (constructors): one count per finishing position per race, so a
    shared car is one result but two cars on the podium are two. Points always sum every row."""
    rows = [r for r in rows if r.get("type", "RACE_RESULT") == "RACE_RESULT"]
    races = {r["race_id"] for r in rows}
    if dedupe:
        best: dict = {}
        for r in rows:
            if r["position_number"] is not None and (
                    best.get(r["race_id"]) is None or r["position_number"] < best[r["race_id"]]):
                best[r["race_id"]] = r["position_number"]
        placed = list(best.values())
    else:
        placed = [p for _, p in {(r["race_id"], r["position_number"]) for r in rows if r["position_number"]}]

    def flagged(f: str) -> int:
        return len({r["race_id"] for r in rows if r.get(f)}) if dedupe else sum(bool(r.get(f)) for r in rows)

    return {
        "entries": len(races),
        "starts": len({r["race_id"] for r in rows if r["position_text"] not in _NOT_STARTED}),
        "wins": sum(p == 1 for p in placed),
        "podiums": sum(p <= 3 for p in placed),
        "poles": flagged("race_pole_position"),
        "fastest_laps": flagged("race_fastest_lap"),
        "points": round(sum(_num(r.get("race_points")) for r in rows), 2),
    }


def season_payload(year: int, races: list[dict], driver_standing_rows: list[dict],
                   constructor_standing_rows: list[dict], race_driver_standing_rows: list[dict],
                   race_results: list[dict] | None = None) -> dict:
    """Calendar plus F1DB's own standings. by_round: each driver's cumulative (net) points after each round, None for
    rounds not run. finishes: the driver's result text per round (best row of a shared drive), None if absent."""
    races = sorted(races, key=lambda r: r["round"])
    cum = {(r["race_id"], r["driver_id"]): _num(r["points"]) for r in race_driver_standing_rows}
    fin: dict = {}
    order = {r["id"]: r["round"] for r in races}
    team: dict = {}
    for r in sorted(race_results or [], key=lambda r: order.get(r["race_id"], 0)):
        team[r["driver_id"]] = r.get("constructor_id")
    for r in race_results or []:
        k = (r["race_id"], r["driver_id"])
        cur = fin.get(k)
        rank = r["position_number"] if r["position_number"] is not None else 10**6
        if cur is None or rank < cur[0]:
            fin[k] = (rank, r["position_text"])
    return {
        "year": year,
        "calendar": [{"round": r["round"], "slug": r["slug"], "name": r["name"], "date": str(r["date"]),
                      "circuit": {"id": r["circuit_id"], "name": r["circuit_name"]}, "winner": r["winner"],
                      "run": r["run"], "cc": r.get("cc"), "lat": r.get("lat"), "lng": r.get("lng"),
                      "sprint": bool(r.get("sprint")), "sessions": r.get("sessions", [])} for r in races],
        "drivers": [{"pos": d["position_number"], "pos_text": d["position_text"], "driver": d["driver_id"],
                     "pts": _num(d["points"]), "champion": bool(d["championship_won"]),
                     "team": team.get(d["driver_id"]),
                     "by_round": [cum.get((r["id"], d["driver_id"])) if r["run"] else None for r in races],
                     "finishes": [fin[(r["id"], d["driver_id"])][1] if (r["id"], d["driver_id"]) in fin else None
                                  for r in races]}
                    for d in driver_standing_rows],
        "constructors": [{"pos": c["position_number"], "pos_text": c["position_text"],
                          "constructor": c["constructor_id"], "engine": c.get("engine_manufacturer_id"),
                          "pts": _num(c["points"]), "champion": bool(c["championship_won"])}
                         for c in constructor_standing_rows],
    }


def driver_payload(driver: dict, seasons: list[dict], totals: dict, results: list[dict]) -> dict:
    return {"id": driver["id"], "name": driver["name"], "full_name": driver["full_name"],
            "nationality": driver["nationality"], "cc": driver.get("cc"),
            "born": str(driver["date_of_birth"]),
            "died": str(driver["date_of_death"]) if driver.get("date_of_death") else None,
            "titles": driver["total_championship_wins"], "totals": totals, "seasons": seasons, "results": results}


def lineage(rows: list[dict]) -> dict[str, list[dict]]:
    """constructor_chronology rows -> {constructor id: its whole chain in order [{id, from, to}]}.
    F1DB repeats the full chain under every member, own entry included. Teams that never renamed are left out."""
    out: dict[str, list[dict]] = {}
    for r in sorted(rows, key=lambda r: (r["constructor_id"], r["position_display_order"])):
        out.setdefault(r["constructor_id"], []).append(
            {"id": r["other_constructor_id"], "from": r["year_from"], "to": r["year_to"]})
    return {k: v for k, v in out.items() if any(x["id"] != k for x in v)}


def constructor_payload(constructor: dict, seasons: list[dict], totals: dict, chain: list[dict] | None = None) -> dict:
    return {"id": constructor["id"], "name": constructor["name"], "full_name": constructor["full_name"],
            "nationality": constructor["nationality"], "cc": constructor.get("cc"),
            "titles": constructor["total_championship_wins"],
            "totals": totals, "seasons": seasons, "lineage": chain or []}


def circuit_payload(circuit: dict, races: list[dict], outline_from: dict | None) -> dict:
    return {"id": circuit["id"], "name": circuit["name"], "place": circuit["place_name"],
            "country": circuit["country"], "cc": circuit.get("cc"),
            "length": float(circuit["length"]), "turns": circuit["turns"],
            "type": circuit["type"], "direction": circuit["direction"], "races": races, "outline": outline_from}
