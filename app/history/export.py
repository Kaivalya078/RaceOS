"""F1DB (schema f1db) → build-only JSON for the history pages (web/data/history)."""
import json
import math
import shutil
from collections import defaultdict
from pathlib import Path

import pandas as pd

from app.history import F1DB_VERSION
from app.history.build import (
    alpha2,
    career_totals,
    circuit_payload,
    constructor_payload,
    driver_payload,
    lineage,
    p1_driver_map,
    race_payload,
    race_slug,
    season_payload,
    session_times,
)
from app.history.compare import circuit_cards, driver_rows, engine_payloads, teammate_graph
from app.history.stats import nations, on_this_day, records, season_lines, trends
from app.predictor.run import export_predictions
from app.strategy.run import export_strategy


def _clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if hasattr(v, "item"):
        return _clean(v.item())
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if type(v).__name__ == "Decimal":
        return float(v)
    return v


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, default=_clean), encoding="utf-8")


def _rows(e, sql: str) -> list[dict]:
    return [{k: _clean(v) for k, v in r.items()} for r in pd.read_sql(sql, e).to_dict("records")]


def export_history(e, out: Path, p1: dict[tuple[int, int], dict], public: Path | None = None) -> dict[str, int]:
    """p1 maps (year, round) → {"slug", "sessions"} for rounds Project 1 has. Returns counts written per kind.
    public: where the browser-fetched stats files go (leaders.json, onthisday.json); default out/../public-stats."""
    public = public or out.parent / "public-stats"
    for d in (out, public):
        if d.exists():
            shutil.rmtree(d)
    country = {c["id"]: c for c in _rows(e, "select id, name, demonym, alpha2_code from f1db.country")}
    races = _rows(e, """select r.*, c.name circuit_name, c.latitude lat, c.longitude lng, c.country_id circuit_country,
                               g.full_name gp_full_name from f1db.race r
                        join f1db.grand_prix g on g.id = r.grand_prix_id join f1db.circuit c on c.id = r.circuit_id
                        order by r.year, r.round""")
    data = defaultdict(list)
    for r in _rows(e, "select * from f1db.race_data"):
        data[r["race_id"]].append(r)
    abbr = {d["id"]: d["abbreviation"] for d in _rows(e, "select id, abbreviation from f1db.driver")}
    p1_codes = defaultdict(list)
    for r in _rows(e, """select s.year, s.round_number, x.driver_id from results x
                         join sessions s on s.session_id = x.session_id where s.session_type = 'race'"""):
        p1_codes[(r["year"], r["round_number"])].append(r["driver_id"])

    by_race = {}
    for race in races:
        key = (race["year"], race["round"])
        race["slug"] = race_slug(*key, race["gp_full_name"], {k: v["slug"] for k, v in p1.items()})
        payload = race_payload(race, data[race["id"]])
        payload["slug"] = race["slug"]
        payload["sessions"] = p1.get(key, {}).get("sessions", [])
        if key in p1:
            mapping = p1_driver_map(payload, p1_codes.get(key, []), abbr)
            if mapping is None and p1_codes.get(key):
                print(f"  warning: F1DB {F1DB_VERSION} has no results for {key}; bump it to link telemetry")
            if mapping:
                payload["p1_codes"] = mapping
        race["winner"] = next((x["driver"] for x in payload["results"] if x["pos"] == 1), None)
        race["run"] = payload["run"]
        race["name"] = race["gp_full_name"]
        race["cc"] = alpha2(country[race["circuit_country"]])
        race["sprint"] = race.get("sprint_race_date") is not None
        race["sessions"] = session_times(race)
        by_race[race["id"]] = race
        _write(out / "races" / str(race["year"]) / f"{race['slug']}.json", payload)

    # seasons
    sd = defaultdict(list)
    for r in _rows(e, "select * from f1db.season_driver_standing order by year, position_display_order"):
        sd[r["year"]].append(r)
    sc = defaultdict(list)
    for r in _rows(e, "select * from f1db.season_constructor_standing order by year, position_display_order"):
        sc[r["year"]].append(r)
    rd = defaultdict(list)
    for r in _rows(e, "select race_id, driver_id, points from f1db.race_driver_standing"):
        rd[by_race[r["race_id"]]["year"]].append(r)
    years = sorted({r["year"] for r in races})
    season_rows = []
    for y in years:
        yr = [r for r in races if r["year"] == y]
        fins = [x for r in yr for x in data[r["id"]] if x["type"] == "RACE_RESULT"]
        s = season_payload(y, yr, sd[y], sc[y], rd[y], fins)
        _write(out / "seasons" / f"{y}.json", s)
        champ = next((d["driver"] for d in s["drivers"] if d["champion"]), None)
        season_rows.append({"year": y, "races": len(s["calendar"]), "champion": champ})
    _write(out / "seasons.json", season_rows)

    # drivers
    sed = _rows(e, "select distinct year, driver_id, constructor_id from f1db.season_entrant_driver "
                   "where not test_driver order by year")
    teams = defaultdict(lambda: defaultdict(list))
    for r in sed:
        teams[r["driver_id"]][r["year"]].append(r["constructor_id"])
    standing = {(r["year"], r["driver_id"]): r for y in sd for r in sd[y]}
    results_by = defaultdict(list)
    for rows in data.values():
        for r in rows:
            if r["type"] == "RACE_RESULT":
                results_by[r["driver_id"]].append(r)
    driver_index = []
    for d in _rows(e, "select * from f1db.driver order by last_name, first_name"):
        nat = country[d["nationality_country_id"]]
        d["nationality"] = nat["demonym"] or nat["name"]
        d["cc"] = alpha2(nat)
        rows = results_by.get(d["id"], [])
        totals = {**career_totals(rows), "points": float(d["total_points"])}  # F1DB's: includes sprints
        seasons = [{"year": y, "teams": sorted(set(t)), "pos": standing.get((y, d["id"]), {}).get("position_text"),
                    "pts": standing.get((y, d["id"]), {}).get("points")} for y, t in sorted(teams[d["id"]].items())]
        res = sorted(({"year": by_race[r["race_id"]]["year"], "round": by_race[r["race_id"]]["round"],
                       "slug": by_race[r["race_id"]]["slug"], "pos": r["position_number"],
                       "pos_text": r["position_text"], "constructor": r["constructor_id"]} for r in rows),
                     key=lambda x: (x["year"], x["round"]))
        _write(out / "drivers" / f"{d['id']}.json", driver_payload(d, seasons, totals, res))
        yrs = [s["year"] for s in seasons] or [x["year"] for x in res]
        driver_index.append({"id": d["id"], "name": d["name"], "nat": d["nationality"], "cc": d["cc"],
                             "from": min(yrs) if yrs else None, "to": max(yrs) if yrs else None,
                             "starts": totals["starts"], "wins": totals["wins"],
                             "titles": d["total_championship_wins"]})
    _write(out / "drivers.json", driver_index)

    # constructors
    cs = {(r["year"], r["constructor_id"]): r for y in sc for r in sc[y]}
    engines = defaultdict(lambda: defaultdict(set))
    for r in _rows(e, "select year, constructor_id, engine_manufacturer_id from f1db.season_entrant_engine"):
        engines[r["constructor_id"]][r["year"]].add(r["engine_manufacturer_id"])
    drivers_of = defaultdict(lambda: defaultdict(set))
    for r in sed:
        drivers_of[r["constructor_id"]][r["year"]].add(r["driver_id"])
    con_rows = defaultdict(list)
    for rows in data.values():
        for r in rows:
            if r["type"] == "RACE_RESULT":
                con_rows[r["constructor_id"]].append(r)
    chains = lineage(_rows(e, "select * from f1db.constructor_chronology"))
    con_index = []
    for c in _rows(e, "select * from f1db.constructor order by name"):
        c["nationality"] = country[c["country_id"]]["demonym"] or country[c["country_id"]]["name"]
        c["cc"] = alpha2(country[c["country_id"]])
        # F1DB's points: constructors' championship rules (no pre-1958 or Indy points), sprints included
        totals = {**career_totals(con_rows.get(c["id"], []), dedupe=False), "points": float(c["total_points"])}
        seasons = [{"year": y, "engines": sorted(eng), "drivers": sorted(drivers_of[c["id"]][y]),
                    "pos": cs.get((y, c["id"]), {}).get("position_text"), "pts": cs.get((y, c["id"]), {}).get("points")}
                   for y, eng in sorted(engines[c["id"]].items())]
        _write(out / "constructors" / f"{c['id']}.json", constructor_payload(c, seasons, totals, chains.get(c["id"])))
        yrs = [s["year"] for s in seasons]
        con_index.append({"id": c["id"], "name": c["name"], "nat": c["nationality"], "cc": c["cc"],
                          "from": min(yrs) if yrs else None, "to": max(yrs) if yrs else None,
                          "starts": totals["starts"], "wins": totals["wins"], "titles": c["total_championship_wins"]})
    _write(out / "constructors.json", con_index)
    engine_names = _rows(e, "select id, name from f1db.engine_manufacturer")
    _write(out / "engines.json", {r["id"]: r["name"] for r in engine_names})

    # circuits
    circ_index = []
    for c in _rows(e, "select * from f1db.circuit order by name"):
        c["country"] = country[c["country_id"]]["name"]
        c["cc"] = alpha2(country[c["country_id"]])
        held = [r for r in races if r["circuit_id"] == c["id"]]
        rows = [{"year": r["year"], "round": r["round"], "slug": r["slug"], "winner": r["winner"], "run": r["run"]}
                for r in held]
        newest_p1 = next(((r["year"], r["round"]) for r in reversed(held) if (r["year"], r["round"]) in p1), None)
        outline = None
        if newest_p1:
            info = p1[newest_p1]
            outline = {"year": newest_p1[0], "slug": info["slug"], "session": info["sessions"][-1]}
        _write(out / "circuits" / f"{c['id']}.json", circuit_payload(c, rows, outline))
        last = max((r["year"] for r in held if r["run"]), default=None)
        circ_index.append({"id": c["id"], "name": c["name"], "place": c["place_name"], "country": c["country"],
                           "cc": c["cc"],
                           "races": sum(r["run"] for r in held), "last": last})
    _write(out / "circuits.json", circ_index)

    _export_stats(e, out, public, races, data, by_race, sd, sc, country, season_rows)
    _export_compare(e, out, public, data, by_race, sc, country, season_rows)
    export_predictions(e, out, by_race)
    export_strategy(out, by_race)

    return {"races": len(races), "seasons": len(years), "drivers": len(driver_index),
            "constructors": len(con_index), "circuits": len(circ_index)}


