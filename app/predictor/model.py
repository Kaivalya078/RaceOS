"""XGBoost race model: finishing-order regressor plus podium and points classifiers; metrics and walk-forward."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.stats import spearmanr
from sklearn.dummy import DummyClassifier

from app.predictor.features import FEATURES

_PARAMS = {"n_estimators": 200, "max_depth": 4, "learning_rate": 0.05, "subsample": 0.8, "tree_method": "hist",
           "random_state": 0, "n_jobs": 4}


@dataclass
class Models:
    order: xgb.XGBRegressor
    podium: xgb.XGBClassifier | DummyClassifier
    points: xgb.XGBClassifier | DummyClassifier


def _classifier(X, y):
    """XGBoost, or a constant when every training row has the same outcome (it can't learn from one class)."""
    if y.nunique() < 2:
        return DummyClassifier(strategy="constant", constant=y.iloc[0]).fit(X, y)
    return xgb.XGBClassifier(**_PARAMS).fit(X, y)


def _proba(c, X) -> np.ndarray:
    if isinstance(c, DummyClassifier):
        return np.full(len(X), float(c.constant))
    return c.predict_proba(X)[:, 1]


def fit(df: pd.DataFrame) -> Models:
    d = df[df.order.notna()]
    X = d[FEATURES]
    return Models(order=xgb.XGBRegressor(**_PARAMS).fit(X, d.order),
                  podium=_classifier(X, (d.order <= 3).astype(int)),
                  points=_classifier(X, (d.order <= 10).astype(int)))


def predict(m: Models, df: pd.DataFrame) -> pd.DataFrame:
    """Adds score, pred_pos (1..N within each race; ties broken by grid), p_podium, p_points."""
    X = df[FEATURES]
    out = df.assign(score=m.order.predict(X), p_podium=_proba(m.podium, X), p_points=_proba(m.points, X))
    out = out.sort_values(["race_id", "score", "grid"])
    out["pred_pos"] = out.groupby("race_id").cumcount() + 1
    return out


def importance(m: Models, df: pd.DataFrame) -> list[list]:
    """Mean |SHAP value| per input for the finishing-order model (XGBoost's built-in contributions)."""
    contrib = m.order.get_booster().predict(xgb.DMatrix(df[FEATURES]), pred_contribs=True)[:, :-1]
    vals = np.abs(contrib).mean(axis=0)
    return sorted(([f, round(float(v), 3)] for f, v in zip(FEATURES, vals, strict=True)), key=lambda x: -x[1])


def baseline_order(race: pd.DataFrame, by: str) -> list[str]:
    """Simple baselines: finish = grid order, or finish = qualifying order (no time → after, by grid)."""
    return list(race.sort_values([by, "grid"], na_position="last").driver_id)


def race_metrics(pred: list[str], actual: list[str]) -> dict:
    """Winner right (0|1), podium hits (0-3), mean position error, rank correlation, over drivers in both lists."""
    common = [d for d in actual if d in pred]
    pp = {d: i for i, d in enumerate([d for d in pred if d in common])}
    ap = {d: i for i, d in enumerate(common)}
    rho = spearmanr([pp[d] for d in common], [ap[d] for d in common]).statistic if len(common) > 1 else np.nan
    return {"winner": int(pred[0] == actual[0]), "podium": len(set(pred[:3]) & set(actual[:3])),
            "mae": round(float(np.mean([abs(pp[d] - ap[d]) for d in common])), 2), "rho": round(float(rho), 3)}


def walk_forward(df: pd.DataFrame, years: list[int]) -> list[dict]:
    """Predict every race in `years` with a model trained only on races dated before it."""
    out = []
    targets = df[df.year.isin(years)][["race_id", "date"]].drop_duplicates().sort_values("date")
    for race_id, date in targets.itertuples(index=False):
        train = df[(df.date < date) & df.order.notna()]
        p = predict(fit(train), df[df.race_id == race_id])
        out.append({"race_id": race_id, "date": date, "trained_until": train.date.max(), "rows": p})
    return out
