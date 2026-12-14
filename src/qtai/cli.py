"""Interface en ligne de commande : qtai <commande>."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from decimal import Decimal
from pathlib import Path

import pandas as pd

from .backtest.costs import CostModel
from .config import Settings, assert_simulation
from .data import storage
from .data.bars import trades_to_ohlcv
from .data.quality import check_ohlc, check_trades
from .exchange.kraken_rest import KrakenPublicREST


def cmd_fetch_ohlc(a, s: Settings) -> None:
    rest = KrakenPublicREST()
    df, last = rest.ohlc(a.pair, a.interval)
    storage.append(s.data_dir, "ohlc", a.pair, df, a.interval)
    print(f"{len(df)} bougies clôturées stockées ({df['open_time'].min()} -> {df['open_time'].max()}), last={last}")


def cmd_fetch_trades(a, s: Settings) -> None:
    rest = KrakenPublicREST()
    existing = storage.load(s.data_dir, "trades", a.pair)
    if not existing.empty and not a.since:
        since = str(int(existing["event_time"].iloc[-1].value))  # reprise, en ns
    else:
        since = str(int(pd.Timestamp(a.since or "2024-01-01", tz="UTC").value))
    until = pd.Timestamp(a.until, tz="UTC").timestamp() if a.until else None
    total, buf = 0, []
    for page in rest.iter_trades(a.pair, since, until_s=until, max_pages=a.max_pages):
        buf.append(page)
        total += len(page)
        if sum(len(b) for b in buf) >= 200_000:
            storage.append(s.data_dir, "trades", a.pair, pd.concat(buf))
            buf = []
            print(f"... {total} transactions, jusqu'à {page['event_time'].iloc[-1]}", flush=True)
    if buf:
        storage.append(s.data_dir, "trades", a.pair, pd.concat(buf))
    print(f"{total} transactions récupérées")


def cmd_build_bars(a, s: Settings) -> None:
    trades = storage.load(s.data_dir, "trades", a.pair)
    rep = check_trades(trades)
    print(rep.summary())
    bars = trades_to_ohlcv(trades, f"{a.interval}min")
    bars["received_time"] = trades["received_time"].max()
    bars["source"] = "rebuilt_from_trades"
    # on retire la dernière bougie, potentiellement incomplète
    bars = bars.iloc[:-1]
    storage.append(s.data_dir, "ohlc", a.pair, bars, a.interval)
    print(f"{len(bars)} bougies {a.interval} min reconstruites")


def cmd_fetch_daily_sampled(a, s: Settings) -> None:
    from .data.sampled import sample_day_prices
    rest = KrakenPublicREST(min_interval_s=a.min_interval)
    end = a.until or str(pd.Timestamp.now(tz="UTC").floor("D") - pd.Timedelta("1D"))
    p = sample_day_prices(rest, a.pair, a.since, end,
                          progress=lambda i, n, d: print(f"{a.pair} {i}/{n} {d.date()}", flush=True))
    p = p.rename(columns={"day": "open_time"})
    p["received_time"] = pd.Timestamp.now(tz="UTC")
    storage.append(s.data_dir, "day_prices", a.pair, p)
    print(f"{len(p)} jours échantillonnés, {int(p['price'].isna().sum())} sans transaction")


def cmd_quality(a, s: Settings) -> None:
    df = storage.load(s.data_dir, "ohlc", a.pair, a.interval)
    print(check_ohlc(df, a.interval).summary())


def cmd_report(a, s: Settings) -> None:
    from .research import run_report
    df = storage.load(s.data_dir, "ohlc", a.pair, a.interval)
    rep = check_ohlc(df, a.interval)
    print(rep.summary(), file=sys.stderr)
    costs = CostModel(half_spread=Decimal(a.half_spread), slippage=Decimal(a.slippage))
    md = run_report(df, a.pair, a.interval, costs=costs, use_holdout=a.holdout)
    md += "\n\n## Qualité des données\n\n```\n" + rep.summary() + "\n```\n"
    if a.out:
        Path(a.out).write_text(md)
    print(md)


def cmd_record(a, s: Settings) -> None:
    """Enregistre le flux brut (ticker, trade) et, avec --book, des échantillons du carnet
    (spread, impact) toutes les `--sample-every` secondes pour calibrer les coûts."""
    from .data.calibration import sample_book
    from .exchange.kraken_ws import KrakenPublicWS

    channels = ("ticker", "trade") + (("book",) if a.book else ())

    async def go() -> None:
        ws = KrakenPublicWS(a.symbols, channels=channels, book_depth=a.depth)
        buf: list[dict] = []
        samples: list[dict] = []
        last_sample = 0.0
        t0 = time.time()
        async for evt in ws.stream():
            if evt.channel != "book":
                for d in evt.data:
                    buf.append({"channel": evt.channel, "symbol": d.get("symbol"), "event_time": d.get("timestamp"),
                                "received_time": evt.received_time, "payload": json.dumps(d, default=str)})
            if a.book and time.time() - last_sample >= a.sample_every:
                last_sample = time.time()
                now = pd.Timestamp.now(tz="UTC")
                for book in ws.books.values():
                    row = sample_book(book, now)
                    if row:
                        samples.append(row)
            if time.time() - t0 > 60 or len(buf) >= 5000:
                if buf:
                    df = pd.DataFrame(buf)
                    df["event_time"] = pd.to_datetime(df["event_time"], utc=True, format="ISO8601")
                    df["received_time"] = pd.to_datetime(df["received_time"], unit="s", utc=True)
                    storage.append(s.data_dir, "ws_raw", "ALL", df)
                    lat = (df["received_time"] - df["event_time"]).dt.total_seconds()
                    print(f"{len(df)} messages, latence médiane {lat.median():.3f}s, reconnexions {ws.reconnects}", flush=True)
                if samples:
                    storage.append(s.data_dir, "book_samples", "ALL", pd.DataFrame(samples))
                    print(f"{len(samples)} échantillons de carnet", flush=True)
                buf, samples, t0 = [], [], time.time()
            if a.seconds and time.time() - start > a.seconds:
                return
    start = time.time()
    asyncio.run(go())


def cmd_calibrate(a, s: Settings) -> None:
    from .data.calibration import calibrate
    df = storage.load(s.data_dir, "book_samples", "ALL")
    if df.empty:
        print("aucun échantillon : lancer d'abord `qtai record --book`")
        return
    print(calibrate(df, a.notional).to_string(index=False))


def cmd_paper(a, s: Settings) -> None:
    from .paper.loop import PaperTrader
    from .strategies.baselines import BuyAndHold, SMATrend
    assert_simulation()
    strat = BuyAndHold() if a.strategy == "buy_and_hold" else SMATrend(a.n, a.band)
    from .exchange.instruments import find_rest_pair
    rest = KrakenPublicREST()
    inst = find_rest_pair(rest.asset_pairs([a.pair]), a.pair)
    if not inst.tradable:
        raise SystemExit(f"{a.pair} n'est pas négociable actuellement (statut {inst.status})")
    kw = {"qty_decimals": inst.qty_decimals, "min_cost": inst.cost_min, "min_qty": inst.qty_min}
    pt = PaperTrader(rest, a.pair, a.interval, strat, s.state_dir, broker_kwargs=kw)
    pt.run(poll_s=a.poll, max_steps=a.max_steps)


def cmd_protege(a, s: Settings) -> None:
    """Paper trading du portefeuille « exposition protégée » (simulation uniquement)."""
    from .portfolio.paper import PaperConfig, ProtectedPaperTrader
    from .portfolio.status import write_status
    assert_simulation()
    if a.action == "statut":
        md = write_status(s.state_dir)
        print(md or "aucun état : lancer d'abord `qtai protege once`")
        return
    from .portfolio.instruments import PAIRS, load_instruments
    rest = KrakenPublicREST()
    inst = load_instruments(rest, PAIRS)
    bad = [p for p, i in inst.items() if not i.tradable]
    if bad:
        raise SystemExit(f"paires non négociables actuellement : {bad}")
    cfg = PaperConfig(pairs=PAIRS, weighting=a.weighting)
    pt = ProtectedPaperTrader(rest, s.state_dir, inst, cfg)
    if a.action == "once":
        pt.acquire_lock()
        print(json.dumps(pt.run_once(), default=str, ensure_ascii=False, indent=1))
    else:
        pt.run(poll_s=a.poll, max_steps=a.max_steps)


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(prog="qtai", description="QUANTUM TRADER AI - socle (simulation uniquement)")
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch-ohlc"); f.add_argument("--pair", default="XBTEUR"); f.add_argument("--interval", type=int, default=1440)
    t = sub.add_parser("fetch-trades"); t.add_argument("--pair", default="XBTEUR"); t.add_argument("--since"); t.add_argument("--until"); t.add_argument("--max-pages", type=int)
    b = sub.add_parser("build-bars"); b.add_argument("--pair", default="XBTEUR"); b.add_argument("--interval", type=int, default=60)
    ds = sub.add_parser("fetch-daily-sampled"); ds.add_argument("--pair", default="XBTEUR"); ds.add_argument("--since", default="2016-01-01")
    ds.add_argument("--until"); ds.add_argument("--min-interval", type=float, default=0.6)
    q = sub.add_parser("quality"); q.add_argument("--pair", default="XBTEUR"); q.add_argument("--interval", type=int, default=1440)
    r = sub.add_parser("report"); r.add_argument("--pair", default="XBTEUR"); r.add_argument("--interval", type=int, default=1440)
    r.add_argument("--half-spread", default="0.0001"); r.add_argument("--slippage", default="0.0005"); r.add_argument("--holdout", action="store_true"); r.add_argument("--out")
    w = sub.add_parser("record"); w.add_argument("--symbols", nargs="+", default=["BTC/EUR", "ETH/EUR"]); w.add_argument("--seconds", type=float)
    w.add_argument("--book", action="store_true"); w.add_argument("--depth", type=int, default=25); w.add_argument("--sample-every", type=float, default=5.0)
    c = sub.add_parser("calibrate"); c.add_argument("--notional", type=int, default=1000)
    pp = sub.add_parser("paper"); pp.add_argument("--pair", default="XBTEUR"); pp.add_argument("--interval", type=int, default=60)
    pp.add_argument("--strategy", choices=["buy_and_hold", "sma"], default="sma"); pp.add_argument("--n", type=int, default=50); pp.add_argument("--band", type=float, default=0.02)
    pp.add_argument("--poll", type=float, default=30.0); pp.add_argument("--max-steps", type=int)
    pr = sub.add_parser("protege", help="paper trading de l'exposition protégée (BTC/ETH/SOL EUR)")
    pr.add_argument("action", choices=["once", "run", "statut"]); pr.add_argument("--weighting", choices=["equal", "inv_vol"], default="equal")
    pr.add_argument("--poll", type=float, default=900.0); pr.add_argument("--max-steps", type=int)
    a = p.parse_args(argv)
    s = Settings.from_env()
    {"fetch-ohlc": cmd_fetch_ohlc, "fetch-trades": cmd_fetch_trades, "fetch-daily-sampled": cmd_fetch_daily_sampled, "build-bars": cmd_build_bars, "quality": cmd_quality,
     "report": cmd_report, "record": cmd_record, "calibrate": cmd_calibrate, "paper": cmd_paper,
     "protege": cmd_protege}[a.cmd](a, s)


if __name__ == "__main__":
    main()
