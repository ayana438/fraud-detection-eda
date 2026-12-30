"""Подготовка признаков для моделей и метрики."""
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve

# n_prev намеренно не используется: у 91 карты все операции мошеннические и их
# мало, поэтому по длине истории модель угадывала бы артефакт датасета.
NUMERIC = ["amt", "amt_ratio", "tx_1h", "tx_24h", "amt_24h", "hour", "age", "distance_km"]


def make_x(df: pd.DataFrame) -> pd.DataFrame:
    """Числовые признаки + категория покупки в виде 0/1."""
    x = df[NUMERIC].astype("float32")
    # Суммы сильно скошены вправо, логарифм делает их удобнее для линейной модели
    for col in ["amt", "amt_ratio", "amt_24h"]:
        x[col] = np.log1p(x[col])
    x["is_night"] = df["is_night"].astype("float32")
    return x.join(pd.get_dummies(df["category"], prefix="cat", dtype="float32"))


def best_threshold(y, score) -> float:
    """Порог с максимальным F1. Подбирать только на валидации, не на тесте."""
    p, r, t = precision_recall_curve(y, score)
    f1 = 2 * p[:-1] * r[:-1] / np.maximum(p[:-1] + r[:-1], 1e-12)
    return float(t[f1.argmax()])


def evaluate(df: pd.DataFrame, flag, score=None) -> dict:
    """Метрики по операциям и по деньгам для набора подозрительных операций."""
    y = df["is_fraud"].to_numpy() == 1
    flag = np.asarray(flag, dtype=bool)
    caught = y & flag
    return {
        "Отмечено операций": int(flag.sum()),
        "Precision": caught.sum() / max(flag.sum(), 1),
        "Recall": caught.sum() / y.sum(),
        "Доля пойманных денег": df["amt"].to_numpy()[caught].sum() / df["amt"].to_numpy()[y].sum(),
        "PR-AUC": average_precision_score(y, score) if score is not None else np.nan,
    }


def top_k_per_day(df: pd.DataFrame, score, k: int) -> np.ndarray:
    """Отмечает k самых подозрительных операций каждого дня."""
    rank = pd.Series(np.asarray(score), index=df.index).groupby(df["ts"].dt.date).rank(
        method="first", ascending=False
    )
    return (rank <= k).to_numpy()
