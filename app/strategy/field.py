"""20-car lap-by-lap race simulator: dirty air, passing, stop rejoin and safety-car bunching.

Vectorised over scenarios (S); loops over laps and race positions. Each car runs the Phase A lap-time model plus
its own pace offset. Clocks are cumulative race time, so a car's place is just where its clock sits."""
from dataclasses import dataclass

import numpy as np

from app.strategy.model import Fit, lap_time
from app.strategy.plans import SC_FACTOR, VSC_FACTOR

GRID_GAP = 0.2  # seconds between grid slots at the start
SC_SLOWDOWN = 1.4  # the leader's lap time under a safety car, as a multiple of a clean lap


@dataclass(frozen=True)
class Car:
    abbr: str
    grid: int
    pace: float  # seconds per lap vs the field's typical car (positive = slower)
    compounds: tuple[str, ...]
    stops: tuple[int, ...]  # in-laps
    retire: int | None = None  # last lap completed


@dataclass(frozen=True)
class Traffic:
    dirty_loss: float  # seconds lost per lap within dirty_gap of the car ahead
    pass_margin: float  # clean-time advantage (s per lap) needed to pass
    pass_p: float  # chance per lap of making a pass once the margin is met
    dirty_gap: float = 1.0
    hold_gap: float = 0.5  # closest a car follows another


@dataclass
class Race:
    finish: np.ndarray  # (S, C) classified position 1..C
    clock: np.ndarray  # (S, N, C) race clock after each lap


def plan_laps(fit: Fit, compounds, stops) -> tuple[np.ndarray, np.ndarray]:
    """(clean lap time on that plan per lap (N,), bool (N,) true on each stop's in-lap)."""
    edges = [0, *stops, fit.N]
    tyre, pit = np.empty(fit.N), np.zeros(fit.N, bool)
    for c, a, b in zip(compounds, edges, edges[1:], strict=False):
        for lap in range(a + 1, b + 1):
            tyre[lap - 1] = lap_time(fit, c, lap - a, lap)
    for s in stops:
        pit[s - 1] = True
    return tyre, pit


def run_field(fit: Fit, grid: np.ndarray, pace: np.ndarray, retire: np.ndarray, tyre: np.ndarray, pit: np.ndarray,
              traffic: Traffic, sc: np.ndarray, vsc: np.ndarray, rng: np.random.Generator, noise: float = 0.15
              ) -> Race:
    """tyre (S, C, N) and pit (S, C, N) hold each car's plan in each scenario; retire[c] is the last lap car c
    completes (N if it finishes); sc, vsc are (S, N) bool."""
    S, C, N = tyre.shape
    rows = np.arange(S)
    # a stop in the in- or out-lap under a safety car (VSC) costs less
    pad = lambda m: np.pad(m, ((0, 0), (0, 1)))  # noqa: E731
    sc_hit, vsc_hit = sc | pad(sc)[:, 1:], vsc | pad(vsc)[:, 1:]
    factor = np.where(sc_hit, SC_FACTOR, np.where(vsc_hit, VSC_FACTOR, 1.0))
    clock = np.tile((np.asarray(grid, float) - 1) * GRID_GAP, (S, 1))
    out = np.empty((S, N, C))
    for lap in range(N):
        base = tyre[:, :, lap] + pace + (rng.normal(0, noise, (S, C)) if noise else 0.0)
        extra = fit.pit_loss * pit[:, :, lap] * factor[:, lap:lap + 1]
        u = rng.random((S, C))
        act = np.flatnonzero(retire > lap)
        under_sc = sc[:, lap]
        order = np.argsort(clock[:, act], axis=1, kind="stable")
        new = clock.copy()
        prev = None
        for r in range(len(act)):
            i = act[order[:, r]]
            c0, b, x = clock[rows, i], base[rows, i], extra[rows, i]
            if prev is None:
                n_own = c0 + b * np.where(under_sc, SC_SLOWDOWN, 1.0) + x
            else:
                a_new = new[rows, prev]
                racing = ~under_sc & (c0 - clock[rows, prev] < traffic.dirty_gap)
                n_own = c0 + b + x + np.where(racing, traffic.dirty_loss, 0.0)
                adv = base[rows, prev] + extra[rows, prev] - (b + x)
                free = (extra[rows, prev] > 0) & (x == 0)  # a car in the pit lane is simply driven past
                ok = ~under_sc & (free | ((adv > traffic.pass_margin) & (u[rows, i] < traffic.pass_p)))
                # ponytail: one pass per lap, judged against the car directly ahead only
                clamp = (n_own < a_new + traffic.hold_gap) & ~((n_own < a_new) & ok)
                n_own = np.where(clamp, a_new + traffic.hold_gap, n_own)
            new[rows, i] = n_own
            prev = i
        clock = new
        out[:, lap] = clock
    done = np.asarray(retire) >= N
    key = clock + np.where(done, 0.0, 1e6 * (1 + N - np.asarray(retire)))
    finish = np.argsort(np.argsort(key, axis=1, kind="stable"), axis=1) + 1
    return Race(finish=finish, clock=out)


def simulate_race(fit: Fit, cars: list[Car], traffic: Traffic, sc: np.ndarray, vsc: np.ndarray,
                  rng: np.random.Generator, noise: float = 0.15) -> Race:
    """Every scenario runs the cars' own plans."""
    S, N = sc.shape
    laps = [plan_laps(fit, c.compounds, c.stops) for c in cars]
    tyre = np.tile(np.stack([t for t, _ in laps]), (S, 1, 1))
    pit = np.tile(np.stack([p for _, p in laps]), (S, 1, 1))
    retire = np.array([N if c.retire is None else c.retire for c in cars])
    return run_field(fit, np.array([c.grid for c in cars]), np.array([c.pace for c in cars]), retire, tyre, pit,
                     traffic, sc, vsc, rng, noise)
