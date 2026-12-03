"""2b-1 analysis payloads (Records, Leaderboards, Trends, Nations, On this day) from F1DB rows.

`results` everywhere are f1db.race_data RACE_RESULT rows enriched with their race's year, round, date, slug, name.
Counting follows career_totals; streaks run over the races the driver/team itself started; sprints never count."""
from collections import defaultdict
from datetime import date

from app.history.build import _NOT_STARTED, career_totals


def _race(r: dict) -> dict:
    return {"year": r["year"], "slug": r["slug"], "name": r["name"]}


def season_lines(results: list[dict], standings: list[dict], dedupe: bool) -> list[list]:
    """[year, id, starts, wins, podiums, poles, fastest_laps, championship_points, title] per (year, driver|team)."""
    key = "driver_id" if dedupe else "constructor_id"
    groups = defaultdict(list)
    for r in results:
        groups[(r["year"], r[key])].append(r)
    st = defaultdict(lambda: {"points": 0.0, "championship_won": False})  # a team that ran two engines has a row
    for s in standings:                                                    # per engine: add them up, as F1DB does
        x = st[(s["year"], s["id"])]
        x["points"] += float(s["points"] or 0)
        x["championship_won"] |= bool(s["championship_won"])
    out = []
    for (y, i), rows in sorted(groups.items()):
        t = career_totals(rows, dedupe=dedupe)
        s = st.get((y, i), {})
        out.append([y, i, t["starts"], t["wins"], t["podiums"], t["poles"], t["fastest_laps"],
                    float(s.get("points") or 0), int(bool(s.get("championship_won")))])
    return out


def _races_of(results: list[dict], key: str) -> dict[str, list[dict]]:
    """Per driver/team: the races it started, in order, each {race, best, points, pole, finished}."""
    by = defaultdict(lambda: defaultdict(list))
    for r in results:
        if r["position_text"] not in _NOT_STARTED:
            by[r[key]][r["race_id"]].append(r)
    out = {}
    for i, races in by.items():
        seq = []
        for rows in races.values():
            placed = [r["position_number"] for r in rows if r["position_number"]]
            seq.append({"race": rows[0], "best": min(placed) if placed else None,
                        "points": sum(float(r["race_points"] or 0) for r in rows),
                        "pole": any(r["race_pole_position"] for r in rows), "finished": bool(placed),
                        "positions": placed})
        out[i] = sorted(seq, key=lambda x: (x["race"]["date"], x["race"]["round"]))
    return out


def _longest(seq: list[dict], hit) -> int:
    best = run = 0
    for x in seq:
        run = run + 1 if hit(x) else 0
        best = max(best, run)
    return best


def _running(seq: list[dict], hit) -> int:
    n = 0
    for x in reversed(seq):
        if not hit(x):
            break
        n += 1
    return n


def _top(rows: list[dict], reverse: bool = True, n: int = 10) -> list[dict]:
    rows = [r for r in rows if r["value"]]
    return sorted(rows, key=lambda r: ((-r["value"] if reverse else r["value"]), r["id"]))[:n]


_KEYS = ("starts", "wins", "podiums", "poles", "fl", "pts", "titles")


def _careers(lines: list[list]) -> dict[str, dict]:
    c = defaultdict(lambda: dict.fromkeys(_KEYS, 0))
    for _y, i, *vals in lines:
        for k, v in zip(_KEYS, vals, strict=True):
            c[i][k] += v
    return c


def _rec(key: str, title: str, group: str, kind: str, rows: list[dict]) -> dict:
    return {"key": key, "title": title, "group": group, "kind": kind, "rows": rows}


def _ages(results: list[dict], dob: dict[str, str], hit, oldest: bool) -> list[dict]:
    best = {}
    for r in results:
        if not dob.get(r["driver_id"]) or not hit(r):
            continue
        days = (date.fromisoformat(r["date"][:10]) - date.fromisoformat(dob[r["driver_id"]][:10])).days
        cur = best.get(r["driver_id"])
        if cur is None or (days > cur["value"] if oldest else days < cur["value"]):
            best[r["driver_id"]] = {"id": r["driver_id"], "value": days, "race": _race(r)}
    return _top(list(best.values()), reverse=oldest)


