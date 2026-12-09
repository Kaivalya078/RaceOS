"""Fit the strategy model and print every step: python -m app.strategy.train

For every dry 2023+ race: a before-race fit (that weekend's practice + earlier races at the track) gives the
ranked plans; an after-race fit (the race's own laps) gives each driver's verdict. Both are back-tested on race
time. Saves data/strategy/results.json for the site export."""
import json
import os
import time
from dataclasses import asdict, replace
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine

from app.predictor.data import abbr_map, history_rows, next_race_rows
from app.predictor.practice import _long_runs
from app.strategy.data import DRY, green, is_wet, lap_flags, load_laps, race_length, stints, stops
from app.strategy.model import Fit, Tyre, fit_laps, lap_time, sc_rates, shrink
from app.strategy.plans import MIN_STINT, SC_FACTOR, VSC_FACTOR, families, green_costs, plan_time, simulate

OUT = Path("data/strategy")
FROM = 2023  # the first season with a previous year to learn from
MIN_SC_RACES = 3  # fewer earlier races at a track than this: use the rate over all earlier races
TRACK_TYRES = False  # tyre pace/wear from earlier years here made forecasts worse (14.8s vs 11.2s): season-wide
LIFE_PCT = 90  # a compound's life = this percentile of the stints teams ran on it
MIN_STINTS = 20  # stints needed on a compound before they set its life
RUN_TOL = 0.5  # practice long-run laps further than this from the run's median are cool-down or push laps


def _pit_loss(st: pd.DataFrame) -> float:
    loss = pd.to_numeric(st.loss_s)
    ok = st[st.neutral.isna() & np.isfinite(loss) & (loss > 0)]
    return float(ok.loss_s.median()) if len(ok) else np.nan


def build_history(races: dict, meta: dict) -> dict:
    """races: (year, round) -> race laps of dry races; meta: (year, round) -> {circuit_id, date, laps}.
    Adds each race's own (after-race) fit with its pit loss and SC rates."""
    after, st = {}, {}
    for k, d in races.items():
        st[k] = stops(d)
        f = fit_laps(d, race_length(d))
        if f:
            p_sc, p_vsc = sc_rates([d])
            after[k] = replace(f, pit_loss=_pit_loss(st[k]), p_sc=p_sc, p_vsc=p_vsc)
    return {"races": races, "meta": meta, "after": after, "stops": st}


def _median_fit(fits: list[Fit], N: int, rates: tuple[float, float], pit: float) -> Fit:
    """Season-wide default: the median of each number over earlier races' fits."""
    med = lambda xs: float(np.median(xs)) if xs else np.nan  # noqa: E731
    tyres = {}
    for c in DRY:
        ts = [f.tyres[c] for f in fits if c in f.tyres]
        cl = [t for t in ts if t.cliff_k > 0]
        # ponytail: a cliff only if most races at a typical track showed one
        cliff = (med([t.cliff_age for t in cl]), med([t.cliff_k for t in cl])) if len(cl) * 2 > len(ts) else (99.0, 0)
        tyres[c] = Tyre(offset=med([t.offset for t in ts]), deg=med([t.deg for t in ts]), cliff_age=cliff[0],
                        cliff_k=cliff[1], laps=0)
    return Fit(base=med([f.base for f in fits]), fuel=med([f.fuel for f in fits]), tyres=tyres, pit_loss=pit,
               p_sc=rates[0], p_vsc=rates[1], N=N)


