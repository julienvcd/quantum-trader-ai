import asyncio
import json
from decimal import Decimal as D

import httpx
import pytest

from qtai.exchange.kraken_rest import KrakenAPIError, KrakenPublicREST
from qtai.exchange.kraken_ws import ConnectionBudget, KrakenPublicWS, decode
from qtai.exchange.orderbook import ChecksumMismatch, OrderBook, _fmt


def rest_with(handler):
    client = httpx.Client(base_url="https://api.kraken.com", transport=httpx.MockTransport(handler))
    return KrakenPublicREST(client=client, min_interval_s=0, sleep=lambda s: None)


OHLC = {"error": [], "result": {"XXBTZEUR": [
    [1700000000, "100.0", "110.0", "95.0", "105.0", "103.0", "2.5", 10],
    [1700086400, "105.0", "106.0", "101.0", "102.0", "103.0", "1.5", 7],
    [1700172800, "102.0", "103.0", "102.0", "102.5", "102.2", "0.1", 1]], "last": 1700086400}}


def test_ohlc_drops_uncommitted_last_bar():
    rest = rest_with(lambda req: httpx.Response(200, json=OHLC))
    df, last = rest.ohlc("XBTEUR", 1440)
    assert len(df) == 2 and last == 1700086400
    assert df["close"].tolist() == [105.0, 102.0]
    assert (df["close_time"] - df["open_time"]).iloc[0].total_seconds() == 86400
    assert str(df["open_time"].dt.tz) == "UTC"


def test_ohlc_rejects_unsupported_interval():
    rest = rest_with(lambda req: httpx.Response(200, json=OHLC))
    with pytest.raises(ValueError):
        rest.ohlc("XBTEUR", 3)


def test_retry_on_rate_limit_then_success():
    calls = {"n": 0}
    def h(req):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(200, json={"error": ["EAPI:Rate limit exceeded"]})
        return httpx.Response(200, json={"error": [], "result": {"unixtime": 1, "rfc1123": "x"}})
    assert rest_with(h).server_time() == 1 and calls["n"] == 3


def test_retry_on_http_503_and_gives_up():
    rest = rest_with(lambda req: httpx.Response(503))
    with pytest.raises(KrakenAPIError):
        rest.system_status()


def test_non_retryable_error_raises():
    rest = rest_with(lambda req: httpx.Response(200, json={"error": ["EQuery:Unknown asset pair"]}))
    with pytest.raises(KrakenAPIError, match="Unknown asset pair"):
        rest.ohlc("FOO", 60)


def test_trades_parsing_and_pagination():
    pages = [
        {"error": [], "result": {"XXBTZEUR": [["100.1", "0.5", 1700000000.123456, "b", "m", "", 11],
                                              ["100.2", "0.1", 1700000001.5, "s", "l", "", 12]], "last": "1700000001500000000"}},
        {"error": [], "result": {"XXBTZEUR": [], "last": "1700000001500000000"}},
    ]
    seen = []
    def h(req):
        seen.append(req.url.params.get("since"))
        return httpx.Response(200, json=pages[min(len(seen) - 1, 1)])
    rest = rest_with(h)
    out = list(rest.iter_trades("XBTEUR", since="0"))
    assert len(out) == 1
    df = out[0]
    assert df["side"].tolist() == ["buy", "sell"] and df["ord_type"].tolist() == ["market", "limit"]
    assert df["trade_id"].tolist() == [11, 12]
    assert seen == ["0", "1700000001500000000"]


def test_ticker():
    rest = rest_with(lambda req: httpx.Response(200, json={"error": [], "result": {"XXBTZEUR": {
        "a": ["101.0", "1", "1.0"], "b": ["100.0", "1", "1.0"], "c": ["100.5", "0.1"]}}}))
    t = rest.ticker("XBTEUR")
    assert t["ask"] == D("101.0") and t["bid"] == D("100.0")