def records(lines_d: list[list], lines_c: list[list], results: list[dict], dob: dict[str, str]) -> list[dict]:
    out = []
    for group, lines in (("drivers", lines_d), ("teams", lines_c)):
        car = _careers(lines)
        who = "driver" if group == "drivers" else "team"
        for k, title in (("titles", "Most championships"), ("wins", "Most wins"), ("poles", "Most pole positions"),
                         ("podiums", "Most podiums"), ("fl", "Most fastest laps"), ("starts", "Most starts"),
                         ("pts", "Most championship points")):
            if group == "teams" and k in ("fl", "starts"):
                continue
            out.append(_rec(f"{group}-{k}" if group == "teams" else k, title, group, "count",
                            _top([{"id": i, "value": round(c[k], 1) if k == "pts" else c[k]} for i, c in car.items()])))
        out.append(_rec(f"{group}-season-wins" if group == "teams" else "season-wins", "Most wins in a season",
                        group, "count", _top([{"id": i, "value": w, "year": y} for y, i, _s, w, *_ in lines])))
        seqs = _races_of(results, "driver_id" if group == "drivers" else "constructor_id")
        out.append(_rec(f"{group}-win-streak" if group == "teams" else "win-streak",
                        f"Longest winning streak (races in a row, by the {who})", group, "count",
                        _top([{"id": i, "value": _longest(s, lambda x: x["best"] == 1)} for i, s in seqs.items()])))
        if group == "teams":
            out.append(_rec("teams-one-two", "Most 1-2 finishes", group, "count",
                            _top([{"id": i, "value": sum({1, 2} <= set(x["positions"]) for x in s)}
                                  for i, s in seqs.items()])))
        else:
            out.append(_rec("win-rate", "Best win rate (at least 20 starts)", group, "pct",
                            _top([{"id": i, "value": round(100 * c["wins"] / c["starts"], 1)}
                                  for i, c in car.items() if c["starts"] >= 20])))
    started = lambda r: r["position_text"] not in _NOT_STARTED  # noqa: E731
    won = lambda r: r["position_number"] == 1  # noqa: E731
    pole = lambda r: bool(r["race_pole_position"])  # noqa: E731
    for key, title, hit, oldest in (("youngest-winner", "Youngest race winner", won, False),
                                    ("oldest-winner", "Oldest race winner", won, True),
                                    ("youngest-pole", "Youngest pole-sitter", pole, False),
                                    ("oldest-pole", "Oldest pole-sitter", pole, True),
                                    ("youngest-starter", "Youngest starter", started, False),
                                    ("oldest-starter", "Oldest starter", started, True)):
        out.append(_rec(key, title, "drivers", "days", _ages(results, dob, hit, oldest)))
    out.append(_rec("grid-win", "Win from furthest back on the grid", "drivers", "grid",
                    _top([{"id": r["driver_id"], "value": r["race_grid_position_number"], "race": _race(r)}
                          for r in results if won(r) and r["race_grid_position_number"]])))
    return out


def _trend(i: str, seq: list[dict], year: int) -> dict:
    def since(hit):
        for n, x in enumerate(reversed(seq)):
            if hit(x):
                return {"n": n, "race": _race(x["race"])}
        return {"n": len(seq), "race": None}

    last5 = seq[-5:]
    this = [x for x in seq if x["race"]["year"] == year]
    return {"id": i,
            "streaks": {"points": _running(seq, lambda x: x["points"] > 0),
                        "podiums": _running(seq, lambda x: x["best"] is not None and x["best"] <= 3),
                        "finishes": _running(seq, lambda x: x["finished"])},
            "since": {"win": since(lambda x: x["best"] == 1),
                      "podium": since(lambda x: x["best"] is not None and x["best"] <= 3),
                      "pole": since(lambda x: x["pole"])},
            "form": {"last5": round(sum(x["points"] for x in last5) / len(last5), 1),
                     "season": round(sum(x["points"] for x in this) / len(this), 1) if this else 0.0},
            "season_pts": sum(x["points"] for x in this)}


