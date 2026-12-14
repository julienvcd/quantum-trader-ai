import asyncio
import json
from decimal import Decimal as D

import pandas as pd

from qtai.backtest.broker import SimBroker
from qtai.backtest.costs import CostModel
from qtai.data.calibration import calibrate, market_impact_bps, sample_book
from qtai.exchange.instruments import find_rest_pair, from_ws_instrument
from qtai.exchange.kraken_ws import KrakenPublicWS
from qtai.exchange.orderbook import OrderBook
from test_kraken import FakeWS

T = pd.Timestamp("2026-01-01", tz="UTC")


def test_rest_asset_pair_parsing():
    ap = {"XXBTZEUR": {"altname": "XBTEUR", "wsname": "XBT/EUR", "pair_decimals": 1, "lot_decimals": 8,
                       "ordermin": "0.00005", "costmin": "0.5", "status": "online"}}
    i = find_rest_pair(ap, "XBTEUR")
    assert (i.price_decimals, i.qty_decimals, i.qty_min, i.cost_min, i.tradable) == (1, 8, D("0.00005"), D("0.5"), True)


def test_broker_respects_ordermin():
    b = SimBroker(cash=D(1000), costs=CostModel(fee=D(0)), min_qty=D(20))
    assert b.rebalance("a", 1.0, D(100), T) is None  # 10 unités < ordermin 20


def _book():
    b = OrderBook("BTC/EUR", 1, 8)
    b.asks = {D("100.0"): D("5"), D("101.0"): D("5")}
    b.bids = {D("99.0"): D("5"), D("98.0"): D("5")}
    return b


def test_market_impact():
    b = _book()  # mid 99.5
    # 100 € : entièrement au meilleur ask 100 -> (100-99.5)/99.5
    assert abs(market_impact_bps(b, D(100), "buy") - 0.5 / 99.5 * 1e4) < 1e-6
    # 1000 € : 500 à 100, 500 à 101 -> prix moyen > 100
    assert market_impact_bps(b, D(1000), "buy") > market_impact_bps(b, D(100), "buy")
    assert market_impact_bps(b, D(10_000), "buy") is None  # profondeur insuffisante : pas d'extrapolation
    assert market_impact_bps(b, D(100), "sell") > 0


def test_calibrate():
    rows = [sample_book(_book(), T + pd.Timedelta(seconds=i)) for i in range(10)]
    out = calibrate(pd.DataFrame(rows))
    r = out.iloc[0]
    assert r["echantillons"] == 10
    assert abs(r["demi_spread_median_bps"] - 0.5 / 99.5 * 1e4) < 1e-2
    assert r["reco_slippage"] >= 0


def test_ws_book_waits_for_instrument_precisions(monkeypatch):
    inst = json.dumps({"channel": "instrument", "type": "snapshot", "data": {"assets": [], "pairs": [
        {"symbol": "BTC/EUR", "price_precision": 1, "qty_precision": 8, "qty_min": 0.00005, "cost_min": 0.5, "status": "online"}]}})
    tmp = OrderBook("BTC/EUR", 1, 8)
    asks = [{"price": 101.5, "qty": 0.5}]
    bids = [{"price": 101.0, "qty": 0.25}]
    tmp.asks = {D("101.5"): D("0.5")}
    tmp.bids = {D("101.0"): D("0.25")}
    snap = json.dumps({"channel": "book", "type": "snapshot", "data": [{"symbol": "BTC/EUR", "asks": asks, "bids": bids, "checksum": tmp.checksum()}]})
    conn = FakeWS([inst, snap])
    ws = KrakenPublicWS(["BTC/EUR"], channels=("book",), connect=lambda url: conn)
    async def go():
        return [e async for e in ws.stream(max_events=1)]
    evts = asyncio.run(go())
    assert evts[0].channel == "book"
    assert [m["params"]["channel"] for m in conn.sent] == ["instrument", "book"]
    assert ws.books["BTC/EUR"].best_ask() == D("101.5")
    assert ws.instruments["BTC/EUR"].cost_min == D("0.5")


def test_from_ws_instrument():
    i = from_ws_instrument({"symbol": "ETH/EUR", "price_precision": 2, "qty_precision": 8, "status": "maintenance"})
    assert not i.tradable and i.price_decimals == 2
