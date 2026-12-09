"""Stage 2 back-test: does the 20-car plan choice beat naive guesses at what teams run?

For every dry, red-flag-free 2023+ race: Phase A's before-race fit, each driver's pace from the weekend's practice
(else qualifying), traffic settings fitted on earlier races only, candidate plans, fictitious play. Scored on the
winning driver's plan and on every finisher's plan. eta is tuned on 2023 races only; the verdict is on 2024+.
Run: python -m app.strategy.field_backtest"""
import json
import os
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

from app.predictor.data import history_rows
from app.strategy.choose import Plan, candidates, fictitious_play
from app.strategy.data import is_wet, lap_flags, load_laps, race_length, stints
from app.strategy.field import Car
from app.strategy.field_data import weekend_pace
from app.strategy.plans import timelines
from app.strategy.replay import _grids
from app.strategy.traffic import fit_pairs, race_pairs
from app.strategy.train import FROM, before_fit, build_history

OUT = Path("data/strategy")
TUNE_YEAR = 2023  # eta is tuned on this season only; later seasons are the verdict
ETAS = (0.5, 1.0, 2.0)
S, ROUNDS, OPTIMISERS = 60, 6, 12  # timed: about 9 s a race (32 s at S=100, 8 rounds, every car)
FLOOR = 1e-3  # probability given to a plan the sim or the history never saw
MH = ("MEDIUM", "HARD")
TOP3 = {MH, ("MEDIUM", "HARD", "HARD"), ("MEDIUM", "MEDIUM", "HARD")}  # picked after seeing the winners: flattering


def _by_sequence(row: np.ndarray, cands: list[Plan]) -> dict[tuple[str, ...], float]:
    out: dict = {}
    for p, plan in zip(row, cands, strict=True):
        out[plan[0]] = out.get(plan[0], 0.0) + float(p)
    return out


def score_race(spread: np.ndarray, cands: list[Plan], real: list[tuple[str, ...]], winner: int) -> dict:
    """spread (C, K) over cands; real[i] is car i's real compound sequence; winner is the winning car's index.
    top1: the winner car's likeliest compound sequence is the winner's real one; top3: it is among its three
    likeliest; logp: mean log probability of every car's real sequence (probability adds up across candidates
    with the same compounds; a sequence that isn't a candidate gets FLOOR)."""
    by = [_by_sequence(row, cands) for row in spread]
    ranked = sorted(by[winner], key=lambda s: -by[winner][s])
    logp = float(np.mean([np.log(max(by[i].get(real[i], 0.0), FLOOR)) for i in range(len(real))]))
    return {"top1": ranked[0] == real[winner], "top3": real[winner] in ranked[:3], "logp": logp}


def _seq(s: pd.DataFrame) -> dict[str, tuple[str, ...]]:
    return {a: tuple(g.compound) for a, g in s.groupby("abbr")}


