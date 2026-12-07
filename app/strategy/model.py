"""One-car race-time model: lap = base + fuel*(N-lap) + offset_c + deg_c*age + cliff_k*max(0, age-cliff_age)^2."""
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

from app.strategy.data import DRY, green, lap_flags

PRIOR_LAPS = 40  # weekend laps on a compound that count as much as the prior
NO_CLIFF = 99.0
CLIFF_AGES = range(10, 51)
CLIFF_GAIN = 0.01  # a cliff must cut the squared error by 1% to be kept


@dataclass
class Tyre:
    offset: float
    deg: float
    cliff_age: float
    cliff_k: float
    laps: int
    life: float = np.inf  # longest stint a plan may use on this compound


@dataclass
class Fit:
    base: float
    fuel: float
    tyres: dict[str, Tyre]
    pit_loss: float
    p_sc: float
    p_vsc: float
    N: int


def lap_time(fit: Fit, compound: str, age: float, lap: int) -> float:
    t = fit.tyres[compound]
    return (fit.base + fit.fuel * (fit.N - lap) + t.offset + t.deg * age
            + t.cliff_k * max(0.0, age - t.cliff_age) ** 2)


def _usable(laps: pd.DataFrame) -> pd.DataFrame:
    ok = green(laps) & laps.is_valid.fillna(False).astype(bool) & laps.compound.isin(DRY) & laps.tyre_age.notna()
    return laps[ok]


def _solve(d, comps, cliffs, group, N, fuel, offsets=True):
    """Least squares with one intercept per group; returns (coef dict, sse)."""
    g = pd.get_dummies(d[group]).astype(float)
    cols = {f"g:{k}": g[k].to_numpy() for k in g.columns}
    y = d.lap_time.to_numpy(float)
    gap = (N - d.lap_number).to_numpy(float)
    if fuel is None:
        cols["fuel"] = gap
    else:
        y = y - fuel * gap
    age = d.tyre_age.to_numpy(float)
    for i, c in enumerate(comps):
        m = (d.compound == c).to_numpy(float)
        if i and offsets:  # comps[0] is the reference compound, offset 0
            cols[f"off:{c}"] = m
        cols[f"deg:{c}"] = m * age
        if c in cliffs:
            cols[f"cliff:{c}"] = m * np.maximum(0, age - cliffs[c]) ** 2
    X = np.column_stack(list(cols.values()))
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    sse = float(((X @ beta - y) ** 2).sum())
    return dict(zip(cols, beta, strict=True)), sse


def fit_laps(laps: pd.DataFrame, N: int, fuel: float | None = None, group: str = "abbr") -> Fit | None:
    """Fit on green, valid laps (not lap 1, not in/out laps), one intercept per driver (or per practice run).
    Pass `fuel` to fix it (practice can't separate fuel from wear). pit_loss and SC rates are left NaN."""
    d = _usable(laps)
    if d.empty:
        return None
    n = d.compound.value_counts()
    # ponytail: offsets are relative to MEDIUM, or to the most-run compound when nobody ran a Medium
    comps = ["MEDIUM"] * ("MEDIUM" in n) + [c for c in n.index if c != "MEDIUM"]
    # one compound per group (a practice run): the intercepts swallow the offsets, and runs are too short to
    # show a cliff, so only wear is learnt
    offsets = bool((d.groupby(group).compound.nunique() > 1).any())
    cliffs: dict[str, float] = {}
    coef, sse = _solve(d, comps, cliffs, group, N, fuel, offsets)
    for c in comps if offsets else []:
        top = d.tyre_age[d.compound == c].max()
        best = None
        for L in CLIFF_AGES:
            if L > top - 3:
                break
            k, s = _solve(d, comps, {**cliffs, c: L}, group, N, fuel, offsets)
            if k[f"cliff:{c}"] > 0 and s < sse * (1 - CLIFF_GAIN) and (best is None or s < best[1]):
                best = (L, s, k)
        if best:
            cliffs[c], sse, coef = best[0], best[1], best[2]
    tyres = {c: Tyre(offset=float(coef.get(f"off:{c}", 0.0)) if offsets else np.nan, deg=float(coef[f"deg:{c}"]),
                     cliff_age=float(cliffs.get(c, NO_CLIFF)), cliff_k=float(coef.get(f"cliff:{c}", 0.0)),
                     laps=int(n[c])) for c in comps}
    base = float(np.median([v for k, v in coef.items() if k.startswith("g:")]))
    return Fit(base=base, fuel=float(coef["fuel"]) if fuel is None else fuel, tyres=tyres,
               pit_loss=np.nan, p_sc=np.nan, p_vsc=np.nan, N=N)


def sc_rates(race_laps_list: list[pd.DataFrame]) -> tuple[float, float]:
    """New safety cars (VSCs) started per race lap, over the given races."""
    sc = vsc = laps = 0
    for r in race_laps_list:
        f = lap_flags(r.track_status).groupby(r.lap_number.to_numpy()).any().sort_index()
        start = lambda s: int((s & ~s.shift(fill_value=False)).sum())  # noqa: E731
        sc += start(f.sc)
        vsc += start(f.vsc & ~f.sc)
        laps += len(f)
    return (sc / laps, vsc / laps) if laps else (np.nan, np.nan)


def _blend(p: Tyre, w: Tyre | None) -> Tyre:
    if w is None:
        return p
    a = w.laps / (w.laps + PRIOR_LAPS)
    mix = lambda x, y: a * y + (1 - a) * x  # noqa: E731
    # short practice runs rarely reach a cliff: no cliff seen there keeps the prior's
    if not w.cliff_k:
        cliff = (p.cliff_age, p.cliff_k)
    elif not p.cliff_k:
        cliff = (w.cliff_age, w.cliff_k)
    else:
        cliff = (mix(p.cliff_age, w.cliff_age), mix(p.cliff_k, w.cliff_k))
    return Tyre(offset=p.offset if np.isnan(w.offset) else mix(p.offset, w.offset), deg=mix(p.deg, w.deg),
                cliff_age=cliff[0], cliff_k=cliff[1], laps=p.laps + w.laps, life=p.life)


def shrink(prior: Fit | None, weekend: Fit | None, default: Fit) -> Fit:
    """Weekend compound numbers pulled toward the prior (earlier years here), weight laps/(laps+PRIOR_LAPS).
    A compound or a number the prior lacks comes from `default`; fuel, base, pit loss and SC rates from the
    prior, else the default."""
    p = prior or default
    tyres = {c: _blend(p.tyres.get(c) or default.tyres[c], weekend.tyres.get(c) if weekend else None)
             for c in DRY}
    pick = lambda k: getattr(p, k) if not np.isnan(getattr(p, k)) else getattr(default, k)  # noqa: E731
    return replace(p, tyres=tyres, base=pick("base"), fuel=pick("fuel"), pit_loss=pick("pit_loss"),
                   p_sc=pick("p_sc"), p_vsc=pick("p_vsc"))
