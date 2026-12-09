"""What-if: replay a real race, then swap one car at a time onto other tyre plans.

Everyone else keeps their real plan, pace, retirement and the race's real safety-car laps; the swapped car's mean
finishing place and F1 points come from S scenarios per plan. The car's real plan is always one of the rows, so a
difference against it comes from the same batch of scenarios."""
import json
import os
import time
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

from app.predictor.data import history_rows
from app.strategy.choose import F1_POINTS, Plan, candidates
from app.strategy.data import is_wet, lap_flags, load_laps, race_length
from app.strategy.field import Car, Traffic, plan_laps, run_field, simulate_race
from app.strategy.field_data import replay_inputs
from app.strategy.model import Fit
from app.strategy.replay import _grids, replay_mae
from app.strategy.traffic import fit_pairs, race_pairs
from app.strategy.train import FROM, build_history

OUT = Path("data/strategy")
S, K = 100, 6  # scenarios per plan; plans per driver besides the real one
CLASSIFIED = 0.9  # a car that completed this share of the race distance is a finisher, not a retirement


@dataclass(frozen=True)
class PlanResult:
    compounds: tuple[str, ...]
    stops: tuple[int, ...]
    place: float
    points: float
    real: bool


def alternatives(fit: Fit, car: Car, k: int = 6) -> list[Plan]:
    """The k best plans by green-flag time, plus the car's real plan when it is not among them."""
    plans = candidates(fit, k)
    real = (car.compounds, car.stops)
    return plans if real in plans else [*plans, real]


def what_if(fit: Fit, cars: list[Car], traffic: Traffic, sc: np.ndarray, vsc: np.ndarray, S: int = 100, k: int = 6,
            seed: int = 0) -> dict[str, list[PlanResult]]:
    """abbr -> plan rows sorted by mean finishing place; [] for a car that retired. sc, vsc are (1, N) masks."""
    N = fit.N
    rng = np.random.default_rng(seed)
    grid, pace = np.array([c.grid for c in cars]), np.array([c.pace for c in cars])
    retire = np.array([N if c.retire is None else c.retire for c in cars])
    real = [plan_laps(fit, c.compounds, c.stops) for c in cars]
    real_tyre, real_pit = np.stack([t for t, _ in real]), np.stack([p for _, p in real])  # (C, N)
    pts = np.array([*F1_POINTS, 0.0])
    out: dict[str, list[PlanResult]] = {}
    for i, car in enumerate(cars):
        if car.retire is not None:
            out[car.abbr] = []
            continue
        plans = alternatives(fit, car, k)
        laps = [plan_laps(fit, *p) for p in plans]
        K = len(plans)
        tyre = np.tile(real_tyre, (K * S, 1, 1))  # row p*S+s: scenario s with car i on plan p
        pit = np.tile(real_pit, (K * S, 1, 1))
        tyre[:, i] = np.repeat(np.stack([t for t, _ in laps]), S, axis=0)
        pit[:, i] = np.repeat(np.stack([p for _, p in laps]), S, axis=0)
        race = run_field(fit, grid, pace, retire, tyre, pit, traffic, np.tile(sc, (K * S, 1)),
                         np.tile(vsc, (K * S, 1)), rng)
        place = race.finish[:, i].reshape(K, S)
        points = pts[np.minimum(place, 11) - 1].mean(1)
        rows = [PlanResult(tuple(p[0]), tuple(p[1]), float(place[j].mean()), float(points[j]),
                           p == (car.compounds, car.stops)) for j, p in enumerate(plans)]
        out[car.abbr] = sorted(rows, key=lambda r: r.place)
    return out


def _num(x: float) -> float | None:
    return None if x is None or np.isnan(x) else round(float(x), 3)


