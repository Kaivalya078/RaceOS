"""SQL loaders for the predictor: F1DB result history, practice laps, and the next race's entry list."""
import numpy as np
import pandas as pd

TRAIN_FROM = 2000


def _rows(e, sql: str) -> list[dict]:
    return pd.read_sql(sql, e).replace({np.nan: None}).to_dict("records")


def history_rows(e) -> list[dict]:
    """One row per driver per started Grand Prix since TRAIN_FROM (best row if a car was shared)."""
    rows = _rows(e, f"""
        select r.race_id, x.date::text date, x.year, x.round, x.circuit_id, r.driver_id, d.abbreviation abbr,
               r.constructor_id, r.race_grid_position_number grid, r.race_qualification_position_number qpos,
               least(q.qualifying_time_millis, q.qualifying_q1_millis, q.qualifying_q2_millis,
                     q.qualifying_q3_millis) qtime_ms,
               r.position_display_order "order", r.position_number is not null classified
        from f1db.race_data r join f1db.race x on x.id = r.race_id join f1db.driver d on d.id = r.driver_id
        left join f1db.race_data q on q.race_id = r.race_id and q.driver_id = r.driver_id
                                   and q.type = 'QUALIFYING_RESULT'
        where r.type = 'RACE_RESULT' and x.year >= {TRAIN_FROM}
          and r.position_text not in ('DNS', 'DNQ', 'DNPQ', 'DNP', 'EX')""")
    best = {}
    for r in rows:
        k = (r["race_id"], r["driver_id"])
        if k not in best or r["order"] < best[k]["order"]:
            best[k] = r
    return list(best.values())


def abbr_map(rows: list[dict]) -> dict[tuple[int, str], str]:
    """(year, abbreviation) -> F1DB driver id; an abbreviation two drivers share in a season is dropped."""
    seen: dict[tuple[int, str], set] = {}
    for r in rows:
        if r.get("abbr"):
            seen.setdefault((r["year"], r["abbr"]), set()).add(r["driver_id"])
    for (y, a), ids in sorted(seen.items()):
        if len(ids) > 1:
            print(f"  warning: {y} {a} is ambiguous ({', '.join(sorted(ids))}); no practice inputs for them")
    return {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}


def load_laps(e, from_year: int = 2022) -> pd.DataFrame:
    return pd.read_sql(f"""
        select s.year, s.round_number "round", s.session_type, l.driver_id abbr, l.lap_number, l.lap_time,
               l.tyre_age, l.stint_number, l.is_valid, l.pit_in_time, l.pit_out_time, l.track_status
        from laps l join sessions s on s.session_id = l.session_id
        where s.session_type in ('fp1', 'fp2', 'fp3') and s.year >= {from_year}""", e)


def next_race_rows(e) -> tuple[dict | None, list[dict], list[str]]:
    """The first F1DB race without results: its rows (order None) and which calls can be made.
    calls: ["fri", "sat"] once qualifying is ingested, ["fri"] with only practice, [] with neither."""
    race = next(iter(_rows(e, """
        select x.id race_id, x.date::text date, x.year, x.round, x.circuit_id from f1db.race x
        where not exists (select 1 from f1db.race_data d where d.race_id = x.id and d.type = 'RACE_RESULT')
        order by x.date limit 1""")), None)
    if not race:
        return None, [], []
    types = {r["session_type"] for r in _rows(e, f"""select session_type from sessions
        where year = {race['year']} and round_number = {race['round']}""")}
    who = {r["abbreviation"]: r for r in _rows(e, f"""
        select distinct on (d.abbreviation) d.abbreviation, d.id driver_id, r.constructor_id, x.date::text date
        from f1db.race_data r join f1db.race x on x.id = r.race_id join f1db.driver d on d.id = r.driver_id
        where x.year = {race['year']} and r.type = 'RACE_RESULT' order by d.abbreviation, x.date desc""")}
    base = {**race, "order": None, "classified": None}
    quali = []
    if "q" in types:
        quali = _rows(e, f"""
            select x.driver_id code, x.position,
                   coalesce(least(x.q1_s, x.q2_s, x.q3_s),  -- some sessions lack Q times: fastest lap instead
                            (select min(l.lap_time) from laps l where l.session_id = s.session_id
                                                                 and l.driver_id = x.driver_id)) best_s
            from results x join sessions s on s.session_id = x.session_id
            where s.year = {race['year']} and s.round_number = {race['round']} and s.session_type = 'q'""")
    if quali:
        missing = [q["code"] for q in quali if q["code"] not in who]
        if missing:
            print(f"  warning: predictor: no F1DB driver for {', '.join(missing)}; no next-race prediction")
            return race, [], []
        return race, [{**base, "abbr": q["code"], "driver_id": who[q["code"]]["driver_id"],
                       "constructor_id": who[q["code"]]["constructor_id"], "grid": q["position"],
                       "qpos": q["position"], "qtime_ms": q["best_s"] * 1000 if q["best_s"] else None}
                      for q in quali], ["fri", "sat"]
    if types & {"fp1", "fp2", "fp3"} and who:
        # ponytail: Friday entry list = entrants of this season's latest race; a season opener has none yet
        last = max(w["date"] for w in who.values())
        return race, [{**base, "abbr": a, "driver_id": w["driver_id"], "constructor_id": w["constructor_id"],
                       "grid": None, "qpos": None, "qtime_ms": None}
                      for a, w in who.items() if w["date"] == last], ["fri"]
    return race, [], []
