"""Pure helpers that turn DB rows into the site's JSON: slugs, facts, generated story copy, telemetry."""
import re
import unicodedata

import numpy as np
import pandas as pd

RACE_LIKE = ("race", "sprint")
QUALI_LIKE = ("q", "sq")


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def event_slug(rnd: int, event_name: str) -> str:
    name = unicodedata.normalize("NFKD", event_name.replace(" Grand Prix", "")).encode("ascii", "ignore").decode()
    return f"{rnd:02d}-" + re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _family(row: dict) -> str:
    return (row.get("full_name") or row["driver_id"]).split()[-1]


def _by_pos(results: list[dict]) -> list[dict]:
    return sorted((r for r in results if r.get("position")), key=lambda r: r["position"])


def _best_q(r: dict) -> float | None:
    return r.get("q3_s") or r.get("q2_s") or r.get("q1_s")


def _classified(r: dict) -> bool:
    return str(r.get("classified_position") or "").isdigit()


def practice_rows(fastest: list[tuple[str, float]], meta: dict[str, dict]) -> list[dict]:
    """Practice classification: drivers ranked by fastest lap, then those with no timed lap (no position)."""
    ranked = sorted(fastest, key=lambda f: f[1])
    rows = [{**meta.get(c, {"driver_id": c}), "driver_id": c, "position": i + 1, "time_s": t}
            for i, (c, t) in enumerate(ranked)]
    timed = {c for c, _ in ranked}
    return rows + [{**m, "driver_id": c, "position": None, "time_s": None} for c, m in meta.items() if c not in timed]


def reference_lap(fastest: list[tuple[int, float]], with_telemetry: set[int]) -> int | None:
    """The quickest lap (lap_id, time) that has telemetry: it sets the track outline and lap length."""
    return next((lap_id for lap_id, _ in sorted(fastest, key=lambda f: f[1]) if lap_id in with_telemetry), None)


def _started(r: dict) -> bool:
    return str(r.get("classified_position") or "") != "W"   # FastF1: W = withdrawn / did not start


def key_facts(results: list[dict], slug: str) -> dict:
    ordered = _by_pos(results)
    if slug in RACE_LIKE:
        starters = sum(_started(r) for r in results)
        moves = []
        for r in ordered:
            if not _classified(r):
                continue
            grid = r["grid"] if r.get("grid") and r["grid"] > 0 else starters
            moves.append({"code": r["driver_id"], "grid": grid, "pos": r["position"], "delta": grid - r["position"]})
        gained = max(moves, key=lambda m: m["delta"], default=None)
        lost = min(moves, key=lambda m: m["delta"], default=None)
        strip = lambda m: {k: m[k] for k in ("code", "grid", "pos")}  # noqa: E731
        winner = ordered[0] if ordered else None
        second = ordered[1] if len(ordered) > 1 else None
        return {
            "winner": winner["driver_id"] if winner else None,
            "winner_grid": (winner.get("grid") or starters) if winner else None,
            "pole": next((r["driver_id"] for r in results if r.get("grid") == 1), None),
            "margin_s": second.get("time_s") if second and second.get("status") == "Finished" else None,
            "most_gained": strip(gained) if gained and gained["delta"] > 0 else None,
            "most_lost": strip(lost) if lost and lost["delta"] < 0 else None,
        }
    timed = [r for r in ordered if (_best_q(r) if slug in QUALI_LIKE else r.get("time_s"))]
    t = _best_q if slug in QUALI_LIKE else (lambda r: r["time_s"])
    gap = round(t(timed[1]) - t(timed[0]), 3) if len(timed) > 1 else None
    key = "pole" if slug in QUALI_LIKE else "fastest"
    return {key: timed[0]["driver_id"] if timed else None, "gap_s": gap}


def story(results: list[dict], slug: str) -> str:
    ordered = _by_pos(results)
    names = {r["driver_id"]: _family(r) for r in results}
    f = key_facts(results, slug)
    if slug in RACE_LIKE:
        if len(ordered) < 2:
            return ""
        w, p2 = names[ordered[0]["driver_id"]], names[ordered[1]["driver_id"]]
        start = "pole" if f["winner_grid"] == 1 else f"{ordinal(f['winner_grid'])} on the grid"
        s = (f"{w} won from {start}, {f['margin_s']:.1f} seconds clear of {p2}." if f["margin_s"] is not None
             else f"{w} won from {start} ahead of {p2}.")
        g = f["most_gained"]
        if g:
            s += (f" {names[g['code']]} made up the most ground, "
                  f"from {ordinal(g['grid'])} on the grid to {ordinal(g['pos'])}.")
        return s
    lead = f.get("pole") or f.get("fastest")
    if not lead or f["gap_s"] is None:
        return ""
    timed = [r for r in ordered if (_best_q(r) if slug in QUALI_LIKE else r.get("time_s"))]
    second = names[timed[1]["driver_id"]]
    verb = "took pole" if slug in QUALI_LIKE else "was fastest"
    return f"{names[lead]} {verb}, {f['gap_s']:.3f} seconds ahead of {second}."


def align_distance(d, x, y, corners: list[dict], lap_length: float) -> np.ndarray:
    """Remap a lap's own distance so it matches the session's corner distances (and lap length).

    Each driver's distance is integrated from their own speed, so it drifts; anchoring it at every
    corner keeps two drivers' distances comparable (gap/delta) and aligned at the timing line.
    """
    d, x, y = (np.asarray(a, dtype=float) for a in (d, x, y))
    scale = d[-1] / lap_length if lap_length else 1.0
    src, dst = [0.0], [0.0]
    for c in sorted(corners, key=lambda c: c["d"]):
        expect = c["d"] * scale
        window = np.where(np.abs(d - expect) <= 0.15 * d[-1])[0]   # avoid matching a crossing part of the track
        if not len(window):
            continue
        i = window[np.argmin((x[window] - c["x"]) ** 2 + (y[window] - c["y"]) ** 2)]
        if d[i] > src[-1] and c["d"] > dst[-1]:
            src.append(d[i])
            dst.append(c["d"])
    src.append(max(d[-1], src[-1] + 1e-6))
    dst.append(lap_length)
    return np.maximum.accumulate(np.interp(d, src, dst))


def encode_telemetry(rows: pd.DataFrame, corners: list[dict], lap_length: float, lap_time: float) -> dict | None:
    """Column arrays for the replay; None if too sparse to animate (< 50% of a 4 Hz lap)."""
    if len(rows) < 0.5 * lap_time * 4:
        return None
    rows = rows.sort_values("timestamp")
    d = align_distance(rows["distance"], rows["x"], rows["y"], corners, lap_length)
    t = rows["timestamp"].to_numpy(float)
    return {
        "t": np.round(t - t[0], 3).tolist(),
        "x": np.round(rows["x"].to_numpy(float)).astype(int).tolist(),   # FastF1 units are 0.1 m
        "y": np.round(rows["y"].to_numpy(float)).astype(int).tolist(),
        "d": np.round(d, 1).tolist(),
        **{k: rows[k].fillna(0).round().astype(int).tolist() for k in ("speed", "throttle", "gear")},
        "brake": rows["brake"].fillna(0).astype(bool).astype(int).tolist(),
    }
