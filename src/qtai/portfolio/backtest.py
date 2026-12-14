"""Backtest journalier du portefeuille, même stratégie et même règle de
rééquilibrage que le paper trading.

Décision à la clôture du jour J (bougies clôturées uniquement), exécution à
l'ouverture de J+1. Deux hypothèses d'exécution, pour encadrer la réalité :
  - "taker" (prudente) : frais taker + demi-spread + slippage à chaque ordre ;
  - "maker" (optimiste) : frais maker, au prix d'ouverture, en supposant que
    l'ordre limite est toujours exécuté, ce qui n'est pas garanti.
Le paper trading, lui, simule l'ordre limite puis bascule en taker s'il n'est
pas exécuté à temps.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal

import pandas as pd

from ..backtest.costs import CostModel
from .broker import PortfolioBroker
from .strategy import plan_orders

D = Decimal


@dataclass
class PortfolioResult:
    name: str
    equity: pd.Series
    exposure: pd.Series
    broker: PortfolioBroker
    weights: pd.DataFrame = field(default_factory=pd.DataFrame)

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().dropna()


@dataclass(frozen=True)
class ExecModel:
    liquidity: str = "taker"  # "taker" ou "maker"
    costs: CostModel = CostModel(fee=D("0.0080"))
    maker_fee: Decimal = D("0.0040")

    def fee(self) -> Decimal:
        return self.maker_fee if self.liquidity == "maker" else self.costs.fee_rate(D(0))

    def price(self, ref: Decimal, side: str) -> Decimal:
        return ref if self.liquidity == "maker" else self.costs.fill_price(ref, side)


class _Hold:
    """Référence buy-and-hold : poids égaux achetés une fois, jamais rééquilibrés."""

    name = "buy_and_hold_equipondere"
    lookback = 1

    def target(self, histories: dict[str, pd.DataFrame]) -> dict[str, float]:
        live = [p for p, h in histories.items() if len(h)]
        return {p: (1.0 / len(live) if p in live else 0.0) for p in histories}


def buy_and_hold() -> _Hold:
    return _Hold()


def run_portfolio_backtest(bars: dict[str, pd.DataFrame], strategy, instruments: dict, initial_cash: Decimal = D("1000"),
                           exec_model: ExecModel = ExecModel(), rebalance_band: Decimal = D("0.10"),
                           start: pd.Timestamp | None = None) -> PortfolioResult:
    is_hold = isinstance(strategy, _Hold)
    band = D("10") if is_hold else rebalance_band  # le buy-and-hold n'est jamais rééquilibré
    frames = {p: b.sort_values("open_time").reset_index(drop=True) for p, b in bars.items()}
    days = sorted(set().union(*[set(b["open_time"]) for b in frames.values()]))
    if start is not None:
        days = [d for d in days if d >= start]
    by_day = {p: b.set_index("open_time") for p, b in frames.items()}
    pos_idx = {p: set(b["open_time"]) for p, b in frames.items()}
    broker = PortfolioBroker(cash=initial_cash)
    last_close: dict[str, Decimal] = {}
    eq, ex, ts, wrows = [], [], [], []
    fee = exec_model.fee()
    lb = int(getattr(strategy, "lookback", 1))
    for k, day in enumerate(days):
        # 1) exécution à l'ouverture du jour `day` des ordres décidés la veille
        if k > 0:
            opens = {p: D(str(by_day[p].at[day, "open"])) for p in frames if day in pos_idx[p]}
            marks = {**last_close, **opens}
            tradable_targets = {p: w for p, w in pending.items() if p in opens}
            orders = plan_orders(tradable_targets, broker.positions, marks, broker.cash, fee, band, instruments)
            for o in orders:
                px = exec_model.price(opens[o.pair], o.side)
                qty = o.qty
                if o.side == "buy":  # le prix d'exécution taker est un peu plus haut que la référence
                    cap = (broker.cash / (px * (1 + fee))).quantize(D(1).scaleb(-instruments[o.pair].qty_decimals), rounding=ROUND_DOWN)
                    qty = min(qty, cap)
                    if qty <= 0 or qty * px < instruments[o.pair].cost_min:
                        continue
                broker.execute(f"{strategy.name}:{day.isoformat()}:{o.pair}", o.pair, o.side, qty, px, fee, day.isoformat(),
                               exec_model.liquidity)
        # 2) marquage à la clôture
        for p in frames:
            if day in pos_idx[p]:
                last_close[p] = D(str(by_day[p].at[day, "close"]))
        e = broker.equity(last_close)
        eq.append(float(e))
        ex.append(float((e - broker.cash) / e) if e > 0 else 0.0)
        ts.append(day + pd.Timedelta(days=1))
        # 3) décision à la clôture, sur bougies clôturées uniquement
        hist = {}
        for p, b in frames.items():
            # dernière bougie clôturée <= day ; un trou reste un trou (la paire devient « en retard »)
            i = int(b["open_time"].searchsorted(day, side="right")) - 1
            hist[p] = b.iloc[max(0, i + 1 - lb - 1): i + 1] if i >= 0 else b.iloc[0:0]
        pending = strategy.target(hist)
        wrows.append({"time": day, **pending})
    broker.check_conservation()
    idx = pd.DatetimeIndex(ts)
    return PortfolioResult(strategy.name, pd.Series(eq, index=idx), pd.Series(ex, index=idx), broker,
                           pd.DataFrame(wrows).set_index("time"))
