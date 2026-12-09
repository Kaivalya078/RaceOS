"""Stage 1 gate: replay real races through the 20-car simulator and compare finishing orders.

Every car runs the plan it really ran, with its real pace, real retirement and the race's real safety-car laps, so
this tests the mechanics (dirty air, passing, stop rejoin, bunching), not the strategy search.
Run: python -m app.strategy.replay [--baselines]"""
import os
import sys
from dataclasses import replace

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

from app.predictor.data import history_rows
from app.strategy.data import is_wet, load_laps, race_length
from app.strategy.field import Traffic, plan_laps, simulate_race
from app.strategy.field_data import replay_inputs
from app.strategy.model import Fit
from app.strategy.traffic import fit_pairs, race_pairs
from app.strategy.train import FROM, build_history

NO_GRID = 99  # a driver with no grid slot (pit-lane start) lines up behind the rest


def _ranks(x: np.ndarray) -> np.ndarray:
    return np.argsort(np.argsort(x, kind="stable"), kind="stable") + 1


def replay_mae(race_laps: pd.DataFrame, fit: Fit, grid: dict[str, int], traffic: Traffic | None, S: int = 50,
               seed: int = 0) -> dict[str, float]:
    """Mean absolute finishing-position error over lead-lap finishers: `sim` (mean place over S scenarios, ranked),
    `grid` (everyone keeps their grid slot) and `alone` (each car's plan timed alone on a clear track, plus its
    pace). `sim` is NaN when traffic is None. `n` is the number of finishers scored."""
    N = race_length(race_laps)
    cars, sc, vsc = replay_inputs(race_laps, replace(fit, N=N), grid)
    last = race_laps[race_laps.lap_number == N].set_index("abbr").position
    scored = [i for i, c in enumerate(cars) if c.retire is None and c.abbr in last.index and pd.notna(last[c.abbr])]
    real = np.array([last[cars[i].abbr] for i in scored], float)
    err = lambda pred: float(np.abs(pred[scored] - real).mean()) if scored else float("nan")  # noqa: E731
    f = replace(fit, N=N)
    cost = []
    for c in cars:
        tyre, pit = plan_laps(f, c.compounds, c.stops)
        out = 0.0 if c.retire is None else 1e6 * (1 + N - c.retire)
        cost.append(tyre.sum() + pit.sum() * f.pit_loss + c.pace * N + out)
    res = {"grid": err(_ranks(np.array([c.grid for c in cars]))), "alone": err(_ranks(np.array(cost))),
           "n": len(scored), "sim": float("nan")}
    if traffic is not None:
        r = simulate_race(f, cars, traffic, np.repeat(sc, S, 0), np.repeat(vsc, S, 0), np.random.default_rng(seed))
        res["sim"] = err(_ranks(r.finish.mean(0)))
    return res


def _grids(rows: list[dict]) -> dict[tuple[int, int], dict[str, int]]:
    out: dict = {}
    for r in rows:
        g = r["grid"] if r["grid"] and r["grid"] > 0 else NO_GRID
        out.setdefault((r["year"], r["round"]), {})[r["abbr"]] = g
    return {k: {a: i + 1 for i, a in enumerate(sorted(v, key=lambda a: (v[a], a)))} for k, v in out.items()}


def main(argv: list[str] | None = None) -> None:
    baselines_only = "--baselines" in (sys.argv[1:] if argv is None else argv)
    load_dotenv()
    e = create_engine(os.environ["SYNC_DATABASE_URL"])
    grids = _grids(history_rows(e))
    info = pd.read_sql("""select id race_id, year, round, date::text date, circuit_id,
                                 coalesce(scheduled_laps, laps) laps from f1db.race where year >= 2022""", e)
    meta = {(r.year, r["round"]): r.to_dict() for _, r in info.iterrows()}
    races = {}
    for k, d in load_laps(e, ("race",)).groupby(["year", "round"]):
        k = (int(k[0]), int(k[1]))
        if k in meta and not is_wet(d):
            races[k] = d.reset_index(drop=True)
    history = build_history(races, meta)
    after, pairs, tot = history["after"], {}, {"sim": 0.0, "grid": 0.0, "alone": 0.0, "n": 0}
    for k in sorted(k for k in races if k[0] >= FROM and k in after and k in grids):
        traffic = None
        if not baselines_only:
            for j in (j for j in races if j in after and meta[j]["date"] < meta[k]["date"] and j not in pairs):
                pairs[j] = race_pairs(races[j], after[j])
            traffic = fit_pairs([pairs[j] for j in pairs if meta[j]["date"] < meta[k]["date"]])
        m = replay_mae(races[k], after[k], grids[k], traffic)
        print(f"  {k[0]} R{k[1]:<2} {meta[k]['circuit_id']:<22} sim {m['sim']:.2f}  grid {m['grid']:.2f}  "
              f"alone {m['alone']:.2f}  n={m['n']}", flush=True)
        for key in ("sim", "grid", "alone"):
            tot[key] += (0.0 if np.isnan(m[key]) else m[key]) * m["n"]
        tot["n"] += m["n"]
    n = max(tot["n"], 1)
    mean = {key: tot[key] / n for key in ("sim", "grid", "alone")}
    print(f"\n== Replay, finishing-position error over {tot['n']} lead-lap finishers ==")
    print(f"  everyone keeps their grid slot   {mean['grid']:.3f}")
    print(f"  one-car-alone ordering (Phase A) {mean['alone']:.3f}")
    if not baselines_only:
        print(f"  20-car simulator                 {mean['sim']:.3f}")
        print("GATE: PASS" if mean["sim"] < min(mean["grid"], mean["alone"]) else "GATE: FAIL")


if __name__ == "__main__":
    main()