def build_race(race_laps: pd.DataFrame, fit: Fit, grid: dict[str, int], traffic: Traffic, driver_ids: dict[str, str],
               S: int = S, seed: int = 0) -> dict:
    """The what-if page for one race. Drivers without an id in `driver_ids` are left out."""
    N = race_length(race_laps)
    f = replace(fit, N=N)
    cars, sc, vsc = replay_inputs(race_laps, f, grid)
    # a car a lap or two down finished the race: let it run the full distance (the clock puts it behind the leaders)
    cars = [replace(c, retire=None) if c.retire is not None and c.retire >= CLASSIFIED * N else c for c in cars]
    rows = what_if(f, cars, traffic, sc, vsc, S=S, seed=seed)
    base = simulate_race(f, cars, traffic, np.repeat(sc, S, 0), np.repeat(vsc, S, 0),
                         np.random.default_rng(seed)).finish.mean(0)
    last = race_laps.sort_values("lap_number").groupby("abbr").position.last()  # each car's final position
    drivers = []
    for i, c in enumerate(cars):
        if c.abbr not in driver_ids:
            continue
        done = c.retire is None and c.abbr in last.index and pd.notna(last[c.abbr])
        drivers.append({
            "driver": driver_ids[c.abbr], "abbr": c.abbr, "grid": c.grid, "actual": int(last[c.abbr]) if done else None,
            "retired_lap": c.retire, "sim_place": _num(base[i]),
            "plans": [{"compounds": list(r.compounds), "stops": list(r.stops), "place": round(r.place, 2),
                       "points": round(r.points, 2), "real": r.real} for r in rows[c.abbr]]})
    replay = replay_mae(race_laps, fit, grid, traffic, seed=seed)
    return {"laps": N, "sc_laps": [int(x) + 1 for x in np.flatnonzero(sc[0])],
            "vsc_laps": [int(x) + 1 for x in np.flatnonzero(vsc[0])],
            "replay": {k: (int(v) if k == "n" else _num(v)) for k, v in replay.items()}, "drivers": drivers}


def main() -> None:
    t0 = time.time()
    load_dotenv()
    e = create_engine(os.environ["SYNC_DATABASE_URL"])
    rows = history_rows(e)
    grids = _grids(rows)
    ids: dict = {}
    for r in rows:
        ids.setdefault((r["year"], r["round"]), {})[r["abbr"]] = r["driver_id"]
    info = pd.read_sql("""select id race_id, year, round, date::text date, circuit_id,
                                 coalesce(scheduled_laps, laps) laps from f1db.race where year >= 2022""", e)
    meta = {(r.year, r["round"]): r.to_dict() for _, r in info.iterrows()}
    races = {}
    for k, d in load_laps(e, ("race",)).groupby(["year", "round"]):
        k = (int(k[0]), int(k[1]))
        if k in meta and not is_wet(d):
            races[k] = d.reset_index(drop=True)
    after = build_history(races, meta)["after"]
    pairs, out = {}, []
    print(f"== Data loaded ({time.time() - t0:.0f}s): {len(races)} dry races ==", flush=True)
    for k in sorted(k for k in races if k[0] >= FROM and k in after and k in grids):
        if lap_flags(races[k].track_status).red.any():
            continue
        before = [j for j in races if j in after and meta[j]["date"] < meta[k]["date"]]
        for j in before:
            if j not in pairs:
                pairs[j] = race_pairs(races[j], after[j])
        traffic = fit_pairs([pairs[j] for j in before])
        page = build_race(races[k], after[k], grids[k], traffic, ids.get(k, {}), seed=k[0] * 100 + k[1])
        out.append({"race_id": meta[k]["race_id"], "year": k[0], "round": k[1], "circuit": meta[k]["circuit_id"],
                    **page})
        print(f"  {k[0]} R{k[1]:<2} {meta[k]['circuit_id']:<22} {len(page['drivers'])} drivers, replay error "
              f"{page['replay']['sim']} ({time.time() - t0:.0f}s)", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "whatif.json").write_text(json.dumps({
        "trained_at": datetime.now().isoformat(timespec="seconds"), "settings": {"S": S, "k": K}, "races": out},
        separators=(",", ":")), encoding="utf-8")
    print(f"\n== Saved {OUT / 'whatif.json'}: {len(out)} races ({time.time() - t0:.0f}s) ==")


if __name__ == "__main__":
    main()
