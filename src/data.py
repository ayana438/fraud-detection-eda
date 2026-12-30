"""Загрузка, очистка и расчёт признаков. Используется всеми ноутбуками."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
IMAGES = ROOT / "images"
DASHBOARD = ROOT / "dashboard"

# Начало тестового периода: первая транзакция файла fraudTest.csv
TEST_START = pd.Timestamp("2020-06-21 12:14:25")

# Персональные и служебные поля, которые не нужны для анализа
DROP = ["Unnamed: 0", "first", "last", "street", "zip", "job", "unix_time"]


def load_raw() -> pd.DataFrame:
    """Читает оба файла Kaggle и объединяет их в одну таблицу."""
    files = [RAW / "fraudTrain.csv", RAW / "fraudTest.csv"]
    for f in files:
        if not f.exists():
            raise FileNotFoundError(f"Нет файла {f}. Как скачать данные, описано в README.")
    return pd.concat([pd.read_csv(f, engine="pyarrow") for f in files], ignore_index=True)


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Удаляет лишние поля, приводит типы, обезличивает номер карты."""
    df = raw.drop(columns=DROP).rename(
        columns={"trans_date_trans_time": "ts", "trans_num": "trans_id"}
    )
    df["ts"] = pd.to_datetime(df["ts"])
    df["dob"] = pd.to_datetime(df["dob"])
    # Префикс fraud_ стоит у всех магазинов и ничего не означает
    df["merchant"] = df["merchant"].str.removeprefix("fraud_")
    df["card_id"] = pd.factorize(df["cc_num"], sort=True)[0]
    df = df.drop(columns="cc_num").drop_duplicates("trans_id")
    for col in ["merchant", "category", "gender", "city", "state"]:
        df[col] = df[col].astype("category")
    return df.sort_values(["ts", "trans_id"], ignore_index=True)


def haversine_km(lat1, lon1, lat2, lon2):
    """Расстояние между точками на поверхности Земли, км."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (
        np.sin((lat2 - lat1) / 2) ** 2
        + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Добавляет признаки. История карты считается только по прошлым операциям."""
    df = df.copy()
    df["hour"] = df["ts"].dt.hour
    df["weekday"] = df["ts"].dt.day_of_week
    df["is_night"] = (df["hour"] >= 22) | (df["hour"] < 4)
    df["age"] = (df["ts"] - df["dob"]).dt.days // 365.25
    df["distance_km"] = haversine_km(df["lat"], df["long"], df["merch_lat"], df["merch_long"])

    n = len(df)
    seconds = (df["ts"] - pd.Timestamp("2019-01-01")).dt.total_seconds().to_numpy()
    amt = df["amt"].to_numpy()
    prev_mean = np.full(n, np.nan)
    tx_1h, tx_24h, n_prev = (np.zeros(n, dtype="int32") for _ in range(3))
    amt_24h = np.zeros(n)

    # df отсортирован по времени, поэтому внутри каждой карты порядок верный
    for idx in df.groupby("card_id").indices.values():
        t, a = seconds[idx], amt[idx]
        total = np.concatenate([[0.0], np.cumsum(a)])
        # before = сколько операций было строго раньше текущей
        before = np.searchsorted(t, t, side="left")
        from_1h = np.searchsorted(t, t - 3600, side="left")
        from_24h = np.searchsorted(t, t - 86400, side="left")
        n_prev[idx] = before
        tx_1h[idx] = before - from_1h
        tx_24h[idx] = before - from_24h
        amt_24h[idx] = total[before] - total[from_24h]
        prev_mean[idx] = np.divide(
            total[before], before, out=np.full(len(idx), np.nan), where=before > 0
        )

    df["n_prev"] = n_prev
    df["tx_1h"] = tx_1h
    df["tx_24h"] = tx_24h
    df["amt_24h"] = amt_24h.round(2)
    # Для первой операции карты сравнивать не с чем, поэтому 1
    df["amt_ratio"] = pd.Series(amt / prev_mean, index=df.index).fillna(1.0)
    return df
