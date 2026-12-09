import numpy as np

from app.strategy.field import Car, Traffic, plan_laps, run_field, simulate_race
from tests.test_strategy_plans import fit

N = 50
PLAN = (("MEDIUM", "HARD"), (25,))


def car(abbr, grid, pace, plan=PLAN, retire=None):
    return Car(abbr, grid, pace, plan[0], plan[1], retire)


def go(cars, traffic, sc=None, noise=0.0, seed=0):
    off = np.zeros((1, N), bool)
    return simulate_race(fit(), cars, traffic, off if sc is None else sc, off, np.random.default_rng(seed), noise)


FREE = Traffic(dirty_loss=0, pass_margin=0, pass_p=1)


def test_no_traffic_order_is_by_pace():
    r = go([car("A", 3, 0.0), car("B", 2, 0.3), car("C", 1, 0.6)], FREE)
    assert r.finish[0].tolist() == [1, 2, 3]


def test_slow_leader_holds_up_fast_car():
    cars = [car("slow", 1, 1.0), car("fast", 2, 0.0)]
    held = go(cars, Traffic(dirty_loss=0.3, pass_margin=99, pass_p=0))
    assert held.finish[0].tolist() == [1, 2]
    assert held.clock[0, -1, 1] >= held.clock[0, -1, 0] + Traffic(0, 0, 0).hold_gap - 1e-9
    assert go(cars, FREE).finish[0].tolist() == [2, 1]


def test_stop_rejoins_behind_traffic():
    a = car("A", 1, -1.0, (("MEDIUM", "HARD"), (10,)))
    b = car("B", 2, 0.0, (("MEDIUM",), ()))
    r = go([a, b], FREE)
    assert r.clock[0, 8, 0] < r.clock[0, 8, 1]  # after lap 9 A leads
    assert r.clock[0, 9, 1] < r.clock[0, 9, 0]  # the lap-10 stop drops A behind B


def test_safety_car_bunches_field():
    sc = np.zeros((1, N), bool)
    sc[0, 9:13] = True  # laps 10-13
    r = go([car("A", 1, 0.0), car("B", 2, 1.0), car("C", 3, 2.0)], FREE, sc=sc)
    assert r.clock[0, 8, 2] - r.clock[0, 8, 0] > 10  # spread out before it
    gaps = np.diff(np.sort(r.clock[0, 12]))
    assert (gaps <= Traffic(0, 0, 0).hold_gap + 1e-6).all()


def test_retired_car_classified_last():
    r = go([car("L", 1, -1.0, retire=20), car("A", 2, 0.0), car("B", 3, 0.5)], FREE)
    assert r.finish[0].tolist() == [3, 1, 2]


def test_plan_laps_ages_reset_and_pit_flags():
    tyre, pit = plan_laps(fit(), ("MEDIUM", "HARD"), (25,))
    assert tyre.shape == pit.shape == (N,) and pit.nonzero()[0].tolist() == [24]
    f = fit()
    assert tyre[0] == f.base + f.fuel * (N - 1) + f.tyres["MEDIUM"].deg * 1  # age 1 on lap 1
    assert tyre[25] == f.base + f.fuel * (N - 26) + f.tyres["HARD"].offset + f.tyres["HARD"].deg * 1


def test_run_field_takes_different_plans_per_scenario():
    f = fit()
    t1, p1 = plan_laps(f, ("MEDIUM", "HARD"), (25,))
    t2, p2 = plan_laps(f, ("MEDIUM", "HARD"), (5,))  # a very early stop is slower on this fit
    tyre = np.stack([[t1, t1], [t1, t2]])  # (S=2, C=2, N)
    pit = np.stack([[p1, p1], [p1, p2]])
    off = np.zeros((2, N), bool)
    r = run_field(f, np.array([1, 2]), np.zeros(2), np.full(2, N), tyre, pit, FREE, off, off,
                  np.random.default_rng(0), 0.0)
    assert r.finish.shape == (2, 2) and r.clock.shape == (2, N, 2)
    assert r.clock[1, -1, 1] != r.clock[0, -1, 1]  # scenario 1's second car really ran a different plan
