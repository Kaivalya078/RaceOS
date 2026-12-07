"""Export Postgres → compact JSON for the static site.

Usage: python export.py [--out web/public/data]   (history JSON goes to web/data/history; load F1DB first)
"""
import json
import math
import os
import shutil
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

from app.export.build import (
    QUALI_LIKE,
    RACE_LIKE,
    encode_telemetry,
    event_slug,
    key_facts,
    practice_rows,
    reference_lap,
    story,
)
from app.history.export import export_history

load_dotenv()


def _clean(v):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    if hasattr(v, "item"):
        return _clean(v.item())
    return v


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def _records(df: pd.DataFrame) -> list[dict]:
    return [{k: _clean(v) for k, v in r.items()} for r in df.to_dict("records")]


def export_session(e, s: dict, out: Path) -> dict:
    sid = s["session_id"]
    results = _records(pd.read_sql(f"select * from results where session_id={sid}", e))
    laps = pd.read_sql(f"select * from laps where session_id={sid} order by driver_id, lap_number", e)
    fastest = laps[laps["is_fastest"]].sort_values("lap_time")
    color = {r["driver_id"]: r["team_color"] for r in results}
    meta = {r["driver_id"]: r for r in results}
    slug = s["session_type"]

    timed = fastest.dropna(subset=["lap_time"])
    if slug not in RACE_LIKE and slug not in QUALI_LIKE:   # practice: rank by fastest lap
        story_rows = practice_rows(list(zip(timed["driver_id"], timed["lap_time"], strict=True)), meta)
    else:
        story_rows = results

    tel_all = pd.read_sql(
        f"select t.* from telemetry t join laps l on l.lap_id=t.lap_id where l.session_id={sid} and l.is_fastest", e)
    ref_id = reference_lap(list(zip(timed["lap_id"], timed["lap_time"], strict=True)), set(tel_all["lap_id"]))
    ref_tel = tel_all[tel_all["lap_id"] == ref_id].sort_values("timestamp") if ref_id is not None else None
    lap_length = float(ref_tel["distance"].max()) if ref_tel is not None and len(ref_tel) else 0.0
    corners = s["corners"] or []

    base = out / str(s["year"]) / s["slug"] / slug
    drivers = []
    for r in fastest.itertuples():
        rows = tel_all[tel_all["lap_id"] == r.lap_id]
        enc = encode_telemetry(rows, corners, lap_length, r.lap_time) if r.lap_time else None
        if enc:
            _write(base / "tel" / f"{r.driver_id}.json", {"lap": r.lap_number, "lap_time": r.lap_time, **enc})
        drivers.append({"code": r.driver_id, "fastest": bool(enc)})
    seen = {d["code"] for d in drivers}
    drivers += [{"code": c, "fastest": False} for c in meta if c not in seen]
    for d in drivers:
        m = meta.get(d["code"], {})
        d.update(name=m.get("full_name") or d["code"], team=m.get("team") or "", color=color.get(d["code"], "#8b8f94"))

    outline = {"x": [], "y": []}
    if ref_tel is not None and len(ref_tel):
        outline = {"x": ref_tel["x"].iloc[::4].round(1).tolist(), "y": ref_tel["y"].iloc[::4].round(1).tolist()}

    _write(base / "summary.json", {
        "name": s["event_name"], "session": slug, "session_name": s["session_name"],
        "date": s["session_date"].isoformat() if s["session_date"] is not None else None,
        "story": story(story_rows, slug), "facts": key_facts(story_rows, slug),
        "results": [{
            "code": r["driver_id"], "name": r.get("full_name"), "team": r.get("team"),
            "color": r.get("team_color") or color.get(r["driver_id"]), "pos": r.get("position"),
            "classified": r.get("classified_position"), "grid": r.get("grid"), "status": r.get("status"),
            "time": r.get("time_s"), "pts": r.get("points"), "q1": r.get("q1_s"), "q2": r.get("q2_s"),
            "q3": r.get("q3_s"),
        } for r in sorted(story_rows, key=lambda r: r.get("position") or 99)],
        "circuit": {"rotation": s["rotation"], "corners": corners, "outline": outline, "length": lap_length},
        "drivers": drivers,
    })

    cols = {"driver": "driver_id", "lap": "lap_number", "time": "lap_time", "s1": "sector1_time",
            "s2": "sector2_time", "s3": "sector3_time", "compound": "compound", "tyre_age": "tyre_age",
            "stint": "stint_number", "pit_in": "pit_in_time", "pit_out": "pit_out_time", "position": "position",
            "track_status": "track_status", "valid": "is_valid"}
    _write(base / "laps.json", {k: [_clean(v) for v in laps[c].tolist()] for k, c in cols.items()})
    return {"slug": slug, "date": s["session_date"]}


SITE_FROM_YEAR = 2025  # older seasons are laps-only training data for the predictor


def site_sessions(sessions: pd.DataFrame) -> pd.DataFrame:
    return sessions[sessions["year"] >= SITE_FROM_YEAR]

def main(out: Path) -> None:
    e = create_engine(os.environ["SYNC_DATABASE_URL"])
    sessions = site_sessions(pd.read_sql("select * from sessions order by year, round_number, session_date", e))
    if out.exists():
        shutil.rmtree(out)
    seasons: dict[int, dict] = {}
    for s in sessions.to_dict("records"):
        s["slug"] = event_slug(s["round_number"], s["event_name"])
        info = export_session(e, s, out)
        season = seasons.setdefault(s["year"], {"year": s["year"], "rounds": {}})
        rnd = season["rounds"].setdefault(s["round_number"], {
            "round": s["round_number"], "slug": s["slug"], "name": s["event_name"], "location": s["location"],
            "country": s["country"], "date": None, "sessions": []})
        rnd["sessions"].append(info["slug"])
        rnd["date"] = info["date"].date().isoformat() if info["date"] is not None else rnd["date"]
        print(f"  {s['year']} {s['slug']} {info['slug']}")
    _write(out / "index.json", {"seasons": [
        {"year": y, "rounds": [r for _, r in sorted(v["rounds"].items())]} for y, v in sorted(seasons.items())]})
    p1 = {(y, n): {"slug": r["slug"], "sessions": r["sessions"]}
          for y, v in seasons.items() for n, r in v["rounds"].items()}
    counts = export_history(e, out.parent.parent / "data" / "history", p1, public=out / "history")
    print("  history:", ", ".join(f"{k} {v}" for k, v in counts.items()))


if __name__ == "__main__":
    args = sys.argv[1:]
    main(Path(args[args.index("--out") + 1]) if "--out" in args else Path("web/public/data"))
