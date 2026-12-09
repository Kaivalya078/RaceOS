"""Fit the simulator's traffic settings (dirty-air loss, passing margin and chance) from real race laps.

Race clocks are cumulative lap times, so the gap to the car ahead at the start of a lap is the clock difference to
the car one place up at the end of the previous lap."""
from dataclasses import replace

import numpy as np
import pandas as pd

from app.strategy.data import green
from app.strategy.field import Traffic
from app.strategy.model import Fit, lap_time

CLEAR = 3.0  # a gap over this many seconds is clear air
FALLBACK = Traffic(dirty_loss=0.3, pass_margin=1.0, pass_p=0.2)  # ponytail: used when a fit has no pairs to learn from
MIN_PAIRS = 30
ADV_STEP = 0.1
FEASIBLE = 0.2  # seconds of slack over the gap, for lap-time noise
SURE = 0.5
SEEN = 8  # clear-air laps a driver needs before their pace counts: a car stuck behind others has no visible pace


def _frame(laps: pd.DataFrame, fit: Fit) -> pd.DataFrame:
    """Laps with the model time, residual, race clock, gap to the car ahead (and who it is) and clear-air pace."""
    d = laps.sort_values(["abbr", "lap_number"]).reset_index(drop=True)
    f = replace(fit, N=int(d.lap_number.max()))
    ok = d.compound.isin(list(f.tyres)) & d.tyre_age.notna()
    d["model"] = np.nan
    d.loc[ok, "model"] = [lap_time(f, c, a, n) for c, a, n in zip(d.compound[ok], d.tyre_age[ok], d.lap_number[ok],
                                                                   strict=True)]
    d["g"] = green(d) & ok
    d["res"] = d.lap_time - d.model
    d["clock"] = d.groupby("abbr").lap_time.transform(lambda s: s.cumsum(skipna=False))
    prev = d[["abbr", "lap_number", "position", "clock"]].assign(lap_number=d.lap_number + 1).rename(
        columns={"position": "p_pos", "clock": "p_clock"})
    d = d.merge(prev, on=["abbr", "lap_number"], how="left")
    ahead = prev.rename(columns={"abbr": "a_abbr", "p_pos": "a_pos", "p_clock": "a_clock"})
    d = d.merge(ahead.assign(a_pos=ahead.a_pos), left_on=["lap_number", d.p_pos - 1], right_on=["lap_number", "a_pos"],
                how="left")
    d["gap"] = d.p_clock - d.a_clock
    # pace per driver from clear-air laps, else from all green laps
    clear = d.g & (d.gap.isna() | (d.gap > CLEAR))
    pace = d[clear].groupby("abbr").res.median().combine_first(d[d.g].groupby("abbr").res.median())
    d["pace"] = d.abbr.map(pace)
    d["seen"] = d.abbr.map(d[clear].groupby("abbr").size()).fillna(0)  # clear laps behind each pace estimate
    return d


def _pairs(laps: pd.DataFrame, fit: Fit, dirty_gap: float) -> pd.DataFrame:
    """One row per (driver, lap) that started within dirty_gap behind another car, both on green laps:
    res (lap-time residual vs the driver's clear-air pace), adv (the car ahead's clean time minus this car's),
    swapped (did this car end the lap ahead of that car)."""
    d = _frame(laps, fit)
    now = d[["abbr", "lap_number", "g", "model", "pace", "position", "seen"]].add_suffix("_a")
    d = d.merge(now, left_on=["a_abbr", "lap_number"], right_on=["abbr_a", "lap_number_a"], how="inner")
    d = d[d.g & d.g_a & (d.gap >= 0) & (d.gap < dirty_gap) & (d.seen >= SEEN) & (d.seen_a >= SEEN)]
    out = pd.DataFrame({"res": d.res - d.pace, "adv": (d.model_a + d.pace_a) - (d.model + d.pace), "gap": d.gap,
                        "swapped": d.position < d.position_a})
    return out


def race_pairs(laps: pd.DataFrame, fit: Fit) -> pd.DataFrame:
    """One race's following pairs (the part of the fit that costs time), to be cached and pooled by fit_pairs."""
    return _pairs(laps, fit, Traffic(0, 0, 0).dirty_gap)


def fit_traffic(races: list[tuple[pd.DataFrame, Fit]]) -> Traffic:
    """races: (laps with position, a Fit for that race). dirty_gap and hold_gap keep their defaults."""
    return fit_pairs([race_pairs(laps, fit) for laps, fit in races])


def fit_pairs(pairs: list[pd.DataFrame]) -> Traffic:
    base = Traffic(0, 0, 0)
    pr = pd.concat(pairs, ignore_index=True) if pairs else pd.DataFrame(columns=["res", "adv", "gap", "swapped"])
    if len(pr) < MIN_PAIRS:
        return replace(FALLBACK, dirty_gap=base.dirty_gap, hold_gap=base.hold_gap)
    # dirty air: a follower slower than the car ahead by at least the following gap isn't held back by it, so its
    # loss is dirty air alone
    slow = pr[pr.adv <= -base.hold_gap]
    dirty_loss = float(slow.res.median()) if len(slow) >= MIN_PAIRS // 2 else FALLBACK.dirty_loss
    # passing: swap rate is ~0 below a margin and a constant chance above it; pick the margin by likelihood.
    # Only pairs where a pass was physically possible (faster by more than the gap plus the dirty-air loss) count.
    pr = pr[pr.adv - dirty_loss - pr.gap > FEASIBLE]
    adv, s = pr.adv.to_numpy(), pr.swapped.to_numpy(float)
    eps, best = 0.01, (-np.inf, FALLBACK.pass_margin, FALLBACK.pass_p)
    for m in np.arange(0.0, 3.0 + ADV_STEP, ADV_STEP):
        hi = adv >= m
        if hi.sum() < 10:
            break
        q = float(np.clip(s[hi].mean(), eps, 1 - eps))
        ll = (s[hi] * np.log(q) + (1 - s[hi]) * np.log(1 - q)).sum() + (
            s[~hi] * np.log(eps) + (1 - s[~hi]) * np.log(1 - eps)).sum()
        if ll > best[0]:
            best = (ll, float(m), q)
    # the chance, once the margin is known: only pairs that clearly could have passed, so noise doesn't dilute it
    sure = pr[(pr.adv >= best[1]) & (pr.adv - dirty_loss - pr.gap > SURE)]
    pass_p = float(np.clip(sure.swapped.mean(), eps, 1 - eps)) if len(sure) >= MIN_PAIRS else best[2]
    return replace(base, dirty_loss=dirty_loss, pass_margin=best[1], pass_p=pass_p)
