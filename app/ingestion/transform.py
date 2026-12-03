"""Pure transforms from FastF1-shaped DataFrames to rows for the RaceOS tables."""
import math

import numpy as np
import pandas as pd

SESSION_SLUGS = {
    "Practice 1": "fp1", "Practice 2": "fp2", "Practice 3": "fp3",
    "Sprint Qualifying": "sq", "Sprint Shootout": "sq", "Sprint": "sprint",
    "Qualifying": "q", "Race": "race",
}
DEFAULT_COLOR = "#8b8f94"


def session_slug(name: str) -> str:
    try:
        return SESSION_SLUGS[name]
    except KeyError:
        raise ValueError(f"Unknown session name: {name!r}") from None


def _none(v):
    """NaN / NaT / inf → None."""
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return v


def _secs(v):
    v = _none(v)
    if v is None:
        return None
    return v.total_seconds() if hasattr(v, "total_seconds") else float(v)


def _int(v):
    v = _none(v)
    return None if v is None else int(v)


def _timed(laps: pd.DataFrame) -> pd.DataFrame:
    return laps[laps["LapTime"].notna() & ~laps["Deleted"].fillna(False).astype(bool)]


def fastest_lap_numbers(laps: pd.DataFrame) -> dict[str, int]:
    t = _timed(laps)
    if t.empty:
        return {}
    best = t.loc[t.groupby("Driver")["LapTime"].idxmin()]
    return {r.Driver: int(r.LapNumber) for r in best.itertuples()}


def lap_rows(laps: pd.DataFrame, session_id: int) -> list[dict]:
    fastest = fastest_lap_numbers(laps)
    rows = []
    for r in laps.to_dict("records"):
        drv, n = r["Driver"], int(r["LapNumber"])
        deleted = bool(_none(r.get("Deleted")) or False)
        rows.append({
            "session_id": session_id, "driver_id": drv, "lap_number": n,
            "lap_time": _secs(r.get("LapTime")),
            "sector1_time": _secs(r.get("Sector1Time")),
            "sector2_time": _secs(r.get("Sector2Time")),
            "sector3_time": _secs(r.get("Sector3Time")),
            "compound": _none(r.get("Compound")) or "UNKNOWN",
            "tyre_age": _int(r.get("TyreLife")),
            "stint_number": _int(r.get("Stint")),
            # valid = counts for timing (same rule as fastest_lap_numbers); flags are in track_status
            "is_valid": _none(r.get("LapTime")) is not None and not deleted,
            "pit_in_time": _secs(r.get("PitInTime")),
            "pit_out_time": _secs(r.get("PitOutTime")),
            "track_status": str(_none(r.get("TrackStatus")) or ""),
            "position": _int(r.get("Position")),
            "is_fastest": fastest.get(drv) == n,
        })
    return rows


def result_rows(results: pd.DataFrame, session_id: int) -> list[dict]:
    rows = []
    for r in results.to_dict("records"):
        color = str(_none(r.get("TeamColor")) or "").strip().lstrip("#")
        rows.append({
            "session_id": session_id, "driver_id": r["Abbreviation"],
            "full_name": _none(r.get("FullName")), "team": _none(r.get("TeamName")),
            "team_color": f"#{color}" if color else DEFAULT_COLOR,
            "position": _int(r.get("Position")),
            "classified_position": _none(r.get("ClassifiedPosition")),
            "grid": _int(r.get("GridPosition")),
            "status": _none(r.get("Status")), "points": _none(r.get("Points")),
            "time_s": _secs(r.get("Time")),
            "q1_s": _secs(r.get("Q1")), "q2_s": _secs(r.get("Q2")), "q3_s": _secs(r.get("Q3")),
        })
    return rows


TEL_COLUMNS = {"Distance": "distance", "Speed": "speed", "Throttle": "throttle", "Brake": "brake",
               "nGear": "gear", "RPM": "rpm", "DRS": "drs", "X": "x", "Y": "y"}


def telemetry_rows(tel: pd.DataFrame, lap_id: int) -> pd.DataFrame:
    t = tel.dropna(subset=["X", "Y"])
    out = t[[c for c in TEL_COLUMNS if c in t.columns]].rename(columns=TEL_COLUMNS)
    out.insert(0, "timestamp", t["Time"].dt.total_seconds().to_numpy())
    out["brake"] = out["brake"].astype(float)
    out.insert(0, "lap_id", lap_id)
    return out.reset_index(drop=True)


def corner_rows(corners: pd.DataFrame, ref_tel: pd.DataFrame) -> list[dict]:
    rx, ry, rd = (ref_tel[c].to_numpy(dtype=float) for c in ("X", "Y", "Distance"))
    rows = []
    for c in corners.itertuples():
        i = int(np.argmin((rx - c.X) ** 2 + (ry - c.Y) ** 2))
        rows.append({"n": f"{int(c.Number)}{c.Letter or ''}", "x": float(c.X), "y": float(c.Y),
                     "d": round(float(rd[i]), 1)})
    return rows