def main() -> None:
    t0 = time.time()
    load_dotenv()
    e = create_engine(os.environ["SYNC_DATABASE_URL"])
    rows = history_rows(e)
    grids = _grids(rows)
    order, qms = {}, {}
    for r in sorted(rows, key=lambda r: r["order"] or 999):
        order.setdefault((r["year"], r["round"]), []).append(r["abbr"])
        if r["qtime_ms"]:
            qms.setdefault((r["year"], r["round"]), {})[r["abbr"]] = float(r["qtime_ms"])
    info = pd.read_sql("""select id race_id, year, round, date::text date, circuit_id,
                                 coalesce(scheduled_laps, laps) laps from f1db.race where year >= 2022""", e)
    meta = {(r.year, r["round"]): r.to_dict() for _, r in info.iterrows()}
    races = {}
    for k, d in load_laps(e, ("race",)).groupby(["year", "round"]):
        k = (int(k[0]), int(k[1]))
        if k in meta and not is_wet(d):
            races[k] = d.reset_index(drop=True)
    practice = load_laps(e, ("fp1", "fp2", "fp3"))
    history = build_history(races, meta)
    after = history["after"]
    plans = {k: _seq(stints(d)) for k, d in races.items()}  # each driver's real compounds
    done = {k: [plans[k][a] for a in plans[k] if int(d[d.abbr == a].lap_number.max()) == race_length(d)]
            for k, d in races.items()}  # lead-lap finishers' sequences, for the history baselines
    phase_a = {}
    if (OUT / "results.json").exists():
        for x in json.loads((OUT / "results.json").read_text(encoding="utf-8"))["races"]:
            if x["plans"]:
                phase_a[(x["year"], x["round"])] = tuple(x["plans"][0]["compounds"])
    print(f"== Data loaded ({time.time() - t0:.0f}s): {len(races)} dry races ==", flush=True)

    pairs, results, tune, eta = {}, [], {e_: [] for e_ in ETAS}, None
    for k in sorted(k for k in races if k[0] >= FROM and k in grids and k in after):
        if lap_flags(races[k].track_status).red.any():
            continue
        f = before_fit(k, practice, history)
        drivers = [a for a in grids[k] if a in plans[k]]
        if f is None or not drivers or not order.get(k) or order[k][0] not in plans[k]:
            continue
        before = [j for j in races if j in after and meta[j]["date"] < meta[k]["date"]]
        for j in before:
            if j not in pairs:
                pairs[j] = race_pairs(races[j], after[j])
        traffic = fit_pairs([pairs[j] for j in before])
        pr = practice[(practice.year == k[0]) & (practice["round"] == k[1])]
        pace = weekend_pace(pr, qms.get(k, {}), f, drivers)
        cars = [Car(a, grids[k][a], pace[a], (), ()) for a in drivers]
        real, win = [plans[k][a] for a in drivers], drivers.index(order[k][0])
        cands = candidates(f, 15)
        sc, vsc = timelines(f.N, f.p_sc, f.p_vsc, n=S, seed=k[0] * 100 + k[1])
        def play(eta_, f=f, cars=cars, cands=cands, sc=sc, vsc=vsc, traffic=traffic, k=k):
            return fictitious_play(f, cars, traffic, cands, sc, vsc, np.random.default_rng(k[0] * 100 + k[1]),
                                   rounds=ROUNDS, eta=eta_, optimisers=OPTIMISERS)
        if k[0] == TUNE_YEAR:
            for e_ in ETAS:
                tune[e_].append(score_race(play(e_), cands, real, win))
            print(f"  tuning {k[0]} R{k[1]}", flush=True)
            continue
        if eta is None:
            eta = max(ETAS, key=lambda e_: np.mean([s["logp"] for s in tune[e_]]))
            print(f"  eta tuned on {TUNE_YEAR}: {eta}", flush=True)
        spread = play(eta)
        sc_ = score_race(spread, cands, real, win)
        cnt = Counter(s for j in before for s in done[j])
        total = max(sum(cnt.values()), 1)
        winner_seq = real[win]
        top = sorted(_by_sequence(spread[win], cands).items(), key=lambda kv: -kv[1])[:3]
        results.append({
            "year": k[0], "round": k[1], "circuit": meta[k]["circuit_id"], "winner": "-".join(winner_seq),
            "sim_top3": [["-".join(s), round(p, 3)] for s, p in top], **sc_,
            "mh": winner_seq == MH, "top3_fixed": winner_seq in TOP3,
            "mode": bool(cnt) and cnt.most_common(1)[0][0] == winner_seq,
            "hist_logp": float(np.mean([np.log(max(cnt[s] / total, FLOOR)) for s in real])),
            "phase_a": phase_a.get(k) == winner_seq})
        print(f"  {k[0]} R{k[1]:<2} {meta[k]['circuit_id']:<20} winner {'-'.join(winner_seq):<22} "
              f"top1 {sc_['top1']!s:<5} top3 {sc_['top3']!s:<5} ({time.time() - t0:.0f}s)", flush=True)

    n = max(len(results), 1)
    print(f"\n== Tuning on {TUNE_YEAR} races (not part of the verdict) ==")
    for e_ in ETAS:
        t = tune[e_]
        print(f"  eta {e_}: top1 {sum(s['top1'] for s in t)}/{len(t)}  top3 {sum(s['top3'] for s in t)}/{len(t)}  "
              f"logp {np.mean([s['logp'] for s in t]):.3f}")
    tot = lambda key: sum(r[key] for r in results)  # noqa: E731
    print(f"\n== Verdict: {len(results)} dry, red-flag-free races, {TUNE_YEAR + 1}+ ==")
    m = len(results)
    line = lambda name, a="", b="", c="": print(f"  {name:<38}{a:>20}{b:>26}{c:>16}")  # noqa: E731
    line("", "winner's exact plan", "winner's plan in top 3", "mean log-prob")
    line(f"20-car simulator (eta {eta})", f"{tot('top1')}/{m}", f"{tot('top3')}/{m}",
         f"{np.mean([r['logp'] for r in results]):.3f}")
    line("Phase A model alone", f"{tot('phase_a')}/{m}")
    line("always Medium-Hard", f"{tot('mh')}/{m}")
    line("always MH / MHH / MMH (flattering)", "", f"{tot('top3_fixed')}/{m}")
    line("most common plan so far", f"{tot('mode')}/{m}")
    line("history only (log-prob)", "", "", f"{np.mean([r['hist_logp'] for r in results]):.3f}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "field_results.json").write_text(json.dumps({
        "trained_at": datetime.now().isoformat(timespec="seconds"), "eta": eta, "settings": {
            "S": S, "rounds": ROUNDS, "optimisers": OPTIMISERS},
        "tuning": {str(e_): tune[e_] for e_ in ETAS}, "races": results}), encoding="utf-8")
    print(f"\n== Saved {OUT / 'field_results.json'} ({time.time() - t0:.0f}s) ==  n={n}")


if __name__ == "__main__":
    main()
