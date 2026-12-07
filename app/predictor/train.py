"""Train the race predictor and print every step: python -m app.predictor.train [--quick]

Tunes Friday (practice) and Saturday (practice + qualifying) rankers on 2022-24, tests them race by race on
2025-26 (each race predicted by a model trained only on races before it), prints the report and saves
data/predictor/results.json for the site export."""
import argparse
import itertools
import json
import math
import os
import time
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

from app.predictor.data import abbr_map, history_rows, load_laps, next_race_rows
from app.predictor.features import FRI, SAT, build_features
from app.predictor.model import (
    Config,
    baseline_order,
    calibration,
    fit,
    predict,
    prob_metrics,
    race_metrics,
    tune_T,
    walk_forward,
)
from app.predictor.practice import PRACTICE, practice_features

OUT = Path("data/predictor")
TEST_YEARS = [2025, 2026]
FOLDS = [2022, 2023, 2024]
GRID = {"max_depth": [3, 5], "learning_rate": [0.05, 0.1], "n_estimators": [200, 400],
        "objective": ["rank:pairwise", "rank:ndcg"], "half_life": [2, 4, math.inf]}
CALLS = {"fri": FRI, "sat": SAT}
TRAIN_FROM = {"fri": 2000, "sat": 2000}
LINEAR_GRID = {"kind": ["linear"], "lam": [0.3, 1.0, 3.0], "K": [1, 3]}
MODEL_GRID = {"fri": LINEAR_GRID, "sat": GRID}  # Friday: linear Plackett-Luce; Saturday: XGBoost ranker
BASELINES = {"fri": {"fastest": "fp_best_pct", "prev": "prev_order"}, "sat": {"grid": "grid", "quali": "qpos"}}


