"""Legal tyre plans, their green-race times, and a safety-car Monte Carlo over them.

A plan's time depends only on its stint lengths (base and fuel are the same for every plan), so every legal
stop-lap combination is scored exactly from per-compound cumulative stint costs; no grid pruning needed."""
import itertools
from dataclasses import replace

import numpy as np

from app.strategy.data import DRY
from app.strategy.model import Fit

MIN_STINT = 5
MAX_STOPS = 3
SC_FACTOR = 0.5  # ponytail: a stop under SC costs half the pit loss; per-track if it matters
VSC_FACTOR = 0.7
SC_LAPS, VSC_LAPS = 4, 2  # ponytail: fixed neutralisation lengths
KEEP_S = 30.0  # combos more than this behind their family's green best are dropped
KEEP_N = 200  # and at most this many per family enter the Monte Carlo
TOP = 4


def families(N: int) -> list[tuple[str, ...]]:
    return [f for k in range(1, MAX_STOPS + 1) if (k + 1) * MIN_STINT <= N
            for f in itertools.product(DRY, repeat=k + 1) if len(set(f)) >= 2]


def _stint_cost(fit: Fit, compound: str, N: int) -> np.ndarray:
    """cost[L] = tyre time of an L-lap stint on new tyres (offset, wear, cliff), L = 0..N."""
    t = fit.tyres[compound]
    age = np.arange(1, N + 1, dtype=float)
    per = t.offset + t.deg * age + t.cliff_k * np.maximum(0, age - t.cliff_age) ** 2
    return np.concatenate([[0.0], np.cumsum(per)])


def _fixed(fit: Fit) -> float:
    N = fit.N
    return N * fit.base + fit.fuel * N * (N - 1) / 2


def plan_time(fit: Fit, compounds, stop_laps, neutral: dict[int, str] | None = None) -> float:
    """Total race time for a plan. stop_laps are in-laps; a stop whose in- or out-lap is under SC (VSC)
    costs pit_loss * SC_FACTOR (VSC_FACTOR)."""
    edges = [0, *stop_laps, fit.N]
    t = _fixed(fit) + sum(_stint_cost(fit, c, fit.N)[b - a] for c, a, b in zip(compounds, edges, edges[1:],
                                                                                strict=False))
    for s in stop_laps:
        kind = {(neutral or {}).get(s), (neutral or {}).get(s + 1)}
        t += fit.pit_loss * (SC_FACTOR if "sc" in kind else VSC_FACTOR if "vsc" in kind else 1.0)
    return float(t)


def _lengths(N: int, k: int) -> np.ndarray:
    """All (k+1)-stint length vectors, each >= MIN_STINT, summing to N."""
    hi = N - MIN_STINT * k
    if hi < MIN_STINT:
        return np.empty((0, k + 1), int)
    grid = np.stack(np.meshgrid(*[np.arange(MIN_STINT, hi + 1)] * k, indexing="ij"), -1).reshape(-1, k)
    last = N - grid.sum(1)
    ok = last >= MIN_STINT
    return np.column_stack([grid[ok], last[ok]])


def green_costs(fit: Fit, fam: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
    """(stop_laps (M, k), total green time (M,)) for every legal stop-lap combination of a family,
    keeping those within KEEP_S of the family's best."""
    k, N = len(fam) - 1, fit.N
    L = _lengths(N, k)
    L = L[np.all([L[:, i] <= fit.tyres[c].life for i, c in enumerate(fam)], axis=0)] if len(L) else L
    if not len(L):
        return np.empty((0, k), int), np.empty(0)
    cost = _fixed(fit) + k * fit.pit_loss + sum(_stint_cost(fit, c, N)[L[:, i]] for i, c in enumerate(fam))
    keep = cost <= cost.min() + KEEP_S
    return np.cumsum(L[keep], 1)[:, :k], cost[keep]


def timelines(N: int, p_sc: float, p_vsc: float, n: int = 10_000, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Bool masks (n, N) of laps under SC and under VSC; column j is lap j+1. One neutralisation at a time."""
    rng = np.random.default_rng(seed)
    u = rng.random((n, N))
    sc, vsc = np.zeros((n, N), bool), np.zeros((n, N), bool)
    left = np.zeros(n, int)
    kind = np.zeros(n, bool)  # True = SC
    for j in range(N):
        start = left == 0
        new_sc = start & (u[:, j] < p_sc)
        new_vsc = start & ~new_sc & (u[:, j] < p_sc + p_vsc)
        left = np.where(new_sc, SC_LAPS, np.where(new_vsc, VSC_LAPS, left))
        kind = np.where(new_sc, True, np.where(new_vsc, False, kind))
        on = left > 0
        sc[:, j], vsc[:, j] = on & kind, on & ~kind
        left = np.maximum(left - 1, 0)
    return sc, vsc


def simulate(fit: Fit, N: int, n: int = 10_000, seed: int = 0) -> list[dict]:
    """The TOP plan families by share of simulated races they'd win, each at its best stop laps per race."""
    fit = replace(fit, N=N)
    sc, vsc = timelines(N, fit.p_sc, fit.p_vsc, n, seed)
    # save[t, s] = pit time saved by stopping on lap s (in-lap s or out-lap s+1 neutralised), lap 0..N
    pad = lambda m: np.pad(m, ((0, 0), (1, 1)))  # noqa: E731
    sc_, vsc_ = pad(sc), pad(vsc)
    sc_hit, vsc_hit = sc_[:, :-1] | sc_[:, 1:], vsc_[:, :-1] | vsc_[:, 1:]
    save = np.where(sc_hit, fit.pit_loss * (1 - SC_FACTOR), np.where(vsc_hit, fit.pit_loss * (1 - VSC_FACTOR), 0))
    scored = [(fam, *green_costs(fit, fam)) for fam in families(N)]
    scored = [x for x in scored if len(x[2])]
    best = min(c.min() for _, _, c in scored)
    reach = fit.pit_loss * (1 - SC_FACTOR)  # most a stop can gain under a safety car
    fams, per = [], []
    for fam, stops, cost in scored:
        if cost.min() > best + reach * (len(fam) - 1):
            continue  # can't win even with every stop under a safety car
        order = np.argsort(cost)[:KEEP_N]
        stops, cost = stops[order], cost[order]
        sim = cost[None, :] - sum(save[:, stops[:, i]] for i in range(stops.shape[1]))
        near = stops[cost <= cost[0] + 1.0]
        fams.append({"stops": len(fam) - 1, "compounds": list(fam),
                     "window": [[int(near[:, i].min()), int(near[:, i].max())] for i in range(near.shape[1])]})
        per.append(sim.min(1))
    per = np.column_stack(per)
    fastest = per.min(1)
    win = np.bincount(per.argmin(1), minlength=per.shape[1]) / n
    for f, w, col in zip(fams, win, per.T, strict=True):
        f["best_pct"] = round(100 * float(w), 1)
        f["delta_s"] = round(float(np.median(col - fastest)), 1)
    return sorted(fams, key=lambda f: (-f["best_pct"], f["delta_s"]))[:TOP]

