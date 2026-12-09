from app.strategy.replay import replay_mae
from tests.test_strategy_plans import fit
from tests.test_strategy_traffic import TRUE, sim_laps


def test_replay_beats_grid_baseline_on_known_traffic():
    laps = sim_laps(3)
    got = replay_mae(laps, fit(), laps.attrs["grid"], TRUE, S=50)
    assert got["n"] >= 15
    assert got["sim"] < got["grid"] and got["sim"] < got["alone"]
