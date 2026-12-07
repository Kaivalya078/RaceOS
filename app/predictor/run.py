"""Export step: data/predictor/results.json (from `python -m app.predictor.train`) -> site JSON. Never trains."""
import json
import time
from pathlib import Path

from app.predictor.model import race_metrics

RESULTS = Path("data/predictor/results.json")
SURE = 0.6


def _top(rows: list[dict], call: str) -> dict | None:
    have = [r for r in rows if r[call]]
    if not have:
        return None
    r = min(have, key=lambda r: r[call]["pos"])  # the call is P1, same as the table and the CLI
    return {"driver": r["driver"], "p": r[call]["p_win"]}


def _by(rows: list[dict], key) -> list[str]:
    return [r["driver"] for r in sorted(rows, key=key)]


def site_json(results: dict, by_race: dict) -> tuple[dict, dict[tuple[int, str], dict]]:
    """predictor.json, and per-race pages keyed (year, slug)."""
    ref = lambda rid: {k: by_race[rid][k] for k in ("year", "slug", "name")}  # noqa: E731
    big = 999
    pages, races, sure = {}, [], {c: {"n": 0, "hit": 0} for c in ("fri", "sat")}
    for r in results["races"]:
        rows = sorted(r["rows"], key=lambda x: (x["sat"] or x["fri"])["pos"])
        actual = _by(rows, lambda x: x["actual"] if x["actual"] is not None else big)
        tops = {c: _top(rows, c) for c in ("fri", "sat")}
        for c, t in tops.items():
            if t and t["p"] >= SURE:
                sure[c]["n"] += 1
                sure[c]["hit"] += t["driver"] == actual[0]
        metrics = {c: race_metrics(_by(rows, lambda x, c=c: x[c]["pos"]), actual) for c in ("fri", "sat")}
        metrics["grid"] = race_metrics(_by(rows, lambda x: x["grid"] or big), actual)
        pages[(by_race[r["race_id"]]["year"], by_race[r["race_id"]]["slug"])] = {
            "race": ref(r["race_id"]), "calls": ["fri", "sat"], "rows": rows, "metrics": metrics}
        races.append({**ref(r["race_id"]), "date": r["date"], **tops, "winner": actual[0]})
    nxt = results.get("next")
    if nxt:
        rows = sorted(nxt["rows"], key=lambda x: (x["sat"] or x["fri"])["pos"])
        pages[(by_race[nxt["race_id"]]["year"], by_race[nxt["race_id"]]["slug"])] = {
            "race": ref(nxt["race_id"]), "calls": nxt["calls"], "rows": rows}
    predictor = {"years": sorted({r["year"] for r in races}), "summary": results["summary"], "prob": results["prob"],
                 "calibration": results["calibration"], "sure": sure, "races": races,
                 "next": {**ref(nxt["race_id"]), "calls": nxt["calls"]} if nxt else None}
    return predictor, pages


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def export_predictions(e, out: Path, by_race: dict, results: Path = RESULTS) -> int:
    """Writes out/predictions/<year>/<slug>.json and out/predictor.json; returns the number of races tested.
    by_race: F1DB race id -> {year, slug, name}. `e` is unused (kept so export.py's call stays the same)."""
    if not results.exists():
        raise SystemExit("predictor: no results; run python -m app.predictor.train")
    t0 = time.time()
    predictor, pages = site_json(json.loads(results.read_text(encoding="utf-8")), by_race)
    for (year, slug), page in pages.items():
        _write(out / "predictions" / str(year) / f"{slug}.json", page)
    _write(out / "predictor.json", predictor)
    print(f"  predictor: {len(predictor['races'])} races{', next race' if predictor['next'] else ''}"
          f" ({time.time() - t0:.1f}s)")
    return len(predictor["races"])
