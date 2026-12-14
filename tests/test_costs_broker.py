from decimal import Decimal as D

import pandas as pd
import pytest

from qtai.backtest.broker import AccountingError, SimBroker
from qtai.backtest.costs import CostModel, kraken_spot_fee

T = pd.Timestamp("2026-01-01", tz="UTC")


def test_kraken_tiers():
    assert kraken_spot_fee(D(0), maker=False) == D("0.0080")
    assert kraken_spot_fee(D(0), maker=True) == D("0.0040")
    assert kraken_spot_fee(D(2500), maker=False) == D("0.0060")
    assert kraken_spot_fee(D(9999), maker=False) == D("0.0060")
    assert kraken_spot_fee(D(10_000_000), maker=True) == D(0)


def test_fill_price_adverse():
    c = CostModel(fee=D(0), half_spread=D("0.001"), slippage=D("0.001"))
    assert c.fill_price(D(100), "buy") == D("100.200")
    assert c.fill_price(D(100), "sell") == D("99.800")


def test_buy_sell_roundtrip_costs():
    c = CostModel(fee=D("0.008"), half_spread=D(0), slippage=D(0))
    b = SimBroker(cash=D(1000), costs=c)
    b.rebalance("d1", 1.0, D(100), T)
    assert b.cash >= 0 and b.position > 0
    b.rebalance("d2", 0.0, D(100), T)
    assert b.position == 0
    # aller-retour taker palier 1 : ~1,6 % de perte à prix constant
    assert D("983") < b.cash < D("985")
    b.check_conservation()


def test_duplicate_decision_executed_once():
    b = SimBroker(cash=D(1000), costs=CostModel(fee=D(0)))
    assert b.rebalance("same", 1.0, D(100), T) is not None
    pos = b.position
    assert b.rebalance("same", 0.0, D(100), T) is None
    assert b.position == pos


def test_no_leverage_no_short():
    b = SimBroker(cash=D(1000))
    with pytest.raises(ValueError):
        b.rebalance("x", 1.5, D(100), T)
    with pytest.raises(ValueError):
        b.rebalance("y", -0.5, D(100), T)


def test_min_cost_and_min_rebalance():
    b = SimBroker(cash=D(1000), costs=CostModel(fee=D(0)))
    assert b.rebalance("a", 0.01, D(100), T) is None  # sous le seuil de rééquilibrage
    b2 = SimBroker(cash=D("0.4"), costs=CostModel(fee=D(0)))
    assert b2.rebalance("a", 1.0, D(100), T) is None  # sous costmin


def test_conservation_detects_tampering():
    b = SimBroker(cash=D(1000), costs=CostModel(fee=D("0.001")))
    b.rebalance("a", 1.0, D(100), T)
    b.cash += D("0.01")
    with pytest.raises(AccountingError):
        b.check_conservation()


def test_volume_tier_progression():
    c = CostModel(half_spread=D(0), slippage=D(0), usd_per_quote=D(1))
    b = SimBroker(cash=D(1000), costs=c)
    f1 = b.rebalance("a", 1.0, D(100), T)
    assert f1.fee_rate == D("0.008")
    for i in range(3):
        b.rebalance(f"s{i}", 0.0, D(100), T + pd.Timedelta(hours=2 * i + 1))
        b.rebalance(f"b{i}", 1.0, D(100), T + pd.Timedelta(hours=2 * i + 2))
    assert b.fills[-1].fee_rate == D("0.006")  # > 2 500 $ sur 30 j
    late = b.rebalance("late", 0.0, D(100), T + pd.Timedelta(days=40))
    assert late.fee_rate == D("0.008")  # fenêtre 30 j expirée