def tyre_life(track: list, season: list, N: int, min_n: int = MIN_STINTS) -> dict[str, float]:
    """How long each compound lasts, from the stints teams ran: (stints frame, race laps) pairs from earlier
    races at this track, else from the whole season as a share of race distance. Too few stints: no limit.
    Never below a quarter of the race, so a 3-stop plan always fits."""
    def lens(pairs, share):
        if not pairs:
            return pd.DataFrame(columns=["compound", "n"])
        d = pd.concat([s.assign(n=(s.end_lap - s.start_lap + 1) / (n if share else 1)) for s, n in pairs])
        return d[["compound", "n"]]
    t, s = lens(track, False), lens(season, True)
    out = {}
    for c in DRY:
        tc, sc = t.n[t.compound == c], s.n[s.compound == c]
        if len(tc) >= min_n:
            life = np.percentile(tc, LIFE_PCT)
        else:
            life = np.percentile(sc, LIFE_PCT) * N if len(sc) >= min_n else np.inf
        out[c] = float(max(life, np.ceil(N / 4)))
    return out


def clean_runs(runs: pd.DataFrame) -> pd.DataFrame:
    """Practice long runs without cool-down or push laps; runs left shorter than MIN_STINT laps are dropped."""
    k = runs[(runs.lap_time - runs.groupby("run").lap_time.transform("median")).abs() <= RUN_TOL]
    return k[k.groupby("run").lap_time.transform("size") >= MIN_STINT]


def before_fit(race_key, practice: pd.DataFrame, history: dict) -> Fit | None:
    """The forecast for one race: that weekend's practice long runs shrunk toward earlier races at the track,
    else toward the median of all earlier races. Never reads the race's own laps."""
    meta, after = history["meta"], history["after"]
    m = meta[race_key]
    N = int(m["laps"])
    earlier = sorted((k for k in after if meta[k]["date"] < m["date"]), key=lambda k: meta[k]["date"])
    if not earlier:
        return None
    same = [k for k in earlier if meta[k]["circuit_id"] == m["circuit_id"]]
    all_stops = pd.concat([history["stops"][k] for k in earlier])
    default = _median_fit([after[k] for k in earlier], N, sc_rates([history["races"][k] for k in earlier]),
                          _pit_loss(all_stops))
    prior = None
    if same:
        laps = pd.concat([history["races"][k].assign(  # line the fuel term up with this race's length
            lap_number=lambda d, k=k: d.lap_number + N - race_length(history["races"][k]),
            who=lambda d, k=k: f"{k}-" + d.abbr) for k in same])
        prior = fit_laps(laps, N, group="who")
    if prior:
        rates = sc_rates([history["races"][k] for k in same]) if len(same) >= MIN_SC_RACES else \
            (default.p_sc, default.p_vsc)
        prior = replace(prior, pit_loss=_pit_loss(pd.concat([history["stops"][k] for k in same])),
                        p_sc=rates[0], p_vsc=rates[1])
    pr = practice[(practice["year"] == race_key[0]) & (practice["round"] == race_key[1])]
    runs = clean_runs(_long_runs(pr)) if len(pr) else pr
    weekend = fit_laps(runs, N, fuel=(prior or default).fuel, group="run") if len(runs) else None
    f = replace(shrink(prior if TRACK_TYRES else None, weekend, default), N=N)
    if prior and not TRACK_TYRES:  # this track's pit lane and safety cars still count
        f = replace(f, pit_loss=prior.pit_loss, p_sc=prior.p_sc, p_vsc=prior.p_vsc)
    life = tyre_life([(stints(history["races"][k]), race_length(history["races"][k])) for k in same],
                     [(stints(history["races"][k]), race_length(history["races"][k])) for k in earlier], N)
    return wear_from_life(replace(f, tyres={c: replace(t, life=life[c]) for c, t in f.tyres.items()}))


def wear_from_life(fit: Fit) -> Fit:
    """Wear per lap from how long teams ran each compound: deg ∝ 1/life, scaled so the mean wear is the fit's.
    Practice can't measure wear well; what teams chose to run can. Drops cliffs. Under two limited compounds: as is."""
    lives = {c: t.life for c, t in fit.tyres.items() if np.isfinite(t.life)}
    if len(lives) < 2:
        return fit
    k = np.mean([fit.tyres[c].deg for c in lives]) * np.mean(list(lives.values()))
    return replace(fit, tyres={c: replace(t, deg=k / lives[c] if c in lives else t.deg, cliff_k=0)
                               for c, t in fit.tyres.items()})


