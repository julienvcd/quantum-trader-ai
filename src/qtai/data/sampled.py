"""Historique journalier long reconstruit par échantillonnage de /0/public/Trades.

Kraken ne sert que 720 bougies via OHLC et pas de dump historique par API.
Paginer toutes les transactions depuis 2016 coûterait des centaines de milliers
d'appels. On fait donc UN appel par jour : `Trades?since=<minuit UTC>` renvoie les
premières transactions après minuit ; leur prix est le prix de passage de jour,
c'est-à-dire la clôture de J-1 et l'ouverture de J.

Limites (assumées et signalées) :
- high/low ne sont pas connus : ils sont fixés à max/min(open, close) ; toute
  stratégie qui utilise high/low/volume est INTERDITE sur ces données ;
- le prix est celui des transactions des 10 premières minutes (médiane), ou à
  défaut de la première transaction ; `lag_s` mesure le délai depuis minuit
  (marché peu liquide dans les premières années) ;
- un jour sans transaction reste un trou.
"""
from __future__ import annotations

import pandas as pd

from ..exchange.kraken_rest import KrakenPublicREST

WINDOW_S = 600


def sample_day_prices(rest: KrakenPublicREST, pair: str, start: str, end: str, progress=None) -> pd.DataFrame:
    days = pd.date_range(pd.Timestamp(start, tz="UTC").floor("D"), pd.Timestamp(end, tz="UTC").floor("D"), freq="D")
    rows = []
    for i, d in enumerate(days):
        df, _ = rest.trades(pair, since=str(int(d.value)), count=50)
        if df.empty:
            rows.append({"day": d, "price": float("nan"), "lag_s": float("nan"), "n": 0})
            continue
        df = df[df["event_time"] >= d]
        lag = (df["event_time"] - d).dt.total_seconds()
        win = df[lag <= WINDOW_S]
        px = float(win["price"].median()) if len(win) else float(df["price"].iloc[0])
        rows.append({"day": d, "price": px, "lag_s": float(lag.iloc[0]), "n": int(len(win))})
        if progress and i % 200 == 0:
            progress(i, len(days), d)
    return pd.DataFrame(rows)


def day_prices_to_bars(p: pd.DataFrame, max_lag_s: float = 6 * 3600) -> pd.DataFrame:
    """Bougie J = [prix à minuit J, prix à minuit J+1]. Les jours au délai trop long sont des trous."""
    p = p.sort_values("day").reset_index(drop=True)
    p.loc[p["lag_s"] > max_lag_s, "price"] = float("nan")
    nxt = p["price"].shift(-1)
    contiguous = (p["day"].shift(-1) - p["day"]) == pd.Timedelta("1D")
    b = pd.DataFrame({"open_time": p["day"], "open": p["price"], "close": nxt.where(contiguous)})
    b = b.dropna().reset_index(drop=True)
    b["high"] = b[["open", "close"]].max(axis=1)
    b["low"] = b[["open", "close"]].min(axis=1)
    b["vwap"] = b["close"]
    b["volume"] = float("nan")
    b["count"] = 0
    b["close_time"] = b["open_time"] + pd.Timedelta("1D")
    b["received_time"] = pd.Timestamp.now(tz="UTC")
    b["source"] = "sampled_trades_midnight"
    return b[["open_time", "open", "high", "low", "close", "vwap", "volume", "count", "close_time", "received_time", "source"]]
