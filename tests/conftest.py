import numpy as np
import pandas as pd
import pytest


def make_bars(n=500, seed=0, drift=0.0005, vol=0.03, freq="1D", start="2022-01-01"):
    rng = np.random.default_rng(seed)
    r = rng.normal(drift, vol, n)
    close = 30000 * np.exp(np.cumsum(r))
    open_ = np.concatenate([[30000], close[:-1]])
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, n))
    t = pd.date_range(start, periods=n, freq=freq, tz="UTC")
    return pd.DataFrame({"open_time": t, "open": open_, "high": high, "low": low, "close": close,
                         "vwap": close, "volume": 1.0, "count": 10, "close_time": t + pd.Timedelta(freq)})


@pytest.fixture
def bars():
    return make_bars()