def _neutral(race_laps: pd.DataFrame) -> dict[int, str]:
    f = lap_flags(race_laps.track_status).groupby(race_laps.lap_number.to_numpy()).any()
    return {int(n): "sc" if r.sc else "vsc" for n, r in f.iterrows() if r.sc or r.vsc}


def best_time(fit: Fit, neutral: dict[int, str]) -> float:
    """The fastest legal plan's time on a race whose neutralised laps are known (hindsight)."""
    save = np.zeros(fit.N + 2)
    for lap in range(1, fit.N + 1):
        kind = {neutral.get(lap), neutral.get(lap + 1)}
        save[lap] = fit.pit_loss * (1 - SC_FACTOR if "sc" in kind else 1 - VSC_FACTOR if "vsc" in kind else 0)
    best = np.inf
    for fam in families(fit.N):
        if not set(fam) <= set(fit.tyres):
            continue  # a compound nobody raced
        s, cost = green_costs(fit, fam)
        if len(cost):
            best = min(best, float((cost - save[s].sum(1)).min()))
    return best


def verdicts(race_laps: pd.DataFrame, fit: Fit, N: int) -> list[dict]:
    """Each driver's plan against the best one. lost_s is None for a driver who didn't finish on the lead lap."""
    st = stints(race_laps)
    life = tyre_life([(st, N)], [], N, min_n=5)  # hindsight: no longer than teams ran that day
    fit = replace(fit, N=N, tyres={c: replace(t, life=life[c]) for c, t in fit.tyres.items()})
    neutral = _neutral(race_laps)
    best = best_time(fit, neutral)
    out = []
    for abbr, d in race_laps.groupby("abbr"):
        s = st[st.abbr == abbr]
        comps, laps = s.compound.tolist(), [int(x) for x in s.end_lap.iloc[:-1]]
        done = int(d.lap_number.max()) == N
        ok = done and all(c in fit.tyres for c in comps)
        actual = float(d.lap_time.sum()) if done and d.lap_time.notna().sum() == N else None
        mine = plan_time(fit, comps, laps, neutral) if ok else None
        out.append({"driver": abbr, "compounds": comps, "stop_laps": laps,
                    "actual_s": round(actual, 1) if actual else None, "best_s": round(best, 1),
                    "lost_s": round(mine - best, 1) if mine is not None else None})
    return out


def race_time_errors(race_laps: pd.DataFrame, fit: Fit) -> list[tuple[float, float, float]]:
    """(predicted, baseline, actual) race time for every driver who finished on the lead lap with every lap
    timed. Lap 1 and neutralised laps take the field's median time on that lap in both; each driver's pace
    level is their median green-lap residual (model) or median green lap (baseline)."""
    N = race_length(race_laps)
    fit = replace(fit, N=N)
    neutral = _neutral(race_laps)
    f = lap_flags(race_laps.track_status)
    fixed_lap = race_laps.lap_number.isin([1, *neutral]) | f.red
    field = race_laps.groupby("lap_number").lap_time.median()
    sp = stops(race_laps)
    out = []
    for abbr, d in race_laps.groupby("abbr"):
        if d.lap_number.max() != N or d.lap_time.notna().sum() != N:
            continue
        fx = fixed_lap[d.index]
        run = d[~fx]
        if not run.compound.isin(fit.tyres).all() or run.tyre_age.isna().any():
            continue
        model = np.array([lap_time(fit, c, a, n) for c, a, n in zip(run.compound, run.tyre_age, run.lap_number,
                                                                     strict=True)])
        g = green(run).to_numpy()
        if not g.any():
            continue
        shift = float(np.median(run.lap_time.to_numpy()[g] - model[g]))
        mine = sp[sp.abbr == abbr]
        pit = sum(fit.pit_loss * (SC_FACTOR if n == "sc" else VSC_FACTOR if n == "vsc" else 1)
                  for n in mine.neutral)
        fixed = float(field.loc[d.lap_number[fx]].sum())
        pred = model.sum() + shift * len(run) + fixed + pit
        base = float(run.lap_time[g].median()) * len(run) + fixed + pit
        out.append((float(pred), base, float(d.lap_time.sum())))
    return out