def _export_stats(e, out: Path, public: Path, races, data, by_race, sd, sc, country, season_rows) -> None:
    """2b-1: records, trends, nations (build-only) and leaders, on-this-day (shipped to the browser)."""
    results = [{**r, **{k: by_race[r["race_id"]][k] for k in ("year", "round", "date", "slug", "name")}}
               for rows in data.values() for r in rows if r["type"] == "RACE_RESULT"]
    std = [{"year": r["year"], "id": r["driver_id"], "points": r["points"], "championship_won": r["championship_won"]}
           for y in sd for r in sd[y]]
    stc = [{"year": r["year"], "id": r["constructor_id"], "points": r["points"],
            "championship_won": r["championship_won"]} for y in sc for r in sc[y]]
    lines_d, lines_c = season_lines(results, std, dedupe=True), season_lines(results, stc, dedupe=False)
    drivers = _rows(e, "select id, name, nationality_country_id country, date_of_birth dob from f1db.driver")
    teams = _rows(e, "select id, name, country_id country from f1db.constructor")
    cc = {c: alpha2(country[c]) for c in country}
    names = {x["id"]: [x["name"], cc[x["country"]]] for x in [*drivers, *teams]}

    _write(out / "records.json", records(lines_d, lines_c, results, {d["id"]: d["dob"] for d in drivers}))
    last = max((r for r in by_race.values() if r["run"]), key=lambda r: (r["year"], r["round"]))
    _write(out / "trends.json", trends(results, last["id"]))
    run = [r for r in by_race.values() if r["run"]]
    index, pages = nations(drivers, teams, [{**r, "country": r["circuit_country"]} for r in run], lines_d,
                           {c: {"name": country[c]["name"], "cc": cc[c]} for c in country}, lines_c)
    _write(out / "nations.json", index)
    for cid, page in pages.items():
        _write(out / "nations" / f"{cid}.json", page)

    _write(public / "leaders.json", {"d": lines_d, "c": lines_c,
                                     "names": {i: names[i] for i in {x[1] for x in [*lines_d, *lines_c]}}})
    champ = {s["year"]: s["champion"] for s in season_rows}
    deciders = [{**r, "champion": champ[r["year"]]} for r in run if r.get("drivers_championship_decider")]
    ev = on_this_day(sorted(run, key=lambda r: (r["year"], r["round"])), drivers, results, deciders)
    ids = {x[5] for x in ev if x[2] == "race"} | {x[3] for x in ev if x[2] != "race"}
    _write(public / "onthisday.json", {"e": ev, "names": {i: names[i] for i in ids if i in names}})


