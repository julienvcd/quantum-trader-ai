"""Courtier simulé multi-paires (spot, sans levier), en Decimal.

Un seul compte EUR, une position par paire. Toute exécution porte un
identifiant : une exécution reçue deux fois n'est appliquée qu'une fois.
Aucun solde ne peut devenir négatif.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from ..backtest.broker import AccountingError

D = Decimal
ZERO = D(0)


@dataclass
class PFill:
    ts: str
    fill_id: str
    pair: str
    side: str
    qty: Decimal
    price: Decimal
    fee: Decimal
    fee_rate: Decimal
    liquidity: str  # "maker" ou "taker"

    @property
    def notional(self) -> Decimal:
        return self.qty * self.price

    def to_dict(self) -> dict:
        return {"ts": self.ts, "fill_id": self.fill_id, "pair": self.pair, "side": self.side, "qty": str(self.qty),
                "price": str(self.price), "fee": str(self.fee), "fee_rate": str(self.fee_rate), "liquidity": self.liquidity}

    @classmethod
    def from_dict(cls, d: dict) -> "PFill":
        return cls(d["ts"], d["fill_id"], d["pair"], d["side"], D(d["qty"]), D(d["price"]), D(d["fee"]), D(d["fee_rate"]),
                   d["liquidity"])


@dataclass
class PortfolioBroker:
    cash: Decimal
    positions: dict[str, Decimal] = field(default_factory=dict)
    initial_cash: Decimal | None = None
    fees_paid: Decimal = ZERO
    fills: list[PFill] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.cash = D(self.cash)
        if self.initial_cash is None:
            self.initial_cash = self.cash

    def equity(self, prices: dict[str, Decimal]) -> Decimal:
        return self.cash + sum((q * prices[p] for p, q in self.positions.items() if q), ZERO)

    def weights(self, prices: dict[str, Decimal]) -> dict[str, Decimal]:
        eq = self.equity(prices)
        return {p: (q * prices[p] / eq if eq > 0 else ZERO) for p, q in self.positions.items()}

    def execute(self, fill_id: str, pair: str, side: str, qty: Decimal, price: Decimal, fee_rate: Decimal, ts: str,
                liquidity: str) -> PFill | None:
        if fill_id in {f.fill_id for f in self.fills}:
            return None  # déjà appliqué (idempotence)
        qty, price, fee_rate = D(qty), D(price), D(fee_rate)
        if qty <= 0 or price <= 0:
            raise ValueError("quantité ou prix invalide")
        notional = qty * price
        fee = notional * fee_rate
        pos = self.positions.get(pair, ZERO)
        if side == "buy":
            if notional + fee > self.cash:
                raise AccountingError(f"cash insuffisant pour {fill_id}: {notional + fee} > {self.cash}")
            self.cash -= notional + fee
            self.positions[pair] = pos + qty
        elif side == "sell":
            if qty > pos:
                raise AccountingError(f"vente supérieure à la position pour {fill_id}")
            self.cash += notional - fee
            self.positions[pair] = pos - qty
        else:
            raise ValueError(side)
        self.fees_paid += fee
        f = PFill(ts, fill_id, pair, side, qty, price, fee, fee_rate, liquidity)
        self.fills.append(f)
        return f

    def check_conservation(self) -> None:
        cash, pos = self.initial_cash, {}
        for f in self.fills:
            sgn = 1 if f.side == "buy" else -1
            cash -= sgn * f.notional + f.fee
            pos[f.pair] = pos.get(f.pair, ZERO) + sgn * f.qty
        if cash != self.cash or any(pos.get(p, ZERO) != q for p, q in self.positions.items()):
            raise AccountingError(f"divergence comptable: cash {cash} vs {self.cash}")
