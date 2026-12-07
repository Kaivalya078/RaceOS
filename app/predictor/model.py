"""Race models (XGBoost ranker or linear Plackett-Luce) + simulation; metrics, calibration, walk-forward."""
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.optimize import minimize
from scipy.stats import spearmanr

from app.predictor.sim import simulate, win_prob

PHRASE = {
    "grid": "grid position", "qpos": "qualifying position", "gap_pct": "gap to pole",
    "d_form5": "recent results", "t_form5": "team form", "d_dnf20": "reliability", "t_dnf20": "team reliability",
    "d_circuit": "record at this track", "field": "field size", "tm_gap5": "beating teammate lately",
    "era": "rules era", "is_new_era_season": "new-rules season", "fp_best_pct": "one-lap pace in practice",
    "lr_pace_pct": "long-run pace in practice", "lr_deg": "tyre wear in practice", "fp_laps_pct": "practice mileage",
}


@dataclass
class Config:
    max_depth: int = 3
    learning_rate: float = 0.05
    n_estimators: int = 200
    objective: str = "rank:ndcg"
    half_life: float = math.inf  # seasons; math.inf = no recency weighting (XGBoost only)
    T: float = 1.0
    kind: str = "xgb"  # "xgb" ranker or "linear" Plackett-Luce
    lam: float = 1.0  # linear: L2 penalty
    K: int = 1  # linear: fit the top K finishing places (1 = the winner)


def pl_nll(w: np.ndarray, races: list[np.ndarray], lam: float, K: int) -> tuple[float, np.ndarray]:
    """Plackett-Luce negative log-likelihood (+ L2) and its gradient; each race's rows in finishing order."""
    f, g = 0.5 * lam * w @ w, lam * w
    for Z in races:
        s = Z @ w
        for k in range(min(K, len(s) - 1)):
            t = s[k:]
            m = t.max()
            ex = np.exp(t - m)
            p = ex / ex.sum()
            f -= s[k] - (m + np.log(ex.sum()))
            g = g - (Z[k] - p @ Z[k:])
    return float(f), g


class LinearPL:
    """Linear Plackett-Luce: score = standardised inputs . w; missing inputs count as average (0)."""

    def __init__(self, lam: float, K: int):
        self.lam, self.K = lam, K

    def _z(self, X: pd.DataFrame) -> np.ndarray:
        return np.nan_to_num(np.clip((X.to_numpy(float) - self.mu) / self.sd, -4, 4))

    def fit(self, d: pd.DataFrame, feats: list[str]) -> "LinearPL":
        self.feats = feats
        X = d[feats].to_numpy(float)
        self.mu, self.sd = np.nan_to_num(np.nanmean(X, 0)), np.nan_to_num(np.nanstd(X, 0)) + 1e-9
        races = [self._z(g.sort_values("order")[feats]) for _, g in d.groupby("race_id")]
        self.w = minimize(pl_nll, np.zeros(len(feats)), args=(races, self.lam, self.K), jac=True,
                          method="L-BFGS-B").x
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self._z(X) @ self.w

    def contribs(self, X: pd.DataFrame) -> np.ndarray:
        return self._z(X) * self.w

    def save_model(self, path) -> None:
        Path(path).write_text(json.dumps({"weights": dict(zip(self.feats, self.w.tolist(), strict=True)),
                                          "mean": self.mu.tolist(), "sd": self.sd.tolist()}))


def _by_race(df: pd.DataFrame) -> pd.DataFrame:
    return df.sort_values(["date", "race_id"], kind="stable")


def group_weights(df: pd.DataFrame, half_life: float) -> np.ndarray:
    """One weight per race (in date order): halves every half_life seasons back from the newest season."""
    races = _by_race(df)[["race_id", "year"]].drop_duplicates("race_id")
    if math.isinf(half_life):
        return np.ones(len(races))
    return 0.5 ** ((races.year.max() - races.year.to_numpy()) / half_life)


def fit(df: pd.DataFrame, feats: list[str], cfg: Config) -> "xgb.XGBRanker | LinearPL":
    d = _by_race(df[df.order.notna()])
    if cfg.kind == "linear":
        return LinearPL(cfg.lam, cfg.K).fit(d, feats)
    m = xgb.XGBRanker(objective=cfg.objective, max_depth=cfg.max_depth, learning_rate=cfg.learning_rate,
                      n_estimators=cfg.n_estimators, tree_method="hist", random_state=0, n_jobs=4)
    label = (d.field + 1 - d.order).clip(lower=0).astype(int)
    return m.fit(d[feats], label, qid=pd.factorize(d.race_id)[0], sample_weight=group_weights(d, cfg.half_life))