def trends(results: list[dict], last_race_id) -> dict:
    """Streaks still running, droughts and form for the drivers and teams of the newest run race."""
    last = [r for r in results if r["race_id"] == last_race_id]
    year = last[0]["year"]
    out = {"after": _race(last[0])}
    for group, key in (("drivers", "driver_id"), ("teams", "constructor_id")):
        seqs = _races_of(results, key)
        now = {r[key]: r for r in last}
        rows = [_trend(i, seqs[i], year) for i in now if i in seqs]
        if group == "drivers":
            for t in rows:
                t["team"] = now[t["id"]]["constructor_id"]
        out[group] = sorted(rows, key=lambda t: (-t["season_pts"], t["id"]))
    return out


def nations(drivers: list[dict], constructors: list[dict], races: list[dict], lines_d: list[list],
            countries: dict[str, dict], lines_c: list[list] = ()) -> tuple[list[dict], dict[str, dict]]:
    """drivers/constructors: {id, name, country}; races: {year, slug, name, country, winner}."""
    car_d, car_c = _careers(lines_d), _careers(list(lines_c))
    yrs = defaultdict(list)
    for y, i, *_ in [*lines_d, *lines_c]:
        yrs[i].append(y)
    nat = {d["id"]: d["country"] for d in drivers}
    pages = {}
    for cid in sorted({d["country"] for d in drivers}):
        ds = [d for d in drivers if d["country"] == cid]
        cs = [c for c in constructors if c["country"] == cid]

        def row(x, car):
            return {"id": x["id"], "from": min(yrs[x["id"]], default=None), "to": max(yrs[x["id"]], default=None),
                    "wins": car[x["id"]]["wins"] if x["id"] in car else 0,
                    "titles": car[x["id"]]["titles"] if x["id"] in car else 0}

        pages[cid] = {"id": cid, **countries[cid],
                      "drivers": sorted((row(d, car_d) for d in ds), key=lambda r: (-r["titles"], -r["wins"], r["id"])),
                      "teams": sorted((row(c, car_c) for c in cs), key=lambda r: (-r["titles"], -r["wins"], r["id"])),
                      "home": [{k: r[k] for k in ("year", "slug", "name", "winner")} for r in races
                               if r["country"] == cid and r["winner"] and nat.get(r["winner"]) == cid]}
    index = [{"id": p["id"], "name": p["name"], "cc": p["cc"], "drivers": len(p["drivers"]), "teams": len(p["teams"]),
              "wins": sum(d["wins"] for d in p["drivers"]), "titles": sum(d["titles"] for d in p["drivers"])}
             for p in pages.values()]
    return sorted(index, key=lambda n: (-n["titles"], -n["wins"], -n["drivers"], n["name"])), pages


def on_this_day(races: list[dict], drivers: list[dict], results: list[dict], deciders: list[dict]) -> list[list]:
    """[MM-DD, year, kind, ...]: race (name, slug, winner), born (id), win1 (id, slug, name), title (id, slug, name).
    races: run races {year, date, name, slug, winner}; deciders: {year, date, slug, name, champion}."""
    ev = [[r["date"][5:10], r["year"], "race", r["name"], r["slug"], r["winner"]] for r in races]
    ev += [[d["dob"][5:10], int(d["dob"][:4]), "born", d["id"]] for d in drivers if d.get("dob")]
    first = {}
    for r in sorted(results, key=lambda r: (r["date"], r["round"])):
        if r["position_number"] == 1 and r["driver_id"] not in first:
            first[r["driver_id"]] = r
    ev += [[r["date"][5:10], r["year"], "win1", i, r["slug"], r["name"]] for i, r in first.items()]
    ev += [[d["date"][5:10], d["year"], "title", d["champion"], d["slug"], d["name"]] for d in deciders]
    return sorted(ev, key=lambda e: (e[0], e[1], e[2]))
