"""Every car's choice of plan, found together by fictitious play over the 20-car simulator.

Each car holds a probability spread over a short list of candidate plans. Each round it samples the others' plans
from their spreads, scores each of its own candidates by expected F1 points over safety-car scenarios, and moves
its spread toward: prior x exp(eta x points), the prior being the plan's green-time cost."""
import numpy as np

from app.strategy.field import Car, Traffic, plan_laps, run_field
from app.strategy.model import Fit
from app.strategy.plans import MIN_STINT, families, green_costs, plan_time

Plan = tuple[tuple[str, ...], tuple[int, ...]]  # (compounds, stop laps)
F1_POINTS = (25, 18, 15, 12, 10, 8, 6, 4, 2, 1)
SHIFT = 4  # the leading family also runs its first stop this many laps earlier and later
START_SCALE = 5.0  # seconds: initial spread is proportional to exp(-time behind the fastest plan / START_SCALE)


def _legal(fit: Fit, compounds, stops) -> bool:
    return all(MIN_STINT <= n <= fit.tyres[c].life for c, n in zip(compounds, np.diff([0, *stops, fit.N]),
                                                                    strict=True))


def candidates(fit: Fit, k: int = 15) -> list[Plan]:
    """The k best plan families by green-time cost, each at its best stop laps; the leading family also at its first
    stop moved SHIFT laps earlier and later (when legal), so undercut timing is a choice."""
    ranked = []
    for fam in families(fit.N):
        if set(fam) <= set(fit.tyres):
            stops, cost = green_costs(fit, fam)
            if len(cost):
                j = int(cost.argmin())
                ranked.append((float(cost[j]), fam, tuple(int(x) for x in stops[j])))
    ranked.sort()
    out = [(fam, st) for _, fam, st in ranked[:k]]
    if ranked:
        _, fam, st = ranked[0]
        extra = [(fam, (st[0] + d, *st[1:])) for d in (-SHIFT, SHIFT) if _legal(fit, fam, (st[0] + d, *st[1:]))]
        out = out[:max(k - len(extra), 0)] + extra
    return out


def _softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max())
    return e / e.sum()


def fictitious_play(fit: Fit, cars: list[Car], traffic: Traffic, cands: list[Plan], sc: np.ndarray,
                    vsc: np.ndarray, rng: np.random.Generator, rounds: int = 8, eta: float = 0.5, damp: float = 0.3,
                    optimisers: int | None = None) -> np.ndarray:
    """(C, K) probabilities: each car's spread over `cands`. Only the first `optimisers` cars on the grid update
    their spread (default all); the rest keep the initial one. sc, vsc are (S, N) bool scenario masks."""
    C, K, S, N = len(cars), len(cands), sc.shape[0], fit.N
    laps = [plan_laps(fit, *p) for p in cands]
    tyre_tab, pit_tab = np.stack([t for t, _ in laps]), np.stack([p for _, p in laps])  # (K, N)
    t = np.array([plan_time(fit, *p) for p in cands])
    prior = np.log(_softmax(-(t - t.min()) / START_SCALE))
    P = np.tile(np.exp(prior), (C, 1))
    grid, pace = np.array([c.grid for c in cars]), np.array([c.pace for c in cars])
    retire = np.full(C, N)
    pts = np.array([*F1_POINTS, 0.0])
    sc_b, vsc_b = np.tile(sc, (K, 1)), np.tile(vsc, (K, 1))
    for _ in range(rounds):
        draw = np.stack([rng.choice(K, size=S, p=P[c]) for c in range(C)], axis=1)  # (S, C) sampled plans
        new = P.copy()
        for i in np.argsort(grid)[:C if optimisers is None else optimisers]:
            b = np.tile(draw, (K, 1))  # row k*S+s: scenario s with car i forced onto candidate k
            b[:, i] = np.repeat(np.arange(K), S)
            race = run_field(fit, grid, pace, retire, tyre_tab[b], pit_tab[b], traffic, sc_b, vsc_b, rng)
            u = pts[np.minimum(race.finish[:, i], 11) - 1].reshape(K, S).mean(1)
            # anchored on the prior, so a car whose place hardly depends on its plan keeps sensible plans
            new[i] = (1 - damp) * P[i] + damp * _softmax(eta * u + prior)
        P = new
    return P
