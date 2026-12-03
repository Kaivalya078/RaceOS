"""Export step: F1DB history (+ Project 1 qualifying for the next race) → walk-forward predictions → JSON."""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from app.predictor.features import build_features
from app.predictor.model import baseline_order, fit, importance, predict, race_metrics, walk_forward

TRAIN_FROM = 2000
PREDICT_YEARS = [2025, 2026]


def _rows(e, sql: str) -> list[dict]:
    return pd.read_sql(sql, e).replace({np.nan: None}).to_dict("records")


def history_rows(e) -> list[dict]:
    """One row per driver per started Grand Prix since TRAIN_FROM (best row if a car was shared)."""
    rows = _rows(e, f"""
        select r.race_id, x.date::text date, x.year, x.round, x.circuit_id, r.driver_id, r.constructor_id,
               r.race_grid_position_number grid, r.race_qualification_position_number qpos,
               least(q.qualifying_time_millis, q.qualifying_q1_millis, q.qualifying_q2_millis,
                     q.qualifying_q3_millis) qtime_ms,
               r.position_display_order "order", r.position_number is not null classified
        from f1db.race_data r join f1db.race x on x.id = r.race_id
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


def next_race_rows(e) -> tuple[dict | None, list[dict]]:
    """The first F1DB race without results, if Project 1 has ingested its qualifying: rows with order None."""
    race = next(iter(_rows(e, """
        select x.id race_id, x.date::text date, x.year, x.round, x.circuit_id from f1db.race x
        where not exists (select 1 from f1db.race_data d where d.race_id = x.id and d.type = 'RACE_RESULT')
        order by x.date limit 1""")), None)
    if not race:
        return None, []
    quali = _rows(e, f"""
        select x.driver_id code, x.position,
               coalesce(least(x.q1_s, x.q2_s, x.q3_s),  -- some sessions lack Q times: fastest lap instead
                        (select min(l.lap_time) from laps l where l.session_id = s.session_id
                                                             and l.driver_id = x.driver_id)) best_s
        from results x
        join sessions s on s.session_id = x.session_id
        where s.year = {race['year']} and s.round_number = {race['round']} and s.session_type = 'q'""")
    if not quali:
        return race, []
    who = {r["abbreviation"]: r for r in _rows(e, f"""
        select distinct on (d.abbreviation) d.abbreviation, d.id driver_id, r.constructor_id
        from f1db.race_data r join f1db.race x on x.id = r.race_id join f1db.driver d on d.id = r.driver_id
        where x.year = {race['year']} and r.type = 'RACE_RESULT' order by d.abbreviation, x.date desc""")}
    rows = []
    for q in quali:
        if q["code"] not in who:
            print(f"  warning: predictor: no F1DB driver for {q['code']}; skipping the next-race prediction")
            return race, []
        rows.append({**race, "driver_id": who[q["code"]]["driver_id"],
                     "constructor_id": who[q["code"]]["constructor_id"], "grid": q["position"], "qpos": q["position"],
                     "qtime_ms": q["best_s"] * 1000 if q["best_s"] else None, "order": None, "classified": None})
    return race, rows


def _race_json(p: pd.DataFrame, info: dict) -> dict:
    p = p.sort_values("pred_pos")
    done = p.order.notna().all()
    out = {"race": info, "rows": [
        {"driver": r.driver_id, "team": r.constructor_id, "grid": int(r.grid),
         "qpos": None if pd.isna(r.qpos) else int(r.qpos), "pred": int(r.pred_pos),
         "p_podium": round(float(r.p_podium), 3), "p_points": round(float(r.p_points), 3),
         "actual": None if pd.isna(r.order) else int(r.order)} for r in p.itertuples()]}
    if done:
        actual = list(p.sort_values("order").driver_id)
        out["metrics"] = {"model": race_metrics(list(p.driver_id), actual),
                          "grid": race_metrics(baseline_order(p, "grid"), actual),
                          "quali": race_metrics(baseline_order(p, "qpos"), actual)}
    return out


def _summary(races: list[dict]) -> dict:
    def avg(kind, k):
        return round(float(np.nanmean([r["metrics"][kind][k] for r in races])), 3)
    return {kind: {"winner": round(100 * avg(kind, "winner"), 1), "podium": avg(kind, "podium"),
                   "mae": avg(kind, "mae"), "rho": avg(kind, "rho")} for kind in ("model", "grid", "quali")}


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def export_predictions(e, out: Path, by_race: dict) -> int:
    """Writes out/predictions/<year>/<slug>.json and out/predictor.json; returns the number of races predicted.
    by_race: F1DB race id → {year, slug, name}."""
    t0 = time.time()
    nxt, nxt_rows = next_race_rows(e)
    df = build_features(history_rows(e) + nxt_rows)
    info = lambda rid: {k: by_race[rid][k] for k in ("year", "slug", "name")}  # noqa: E731
    done = df[df.order.notna()]
    races = []
    for w in walk_forward(done, PREDICT_YEARS):
        j = _race_json(w["rows"], info(w["race_id"]))
        _write(out / "predictions" / str(j["race"]["year"]) / f"{j['race']['slug']}.json", j)
        races.append({**j["race"], "date": w["date"], "metrics": j["metrics"]})
    final = fit(done)
    nxt_json = None
    if nxt_rows:
        j = _race_json(predict(final, df[df.race_id == nxt["race_id"]]), info(nxt["race_id"]))
        _write(out / "predictions" / str(j["race"]["year"]) / f"{j['race']['slug']}.json", j)
        nxt_json = j["race"]
    _write(out / "predictor.json", {"trained_from": TRAIN_FROM, "years": PREDICT_YEARS, "races": races,
                                    "summary": _summary(races), "importance": importance(final, done),
                                    "next": nxt_json})
    print(f"  predictor: {len(races)} races backtested{', next race predicted' if nxt_json else ''}"
          f" in {time.time() - t0:.0f}s")
    return len(races)
