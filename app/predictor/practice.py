"""Practice-pace inputs per (year, round, driver abbreviation), all relative to the field that weekend."""
import numpy as np
import pandas as pd

FUEL_S_PER_LAP = 0.06  # ponytail: one constant for every car/track; fit per circuit if it matters
MIN_STINT = 5
PRACTICE = ["fp_best_pct", "lr_pace_pct", "lr_deg", "fp_laps_pct"]
KEY = ["year", "round", "abbr"]


def _usable(d: pd.DataFrame) -> pd.Series:
    green = d.track_status.isna() | (d.track_status.astype(str) == "1")
    return d.is_valid.fillna(False).astype(bool) & d.pit_in_time.isna() & d.pit_out_time.isna() \
        & d.lap_time.notna() & green


def _long_runs(d: pd.DataFrame) -> pd.DataFrame:
    """Usable laps in runs of >= MIN_STINT consecutive laps within one stint, tagged with a run id."""
    d = d.sort_values(KEY + ["session_type", "lap_number"]).copy()
    d["ok"] = _usable(d)
    grp = KEY + ["session_type", "stint_number"]
    gap = d.groupby(grp, dropna=False).lap_number.diff().ne(1)
    d["run"] = (gap | ~d.ok | ~d.ok.shift(fill_value=False)).cumsum()
    d = d[d.ok]
    d = d[d.groupby("run").lap_number.transform("size") >= MIN_STINT]
    return d.assign(corr=d.lap_time + FUEL_S_PER_LAP * d.lap_number)


def _slope(g: pd.DataFrame) -> float:
    g = g.dropna(subset=["tyre_age"])  # a lap without tyre age still counts for pace, not for wear
    return float(np.polyfit(g.tyre_age, g["corr"], 1)[0]) if g.tyre_age.nunique() > 1 else np.nan


def practice_features(laps: pd.DataFrame) -> pd.DataFrame:
    usable = laps[_usable(laps)]
    best = usable.groupby(KEY + ["session_type"]).lap_time.min()
    sess_best = best.groupby(level=["year", "round", "session_type"]).transform("min")
    fp_best = (100 * (best / sess_best - 1)).groupby(level=KEY).min().rename("fp_best_pct")

    n = laps.groupby(KEY).size()
    fp_laps = (n / n.groupby(level=["year", "round"]).transform("max")).rename("fp_laps_pct")

    runs = _long_runs(laps)
    if runs.empty:
        lr = pd.DataFrame(columns=["lr_pace_pct", "lr_deg"], index=pd.MultiIndex.from_tuples([], names=KEY))
    else:
        per_run = runs.groupby(KEY + ["run"]).apply(
            lambda g: pd.Series({"pace": g["corr"].median(), "slope": _slope(g)}), include_groups=False)
        drv = per_run.groupby(level=KEY).agg(pace=("pace", "min"), deg=("slope", "median"))
        wk = drv.groupby(level=["year", "round"])
        lr = pd.DataFrame({"lr_pace_pct": 100 * (drv.pace / wk.pace.transform("min") - 1),
                           "lr_deg": drv.deg - wk.deg.transform("median")})
    out = pd.concat([fp_best, fp_laps], axis=1).join(lr, how="left")
    return out.reset_index()[KEY + PRACTICE].astype({c: float for c in PRACTICE})
