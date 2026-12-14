"""Carnet d'ordres L2 Kraken WebSocket v2 avec vérification CRC32.

Algorithme (docs.kraken.com, guide « book checksum v2 ») :
  - top 10 niveaux de chaque côté, même si la profondeur souscrite est inférieure ;
  - asks triés par prix croissant, puis bids par prix décroissant ;
  - pour chaque niveau : prix puis quantité, point décimal retiré, zéros de tête retirés ;
  - CRC32 de la concaténation asks + bids, entier non signé 32 bits.
Les prix et quantités doivent être formatés avec la précision de la paire
(décimales prix / lot) : le JSON v2 les envoie comme nombres, d'où l'analyse en Decimal.
"""
from __future__ import annotations

import zlib
from decimal import Decimal


class ChecksumMismatch(RuntimeError):
    pass


def _fmt(value: Decimal, decimals: int) -> str:
    s = f"{value:.{decimals}f}".replace(".", "").lstrip("0")
    return s


class OrderBook:
    def __init__(self, symbol: str, price_decimals: int, qty_decimals: int, depth: int = 10) -> None:
        self.symbol = symbol
        self.price_decimals = price_decimals
        self.qty_decimals = qty_decimals
        self.depth = depth
        self.bids: dict[Decimal, Decimal] = {}
        self.asks: dict[Decimal, Decimal] = {}
        self.last_timestamp: str | None = None

    def apply_snapshot(self, data: dict) -> None:
        self.bids = {Decimal(str(l["price"])): Decimal(str(l["qty"])) for l in data.get("bids", [])}
        self.asks = {Decimal(str(l["price"])): Decimal(str(l["qty"])) for l in data.get("asks", [])}
        self.last_timestamp = data.get("timestamp")
        self._truncate()
        self._verify(data.get("checksum"))

    def apply_update(self, data: dict) -> None:
        for side, book in (("bids", self.bids), ("asks", self.asks)):
            for lvl in data.get(side, []):
                p, q = Decimal(str(lvl["price"])), Decimal(str(lvl["qty"]))
                if q == 0:
                    book.pop(p, None)
                else:
                    book[p] = q
        self.last_timestamp = data.get("timestamp", self.last_timestamp)
        self._truncate()
        self._verify(data.get("checksum"))

    def _truncate(self) -> None:
        self.bids = dict(sorted(self.bids.items(), key=lambda kv: -kv[0])[: self.depth])
        self.asks = dict(sorted(self.asks.items(), key=lambda kv: kv[0])[: self.depth])

    def checksum(self) -> int:
        asks = sorted(self.asks.items(), key=lambda kv: kv[0])[:10]
        bids = sorted(self.bids.items(), key=lambda kv: -kv[0])[:10]
        parts = [_fmt(p, self.price_decimals) + _fmt(q, self.qty_decimals) for p, q in asks]
        parts += [_fmt(p, self.price_decimals) + _fmt(q, self.qty_decimals) for p, q in bids]
        return zlib.crc32("".join(parts).encode()) & 0xFFFFFFFF

    def _verify(self, expected: int | None) -> None:
        if expected is None:
            return
        got = self.checksum()
        if got != int(expected):
            raise ChecksumMismatch(f"{self.symbol}: checksum {got} != {expected}")

    # -- vues --------------------------------------------------------------
    def best_bid(self) -> Decimal | None:
        return max(self.bids) if self.bids else None

    def best_ask(self) -> Decimal | None:
        return min(self.asks) if self.asks else None

    def is_crossed(self) -> bool:
        bb, ba = self.best_bid(), self.best_ask()
        return bb is not None and ba is not None and bb >= ba

    def mid(self) -> Decimal | None:
        bb, ba = self.best_bid(), self.best_ask()
        if bb is None or ba is None:
            return None
        return (bb + ba) / 2
