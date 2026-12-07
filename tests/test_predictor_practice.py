import numpy as np
import pandas as pd

from app.predictor.practice import FUEL_S_PER_LAP, practice_features


def laps(abbr, session, times, stint=1, start=1, tyre0=1, **kw):
    return [{"year": 2025, "round": 1, "session_type": session, "abbr": abbr, "lap_number": start + i,
             "lap_time": t, "tyre_age": tyre0 + i, "stint_number": stint, "is_valid": True, "pit_in_time": None,
             "pit_out_time": None, "track_status": "1", **kw} for i, t in enumerate(times)]


def row(df, abbr):
    return df.set_index("abbr").loc[abbr]


def test_fp_best_pct_relative_to_session_best():
    df = practice_features(pd.DataFrame(laps("VER", "fp1", [90.0]) + laps("NOR", "fp1", [91.8])))
    assert row(df, "VER").fp_best_pct == 0.0
    assert abs(row(df, "NOR").fp_best_pct - 2.0) < 1e-9


def test_long_run_needs_five_consecutive_usable_laps():
    short = laps("AAA", "fp2", [95.0] * 4)
    long = laps("BBB", "fp2", [95.0] * 6)
    broken = laps("CCC", "fp2", [95.0] * 6)
    broken[2]["pit_in_time"] = 1.0  # in-lap in the middle: runs of 2 and 3
    df = practice_features(pd.DataFrame(short + long + broken))
    assert np.isnan(row(df, "AAA").lr_pace_pct)
    assert np.isfinite(row(df, "BBB").lr_pace_pct)
    assert np.isnan(row(df, "CCC").lr_pace_pct)


def test_lr_deg_relative_to_field():
    # corrected = time + fuel*lap; build times so corrected slope vs tyre age is 0.10 / 0.05
    a = laps("AAA", "fp2", [95 + 0.10 * i - FUEL_S_PER_LAP * (1 + i) for i in range(8)])
    b = laps("BBB", "fp2", [95 + 0.05 * i - FUEL_S_PER_LAP * (1 + i) for i in range(8)])
    df = practice_features(pd.DataFrame(a + b))
    assert row(df, "AAA").lr_deg > 0 > row(df, "BBB").lr_deg
    assert abs(df.lr_deg.median()) < 1e-9


def test_wet_session_no_long_runs():
    rows = []
    for d in ("AAA", "BBB"):
        for s in range(3):
            rows += laps(d, "fp1", [100.0 + s, 101.0, 102.0], stint=s + 1, start=1 + 3 * s)
    df = practice_features(pd.DataFrame(rows))
    assert df.lr_pace_pct.isna().all() and df.lr_deg.isna().all()
    assert np.isfinite(df.fp_best_pct).all()


def test_reserve_driver_fp1_does_not_leak():
    rows = laps("BEA", "fp1", [89.0]) + laps("RUS", "fp1", [90.0]) + laps("HAM", "fp2", [91.0]) \
        + laps("RUS", "fp2", [90.0])
    df = practice_features(pd.DataFrame(rows))
    assert abs(row(df, "HAM").fp_best_pct - 100 * (91.0 / 90.0 - 1)) < 1e-9
    assert row(df, "BEA").fp_best_pct == 0.0


def test_fp_laps_pct_max_is_one():
    df = practice_features(pd.DataFrame(laps("AAA", "fp1", [90.0] * 10) + laps("BBB", "fp1", [91.0] * 5)))
    assert df.fp_laps_pct.max() == 1.0
    assert row(df, "BBB").fp_laps_pct == 0.5


def test_missing_tyre_age_in_long_run_does_not_crash():
    rows = laps("AAA", "fp2", [95.0 + 0.1 * i for i in range(6)]) + laps("BBB", "fp2", [95.5] * 6)
    rows[2]["tyre_age"] = None
    df = practice_features(pd.DataFrame(rows))
    assert np.isfinite(row(df, "AAA").lr_pace_pct)
