import numpy as np
import pandas as pd

from conftest import make_bars
from qtai.backtest.costs import CostModel
from qtai.data.sampled import day_prices_to_bars
from qtai.research_long import run_long_report


def test_day_prices_to_bars_no_invented_days():
    d = pd.date_range("2020-01-01", periods=5, freq="D", tz="UTC")
    p = pd.DataFrame({"day": d, "price": [100.0, 110.0, np.nan, 120.0, 130.0], "lag_s": [1, 1, np.nan, 99999, 1], "n": 1})
    b = day_prices_to_bars(p)
    # J0 -> J1 seule bougie complète ; J1 (fin manquante), J3 (délai > 6 h), J4 (pas de lendemain) exclus
    assert list(b["open_time"]) == [d[0]]
    assert (b["open"].iloc[0], b["close"].iloc[0]) == (100.0, 110.0)
    assert (b["close_time"] - b["open_time"] == pd.Timedelta("1D")).all()


def test_long_report_smoke():
    series = {"A": make_bars(400, seed=1), "B": make_bars(400, seed=2)}
    md, s = run_long_report(series, CostModel(), use_holdout=True)
    assert "Holdout" in md and len(s) == 2 and "DSR" in md
