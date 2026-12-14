"""Client REST public Kraken Spot (aucune authentification).

Endpoints utilisés, vérifiés sur docs.kraken.com (2026-12-14) :
  GET /0/public/Time, /0/public/SystemStatus, /0/public/AssetPairs,
  GET /0/public/OHLC   (max 720 entrées les plus récentes, quel que soit `since`)
  GET /0/public/Trades (count 1..1000, `last` à réutiliser comme `since`)
  GET /0/public/Depth
Format OHLC : [time, open, high, low, close, vwap, volume, count]
Format Trades : [price, volume, time, buy/sell, market/limit, misc, trade_id]
"""
from __future__ import annotations

import time
from decimal import Decimal
from typing import Any, Callable

import httpx
import pandas as pd

BASE_URL = "https://api.kraken.com"
OHLC_INTERVALS = (1, 5, 15, 30, 60, 240, 1440, 10080, 21600)


class KrakenAPIError(RuntimeError):
    pass


class KrakenPublicREST:
    name = "kraken"

    def __init__(
        self,
        client: httpx.Client | None = None,
        min_interval_s: float = 1.0,
        max_retries: int = 5,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client or httpx.Client(base_url=BASE_URL, timeout=20.0)
        self._min_interval = min_interval_s
        self._max_retries = max_retries
        self._clock = clock
        self._sleep = sleep
        self._last_call = -1e18

    # -- bas niveau ------------------------------------------------------
    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        attempt = 0
        while True:
            wait = self._min_interval - (self._clock() - self._last_call)
            if wait > 0:
                self._sleep(wait)
            self._last_call = self._clock()
            try:
                resp = self._client.get(f"/0/public/{path}", params=params)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise httpx.HTTPStatusError("retryable", request=resp.request, response=resp)
                resp.raise_for_status()
                payload = resp.json()
            except (httpx.TransportError, httpx.HTTPStatusError) as exc:
                attempt += 1
                if attempt > self._max_retries:
                    raise KrakenAPIError(f"{path}: échec après {attempt} tentatives: {exc}") from exc
                self._sleep(min(60.0, 2.0 ** attempt))
                continue
            errors = payload.get("error") or []
            if errors:
                # EAPI:Rate limit exceeded / EService:Unavailable / Busy => on réessaie
                if any(e.startswith(("EAPI:Rate limit", "EService:Unavailable", "EService:Busy")) for e in errors):
                    attempt += 1
                    if attempt > self._max_retries:
                        raise KrakenAPIError(f"{path}: {errors}")
                    self._sleep(min(60.0, 2.0 ** attempt))
                    continue
                raise KrakenAPIError(f"{path}: {errors}")
            return payload["result"]

    # -- endpoints -------------------------------------------------------
    def server_time(self) -> int:
        return int(self._get("Time")["unixtime"])

    def system_status(self) -> str:
        return str(self._get("SystemStatus")["status"])

    def asset_pairs(self, pairs: list[str] | None = None) -> dict:
        params = {"pair": ",".join(pairs)} if pairs else None
        return self._get("AssetPairs", params)

    @staticmethod
    def _single(result: dict) -> tuple[str, Any]:
        keys = [k for k in result if k != "last"]
        if len(keys) != 1:
            raise KrakenAPIError(f"réponse inattendue, clés: {list(result)}")
        return keys[0], result[keys[0]]

    def ohlc(self, pair: str, interval_min: int, since: int | None = None) -> tuple[pd.DataFrame, int]:
        """Retourne (bougies CLÔTURÉES uniquement, last).

        La dernière entrée renvoyée par Kraken est la bougie en cours, non
        engagée : elle est retirée pour éviter tout look-ahead.
        """
        if interval_min not in OHLC_INTERVALS:
            raise ValueError(f"intervalle non supporté par Kraken: {interval_min}")
        params: dict[str, Any] = {"pair": pair, "interval": interval_min}
        if since is not None:
            params["since"] = since
        received = time.time()
        result = self._get("OHLC", params)
        _, rows = self._single(result)
        df = ohlc_rows_to_frame(rows[:-1], interval_min, received)
        return df, int(result["last"])

    def trades(self, pair: str, since: str | None = None, count: int = 1000) -> tuple[pd.DataFrame, str]:
        params: dict[str, Any] = {"pair": pair, "count": count}
        if since is not None:
            params["since"] = since
        received = time.time()
        result = self._get("Trades", params)
        _, rows = self._single(result)
        return trade_rows_to_frame(rows, received), str(result["last"])

    def ticker(self, pair: str) -> dict:
        """Meilleurs bid/ask courants. Champs Kraken : a=[ask, whole lot vol, lot vol], b=[bid, ...], c=[last, vol]."""
        _, t = self._single(self._get("Ticker", {"pair": pair}))
        return {"ask": Decimal(t["a"][0]), "bid": Decimal(t["b"][0]), "last": Decimal(t["c"][0]), "received_time": time.time()}

    def depth(self, pair: str, count: int = 10) -> dict:
        _, book = self._single(self._get("Depth", {"pair": pair, "count": count}))
        return book

    def iter_trades(self, pair: str, since: str, until_s: float | None = None, max_pages: int | None = None):
        """Pagine l'historique des transactions (1 requête/s par défaut).

        Kraken ne fournit pas de dump historique : c'est la seule source
        officielle pour reconstituer des bougies au-delà de 720 entrées.
        """
        pages = 0
        cursor = since
        while True:
            df, last = self.trades(pair, since=cursor)
            pages += 1
            if not df.empty:
                yield df
            if df.empty or last == cursor:
                return
            if until_s is not None and not df.empty and df["event_time"].iloc[-1].timestamp() >= until_s:
                return
            if max_pages is not None and pages >= max_pages:
                return
            cursor = last


def ohlc_rows_to_frame(rows: list, interval_min: int, received_s: float) -> pd.DataFrame:
    cols = ["open_time", "open", "high", "low", "close", "vwap", "volume", "count"]
    df = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return _empty_ohlc()
    df["open_time"] = pd.to_datetime(df["open_time"].astype("int64"), unit="s", utc=True)
    for c in ["open", "high", "low", "close", "vwap", "volume"]:
        df[c] = df[c].astype("float64")
    df["count"] = df["count"].astype("int64")
    # heure de l'événement = clôture de la bougie ; disponible au plus tôt à ce moment
    df["close_time"] = df["open_time"] + pd.Timedelta(minutes=interval_min)
    df["received_time"] = pd.Timestamp(received_s, unit="s", tz="UTC")
    df["source"] = "kraken_rest_ohlc"
    return df


def _empty_ohlc() -> pd.DataFrame:
    return pd.DataFrame(
        columns=["open_time", "open", "high", "low", "close", "vwap", "volume", "count", "close_time", "received_time", "source"]
    )


def trade_rows_to_frame(rows: list, received_s: float) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["event_time", "price", "volume", "side", "ord_type", "misc", "trade_id", "received_time", "source"])
    df = pd.DataFrame([r[:7] for r in rows], columns=["price", "volume", "time", "side", "ord_type", "misc", "trade_id"])
    df["event_time"] = pd.to_datetime((df["time"].astype("float64") * 1e9).round().astype("int64"), unit="ns", utc=True)
    df["price"] = df["price"].astype("float64")
    df["volume"] = df["volume"].astype("float64")
    df["side"] = df["side"].map({"b": "buy", "s": "sell"})
    df["ord_type"] = df["ord_type"].map({"m": "market", "l": "limit"})
    df["trade_id"] = df["trade_id"].astype("int64")
    df["received_time"] = pd.Timestamp(received_s, unit="s", tz="UTC")
    df["source"] = "kraken_rest_trades"
    return df.drop(columns=["time"])[["event_time", "price", "volume", "side", "ord_type", "misc", "trade_id", "received_time", "source"]]


def to_decimal(x: str | float) -> Decimal:
    return Decimal(str(x))
