"""2b-2 payloads (Head to head, Teammate path, Compare circuits, Engines) from F1DB rows.

`results` are f1db.race_data RACE_RESULT rows enriched with their race's year, round, date, slug, circuit_id.
Grands Prix only; a shared drive counts once, at the driver's best row in that race."""
from collections import Counter, defaultdict

from app.history.build import _NOT_STARTED


def _started(results: list[dict]) -> list[dict]:
    return sorted((r for r in results if r["position_text"] not in _NOT_STARTED),
                  key=lambda r: (r["date"], r["round"]))


def _best(rows: list[dict]) -> dict:
    return min(rows, key=lambda r: (r["position_number"] is None, r["position_number"] or 0))


def driver_rows(results: list[dict]) -> dict[str, list[list]]:
    """Per driver, races started in order: [year, round, slug, constructor, pos, qpos, points, pole (0|1)]."""
    by = defaultdict(lambda: defaultdict(list))
    for r in _started(results):
        by[r["driver_id"]][r["race_id"]].append(r)
    out = {}
    for d, races in by.items():
        out[d] = []
        for rows in races.values():
            b = _best(rows)
            out[d].append([b["year"], b["round"], b["slug"], b["constructor_id"], b["position_number"],
                           b["race_qualification_position_number"],
                           float(sum(float(r["race_points"] or 0) for r in rows)),
                           int(any(r["race_pole_position"] for r in rows))])
    return out


def teammate_graph(results: list[dict]) -> dict:
    """Drivers who started the same race for the same team; each edge keeps the first season and team shared."""
    cars = defaultdict(set)
    for r in _started(results):
        cars[(r["race_id"], r["year"], r["date"], r["constructor_id"])].add(r["driver_id"])
    first = {}
    for (_race, year, _day, team), ds in sorted(cars.items(), key=lambda kv: kv[0][2]):
        for a in ds:
            for b in ds:
                if a < b and (a, b) not in first:
                    first[(a, b)] = (year, team)
    ids = sorted({r["driver_id"] for r in results})
    teams = sorted({t for _y, t in first.values()})
    ix, tx = {d: i for i, d in enumerate(ids)}, {t: i for i, t in enumerate(teams)}
    adj = [[] for _ in ids]
    for (a, b), (y, t) in first.items():
        adj[ix[a]].append([ix[b], y, tx[t]])
        adj[ix[b]].append([ix[a], y, tx[t]])
    for edges in adj:
        edges.sort()
    return {"ids": ids, "teams": teams, "adj": adj}


def _top3(c: Counter) -> list[list]:
    return [[k, n] for k, n in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:3]]


def circuit_cards(circuits: list[dict], races: list[dict], results: list[dict]) -> list[dict]:
    """circuits: {id, name, place_name, cc, length, turns, type, direction}; races: {id, circuit_id, run, year}."""
    winners = defaultdict(list)
    for r in results:
        if r["position_number"] == 1:
            winners[r["race_id"]].append(r)
    out = []
    for c in circuits:
        held = [r for r in races if r["circuit_id"] == c["id"] and r["run"]]
        won = [w for r in held for w in winners[r["id"]][:1]]
        out.append({"id": c["id"], "name": c["name"], "place": c["place_name"], "cc": c["cc"],
                    "length": float(c["length"]) if c["length"] is not None else None, "turns": c["turns"],
                    "type": c["type"], "direction": c["direction"], "races": len(held),
                    "first": min((r["year"] for r in held), default=None),
                    "last": max((r["year"] for r in held), default=None),
                    "winners": _top3(Counter(w["driver_id"] for w in won)),
                    "teams": _top3(Counter(w["constructor_id"] for w in won)),
                    "pole_win": round(100 * sum(bool(w["race_pole_position"]) for w in won) / len(won), 1)
                    if won else None})
    return out


def engine_payloads(engines: list[dict], entries: list[dict], results: list[dict], con_standings: list[dict],
                    champions: dict[int, str]) -> tuple[list[dict], dict[str, dict]]:
    """engines: {id, name, cc}; entries: season_entrant_engine {year, constructor_id, engine_manufacturer_id};
    con_standings: {year, constructor_id, engine_manufacturer_id, championship_won}; champions: year → driver."""
    teams = defaultdict(lambda: defaultdict(set))
    for e in entries:
        teams[e["engine_manufacturer_id"]][e["year"]].add(e["constructor_id"])
    wins, poles = _per_race(results, "position_number", 1), _per_race(results, "race_pole_position", True)
    c_title = {(s["engine_manufacturer_id"], s["year"]): s["constructor_id"] for s in con_standings
               if s["championship_won"]}
    used = defaultdict(Counter)
    for r in _started(results):
        if champions.get(r["year"]) == r["driver_id"]:
            used[r["year"]][r["engine_manufacturer_id"]] += 1
    d_title = {(c.most_common(1)[0][0], y): champions[y] for y, c in used.items()}

    index, pages = [], {}
    for e in engines:
        years = [{"year": y, "teams": sorted(ts), "wins": wins[(e["id"], y)], "poles": poles[(e["id"], y)],
                  "c_title": c_title.get((e["id"], y)), "d_title": d_title.get((e["id"], y))}
                 for y, ts in sorted(teams[e["id"]].items())]
        pages[e["id"]] = {**e, "years": years}
        index.append({**e, "from": years[0]["year"] if years else None, "to": years[-1]["year"] if years else None,
                      "teams": len({t for y in years for t in y["teams"]}), "wins": sum(y["wins"] for y in years),
                      "poles": sum(y["poles"] for y in years), "c_titles": sum(bool(y["c_title"]) for y in years),
                      "d_titles": sum(bool(y["d_title"]) for y in years)})
    return sorted(index, key=lambda x: (-x["wins"], -x["teams"], x["name"])), pages


def _per_race(results: list[dict], field: str, value) -> Counter:
    """(engine, year) → number of races where some car with that engine had results[field] == value."""
    hits = {(r["engine_manufacturer_id"], r["year"], r["race_id"]) for r in results if r[field] == value}
    return Counter((eng, year) for eng, year, _race in hits)
