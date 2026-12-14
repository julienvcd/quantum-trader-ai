"""Paires suivies et minimums Kraken.

Valeurs lues sur /0/public/AssetPairs le 2026-12-14 (champs `ordermin`, `costmin`,
`lot_decimals`, `pair_decimals`, `status`, documentés sur docs.kraken.com, vérifiés
le 2026-12-14). Le paper trading relit ces valeurs à chaque démarrage ; ces
constantes ne servent qu'au backtest et en secours.
"""
from __future__ import annotations

from decimal import Decimal

from ..exchange.instruments import Instrument, find_rest_pair

D = Decimal
PAIRS = ("XBTEUR", "ETHEUR", "SOLEUR")
WS_NAMES = {"XBTEUR": "BTC/EUR", "ETHEUR": "ETH/EUR", "SOLEUR": "SOL/EUR"}

DEFAULT_INSTRUMENTS: dict[str, Instrument] = {
    "XBTEUR": Instrument("XBTEUR", 1, 8, D("0.00006"), D("0.45"), "online"),
    "ETHEUR": Instrument("ETHEUR", 2, 8, D("0.002"), D("0.45"), "online"),
    "SOLEUR": Instrument("SOLEUR", 2, 8, D("0.05"), D("0.45"), "online"),
}


def load_instruments(rest, pairs=PAIRS) -> dict[str, Instrument]:
    ap = rest.asset_pairs(list(pairs))
    return {p: find_rest_pair(ap, p) for p in pairs}
