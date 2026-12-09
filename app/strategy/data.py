"""Race and practice laps for the strategy model: track-status flags, stints and pit stops."""
import pandas as pd

DRY = ("SOFT", "MEDIUM", "HARD")
WET_SHARE = 0.10


def load_laps(e, session_types: tuple[str, ...], from_year: int = 2022) -> pd.DataFrame:
    types = ", ".join(f"'{t}'" for t in session_types)
    return pd.read_sql(f"""
        select s.year, s.round_number "round", s.session_type, l.driver_id abbr, l.lap_number, l.lap_time,
               l.compound, l.tyre_age, l.stint_number, l.is_valid, l.pit_in_time, l.pit_out_time, l.track_status,
               l.position
        from laps l join sessions s on s.session_id = l.session_id
        where s.session_type in ({types}) and s.year >= {from_year}""", e)


def lap_flags(status: pd.Series) -> pd.DataFrame:
    """Track status strings combine codes: '4' safety car, '6'/'7' virtual safety car, '5' red flag."""
    s = status.fillna("").astype(str)
    return pd.DataFrame({"sc": s.str.contains("4"), "vsc": s.str.contains("[67]"), "red": s.str.contains("5")},
                        index=status.index)


def green(d: pd.DataFrame) -> pd.Series:
    """Racing laps: green flag, a time, not lap 1, not an in- or out-lap."""
    st = d.track_status.fillna("1").astype(str)
    return (st == "1") & d.lap_time.notna() & (d.lap_number > 1) & d.pit_in_time.isna() & d.pit_out_time.isna()


def is_wet(race_laps: pd.DataFrame) -> bool:
    return bool(race_laps.compound.isin(["INTERMEDIATE", "WET"]).mean() > WET_SHARE)


def race_length(race_laps: pd.DataFrame) -> int:
    return int(race_laps.lap_number.max())


def stops(race_laps: pd.DataFrame) -> pd.DataFrame:
    """Real stops: a pit-in lap followed by a pit-out lap. Tyre changes under a red flag are not stops."""
    med = race_laps[green(race_laps)].groupby("abbr").lap_time.median()
    d = race_laps.set_index(["abbr", "lap_number"]).sort_index()
    f = lap_flags(d.track_status)
    rows = []
    for abbr, lap in d.index[d.pit_in_time.notna()]:
        out = (abbr, lap + 1)
        if out not in d.index or pd.isna(d.at[out, "pit_out_time"]):
            continue  # retired in the pits, or the last lap
        both = f.loc[[(abbr, lap), out]]
        if both.red.any():
            continue
        neutral = "sc" if both.sc.any() else "vsc" if both.vsc.any() else None
        loss = d.at[(abbr, lap), "lap_time"] + d.at[out, "lap_time"] - 2 * med.get(abbr, float("nan"))
        rows.append({"abbr": abbr, "lap": int(lap), "loss_s": float(loss), "neutral": neutral})
    return pd.DataFrame(rows, columns=["abbr", "lap", "loss_s", "neutral"])


def stints(race_laps: pd.DataFrame) -> pd.DataFrame:
    """One row per stint; consecutive stints on one compound with no real stop between (red flag) merge."""
    s = race_laps.dropna(subset=["stint_number"]).groupby(["abbr", "stint_number"]).agg(
        compound=("compound", lambda c: c.mode().iat[0] if c.notna().any() else None),
        start_lap=("lap_number", "min"), end_lap=("lap_number", "max")).reset_index()
    real = set(map(tuple, stops(race_laps)[["abbr", "lap"]].values.tolist()))
    out = []
    for r in s.sort_values(["abbr", "start_lap"]).itertuples(index=False):
        p = out[-1] if out and out[-1]["abbr"] == r.abbr else None
        if p and p["compound"] == r.compound and (r.abbr, p["end_lap"]) not in real:
            p["end_lap"] = int(r.end_lap)
        else:
            out.append({"abbr": r.abbr, "stint": len([o for o in out if o["abbr"] == r.abbr]) + 1,
                        "compound": r.compound, "start_lap": int(r.start_lap), "end_lap": int(r.end_lap)})
    return pd.DataFrame(out, columns=["abbr", "stint", "compound", "start_lap", "end_lap"])
