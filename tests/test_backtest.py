from decimal import Decimal as D

import numpy as np
import pandas as pd

from conftest import make_bars
from qtai.backtest.costs import CostModel
from qtai.backtest.engine import run_backtest
from qtai.backtest.metrics import block_bootstrap_sharpe_diff, deflated_sharpe_ratio, max_drawdown, summarize
from qtai.backtest.walkforward import split_holdout, walk_forward
from qtai.strategies.baselines import BuyAndHold, Cash, SMATrend, TSMomentum

FREE = CostModel(fee=D(0), half_spread=D(0), slippage=D(0))


def test_buy_and_hold_frictionless_matches_price(bars):
    res = run_backtest(bars, BuyAndHold(), costs=FREE)
    # achat à l'ouverture de la bougie 1, valorisation à la dernière clôture
    expected = 1000 * bars["close"].iloc[-1] / bars["open"].iloc[1]
    assert abs(res.equity.iloc[-1] - expected) / expected < 1e-6


def test_costs_reduce_buy_and_hold_by_entry_fee(bars):
    free = run_backtest(bars, BuyAndHold(), costs=FREE).equity.iloc[-1]
    paid = run_backtest(bars, BuyAndHold(), costs=CostModel(fee=D("0.008"), half_spread=D(0), slippage=D(0))).equity.iloc[-1]
    assert abs(paid / free - 1 / 1.008) < 1e-4


def test_cash_stays_flat(bars):
    res = run_backtest(bars, Cash())
    assert res.equity.iloc[-1] == 1000 and not res.fills


def test_no_lookahead_future_changes_do_not_alter_past(bars):
    """Modifier les données après la bougie k ne doit changer aucune décision avant k."""
    k = 300
    a = run_backtest(bars, SMATrend(20), costs=FREE)
    altered = bars.copy()
    altered.loc[k:, ["open", "high", "low", "close"]] *= 3.0
    b = run_backtest(altered, SMATrend(20), costs=FREE)
    fa = [(f.decision_id, f.qty) for f in a.fills if f.ts <= bars["open_time"].iloc[k]]
    fb = [(f.decision_id, f.qty) for f in b.fills if f.ts <= bars["open_time"].iloc[k]]
    assert fa == fb
    assert np.allclose(a.equity.iloc[:k].to_numpy(), b.equity.iloc[:k].to_numpy())


def test_execution_uses_next_open_not_same_close(bars):
    res = run_backtest(bars, BuyAndHold(), costs=FREE)
    f = res.fills[0]
    assert f.ts == bars["open_time"].iloc[1]
    assert float(f.price) == bars["open"].iloc[1]


def test_strategy_never_sees_future():
    class Spy:
        name, lookback = "spy", 5
        seen = []
        def target(self, h):
            self.seen.append(h["open_time"].iloc[-1])
            return 0.0
    bars = make_bars(50)
    s = Spy()
    run_backtest(bars, s)
    # la décision exécutée à l'ouverture i+1 ne voit que jusqu'à la bougie i
    assert s.seen == list(bars["open_time"].iloc[:-1])


def test_trend_pays_more_fees_than_bh(bars):
    c = CostModel()
    bh = summarize(run_backtest(bars, BuyAndHold(), costs=c))
    tr = summarize(run_backtest(bars, SMATrend(10), costs=c))
    assert tr["nb_ordres"] > bh["nb_ordres"] and tr["frais_payes"] > bh["frais_payes"]


def test_metrics_basic():
    eq = pd.Series([100, 120, 90, 130], index=pd.date_range("2024", periods=4, tz="UTC"))
    assert abs(max_drawdown(eq) - (-0.25)) < 1e-12


def test_noise_has_no_edge_after_walk_forward():
    """Sur une marche aléatoire sans dérive, le walk-forward ne doit pas trouver d'edge significatif."""
    bars = make_bars(800, seed=3, drift=0.0)
    research, hold = split_holdout(bars, 0.2)
    assert len(hold) == 160 and research["open_time"].iloc[-1] < hold["open_time"].iloc[0]
    wf = walk_forward(research, lambda p: SMATrend(p), [10, 20, 50], n_folds=3)
    assert wf.oos_returns.index.is_monotonic_increasing
    assert len(wf.chosen) == 3
    dsr = deflated_sharpe_ratio(wf.oos_returns, n_trials=3, trials_sr_var=0.0001)
    assert dsr < 0.95


def test_bootstrap_identical_series_zero_diff(bars):
    r = run_backtest(bars, BuyAndHold()).returns
    out = block_bootstrap_sharpe_diff(r, r, 365)
    assert out["diff"] == 0 and out["ic90"] == (0.0, 0.0)


def test_tsmom_lookback():
    s = TSMomentum(3)
    h = pd.DataFrame({"close": [1, 2, 3, 4]})
    assert s.target(h) == 1.0
    assert s.target(pd.DataFrame({"close": [4, 3, 2, 1]})) == 0.0
