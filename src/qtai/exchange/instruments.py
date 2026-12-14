"""Caractéristiques officielles des paires (précision, minimums).

Deux sources Kraken, vérifiées sur docs.kraken.com le 2026-12-14 :
  - REST  /0/public/AssetPairs : pair_decimals, lot_decimals, ordermin, costmin, status
    (noms « v1 », ex. XBT/EUR dans `wsname`) ;
  - WS v2 canal `instrument` : price_precision, qty_precision, qty_min, cost_min,
    price_increment, status (noms v2, ex. BTC/EUR).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Instrument:
    symbol: str
    price_decimals: int
    qty_decimals: int
    qty_min: Decimal
    cost_min: Decimal
    status: str

    @property
    def tradable(self) -> bool:
        return self.status == "online"


def from_rest_asset_pair(altname: str, info: dict) -> Instrument:
    return Instrument(
        symbol=altname,
        price_decimals=int(info["pair_decimals"]),
        qty_decimals=int(info["lot_decimals"]),
        qty_min=Decimal(str(info.get("ordermin", "0"))),
        cost_min=Decimal(str(info.get("costmin", "0"))),
        status=str(info.get("status", "online")),
    )


def from_ws_instrument(pair: dict) -> Instrument:
    return Instrument(
        symbol=str(pair["symbol"]),
        price_decimals=int(pair["price_precision"]),
        qty_decimals=int(pair["qty_precision"]),
        qty_min=Decimal(str(pair.get("qty_min", "0"))),
        cost_min=Decimal(str(pair.get("cost_min", "0"))),
        status=str(pair.get("status", "online")),
    )


def find_rest_pair(asset_pairs: dict, altname: str) -> Instrument:
    for key, info in asset_pairs.items():
        if key == altname or info.get("altname") == altname:
            return from_rest_asset_pair(info.get("altname", key), info)
    raise KeyError(f"paire inconnue chez Kraken: {altname}")