def _mae(rows) -> dict:
    if not rows:
        return {"mae_s": None, "mae_pct": None, "n": 0}
    p, a = np.array([r[0] for r in rows]), np.array([r[1] for r in rows])
    return {"mae_s": round(float(np.abs(p - a).mean()), 1),
            "mae_pct": round(float(100 * (np.abs(p - a) / a).mean()), 3), "n": len(rows)}


def _fit_json(f: Fit | None) -> dict | None:
    if f is None:
        return None
    d = asdict(f)
    r = lambda x: None if x is None or not np.isfinite(x) else round(float(x), 4)  # noqa: E731
    return {k: r(v) if isinstance(v, float) else v for k, v in d.items() if k != "tyres"} | {
        "tyres": {c: {k: r(v) if isinstance(v, float) else v for k, v in t.items()} for c, t in d["tyres"].items()}}


def _fit_line(name: str, f: Fit) -> str:
    t = " ".join(f"{c[0]} {f.tyres[c].offset:+.2f}/{f.tyres[c].deg:.3f}"
                 + (f"@{f.tyres[c].cliff_age:.0f}" if f.tyres[c].cliff_k > 0 else "") for c in DRY if c in f.tyres)
    return (f"  {name:<26} {t}  fuel {f.fuel:.3f}  pit {f.pit_loss:.1f}s  SC {100 * f.p_sc:.1f}%"
            f" VSC {100 * f.p_vsc:.1f}%/lap")


def _plan_str(p: dict) -> str:
    w = ", ".join(f"{a}-{b}" for a, b in p["window"])
    return (f"{p['stops']}-stop {'-'.join(c[0] for c in p['compounds'])} lap {w}  best in {p['best_pct']}%"
            f"  +{p['delta_s']}s")


