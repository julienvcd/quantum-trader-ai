from decimal import Decimal as D

import pandas as pd
import pytest

from conftest import make_bars
from qtai.config import LiveTradingForbidden, assert_simulation
from qtai.paper.loop import AlreadyRunning, PaperTrader
from qtai.strategies.baselines import BuyAndHold, SMATrend


class FakeREST:
    def __init__(self, bars):
        self.all = bars
        self.n = 60
        self.bid, self.ask = D("100"), D("100.1")
    def ohlc(self, pair, interval):
        return self.all.iloc[: self.n].reset_index(drop=True), 0
    def ticker(self, pair):
        import time
        return {"bid": self.bid, "ask": self.ask, "last": self.bid, "received_time": time.time()}


def test_live_mode_forbidden(monkeypatch):
    monkeypatch.setenv("QTAI_MODE", "live")
    with pytest.raises(LiveTradingForbidden):
        assert_simulation()
    with pytest.raises(LiveTradingForbidden):
        PaperTrader(FakeREST(make_bars(10)), "XBTEUR", 60, BuyAndHold(), "/tmp/x")


def test_invalid_mode(monkeypatch):
    monkeypatch.setenv("QTAI_MODE", "yolo")
    with pytest.raises(ValueError):
        assert_simulation()


def test_paper_buys_at_ask_and_is_idempotent_across_restart(tmp_path):
    rest = FakeREST(make_bars(100, freq="1h"))
    pt = PaperTrader(rest, "XBTEUR", 60, BuyAndHold(), tmp_path)
    rec = pt.step()
    assert rec["fill"]["side"] == "buy"
    assert D(rec["fill"]["price"]) > rest.ask  # ask + slippage
    assert pt.step() is None  # pas de nouvelle bougie : rien
    # redémarrage : l'état est rechargé, aucune double exécution
    pt2 = PaperTrader(rest, "XBTEUR", 60, BuyAndHold(), tmp_path)
    assert pt2.broker.position == pt.broker.position
    assert pt2.step() is None
    rest.n += 1
    rec2 = pt2.step()
    assert rec2 is not None and rec2["fill"] is None  # déjà investi : pas d'ordre
    assert len(open(pt.journal_path).readlines()) == 2


def test_paper_skips_crossed_quote(tmp_path):
    rest = FakeREST(make_bars(100, freq="1h"))
    rest.bid, rest.ask = D("101"), D("100")
    rec = PaperTrader(rest, "XBTEUR", 60, BuyAndHold(), tmp_path).step()
    assert "skipped" in rec


def test_single_instance_lock(tmp_path):
    rest = FakeREST(make_bars(100, freq="1h"))
    a = PaperTrader(rest, "XBTEUR", 60, BuyAndHold(), tmp_path)
    a.acquire_lock()
    b = PaperTrader(rest, "XBTEUR", 60, SMATrend(20), tmp_path)
    with pytest.raises(AlreadyRunning):
        b.acquire_lock()


def test_no_private_endpoint_or_order_code_in_source():
    """Le socle ne doit contenir aucun appel aux endpoints privés (ordres, retraits)."""
    import pathlib
    src = pathlib.Path(__file__).parents[1] / "src" / "qtai"
    text = "".join(p.read_text() for p in src.rglob("*.py"))
    for forbidden in ("/0/private", "AddOrder", "Withdraw", "API-Sign"):
        assert forbidden not in text
