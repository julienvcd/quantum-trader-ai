"""Modèle de coûts : frais Kraken Pro, spread et slippage.

Grille spot Kraken Pro vérifiée le 2026-12-14 sur kraken.com/pro/fees et
blog.kraken.com (en vigueur depuis le 2026-07-09). Le palier est le meilleur
de : volume spot 30 j (USD), volume futures 30 j, ou actifs sur la plateforme (AOP).
Avec 1 000 €, le compte démarre au palier 1 : 0,40 % maker / 0,80 % taker.

Les frais réels du compte doivent remplacer cette grille dès que les clés
privées en lecture seule seront branchées (endpoint TradeVolume).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

D = Decimal

# (volume spot 30 j minimal en USD, maker, taker) - fractions, pas pourcentages
KRAKEN_SPOT_TIERS: tuple[tuple[Decimal, Decimal, Decimal], ...] = (
    (D("0"), D("0.0040"), D("0.0080")),
    (D("2500"), D("0.0030"), D("0.0060")),
    (D("10000"), D("0.0022"), D("0.0038")),
    (D("25000"), D("0.0020"), D("0.0035")),
    (D("50000"), D("0.0015"), D("0.0030")),
    (D("100000"), D("0.0012"), D("0.0025")),
    (D("250000"), D("0.0010"), D("0.0022")),
    (D("500000"), D("0.0008"), D("0.0020")),
    (D("1000000"), D("0.0006"), D("0.0018")),
    (D("2500000"), D("0.0004"), D("0.0015")),
    (D("5000000"), D("0.0002"), D("0.0012")),
    (D("10000000"), D("0"), D("0.0010")),
)

# Paires stablecoin / FX : grille séparée, symétrique (palier 1 : 0,20 %)
KRAKEN_STABLE_FX_TIER1 = D("0.0020")


def kraken_spot_fee(volume_30d_usd: Decimal, maker: bool) -> Decimal:
    rate = KRAKEN_SPOT_TIERS[0]
    for tier in KRAKEN_SPOT_TIERS:
        if volume_30d_usd >= tier[0]:
            rate = tier
    return rate[1] if maker else rate[2]


@dataclass(frozen=True)
class CostModel:
    """Coûts appliqués à chaque exécution simulée.

    - fee: frais en fraction du notionnel (None => grille Kraken selon volume 30 j)
    - half_spread: demi-spread payé en franchissant le carnet (fraction du mid)
    - slippage: glissement additionnel défavorable (fraction)
    - maker: True seulement si l'on modélise des ordres limites passifs, ce qui
      exige une simulation de file d'attente : par défaut, tout est taker.
    """

    fee: Decimal | None = None
    half_spread: Decimal = D("0.0001")
    slippage: Decimal = D("0.0005")
    maker: bool = False
    usd_per_quote: Decimal = D("1.05")  # conversion EUR->USD pour le palier, à mettre à jour

    def fee_rate(self, volume_30d_quote: Decimal) -> Decimal:
        if self.fee is not None:
            return self.fee
        return kraken_spot_fee(volume_30d_quote * self.usd_per_quote, self.maker)

    def fill_price(self, ref_price: Decimal, side: str) -> Decimal:
        adj = self.half_spread + self.slippage
        if side == "buy":
            return ref_price * (D(1) + adj)
        if side == "sell":
            return ref_price * (D(1) - adj)
        raise ValueError(side)
