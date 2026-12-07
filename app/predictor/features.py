"""Pre-race features: one row per driver per race, built only from races dated before it (no leakage)."""
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from app.predictor.practice import PRACTICE

HISTORY = ["d_form5", "t_form5", "d_dnf20", "t_dnf20", "d_circuit", "field", "tm_gap5", "era", "is_new_era_season"]
QUALI = ["grid", "qpos", "gap_pct"]
FRI = HISTORY + PRACTICE
SAT = HISTORY + PRACTICE + QUALI
FEATURES = SAT  # ponytail: alias until model.py/run.py move to FRI/SAT (plan tasks 4 and 6)
ERAS = [2009, 2014, 2017, 2022, 2026]


def _era(year: int) -> int:
    return sum(year >= y for y in ERAS)


def _mean(xs) -> float:
    return float(np.mean(xs)) if xs else np.nan


def build_features(rows: list[dict], practice: pd.DataFrame | None = None) -> pd.DataFrame:
    """rows: {race_id, date, year, round, circuit_id, driver_id, abbr, constructor_id, grid, qpos, qtime_ms, order,
    classified}; order (finishing display order) is None for a race not yet run. practice: practice_features()
    output, merged on (year, round, abbr)."""
    races = defaultdict(list)
    for r in rows:
        races[(r["date"], r["round"], r["race_id"])].append(r)
    d_hist, d_dnf = defaultdict(lambda: deque(maxlen=5)), defaultdict(lambda: deque(maxlen=20))
    t_hist, t_dnf = defaultdict(lambda: deque(maxlen=5)), defaultdict(lambda: deque(maxlen=20))
    circ = defaultdict(list)
    tm, prev = defaultdict(lambda: deque(maxlen=5)), {}
    out = []
    for key in sorted(races):
        rs = races[key]
        field = len(rs)
        times = [r["qtime_ms"] for r in rs if r["qtime_ms"]]
        best = min(times) if times else None
        for r in rs:
            d, t = r["driver_id"], r["constructor_id"]
            out.append({**{k: r[k] for k in ("race_id", "date", "year", "round", "circuit_id", "driver_id",
                                              "constructor_id")}, "abbr": r.get("abbr"),
                        "classified": r["classified"],
                        "grid": r["grid"] or field + 1, "qpos": r["qpos"] if r["qpos"] else np.nan,
                        "gap_pct": round(100 * (r["qtime_ms"] / best - 1), 3) if r["qtime_ms"] and best else np.nan,
                        "field": field, "d_form5": _mean(d_hist[d]), "t_form5": _mean(t_hist[t]),
                        "d_dnf20": _mean(d_dnf[d]), "t_dnf20": _mean(t_dnf[t]),
                        "d_circuit": _mean(circ[(d, r["circuit_id"])]), "tm_gap5": _mean(tm[d]),
                        "era": _era(r["year"]), "is_new_era_season": int(r["year"] in ERAS),
                        "prev_order": prev.get(d, np.nan),
                        "order": r["order"] if r["order"] is not None else np.nan})
        done = [r for r in rs if r["order"] is not None]
        for r in done:  # history updates after the race's own rows are built
            d_hist[r["driver_id"]].append(r["order"])
            d_dnf[r["driver_id"]].append(0.0 if r["classified"] else 1.0)
            t_dnf[r["constructor_id"]].append(0.0 if r["classified"] else 1.0)
            circ[(r["driver_id"], r["circuit_id"])].append(r["order"])
            prev[r["driver_id"]] = r["order"]
            mates = [m["order"] for m in done if m["constructor_id"] == r["constructor_id"]
                     and m["driver_id"] != r["driver_id"] and m["classified"]]
            if mates:
                tm[r["driver_id"]].append(r["order"] - float(np.mean(mates)))
        for t in {r["constructor_id"] for r in done}:
            t_hist[t].append(min(r["order"] for r in done if r["constructor_id"] == t))
    df = pd.DataFrame(out)
    if practice is not None and not practice.empty:
        return df.merge(practice, on=["year", "round", "abbr"], how="left")
    return df.assign(**{c: np.nan for c in PRACTICE})
