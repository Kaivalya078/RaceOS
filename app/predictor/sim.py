"""Plackett-Luce race simulation: driver scores -> win/podium/points chances that add up."""
import numpy as np


def win_prob(scores: np.ndarray, T: float) -> np.ndarray:
    """Exact P(win) under Plackett-Luce: softmax(scores / T)."""
    z = np.asarray(scores, float) / T
    e = np.exp(z - z.max())
    return e / e.sum()


def simulate(scores: np.ndarray, T: float, n: int = 10_000, seed: int = 0) -> dict[str, np.ndarray]:
    """n finishing orders, each a sort of scores/T + Gumbel noise (a Plackett-Luce draw); higher score = stronger."""
    s = np.asarray(scores, float) / T
    noise = np.random.default_rng(seed).gumbel(size=(n, len(s)))
    pos = np.argsort(np.argsort(-(s + noise), axis=1), axis=1)  # 0 = winner, per draw, per driver
    return {"p_win": (pos == 0).mean(0), "p_podium": (pos < 3).mean(0), "p_points": (pos < 10).mean(0),
            "exp_pos": pos.mean(0) + 1}
