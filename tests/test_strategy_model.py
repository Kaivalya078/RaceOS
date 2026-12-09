import numpy as np
import pandas as pd
import pytest

from app.strategy.model import PRIOR_LAPS, Fit, Tyre, fit_laps, lap_time, sc_rates, shrink

TRUE = {"SOFT": (-0.6, 0.10, 18, 0.05), "MEDIUM": (0.0, 0.06, 99, 0.0), "HARD": (0.5, 0.03, 99, 0.0)}
N = 50


def synth(seed=0):
    rng = np.random.default_rng(seed)
    plans = [(("SOFT", 22), ("HARD", 50)), (("MEDIUM", 30), ("HARD", 50)), (("HARD", 28), ("SOFT", 50)),
             (("MEDIUM", 18), ("SOFT", 35), ("MEDIUM", 50)), (("SOFT", 15), ("MEDIUM", 50))]
    rows = []
    for i in range(20):
        lap, base = 1, 90 + 0.2 * i
        for st, (comp, end) in enumerate(plans[i % len(plans)], 1):
            off, deg, L, k = TRUE[comp]
            for age in range(1, end - lap + 2):
                t = base + 0.05 * (N - lap) + off + deg * age + k * max(0, age - L) ** 2 + rng.normal(0, 0.1)
                rows.append({"abbr": f"D{i}", "lap_number": lap, "lap_time": t, "compound": comp, "tyre_age": age,
                             "stint_number": st, "is_valid": True, "pit_in_time": np.nan, "pit_out_time": np.nan,
                             "track_status": "1"})
                lap += 1
    return pd.DataFrame(rows)


def test_fit_recovers_synthetic_params():
    f = fit_laps(synth(), N)
    assert f.fuel == pytest.approx(0.05, rel=0.2)
    assert f.tyres["SOFT"].deg == pytest.approx(0.10, rel=0.2)
    assert f.tyres["HARD"].deg == pytest.approx(0.03, rel=0.2)
    assert f.tyres["SOFT"].offset == pytest.approx(-0.6, rel=0.2)
    assert f.tyres["HARD"].offset == pytest.approx(0.5, rel=0.2)
    assert f.tyres["MEDIUM"].offset == 0
    assert abs(f.tyres["SOFT"].cliff_age - 18) <= 2 and f.tyres["SOFT"].cliff_k == pytest.approx(0.05, rel=0.3)
    assert np.isnan(f.pit_loss)


def tyres(**kw):
    return {c: Tyre(offset=o, deg=d, cliff_age=99, cliff_k=0, laps=n) for c, (o, d, n) in kw.items()}


def fit(t, base=90.0):
    return Fit(base=base, fuel=0.05, tyres=t, pit_loss=20, p_sc=0.01, p_vsc=0.01, N=50)


DEFAULT = fit(tyres(SOFT=(-1, 0.2, 0), MEDIUM=(0, 0.1, 0), HARD=(1, 0.05, 0)))


def test_shrink_weights_by_laps():
    prior = fit(tyres(SOFT=(-0.6, 0.10, 300), MEDIUM=(0, 0.05, 300), HARD=(0.4, 0.02, 300)))
    wk = fit(tyres(SOFT=(-0.8, 0.20, PRIOR_LAPS), MEDIUM=(0, 0.07, 10)))
    s = shrink(prior, wk, DEFAULT)
    assert s.tyres["HARD"].deg == pytest.approx(0.02) and s.tyres["HARD"].offset == pytest.approx(0.4)
    assert s.tyres["SOFT"].deg == pytest.approx(0.15) and s.tyres["SOFT"].offset == pytest.approx(-0.7)
    assert s.pit_loss == 20


def test_shrink_no_prior_uses_weekend_then_default():
    wk = fit(tyres(SOFT=(-0.8, 0.30, PRIOR_LAPS)))
    s = shrink(None, wk, DEFAULT)
    assert s.tyres["SOFT"].deg == pytest.approx(0.25)
    assert s.tyres["HARD"].deg == pytest.approx(0.05)
    assert shrink(None, None, DEFAULT).tyres["MEDIUM"].deg == pytest.approx(0.1)


def test_lap_time_formula():
    f = Fit(base=90, fuel=0.05, tyres={"SOFT": Tyre(-0.5, 0.1, 10, 0.02, 1)}, pit_loss=20, p_sc=0, p_vsc=0, N=50)
    assert lap_time(f, "SOFT", 15, 10) == pytest.approx(90 + 0.05 * 40 - 0.5 + 1.5 + 0.02 * 25)


def test_sc_rates_counts_starts_not_laps():
    rows = [{"abbr": a, "lap_number": n, "track_status": "4" if 10 <= n < 15 else "1"}
            for a in ("A", "B") for n in range(1, 51)]
    p_sc, p_vsc = sc_rates([pd.DataFrame(rows)])
    assert p_sc == pytest.approx(1 / 50) and p_vsc == 0


def test_shrink_keeps_prior_cliff_when_practice_saw_none():
    prior = fit({"SOFT": Tyre(-0.6, 0.1, 18, 0.05, 300)})
    s = shrink(prior, fit(tyres(SOFT=(-0.6, 0.1, 100))), DEFAULT)
    assert s.tyres["SOFT"].cliff_age == 18 and s.tyres["SOFT"].cliff_k == 0.05


def test_one_compound_per_group_leaves_offsets_unknown():
    d = synth().assign(run=lambda x: x.abbr + "-" + x.stint_number.astype(str))
    f = fit_laps(d, N, fuel=0.05, group="run")
    assert all(np.isnan(t.offset) and t.cliff_k == 0 for t in f.tyres.values())
    assert f.tyres["HARD"].deg == pytest.approx(0.03, rel=0.2)


def test_shrink_unknown_offset_takes_prior():
    prior = fit(tyres(SOFT=(-0.6, 0.10, 300)))
    s = shrink(prior, fit({"SOFT": Tyre(np.nan, 0.2, 99, 0, PRIOR_LAPS)}), DEFAULT)
    assert s.tyres["SOFT"].offset == pytest.approx(-0.6) and s.tyres["SOFT"].deg == pytest.approx(0.15)