# --- carnet d'ordres ---------------------------------------------------------------

def test_checksum_formatting_doc_example():
    # exemple de la doc Kraken : ask 45285.2 qty 0.00100000 -> "452852" + "100000"
    assert _fmt(D("45285.2"), 1) + _fmt(D("0.001"), 8) == "452852100000"


def _snapshot(book: OrderBook) -> dict:
    asks = [{"price": D("101.0") + i, "qty": D("1.5")} for i in range(10)]
    bids = [{"price": D("100.0") - i, "qty": D("2.0")} for i in range(10)]
    tmp = OrderBook("BTC/EUR", 1, 8)
    tmp.asks = {l["price"]: l["qty"] for l in asks}
    tmp.bids = {l["price"]: l["qty"] for l in bids}
    return {"symbol": "BTC/EUR", "asks": asks, "bids": bids, "checksum": tmp.checksum()}


def test_book_snapshot_update_and_checksum():
    book = OrderBook("BTC/EUR", 1, 8, depth=10)
    snap = _snapshot(book)
    book.apply_snapshot(snap)
    assert book.best_bid() == D("100.0") and book.best_ask() == D("101.0") and not book.is_crossed()
    # mise à jour : suppression du meilleur ask, ajout d'un niveau
    exp = OrderBook("BTC/EUR", 1, 8)
    exp.asks = {p: q for p, q in book.asks.items() if p != D("101.0")}
    exp.asks[D("111.0")] = D("0.3")
    exp.bids = dict(book.bids)
    upd = {"symbol": "BTC/EUR", "asks": [{"price": D("101.0"), "qty": D(0)}, {"price": D("111.0"), "qty": D("0.3")}], "bids": [],
           "checksum": exp.checksum()}
    book.apply_update(upd)
    assert book.best_ask() == D("102.0")
    bad = dict(upd, asks=[{"price": D("102.0"), "qty": D("9")}], checksum=123)
    with pytest.raises(ChecksumMismatch):
        book.apply_update(bad)


def test_decode_preserves_decimal():
    m = decode('{"price": 0.00100000}')
    assert isinstance(m["price"], D)


# --- WebSocket : reconnexion et flux obsolète ----------------------------------------

class FakeWS:
    def __init__(self, script):
        self.script = list(script)
        self.sent = []
    async def __aenter__(self):
        return self
    async def __aexit__(self, *a):
        return False
    async def send(self, m):
        self.sent.append(json.loads(m))
    async def recv(self):
        if not self.script:
            await asyncio.Event().wait()
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def test_ws_reconnects_after_drop_and_stale(monkeypatch):
    tick = json.dumps({"channel": "ticker", "type": "update", "data": [{"symbol": "BTC/EUR", "bid": 1.0, "ask": 1.1, "timestamp": "2026-01-01T00:00:00Z"}]})
    conns = [FakeWS([tick, ConnectionError("drop")]), FakeWS([json.dumps({"channel": "heartbeat"})]), FakeWS([tick, tick])]
    made = []
    def connect(url):
        made.append(1)
        return conns[len(made) - 1]
    async def fast_sleep(s):
        return None
    ws = KrakenPublicWS(["BTC/EUR"], channels=("ticker",), stale_after_s=0.05, connect=connect)
    monkeypatch.setattr("qtai.exchange.kraken_ws.asyncio.sleep", fast_sleep)
    async def collect():
        return [e async for e in ws.stream(max_events=3)]
    events = asyncio.run(collect())
    assert len(events) == 3 and ws.reconnects == 2
    assert conns[0].sent[0]["params"]["channel"] == "ticker"
    assert conns[0].sent[0]["params"]["event_trigger"] == "bbo"


def test_connection_budget():
    t = [0.0]
    b = ConnectionBudget(max_connects=2, window_s=10, clock=lambda: t[0])
    b.record(); b.record()
    assert b.wait_time() == 10
    t[0] = 11
    assert b.wait_time() == 0
