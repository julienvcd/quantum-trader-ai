import numpy as np
import pandas as pd

from conftest import make_bars
from qtai.data import storage
from qtai.data.bars import resample_ohlcv, trades_to_ohlcv
from qtai.data.quality import check_ohlc, check_staleness, check_trades


def test_quality_clean(bars):
    assert check_ohlc(bars, 1440).ok


def test_quality_detects_problems(bars):
    b = bars.copy()
    b = pd.concat([b.iloc[:10], b.iloc[12:]]).reset_index(drop=True)  # trou de 2 bougies
    b.loc[5, "high"] = b.loc[5, "low"] * 0.5  # incohérence
    b = pd.concat([b, b.iloc[[3]]]).reset_index(drop=True)  # doublon (et non monotone)
    rep = check_ohlc(b, 1440)
    assert not rep.ok
    assert rep.issues["gaps"] >= 1 and rep.details["gap_missing_bars"][0] == 2
    assert rep.issues["ohlc_inconsistent"] == 1
    assert rep.issues["duplicate_timestamps"] == 1
    assert rep.issues["non_monotonic"] >= 1


def test_quality_outlier_and_received_before_close(bars):
    b = bars.copy()
    b.loc[100, ["close", "high"]] = b.loc[100, "close"] * 5
    b["received_time"] = b["close_time"]
    b.loc[200, "received_time"] = b.loc[200, "open_time"]
    rep = check_ohlc(b, 1440)
    assert rep.issues["return_outliers"] >= 1
    assert rep.issues["received_before_close"] == 1


def _trades():
    t = pd.to_datetime(["2024-01-01 00:00:10", "2024-01-01 00:00:50", "2024-01-01 00:03:05"], utc=True)
    return pd.DataFrame({"event_time": t, "price": [100.0, 102.0, 101.0], "volume": [1.0, 3.0, 2.0],
                         "side": ["buy", "sell", "buy"], "trade_id": [1, 2, 4], "received_time": t})


def test_bars_from_trades_no_invented_bars():
    bars = trades_to_ohlcv(_trades(), "1min")
    assert list(bars["open_time"].dt.minute) == [0, 3]  # minutes 1 et 2 absentes, non inventées
    first = bars.iloc[0]
    assert (first["open"], first["high"], first["low"], first["close"], first["volume"]) == (100, 102, 100, 102, 4)
    assert abs(first["vwap"] - 101.5) < 1e-12
    assert first["buy_volume"] == 1.0
    assert (bars["close_time"] - bars["open_time"] == pd.Timedelta("1min")).all()


def test_trade_quality():
    rep = check_trades(_trades())
    assert rep.issues["trade_id_gaps"] == 1 and rep.issues["duplicate_trade_id"] == 0


def test_resample(bars):
    h = make_bars(48, freq="1h")
    d = resample_ohlcv(h, "1D")
    assert len(d) == 2
    assert d["high"].iloc[0] == h["high"].iloc[:24].max()
    assert d["close"].iloc[1] == h["close"].iloc[-1]


def test_staleness():
    ev = pd.Series(pd.to_datetime(["2024-01-01 00:00:00", "2024-01-01 00:00:00"], utc=True))
    rc = pd.Series(pd.to_datetime(["2024-01-01 00:00:01", "2024-01-01 00:00:30"], utc=True))
    assert check_staleness(ev, rc) == [1]


def test_storage_roundtrip_dedup(tmp_path, bars):
    b = bars.copy()
    b["received_time"] = pd.Timestamp("2025-01-01", tz="UTC")
    storage.append(tmp_path, "ohlc", "XBTEUR", b.iloc[:300], 1440)
    later = b.iloc[250:].copy()
    later["received_time"] = pd.Timestamp("2025-02-01", tz="UTC")
    storage.append(tmp_path, "ohlc", "XBTEUR", later, 1440)
    out = storage.load(tmp_path, "ohlc", "XBTEUR", 1440)
    assert len(out) == len(b)
    assert out["open_time"].is_monotonic_increasing
    # la première réception est conservée pour les doublons
    assert (out.loc[260, "received_time"] == pd.Timestamp("2025-01-01", tz="UTC"))
    storage.compact(tmp_path, "ohlc", "XBTEUR", 1440)
    assert len(list((tmp_path / "ohlc" / "pair=XBTEUR" / "interval=1440").glob("*.parquet"))) == 1
    assert len(storage.load(tmp_path, "ohlc", "XBTEUR", 1440)) == len(b)