def _export_compare(e, out: Path, public: Path, data, by_race, sc, country, season_rows) -> None:
    """2b-2: head-to-head rows, teammate graph, people, circuit cards (shipped); engines (build-only)."""
    keys = ("year", "round", "date", "slug", "circuit_id")
    results = [{**r, **{k: by_race[r["race_id"]][k] for k in keys}}
               for rows in data.values() for r in rows if r["type"] == "RACE_RESULT"]
    champ = {s["year"]: s["champion"] for s in season_rows if s["champion"]}
    titles = defaultdict(list)
    for y, d in champ.items():
        titles[d].append(y)
    for d, rows in driver_rows(results).items():
        _write(public / "h2h" / f"{d}.json", {"t": sorted(titles[d]), "r": rows})
    _write(public / "teammates.json", teammate_graph(results))
    drivers = _rows(e, "select id, name, nationality_country_id country from f1db.driver "
                       "order by last_name, first_name")
    started = {r["driver_id"] for r in results}
    _write(public / "people.json", [[d["id"], d["name"], alpha2(country[d["country"]])]
                                    for d in drivers if d["id"] in started])
    circuits = [{**c, "cc": alpha2(country[c["country_id"]])} for c in _rows(e, "select * from f1db.circuit")]
    _write(public / "circuit-cards.json", sorted(circuit_cards(circuits, list(by_race.values()), results),
                                                 key=lambda c: c["name"]))
    engines = [{"id": x["id"], "name": x["name"], "cc": alpha2(country[x["country_id"]])}
               for x in _rows(e, "select id, name, country_id from f1db.engine_manufacturer")]
    entries = _rows(e, "select distinct year, constructor_id, engine_manufacturer_id from f1db.season_entrant_engine")
    cs = [r for y in sc for r in sc[y]]
    index, pages = engine_payloads(engines, entries, results, cs, champ)
    _write(out / "engine-index.json", index)
    for i, page in pages.items():
        _write(out / "engines" / f"{i}.json", page)
