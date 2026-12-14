"""Stratégie « exposition protégée » et règle de rééquilibrage, communes au
backtest et au paper trading.

Interface : `target(histories)` reçoit {paire: bougies journalières CLÔTURÉES}
et renvoie {paire: poids cible en fraction du capital total}, somme <= 1.
Le reste est en cash (EUR).

Règle par paire : filtre SMA(n) avec bande d'hystérésis (identique à
`strategies.baselines.SMATrend`). Signal positif -> la paire reçoit sa poche ;
signal négatif -> sa poche reste en cash. Les poches ne sont PAS redistribuées
aux autres paires : c'est le mécanisme de protection.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal

import numpy as np
import pandas as pd

D = Decimal
WEIGHTINGS = ("equal", "inv_vol")


@dataclass
class ProtectedExposure:
    weighting: str = "equal"
    n: int = 50
    band: float = 0.02
    vol_window: int = 60
    max_stale_days: int = 2  # une paire dont la dernière bougie a plus de 2 jours de retard est ignorée
    name: str = field(default="")
    signals: dict[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.weighting not in WEIGHTINGS:
            raise ValueError(f"pondération inconnue: {self.weighting}")
        if not self.name:
            self.name = f"protege_{self.weighting}_sma{self.n}_b{self.band:g}"

    @property
    def lookback(self) -> int:
        return max(self.n, self.vol_window + 1)

    def _update_signal(self, pair: str, closes: pd.Series) -> float:
        sma = closes.iloc[-self.n:].mean()
        c = closes.iloc[-1]
        s = self.signals.get(pair, 0.0)
        if c > sma * (1 + self.band):
            s = 1.0
        elif c < sma * (1 - self.band):
            s = 0.0
        self.signals[pair] = s
        return s

    def target(self, histories: dict[str, pd.DataFrame]) -> dict[str, float]:
        """Poids cibles des paires à jour. Une paire en retard (trou de données)
        est ABSENTE du résultat : on ne la touche pas, mais elle garde sa part
        dans la normalisation pour ne pas faire tourner les autres poches."""
        latest = max((h["open_time"].iloc[-1] for h in histories.values() if len(h)), default=None)
        eligible: dict[str, pd.Series] = {}
        stale: set[str] = set()
        for pair, h in histories.items():
            if len(h) < self.lookback or latest is None:
                continue
            eligible[pair] = h["close"].astype(float).reset_index(drop=True)
            if (latest - h["open_time"].iloc[-1]) > pd.Timedelta(days=self.max_stale_days):
                stale.add(pair)  # on ne décide pas sur un prix périmé
        out = {p: 0.0 for p in histories if p not in eligible}
        if not eligible:
            return out
        if self.weighting == "equal":
            raw = {p: 1.0 for p in eligible}
        else:
            raw = {}
            for p, c in eligible.items():
                vol = float(np.log(c.iloc[-self.vol_window - 1:]).diff().dropna().std(ddof=1))
                raw[p] = 1.0 / vol if vol > 0 else 0.0
        tot = sum(raw.values())
        for p, c in eligible.items():
            if p in stale:
                continue
            s = self._update_signal(p, c)
            out[p] = (raw[p] / tot if tot > 0 else 0.0) * s
        return out

    def warm_up(self, histories: dict[str, pd.DataFrame], days: int = 365) -> None:
        """Rejoue le filtre sur l'historique pour retrouver l'état d'hystérésis
        courant (sinon, au démarrage, un prix dans la bande donnerait 0 à tort)."""
        self.signals = {}
        for pair, h in histories.items():
            c = h["close"].astype(float).reset_index(drop=True)
            for i in range(max(self.n, len(c) - days), len(c) + 1):
                if i >= self.n:
                    self._update_signal(pair, c.iloc[:i])


@dataclass(frozen=True)
class PlannedOrder:
    pair: str
    side: str
    qty: Decimal


def plan_orders(targets: dict[str, float], positions: dict[str, Decimal], prices: dict[str, Decimal], cash: Decimal,
                fee_rate: Decimal, rebalance_band: Decimal, instruments: dict, side: str | None = None) -> list[PlannedOrder]:
    """Ordres nécessaires pour approcher les poids cibles, ventes d'abord.

    On ne touche une paire que si : sortie complète (cible 0, position > 0),
    entrée (cible > 0, position nulle) ou écart >= `rebalance_band` (fraction
    du capital). Les minimums Kraken (ordermin, costmin) et la précision sont
    respectés : un ordre trop petit n'est pas émis. Les achats sont plafonnés
    au cash disponible (après les ventes prévues dans le même plan).
    """
    equity = cash + sum((positions.get(p, D(0)) * prices[p] for p in prices), D(0))
    if equity <= 0:
        return []
    sells, buys = [], []
    for pair, w in targets.items():
        if pair not in prices:
            continue
        px = prices[pair]
        pos = positions.get(pair, D(0))
        cur = pos * px / equity
        tgt = D(str(w))
        inst = instruments[pair]
        q = D(1).scaleb(-inst.qty_decimals)
        exit_all = tgt == 0 and pos > 0
        enter = tgt > 0 and pos * px < inst.cost_min
        if not (exit_all or enter or abs(tgt - cur) >= rebalance_band):
            continue
        if tgt < cur:
            qty = pos if exit_all else ((cur - tgt) * equity / px).quantize(q, rounding=ROUND_DOWN)
            qty = min(qty, pos)
            if qty > 0 and qty >= inst.qty_min and qty * px >= inst.cost_min:
                sells.append(PlannedOrder(pair, "sell", qty))
        elif tgt > cur:
            buys.append((pair, (tgt - cur) * equity, px, inst, q))
    avail = cash + sum((o.qty * prices[o.pair] * (1 - fee_rate) for o in sells), D(0))
    out = list(sells)
    for pair, value, px, inst, q in buys:
        value = min(value, avail)
        qty = (value / (px * (1 + fee_rate))).quantize(q, rounding=ROUND_DOWN)
        if qty > 0 and qty >= inst.qty_min and qty * px >= inst.cost_min:
            out.append(PlannedOrder(pair, "buy", qty))
            avail -= qty * px * (1 + fee_rate)
    if side is not None:
        out = [o for o in out if o.side == side]
    return out
