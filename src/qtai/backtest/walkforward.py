"""Validation walk-forward et réserve finale (holdout).

- Les données sont coupées chronologiquement : [recherche | holdout final].
- Le holdout n'est évalué que si `use_holdout=True` (à faire UNE fois).
- Sur la partie recherche : plis successifs [train | test]. Le paramètre
  est choisi sur le train (Sharpe net), puis appliqué tel quel au test.
- Les rendements hors échantillon des plis sont chaînés pour l'évaluation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Callable

import numpy as np
import pandas as pd

from .costs import CostModel
from .engine import run_backtest
from .metrics import periods_per_year, sharpe


@dataclass
class WFResult:
    oos_returns: pd.Series
    chosen: list[dict] = field(default_factory=list)
    trial_sharpes: list[float] = field(default_factory=list)

    def equity(self, initial: float = 1000.0) -> pd.Series:
        return initial * (1 + self.oos_returns).cumprod()


def split_holdout(bars: pd.DataFrame, holdout_frac: float = 0.2) -> tuple[pd.DataFrame, pd.DataFrame]:
    cut = int(len(bars) * (1 - holdout_frac))
    return bars.iloc[:cut].reset_index(drop=True), bars.iloc[cut:].reset_index(drop=True)


def walk_forward(
    bars: pd.DataFrame,
    factory: Callable[[object], object],
    grid: list,
    n_folds: int = 4,
    train_frac: float = 0.5,
    costs: CostModel | None = None,
    embargo: int = 0,
) -> WFResult:
    """Fenêtre d'entraînement expansive ; test = blocs successifs de la partie restante."""
    n = len(bars)
    start_test = int(n * train_frac)
    edges = np.linspace(start_test, n, n_folds + 1).astype(int)
    out, chosen, trials = [], [], []
    for k in range(n_folds):
        t0, t1 = edges[k], edges[k + 1]
        train = bars.iloc[: max(t0 - embargo, 2)]
        best, best_s = None, -np.inf
        for p in grid:
            res = run_backtest(train, factory(p), costs=costs)
            s = sharpe(res.returns, periods_per_year(res.equity.index))
            trials.append(s)
            if s > best_s:
                best, best_s = p, s
        strat = factory(best)
        lb = int(getattr(strat, "lookback", 1)) + 1
        w0 = max(0, t0 - lb)
        window = bars.iloc[w0:t1]
        res = run_backtest(window, strat, costs=costs, warmup=t0 - w0)
        out.append(res.returns.iloc[1:])  # retire le point de départ
        chosen.append({"pli": k, "param": best, "sharpe_train": round(float(best_s), 3),
                       "test_debut": bars["open_time"].iloc[t0].isoformat(), "test_fin": bars["open_time"].iloc[t1 - 1].isoformat()})
    oos = pd.concat(out)
    oos = oos[~oos.index.duplicated()]
    return WFResult(oos, chosen, trials)
