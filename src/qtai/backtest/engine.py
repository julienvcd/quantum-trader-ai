"""Moteur de backtest sur bougies (NE simule PAS le tick par tick).

Chronologie, sans look-ahead :
  1. à la clôture de la bougie i, la stratégie voit les bougies [0..i] ;
  2. l'ordre est exécuté à l'OUVERTURE de la bougie i+1, au prix
     ouverture ± (demi-spread + slippage), plus les frais taker ;
  3. le portefeuille est valorisé à la clôture de chaque bougie.
La dernière décision (bougie finale) n'est jamais exécutée.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import pandas as pd

from ..strategies.base import Strategy
from .broker import SimBroker
from .costs import CostModel


@dataclass
class BacktestResult:
    strategy: str
    equity: pd.Series  # valeur du portefeuille à chaque clôture, en devise de cotation
    exposure: pd.Series
    fills: list
    fees_paid: float
    slippage_paid: float
    initial_cash: float

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().fillna(0.0)


def run_backtest(
    bars: pd.DataFrame,
    strategy: Strategy,
    initial_cash: Decimal = Decimal("1000"),
    costs: CostModel | None = None,
    warmup: int = 0,
    broker_kwargs: dict | None = None,
) -> BacktestResult:
    """`warmup` : nombre de bougies initiales servant uniquement d'historique
    (ex. pour qu'une SMA soit calculable dès le début de la fenêtre de test)."""
    if hasattr(strategy, "reset"):
        strategy.reset()
    bars = bars.reset_index(drop=True)
    broker = SimBroker(cash=initial_cash, costs=costs or CostModel(), **(broker_kwargs or {}))
    lookback = max(int(getattr(strategy, "lookback", 1)), 1)
    equity, expo, times = [], [], []
    if len(bars) > warmup:
        # point de départ : capital initial, à l'ouverture de la 1re bougie évaluée
        equity.append(float(initial_cash))
        expo.append(0.0)
        times.append(bars["open_time"].iloc[warmup])
    opens = bars["open"].to_numpy()
    closes = bars["close"].to_numpy()
    otimes = bars["open_time"]
    ctimes = bars["close_time"] if "close_time" in bars else bars["open_time"]
    for i in range(len(bars)):
        if i >= warmup:
            mark = Decimal(str(closes[i]))
            eq = broker.equity(mark)
            equity.append(float(eq))
            expo.append(float(broker.position * mark / eq) if eq > 0 else 0.0)
            times.append(ctimes.iloc[i])
        if i + 1 >= len(bars) or i + 1 < warmup:
            continue
        hist = bars.iloc[max(0, i + 1 - lookback - 1): i + 1]
        tgt = float(strategy.target(hist))
        if i + 1 >= warmup:
            ref = Decimal(str(opens[i + 1]))
            broker.rebalance(f"{strategy.name}:{otimes.iloc[i + 1].isoformat()}", tgt, ref, otimes.iloc[i + 1])
    broker.check_conservation()
    eq = pd.Series(equity, index=pd.DatetimeIndex(times), name=strategy.name)
    return BacktestResult(
        strategy=strategy.name,
        equity=eq,
        exposure=pd.Series(expo, index=eq.index),
        fills=broker.fills,
        fees_paid=float(broker.fees_paid),
        slippage_paid=float(sum((f.slippage_cost for f in broker.fills), Decimal(0))),
        initial_cash=float(initial_cash),
    )