def main(argv=None) -> None:
    t0 = time.time()
    load_dotenv()
    e = create_engine(os.environ["SYNC_DATABASE_URL"])
    print("== Data ==")
    rows = history_rows(e)
    amap = abbr_map(rows)
    order = {}
    for r in sorted(rows, key=lambda r: r["order"] or 999):
        order.setdefault((r["year"], r["round"]), []).append(r["abbr"])
    info = pd.read_sql("""select id race_id, year, round, date::text date, circuit_id,
                                 coalesce(scheduled_laps, laps) laps from f1db.race where year >= 2022""", e)
    meta = {(r.year, r["round"]): r.to_dict() for _, r in info.iterrows()}
    race_laps = load_laps(e, ("race",))
    practice = load_laps(e, ("fp1", "fp2", "fp3"))
    races, wet, skipped = {}, set(), []
    for k, d in race_laps.groupby(["year", "round"]):
        k = (int(k[0]), int(k[1]))
        if k not in meta:
            skipped.append(f"{k} not in F1DB")
        elif is_wet(d):
            wet.add(k)
        else:
            races[k] = d.reset_index(drop=True)
    for y, g in race_laps.groupby("year"):
        print(f"  {y}: {g.groupby('round').ngroups} races, {len(g)} laps")
    print(f"  wet races skipped: {', '.join(f'{y} R{r}' for y, r in sorted(wet)) or 'none'}")
    for s in skipped:
        print(f"  skipped: {s}")
    print(f"  practice laps: {len(practice)}")
    history = build_history(races, meta)

    print("\n== Fitted numbers (before the race: practice + earlier years here) ==")
    print("  compound offset/wear per lap (s) @cliff age, fuel s/lap of fuel, pit loss, SC/VSC starts per lap")
    out, back, check = [], {"after": [], "before": [], "baseline": []}, (
        {"winner": 0, "top3": 0, "in_top3_plans": 0, "stops": 0, "n": 0})
    name = lambda k: f"{k[0]} R{k[1]:<2} {meta[k]['circuit_id']}"  # noqa: E731
    for k in sorted(k for k in meta if k[0] >= FROM and (k in races or k in wet)):
        m = meta[k]
        if k in wet:
            out.append({"race_id": int(m["race_id"]), "year": k[0], "round": k[1], "wet": True,
                        "fit": None, "plans": [], "drivers": []})
            continue
        d, after = races[k], history["after"].get(k)
        before = before_fit(k, practice, history)
        if before is None or after is None:
            print(f"  {name(k)}: no fit")
            continue
        print(_fit_line(name(k), before))
        plans = simulate(before, before.N)
        N = race_length(d)
        err_a, err_b = race_time_errors(d, after), race_time_errors(d, before)
        back["after"] += [(p, a) for p, _, a in err_a]
        back["baseline"] += [(b, a) for _, b, a in err_a]
        back["before"] += [(p, a) for p, _, a in err_b]
        vs = verdicts(d, after, N)
        fam = {v["driver"]: v["compounds"] for v in vs}
        top = order.get(k, [])
        if top and plans and top[0] in fam:
            check["n"] += 1
            check["winner"] += plans[0]["compounds"] == fam[top[0]]
            check["top3"] += any(plans[0]["compounds"] == fam.get(a) for a in top[:3])
            check["in_top3_plans"] += any(p["compounds"] == fam[top[0]] for p in plans[:3])
            check["stops"] += plans[0]["stops"] == len(fam[top[0]]) - 1
        for v in vs:
            v["driver"] = amap.get((k[0], v["driver"]), v["driver"])
        out.append({"race_id": int(m["race_id"]), "year": k[0], "round": k[1], "wet": False,
                    "fit": {"before": _fit_json(before), "after": _fit_json(after)}, "plans": plans, "drivers": vs})

    print(f"\n== Race-time back-test: every dry {FROM}+ race, drivers who finished on the lead lap ==")
    summary = {key: _mae(v) for key, v in back.items()}
    for key, label in [("after", "model, after-race fit"), ("before", "model, before-race fit"),
                       ("baseline", "baseline (median green lap x laps)")]:
        s = summary[key]
        print(f"  {label:<36} off by {s['mae_s']}s on average ({s['mae_pct']}% of race time), n={s['n']}")

    print("\n== Plan check: did the before-race best plan match what the front-runners did? ==")
    n = max(check["n"], 1)
    print(f"  winner used it: {check['winner']}/{check['n']} ({100 * check['winner'] / n:.0f}%)"
          f"   any of the top 3: {check['top3']}/{check['n']} ({100 * check['top3'] / n:.0f}%)")
    print(f"  winner's plan in our top 3: {check['in_top3_plans']}/{check['n']}"
          f"   same number of stops as the winner: {check['stops']}/{check['n']}")

    print("\n== Next race ==")
    nxt = None
    race, _, _ = next_race_rows(e)
    key = (race["year"], race["round"]) if race else None
    if key and key in meta and ((practice["year"] == key[0]) & (practice["round"] == key[1])).any():
        f = before_fit(key, practice, history)
        if f:
            plans = simulate(f, f.N)
            print(f"  {name(key)}")
            for p in plans:
                print(f"    {_plan_str(p)}")
            nxt = {"race_id": int(meta[key]["race_id"]), "year": key[0], "round": key[1], "plans": plans}
    if not nxt:
        print("  no practice in yet")

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "results.json"
    path.write_text(json.dumps({"trained_at": datetime.now().isoformat(timespec="seconds"), "backtest": summary,
                                "plan_check": check, "races": out, "next": nxt}), encoding="utf-8")
    print(f"\n== Saved {path} ({len(out)} races, {time.time() - t0:.0f}s) ==")


if __name__ == "__main__":
    main()
