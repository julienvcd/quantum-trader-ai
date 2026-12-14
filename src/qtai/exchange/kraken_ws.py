"""Client WebSocket v2 public Kraken (wss://ws.kraken.com/v2).

Canaux publics utilisés : ticker, trade, book. Chaque message reçu est
horodaté à réception (heure locale UTC) en plus de l'horodatage Kraken.

Robustesse :
  - reconnexion avec backoff exponentiel plafonné (Kraken/Cloudflare bannit
    une IP ~10 min au-delà d'environ 150 connexions par 10 min glissantes) ;
  - détection de flux obsolète (aucun message depuis `stale_after_s`) ;
  - re-souscription du carnet en cas d'échec du checksum CRC32 ;
  - JSON décodé en Decimal pour préserver la précision des prix.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, AsyncIterator, Callable

from .instruments import Instrument, from_ws_instrument
from .orderbook import ChecksumMismatch, OrderBook

log = logging.getLogger(__name__)
WS_URL = "wss://ws.kraken.com/v2"


@dataclass
class WSEvent:
    channel: str
    type: str
    data: list[dict]
    received_time: float
    raw: dict = field(repr=False, default_factory=dict)


def decode(message: str | bytes) -> dict:
    return json.loads(message, parse_float=Decimal)


def subscribe_msg(channel: str, symbols: list[str], req_id: int, **params: Any) -> str:
    body: dict[str, Any] = {"method": "subscribe", "params": {"channel": channel, "symbol": symbols, **params}, "req_id": req_id}
    return json.dumps(body)


class ConnectionBudget:
    """Limite locale des (re)connexions : 100 par 10 minutes (sous la limite ~150)."""

    def __init__(self, max_connects: int = 100, window_s: float = 600.0, clock: Callable[[], float] = time.monotonic) -> None:
        self.max = max_connects
        self.window = window_s
        self.clock = clock
        self.stamps: list[float] = []

    def wait_time(self) -> float:
        now = self.clock()
        self.stamps = [t for t in self.stamps if now - t < self.window]
        if len(self.stamps) < self.max:
            return 0.0
        return self.window - (now - self.stamps[0])

    def record(self) -> None:
        self.stamps.append(self.clock())


class KrakenPublicWS:
    def __init__(
        self,
        symbols: list[str],
        channels: tuple[str, ...] = ("ticker", "trade"),
        book_depth: int = 10,
        precisions: dict[str, tuple[int, int]] | None = None,
        stale_after_s: float = 30.0,
        url: str = WS_URL,
        connect: Callable | None = None,
    ) -> None:
        self.symbols = symbols
        self.channels = channels
        self.book_depth = book_depth
        self.precisions = precisions or {}
        self.stale_after_s = stale_after_s
        self.url = url
        self._connect = connect
        self.books: dict[str, OrderBook] = {}
        self.instruments: dict[str, Instrument] = {}
        self._book_pending = False
        self.budget = ConnectionBudget()
        self._req = 0
        self.reconnects = 0

    def _next_req(self) -> int:
        self._req += 1
        return self._req

    async def _subscribe_all(self, ws) -> None:
        for ch in self.channels:
            if ch == "book":
                if all(s in self.precisions for s in self.symbols):
                    await ws.send(subscribe_msg("book", self.symbols, self._next_req(), depth=self.book_depth))
                else:
                    # précisions officielles d'abord (canal instrument), le carnet ensuite
                    self._book_pending = True
                    await ws.send(json.dumps({"method": "subscribe", "params": {"channel": "instrument"}, "req_id": self._next_req()}))
            elif ch == "ticker":
                await ws.send(subscribe_msg("ticker", self.symbols, self._next_req(), event_trigger="bbo"))
            else:
                await ws.send(subscribe_msg(ch, self.symbols, self._next_req()))

    def _handle_book(self, evt: WSEvent) -> None:
        for d in evt.data:
            sym = d["symbol"]
            if evt.type == "snapshot" or sym not in self.books:
                pd_, qd = self.precisions[sym]
                self.books[sym] = OrderBook(sym, pd_, qd, depth=self.book_depth)
                self.books[sym].apply_snapshot(d)
            else:
                self.books[sym].apply_update(d)

    async def stream(self, max_events: int | None = None) -> AsyncIterator[WSEvent]:
        """Génère les événements, en se reconnectant indéfiniment en cas d'incident."""
        if self._connect is None:
            import websockets

            self._connect = lambda url: websockets.connect(url, ping_interval=20, ping_timeout=20, max_size=2**22)
        emitted = 0
        backoff = 1.0
        while True:
            wait = self.budget.wait_time()
            if wait > 0:
                log.warning("budget de connexions atteint, attente %.0fs", wait)
                await asyncio.sleep(wait)
            self.budget.record()
            try:
                async with self._connect(self.url) as ws:
                    await self._subscribe_all(ws)
                    backoff = 1.0
                    while True:
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=self.stale_after_s)
                        except asyncio.TimeoutError:
                            log.warning("flux obsolète (> %.0fs sans message), reconnexion", self.stale_after_s)
                            break
                        received = time.time()
                        msg = decode(raw)
                        ch = msg.get("channel")
                        if ch in (None, "heartbeat", "status") or "data" not in msg:
                            if msg.get("method") == "subscribe" and msg.get("success") is False:
                                log.error("souscription refusée: %s", msg.get("error"))
                            continue
                        data = msg["data"]
                        if ch == "instrument":
                            pairs = data.get("pairs", []) if isinstance(data, dict) else []
                            for p in pairs:
                                inst = from_ws_instrument(p)
                                self.instruments[inst.symbol] = inst
                                self.precisions[inst.symbol] = (inst.price_decimals, inst.qty_decimals)
                            if self._book_pending and all(s in self.precisions for s in self.symbols):
                                self._book_pending = False
                                await ws.send(subscribe_msg("book", self.symbols, self._next_req(), depth=self.book_depth))
                            elif self._book_pending and pairs:
                                missing = [s for s in self.symbols if s not in self.precisions]
                                raise ValueError(f"symboles absents du canal instrument: {missing}")
                            continue
                        evt = WSEvent(ch, msg.get("type", ""), data if isinstance(data, list) else [data], received, msg)
                        if ch == "book":
                            try:
                                self._handle_book(evt)
                            except ChecksumMismatch as exc:
                                log.warning("%s : re-souscription du carnet", exc)
                                self.books.clear()
                                await ws.send(json.dumps({"method": "unsubscribe", "params": {"channel": "book", "symbol": self.symbols, "depth": self.book_depth}}))
                                await ws.send(subscribe_msg("book", self.symbols, self._next_req(), depth=self.book_depth))
                                continue
                        yield evt
                        emitted += 1
                        if max_events is not None and emitted >= max_events:
                            return
            except (OSError, asyncio.IncompleteReadError, ConnectionError) as exc:
                log.warning("connexion perdue: %s", exc)
            except Exception as exc:  # websockets.ConnectionClosed et apparentés
                if exc.__class__.__name__.startswith("ConnectionClosed") or exc.__class__.__name__ == "InvalidStatus":
                    log.warning("connexion fermée: %s", exc)
                else:
                    raise
            self.reconnects += 1
            self.books.clear()
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60.0)
