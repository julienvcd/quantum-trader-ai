"""Courtier simulé, partagé par le backtest et le paper trading.

Comptabilité en Decimal. Spot uniquement, sans levier ni vente à découvert :
la position ne peut jamais être négative et le cash ne peut jamais l'être.
Chaque décision porte un identifiant : une décision reçue deux fois n'est
exécutée qu'une fois.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal

import pandas as pd

from .costs import CostModel

D = Decimal
ZERO = D(0)


class AccountingError(RuntimeError):
    pass


@dataclass
class Fill:
    ts: pd.Timestamp
    decision_id: str
    side: str
    qty: Decimal
    ref_price: Decimal
    price: Decimal
    fee: Decimal
    fee_rate: Decimal

    @property
    def notional(self) -> Decimal:
        return self.qty * self.price

    @property
    def slippage_cost(self) -> Decimal:
        return abs(self.price - self.ref_price) * self.qty


@dataclass
class SimBroker:
    cash: Decimal
    costs: CostModel = field(default_factory=CostModel)
    qty_decimals: int = 8
    min_cost: Decimal = D("0.5")  # costmin Kraken typique en EUR ; à lire via AssetPairs
    min_qty: Decimal = ZERO  # ordermin Kraken (en base) ; en dessous, l'ordre serait rejeté
    min_rebalance: Decimal = D("0.05")  # n'ajuste pas l'exposition pour moins de 5 points
    position: Decimal = ZERO
    fills: list[Fill] = field(default_factory=list)
    _seen: set[str] = field(default_factory=set)
    _vol_window: deque = field(default_factory=deque)
    initial_cash: Decimal | None = None
    fees_paid: Decimal = ZERO

    def __post_init__(self) -> None:
        self.cash = D(self.cash)
        if self.initial_cash is None:
            self.initial_cash = self.cash

    def equity(self, mark: Decimal) -> Decimal:
        return self.cash + self.position * mark

    def volume_30d(self, now: pd.Timestamp) -> Decimal:
        cutoff = now - pd.Timedelta(days=30)
        while self._vol_window and self._vol_window[0][0] < cutoff:
            self._vol_window.popleft()
        return sum((v for _, v in self._vol_window), ZERO)

    def rebalance(self, decision_id: str, target_frac: float, ref_price: Decimal, ts: pd.Timestamp) -> Fill | None:
        if decision_id in self._seen:
            return None  # décision déjà traitée (idempotence)
        self._seen.add(decision_id)
        if not 0.0 <= target_frac <= 1.0:
            raise ValueError(f"exposition cible hors [0,1] (spot sans levier): {target_frac}")
        ref_price = D(ref_price)
        if ref_price <= 0:
            raise ValueError("prix de référence invalide")
        eq = self.equity(ref_price)
        current = (self.position * ref_price / eq) if eq > 0 else ZERO
        target = D(str(target_frac))
        if abs(target - current) < self.min_rebalance and not (target == 0 and self.position > 0):
            return None
        fee_rate = self.costs.fee_rate(self.volume_30d(ts))
        q = D(1).scaleb(-self.qty_decimals)
        if target > current:
            price = self.costs.fill_price(ref_price, "buy")
            budget = eq * target - self.position * ref_price
            budget = min(budget, self.cash)
            qty = (budget / (price * (1 + fee_rate))).quantize(q, rounding=ROUND_DOWN)
            side = "buy"
        else:
            price = self.costs.fill_price(ref_price, "sell")
            if target == 0:
                qty = self.position
            else:
                qty = ((self.position * ref_price - eq * target) / ref_price).quantize(q, rounding=ROUND_DOWN)
            qty = min(qty, self.position)
            side = "sell"
        if qty <= 0 or qty * price < self.min_cost or qty < self.min_qty:
            return None  # Kraken rejetterait l'ordre ; un reliquat (« dust ») peut subsister
        notional = qty * price
        fee = notional * fee_rate
        if side == "buy":
            self.cash -= notional + fee
            self.position += qty
        else:
            self.cash += notional - fee
            self.position -= qty
        if self.cash < 0 or self.position < 0:
            raise AccountingError(f"solde négatif: cash={self.cash} position={self.position}")
        self.fees_paid += fee
        self._vol_window.append((ts, notional))
        fill = Fill(ts, decision_id, side, qty, ref_price, price, fee, fee_rate)
        self.fills.append(fill)
        return fill

    def check_conservation(self) -> None:
        """Vérifie que cash + coûts reconstruit le capital initial (aux flux près)."""
        cash = self.initial_cash
        pos = ZERO
        for f in self.fills:
            if f.side == "buy":
                cash -= f.notional + f.fee
                pos += f.qty
            else:
                cash += f.notional - f.fee
                pos -= f.qty
        if cash != self.cash or pos != self.position:
            raise AccountingError(f"divergence comptable: cash {cash} vs {self.cash}, pos {pos} vs {self.position}")
