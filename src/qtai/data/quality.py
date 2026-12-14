"""Contrôles de qualité des données. Rien n'est corrigé silencieusement :
les anomalies sont rapportées, et c'est à l'appelant de décider.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class QualityReport:
    rows: int
    issues: dict[str, int] = field(default_factory=dict)
    details: dict[str, list] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not any(v for k, v in self.issues.items() if k != "zero_volume_bars")

    def add(self, name: str, idx: list) -> None:
        self.issues[name] = len(idx)
        if idx:
            self.details[name] = idx[:20]

    def summary(self) -> str:
        lines = [f"{self.rows} lignes, statut: {'OK' if self.ok else 'ANOMALIES'}"]
        for k, v in self.issues.items():
            lines.append(f"  - {k}: {v}")
        return "\n".join(lines)


def check_ohlc(df: pd.DataFrame, interval_min: int, outlier_z: float = 12.0) -> QualityReport:
    rep = QualityReport(rows=len(df))
    if df.empty:
        rep.add("empty", [0])
        return rep
    t = df["open_time"]
    rep.add("duplicate_timestamps", list(df.index[t.duplicated()]))
    rep.add("non_monotonic", list(df.index[1:][(t.diff().iloc[1:] <= pd.Timedelta(0)).to_numpy()]))
    step = pd.Timedelta(minutes=interval_min)
    gaps = t.diff()
    gap_idx = list(df.index[1:][(gaps.iloc[1:] > step).to_numpy()])
    rep.add("gaps", gap_idx)
    rep.details["gap_missing_bars"] = [int(gaps.loc[i] / step) - 1 for i in gap_idx[:20]]
    bad = (df["high"] < df[["open", "close", "low"]].max(axis=1)) | (df["low"] > df[["open", "close", "high"]].min(axis=1))
    rep.add("ohlc_inconsistent", list(df.index[bad]))
    nonpos = (df[["open", "high", "low", "close"]] <= 0).any(axis=1) | (df["volume"] < 0)
    rep.add("non_positive", list(df.index[nonpos]))
    # Kraken n'émet pas de bougie sans transaction (d'où des "gaps") ; une bougie
    # à volume nul est signalée mais pas bloquante.
    rep.add("zero_volume_bars", list(df.index[df["volume"] == 0]))
    r = np.log(df["close"]).diff()
    mad = (r - r.median()).abs().median()
    if mad and mad > 0:
        z = 0.6745 * (r - r.median()) / mad
        rep.add("return_outliers", list(df.index[z.abs() > outlier_z]))
    if "received_time" in df and "close_time" in df:
        # une bougie ne peut pas avoir été reçue avant sa clôture (sinon : bougie non engagée)
        rep.add("received_before_close", list(df.index[df["received_time"] < df["close_time"]]))
    return rep


def check_trades(df: pd.DataFrame) -> QualityReport:
    rep = QualityReport(rows=len(df))
    if df.empty:
        rep.add("empty", [0])
        return rep
    rep.add("duplicate_trade_id", list(df.index[df["trade_id"].duplicated()]))
    rep.add("non_monotonic_time", list(df.index[1:][(df["event_time"].diff().iloc[1:] < pd.Timedelta(0)).to_numpy()]))
    ids = df["trade_id"].sort_values()
    rep.add("trade_id_gaps", list(ids.index[1:][(ids.diff().iloc[1:] > 1).to_numpy()]))
    rep.add("non_positive", list(df.index[(df["price"] <= 0) | (df["volume"] <= 0)]))
    return rep


def check_staleness(event_times: pd.Series, received_times: pd.Series, max_latency_s: float = 5.0) -> list:
    lat = (received_times - event_times).dt.total_seconds()
    return list(event_times.index[(lat > max_latency_s) | (lat < -1.0)])