def reasons(m, df: pd.DataFrame, feats: list[str]) -> list[list[str]]:
    """Top two inputs pushing each driver up (positive contributions), as plain phrases."""
    if isinstance(m, LinearPL):
        c = m.contribs(df[feats])
    else:
        c = m.get_booster().predict(xgb.DMatrix(df[feats]), pred_contribs=True)[:, :-1]
    out = []
    for row in c:
        top = [i for i in np.argsort(-row)[:2] if row[i] > 0]
        out.append([PHRASE[feats[i]] for i in top])
    return out


def predict(m, df: pd.DataFrame, feats: list[str], T: float) -> pd.DataFrame:
    """Adds score, p_win/p_podium/p_points/exp_pos (simulated per race), pred_pos (by score) and why."""
    out = df.assign(score=m.predict(df[feats]), why=reasons(m, df, feats))
    parts = []
    for _rid, g in out.groupby("race_id", sort=False):
        g = g.assign(**simulate(g.score.to_numpy(), T))
        g = g.sort_values("score", ascending=False, kind="stable")  # exact; the simulated exp_pos is noisy
        parts.append(g.assign(pred_pos=np.arange(1, len(g) + 1)))
    return pd.concat(parts)


def baseline_order(race: pd.DataFrame, by: str) -> list[str]:
    """Simple baselines: finish = grid / qualifying / fastest-in-practice / previous-race order; NaN last."""
    return list(race.sort_values([by, "grid"], na_position="last").driver_id)


def race_metrics(pred: list[str], actual: list[str]) -> dict:
    """Winner right (0|1), podium hits (0-3), mean position error, rank correlation, over drivers in both lists."""
    common = [d for d in actual if d in pred]
    pp = {d: i for i, d in enumerate([d for d in pred if d in common])}
    ap = {d: i for i, d in enumerate(common)}
    rho = spearmanr([pp[d] for d in common], [ap[d] for d in common]).statistic if len(common) > 1 else np.nan
    return {"winner": int(pred[0] == actual[0]), "podium": len(set(pred[:3]) & set(actual[:3])),
            "mae": round(float(np.mean([abs(pp[d] - ap[d]) for d in common])), 2), "rho": round(float(rho), 3)}


def prob_metrics(p_win: np.ndarray, won: np.ndarray) -> dict:
    """One race: winner log-loss and multi-class Brier score."""
    p = np.clip(p_win, 1e-6, 1)
    return {"logloss": float(-np.log(p[np.argmax(won)])), "brier": float(((p_win - won) ** 2).sum())}


def calibration(p: np.ndarray, hit: np.ndarray, bins: int = 10) -> list[list]:
    """[lo, hi, n, mean predicted, observed rate] per probability bin (empty bins skipped)."""
    idx = np.minimum((p * bins).astype(int), bins - 1)
    return [[b / bins, (b + 1) / bins, int((idx == b).sum()), round(float(p[idx == b].mean()), 3),
             round(float(hit[idx == b].mean()), 3)] for b in range(bins) if (idx == b).any()]


def tune_T(scores_by_race: list[np.ndarray], winners: list[int]) -> float:
    """Temperature minimising mean winner log-loss (exact softmax, so it's fast)."""
    grid = np.geomspace(0.1, 10, 41)
    loss = [np.mean([-np.log(max(win_prob(s, t)[w], 1e-12)) for s, w in zip(scores_by_race, winners, strict=True)])
            for t in grid]
    return float(grid[int(np.argmin(loss))])


def walk_forward(df: pd.DataFrame, years: list[int], feats: list[str], cfg: Config) -> list[dict]:
    """Predict every race in `years` with a model trained only on races dated before it."""
    out = []
    targets = df[df.year.isin(years)][["race_id", "date"]].drop_duplicates().sort_values("date")
    for race_id, date in targets.itertuples(index=False):
        train = df[(df.date < date) & df.order.notna()]
        p = predict(fit(train, feats, cfg), df[df.race_id == race_id], feats, cfg.T)
        out.append({"race_id": race_id, "date": date, "trained_until": train.date.max(), "rows": p})
    return out