def fold_split(df: pd.DataFrame, year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    return df[df.year < year], df[df.year == year]


def _call(r) -> dict:
    return {"pos": int(r.pred_pos), "p_win": round(float(r.p_win), 3), "p_podium": round(float(r.p_podium), 3),
            "p_points": round(float(r.p_points), 3), "why": list(r.why)}


def _int(v):
    return None if v is None or pd.isna(v) else int(v)


def _dnf(c) -> bool:
    return c is not None and not pd.isna(c) and not bool(c)


def race_rows(fri: pd.DataFrame, sat: pd.DataFrame | None) -> list[dict]:
    """One race's rows for results.json: both calls merged by driver."""
    s = {r.driver_id: r for r in sat.itertuples()} if sat is not None else {}
    return [{"driver": r.driver_id, "team": r.constructor_id, "grid": _int(r.grid), "qpos": _int(r.qpos),
             "actual": _int(r.order), "dnf": _dnf(r.classified),
             "fri": _call(r), "sat": _call(s[r.driver_id]) if r.driver_id in s else None}
            for r in fri.itertuples()]


def _order(p: pd.DataFrame) -> list[str]:
    return list(p.sort_values("pred_pos").driver_id)


def _actual(p: pd.DataFrame) -> list[str]:
    return list(p.sort_values("order").driver_id)


def _avg(ms: list[dict]) -> dict:
    return {"winner": round(100 * float(np.mean([m["winner"] for m in ms])), 1),
            "podium": round(float(np.mean([m["podium"] for m in ms])), 2),
            "mae": round(float(np.mean([m["mae"] for m in ms])), 2),
            "rho": round(float(np.nanmean([m["rho"] for m in ms])), 3)}


def _won(p: pd.DataFrame) -> np.ndarray:
    return (p.order == p.order.min()).to_numpy().astype(int)


def _scope(df: pd.DataFrame, call: str) -> pd.DataFrame:
    return df[df.year >= TRAIN_FROM[call]]


def tune(df: pd.DataFrame, feats: list[str], name: str, grid: dict) -> Config:
    """Grid search over GRID; score = mean validation winner log-loss over FOLDS (tie: rank correlation).
    Folds with no earlier training data are skipped."""
    print(f"\n== Tuning {name} ({len(list(itertools.product(*GRID.values())))} configs x {len(FOLDS)} folds) ==")
    best = None
    for vals in itertools.product(*grid.values()):
        cfg = Config(**dict(zip(grid, vals, strict=True)))
        scores, winners, rhos = [], [], []
        for y in FOLDS:
            train, val = fold_split(df, y)
            if train.empty:
                continue
            m = fit(train, feats, cfg)
            v = val.assign(score=m.predict(val[feats]))
            for _rid, g in v.groupby("race_id"):
                scores.append(g.score.to_numpy())
                winners.append(int(np.argmax(_won(g))))
                rhos.append(race_metrics(list(g.sort_values("score", ascending=False).driver_id), _actual(g))["rho"])
        T = tune_T(scores, winners)
        ll = float(np.mean([prob_metrics(np.exp(s / T) / np.exp(s / T).sum(), np.eye(len(s))[w])["logloss"]
                            for s, w in zip(scores, winners, strict=True)]))
        rho = float(np.nanmean(rhos))
        mark = ""
        if best is None or (-ll, rho) > (-best[1], best[0]):
            best, mark = (rho, ll, replace(cfg, T=T)), "  <- best so far"
        desc = (f"linear L2 {cfg.lam:<4} top-{cfg.K}" if cfg.kind == "linear" else
                f"depth {cfg.max_depth} lr {cfg.learning_rate:<4} trees {cfg.n_estimators} {cfg.objective:<13} "
                f"half-life {cfg.half_life:<3}")
        print(f"  {desc}  rho {rho:.3f}  winner log-loss {ll:.3f}  T {T:.2f}{mark}")
    print(f"  best {name}: {asdict(best[2])}")
    return best[2]


def test(df: pd.DataFrame, feats: list[str], cfg: Config) -> dict:
    return {w["race_id"]: w["rows"] for w in walk_forward(df, TEST_YEARS, feats, cfg)}


def summarize(preds: dict, call: str) -> tuple[dict, dict, list]:
    rows = list(preds.values())
    summary = {"model": _avg([race_metrics(_order(p), _actual(p)) for p in rows])}
    for k, col in BASELINES[call].items():
        summary[k] = _avg([race_metrics(baseline_order(p, col), _actual(p)) for p in rows])
    pm = [prob_metrics(p.p_win.to_numpy(), _won(p)) for p in rows]
    prob = {k: round(float(np.mean([m[k] for m in pm])), 3) for k in ("logloss", "brier")}
    allp = pd.concat(rows)
    cal = calibration(allp.p_win.to_numpy(), (allp.order == allp.groupby("race_id").order.transform("min")).to_numpy())
    return summary, prob, cal


def _print_summary(call: str, summary: dict, prob: dict, cal: list) -> None:
    print(f"\n  {call.upper()}  {'':<10} winner%  podium/3  avg error  order corr")
    for k, m in summary.items():
        print(f"       {k:<10} {m['winner']:>6}  {m['podium']:>8}  {m['mae']:>9}  {m['rho']:>10}")
    print(f"  winner log-loss {prob['logloss']}  Brier {prob['brier']}")
    print("  calibration (predicted win chance -> how often it happened):")
    for lo, hi, n, mp, rate in cal:
        print(f"    {lo:.0%}-{hi:.0%}  n={n:<4} said {mp:.0%}  happened {rate:.0%}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--quick", action="store_true", help="reuse tuned settings from results.json; skip tuning")
    args = ap.parse_args(argv)
    t0 = time.time()
    load_dotenv()
    e = create_engine(os.environ["SYNC_DATABASE_URL"])

    print("== Data ==")
    rows = history_rows(e)
    nxt, nxt_rows, calls = next_race_rows(e)
    amap = abbr_map(rows + nxt_rows)
    for r in rows + nxt_rows:  # ambiguous abbreviations get no practice inputs
        if amap.get((r["year"], r["abbr"])) != r["driver_id"]:
            r["abbr"] = None
    laps = load_laps(e)
    df = build_features(rows + nxt_rows, practice_features(laps))
    done = df[df.order.notna()]
    print(f"  results: {done.year.min()}-{done.year.max()}, {done.race_id.nunique()} races, {len(done)} driver-rows")
    print(f"  practice laps: {len(laps)} from {laps.groupby(['year', 'round']).ngroups} weekends (2022+)")
    recent = done[done.year >= 2022]
    for c in PRACTICE:
        print(f"  {c:<12} filled for {recent[c].notna().mean():.0%} of 2022+ driver-rows")
    no_fp = sorted({(r.year, r["round"]) for _, r in recent.iterrows() if r[PRACTICE].isna().all()})
    if no_fp:
        print(f"  races with no practice data for some drivers: {len(no_fp)}")
    print(f"  inputs: Friday {len(FRI)} {FRI}\n          Saturday adds {[f for f in SAT if f not in FRI]}")

    old = json.loads((OUT / "results.json").read_text()) if (OUT / "results.json").exists() else None
    if args.quick and old:
        best = {k: Config(**v) for k, v in old["best"].items()}
        print("\n== Tuning skipped (--quick): using saved settings ==")
    else:
        best = {call: tune(_scope(done, call), feats, call, MODEL_GRID[call]) for call, feats in CALLS.items()}

    print(f"\n== Test: every {TEST_YEARS[0]}-{TEST_YEARS[-1]} race, trained only on races before it ==")
    preds = {call: test(_scope(done, call), feats, best[call]) for call, feats in CALLS.items()}
    info = done.drop_duplicates("race_id").set_index("race_id")
    races = []
    for rid, sat in sorted(preds["sat"].items(), key=lambda kv: info.loc[kv[0], "date"]):
        fri = preds["fri"][rid]
        win = _actual(sat)[0]
        f1, s1 = _order(fri)[0], _order(sat)[0]
        i = info.loc[rid]
        print(f"  {i.year} R{i['round']:<2} Fri {f1:<20} {'Y' if f1 == win else '.'}  "
              f"Sat {s1:<20} {'Y' if s1 == win else '.'}  won: {win}")
        races.append({"race_id": int(rid), "year": int(i.year), "round": int(i["round"]), "date": i.date,
                      "rows": race_rows(fri.sort_values("pred_pos"), sat)})

    print("\n== Report ==")
    out = {"summary": {}, "prob": {}, "calibration": {}}
    for call in CALLS:
        s, p, c = summarize(preds[call], call)
        out["summary"][call], out["prob"][call], out["calibration"][call] = s, p, c
        _print_summary(call, s, p, c)

    print("\n== Ablation: same models without practice inputs ==")
    ablation = {}
    for call, feats in CALLS.items():
        no_p = [f for f in feats if f not in PRACTICE]
        ablation[f"{call}_no_practice"] = _avg([race_metrics(_order(p), _actual(p))
                                                for p in test(_scope(done, call), no_p, best[call]).values()])
        a, m = ablation[f"{call}_no_practice"], out["summary"][call]["model"]
        print(f"  {call.upper()}: with practice winner {m['winner']}% rho {m['rho']}  |  "
              f"without winner {a['winner']}% rho {a['rho']}")

    nxt_json = None
    if nxt and calls and nxt_rows:
        nd = df[df.race_id == nxt["race_id"]]
        fri = predict(fit(_scope(done, "fri"), FRI, best["fri"]), nd, FRI, best["fri"].T).sort_values("pred_pos")
        sat = predict(fit(_scope(done, "sat"), SAT, best["sat"]), nd, SAT, best["sat"].T) if "sat" in calls else None
        nxt_json = {**{k: nxt[k] for k in ("race_id", "year", "round", "date")}, "calls": calls,
                    "rows": race_rows(fri, sat)}
        print(f"\n== Next race {nxt['year']} R{nxt['round']}: calls {calls} ==")

    OUT.mkdir(parents=True, exist_ok=True)
    for call, feats in CALLS.items():
        fit(_scope(done, call), feats, best[call]).save_model(OUT / f"{call}.json")
    results = {"trained_at": datetime.now().isoformat(timespec="seconds"),
               "best": {k: asdict(v) for k, v in best.items()}, **out, "ablation": ablation, "races": races,
               "next": nxt_json}
    (OUT / "results.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf-8")
    print(f"\nSaved {OUT / 'results.json'} and models in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
