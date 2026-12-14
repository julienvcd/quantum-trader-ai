"""Reconstruction de bougies à partir des transactions, sans information future.

Une bougie [t, t+Δ) est horodatée à son ouverture ; elle n'est utilisable
qu'à partir de t+Δ (close_time). Les intervalles sans transaction ne
produisent PAS de bougie inventée : ils apparaissent comme des trous.
"""
from __future__ import annotations

import pandas as pd


def trades_to_ohlcv(trades: pd.DataFrame, interval: str) -> pd.DataFrame:
    if trades.empty:
        return pd.DataFrame(columns=["open_time", "open", "high", "low", "close", "vwap", "volume", "count", "buy_volume", "close_time"])
    t = trades.set_index("event_time").sort_index()
    g = t.resample(interval, label="left", closed="left")
    out = g["price"].ohlc()
    out["volume"] = g["volume"].sum()
    out["count"] = g["price"].count()
    notional = (t["price"] * t["volume"]).resample(interval, label="left", closed="left").sum()
    out["vwap"] = notional / out["volume"]
    out["buy_volume"] = t["volume"].where(t["side"] == "buy", 0.0).resample(interval, label="left", closed="left").sum()
    out = out[out["count"] > 0]
    out.index.name = "open_time"
    out = out.reset_index()
    out["close_time"] = out["open_time"] + pd.Timedelta(interval)
    return out


def resample_ohlcv(bars: pd.DataFrame, interval: str) -> pd.DataFrame:
    """Agrège des bougies fines en bougies plus larges (ex. 1h -> 4h)."""
    b = bars.set_index("open_time").sort_index()
    g = b.resample(interval, label="left", closed="left")
    out = pd.DataFrame({
        "open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
        "close": g["close"].last(), "volume": g["volume"].sum(),
    }).dropna(subset=["open"])
    out.index.name = "open_time"
    out = out.reset_index()
    out["close_time"] = out["open_time"] + pd.Timedelta(interval)
    return out
