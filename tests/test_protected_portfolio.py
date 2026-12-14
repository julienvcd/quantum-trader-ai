"""Portefeuille « exposition protégée » : stratégie, règle de rééquilibrage,
courtier multi-paires, backtest et paper trading (simulation uniquement)."""
import time
from decimal import Decimal as D

import pandas as pd
import pytest

from conftest import make_bars
from qtai.backtest.broker import AccountingError
from qtai.config import LiveTradingForbidden
from qtai.exchange.instruments import Instrument
from qtai.portfolio.backtest import ExecModel, buy_and_hold, run_portfolio_backtest
from qtai.portfolio.broker import PortfolioBroker
from qtai.portfolio.paper import AlreadyRunning, PaperConfig, ProtectedPaperTrader
from qtai.portfolio.research import drawdown_episodes
from qtai.portfolio.strategy import ProtectedExposure, plan_orders
from qtai.portfolio.status import write_status

INST = {p: Instrument(p, 2, 8, D("0.0001"), D("0.45"), "online") for p in ("A", "B", "C")}


def _trend(n, start=100.0, step=1.0, t0="2024-01-01"):
    t = pd.date_range(t0, periods=n, freq="1D", tz="UTC")
    c = [start + step * i for i in range(n)]
    return pd.DataFrame({"open_time": t, "open": c, "high": c, "low": c, "close": c, "close_time": t + pd.Timedelta("1D")})


def test_equal_weights_and_cash_pocket():
    s = ProtectedExposure("equal")
    h = {"A": _trend(80, step=1.0), "B": _trend(80, step=-0.5), "C": _trend(80, step=1.0)}
    w = s.target(h)
    assert w["A"] == pytest.approx(1 / 3) and w["C"] == pytest.approx(1 / 3)
    assert w["B"] == 0.0  # tendance baissière : la poche reste en cash, pas redistribuée
    assert sum(w.values()) <= 1.0


def test_inv_vol_gives_less_to_volatile_pair():
    rng = __import__("numpy").random.default_rng(1)
    a, b = _trend(100, step=1.0), _trend(100, step=1.0)
    b["close"] = b["close"] * (1 + rng.normal(0, 0.05, 100))
    b["close"] = b["close"].abs() + 200  # reste au-dessus de la SMA en moyenne
    b.loc[b.index[-1], "close"] = 1000
    w = ProtectedExposure("inv_vol").target({"A": a, "B": b})
    assert w["A"] > w["B"] > 0


def test_stale_pair_is_left_untouched_but_keeps_its_share():
    s = ProtectedExposure("equal")
    h = {"A": _trend(80), "B": _trend(80), "C": _trend(75)}  # C : 5 jours de retard (trou)
    w = s.target(h)
    assert "C" not in w  # on ne décide pas sur un prix périmé
    assert w["A"] == pytest.approx(1 / 3)  # pas de rotation vers A et B


def test_hysteresis_warm_up_restores_state():
    up = _trend(120, step=1.0)
    s = ProtectedExposure("equal")
    s.warm_up({"A": up})
    assert s.signals["A"] == 1.0
    # prix redescendu dans la bande : l'état reste investi
    flat = up.copy()
    flat.loc[flat.index[-1], "close"] = flat["close"].iloc[-50:].mean() * 1.005
    assert s.target({"A": flat})["A"] == 1.0


def test_plan_orders_band_minimums_and_cash():
    prices = {"A": D("100"), "B": D("100")}
    # 3 points d'écart < bande de 10 : rien
    assert plan_orders({"A": 0.53}, {"A": D("5")}, prices, D("500"), D("0.004"), D("0.10"), INST) == []
    # sortie complète toujours exécutée
    o = plan_orders({"A": 0.0}, {"A": D("5")}, prices, D("500"), D("0.004"), D("0.10"), INST)
    assert o[0].side == "sell" and o[0].qty == D("5")
    # achats plafonnés au cash, ventes d'abord
    o = plan_orders({"A": 0.0, "B": 1.0}, {"A": D("5")}, prices, D("0"), D("0.004"), D("0.10"), INST)
    assert [x.side for x in o] == ["sell", "buy"]
    assert o[1].qty * prices["B"] * D("1.004") <= D("500") * D("0.996") + D("0.01")
    # sous le minimum Kraken (costmin 0,45 €) : pas d'ordre
    assert plan_orders({"A": 0.003}, {}, prices, D("100"), D("0.004"), D("0.001"), INST) == []


def test_portfolio_broker_idempotent_and_never_negative():
    b = PortfolioBroker(cash=D("100"))
    assert b.execute("x", "A", "buy", D("0.5"), D("100"), D("0.004"), "t", "maker")
    assert b.execute("x", "A", "buy", D("0.5"), D("100"), D("0.004"), "t", "maker") is None
    with pytest.raises(AccountingError):
        b.execute("y", "A", "buy", D("1"), D("100"), D("0.004"), "t", "maker")
    with pytest.raises(AccountingError):
        b.execute("z", "A", "sell", D("1"), D("100"), D("0.004"), "t", "maker")
    b.check_conservation()


def test_backtest_conserves_and_reduces_drawdown_in_crash():
    up = _trend(150, step=2.0)
    down = _trend(150, start=up["close"].iloc[-1], step=-2.0, t0=str((up["open_time"].iloc[-1] + pd.Timedelta("1D")).date()))
    a = pd.concat([up, down]).reset_index(drop=True)
    bars = {"A": a, "B": a.copy()}
    p = run_portfolio_backtest(bars, ProtectedExposure("equal"), INST)
    h = run_portfolio_backtest(bars, buy_and_hold(), INST)
    dd = lambda e: (e / e.cummax() - 1).min()
    assert dd(p.equity) > dd(h.equity) + 0.2
    assert len(h.broker.fills) == 2  # le buy-and-hold n'est jamais rééquilibré
    maker = run_portfolio_backtest(bars, ProtectedExposure("equal"), INST, exec_model=ExecModel("maker"))
    assert float(maker.broker.fees_paid) < float(p.broker.fees_paid)


def test_drawdown_episodes():
    e = pd.Series([100, 120, 60, 130, 100, 140], index=pd.date_range("2024-01-01", periods=6, tz="UTC"))
    eps = drawdown_episodes(e, 0.3)
    assert len(eps) == 1 and eps[0][1] == e.index[2]


class FakeREST:
    """Bourse factice : bougies journalières, ticker, transactions publiques."""

    def __init__(self):
        t0 = str((pd.Timestamp.now(tz="UTC").floor("D") - pd.Timedelta(days=120)).date())
        self.bars = {"A": _trend(120, step=1.0, t0=t0), "B": _trend(120, step=-1.0, start=300, t0=t0)}
        self.bid, self.ask = D("219"), D("220")
        self.trades_list = []  # (ns, price, volume)

    def ticker(self, pair):
        return {"bid": self.bid, "ask": self.ask, "last": self.bid, "received_time": time.time()}

    def ohlc(self, pair, interval):
        return self.bars[pair], 0

    def trades(self, pair, since=None, count=1000):
        rows = [r for r in self.trades_list if r[0] >= int(since or 0)]
        df = pd.DataFrame({"event_time": pd.to_datetime([r[0] for r in rows], utc=True), "price": [r[1] for r in rows],
                           "volume": [r[2] for r in rows], "trade_id": list(range(len(rows)))})
        return df, str(rows[-1][0] + 1 if rows else since)


def _trader(tmp_path, rest, **kw):
    cfg = PaperConfig(pairs=("A", "B"), **kw)
    return ProtectedPaperTrader(rest, tmp_path, INST, cfg)


def test_paper_maker_fill_through_limit_and_restart(tmp_path):
    rest = FakeREST()
    pt = _trader(tmp_path, rest)
    r = pt.run_once()
    assert r["pending"] == 1  # achat de A en ordre limite au bid ; B baissier -> cash
    o = pt.pending[0]
    assert o["side"] == "buy" and D(o["limit"]) == rest.bid
    # une transaction AU prix limite ne suffit pas (file d'attente) ; il faut passer au travers
    now = pd.Timestamp.now(tz="UTC").value
    rest.trades_list = [(now + 1, 219.0, 100.0)]
    pt2 = _trader(tmp_path, rest)  # redémarrage : l'état est rechargé
    assert len(pt2.pending) == 1
    pt2.run_once()
    assert len(pt2.pending) == 1 and pt2.broker.fills == []
    rest.trades_list.append((now + 2, 218.5, 100.0))
    pt2.run_once()
    assert pt2.pending == [] and len(pt2.broker.fills) == 1
    f = pt2.broker.fills[0]
    assert f.liquidity == "maker" and f.price == D("219") and f.fee_rate == D("0.0040")
    pt2.run_once()  # même bougie : aucune nouvelle décision, aucun double ordre
    assert len(pt2.broker.fills) == 1 and pt2.pending == []
    assert (tmp_path / "statut.md").exists() and "SIMULATION" in (tmp_path / "statut.html").read_text()


def test_paper_taker_fallback_after_deadline(tmp_path):
    rest = FakeREST()
    pt = _trader(tmp_path, rest, maker_timeout_h=0.0)
    pt.run_once()
    deadline = int(pt.pending[0]["deadline_ns"])
    rest.trades_list = [(deadline + 10, 221.0, 0.01)]
    pt.run_once()
    f = pt.broker.fills[0]
    assert f.liquidity == "taker" and f.fee_rate == D("0.0080") and f.price > D("221")


def test_paper_live_mode_forbidden_and_lock(tmp_path, monkeypatch):
    pt = _trader(tmp_path, FakeREST())
    pt.acquire_lock()
    with pytest.raises(AlreadyRunning):
        _trader(tmp_path, FakeREST()).acquire_lock()
    monkeypatch.setenv("QTAI_MODE", "live")
    with pytest.raises(LiveTradingForbidden):
        _trader(tmp_path / "x", FakeREST())
    with pytest.raises(LiveTradingForbidden):
        pt.run_once()


def test_status_written_without_state(tmp_path):
    assert write_status(tmp_path) is None


def test_dashboard_simple_lisible(tmp_path):
    """Tableau de bord mobile : phrase d'état, comparaison, seuils, images SVG, pas de donnée inventée."""
    from qtai.portfolio.dashboard import _prochaine_maj

    rest = FakeREST()
    pt = _trader(tmp_path, rest)
    pt.run_once()
    md = (tmp_path / "statut.md").read_text()
    assert md.startswith("# Mon robot crypto (simulation)")
    assert "Argent fictif" in md and "En ce moment" in md and "Achat simple" in md
    assert "tableau_courbe.svg" in md and "tableau_signaux.svg" in md
    assert "Détail technique" in md  # l'ancien tableau complet reste disponible
    for f in ("tableau_courbe.svg", "tableau_signaux.svg"):
        svg = (tmp_path / f).read_text()
        assert svg.startswith("<svg") and svg.endswith("</svg>")
    # cron "17 */2 * * *" : prochaine exécution à l'heure paire suivante, minute 17
    nxt = _prochaine_maj(pd.Timestamp("2026-12-14T18:41Z"))
    assert nxt == pd.Timestamp("2026-12-14T20:17Z")
    assert _prochaine_maj(pd.Timestamp("2026-12-14T18:10Z")) == pd.Timestamp("2026-12-14T18:17Z")


def test_app_json_simulation_sans_secret(tmp_path):
    """etat_app.json : données de l'application publique = chiffres de simulation uniquement."""
    import json

    rest = FakeREST()
    _trader(tmp_path, rest).run_once()
    d = json.loads((tmp_path / "etat_app.json").read_text())
    assert d["mode"] == "simulation" and d["etat"]["code"] in ("cash", "investi", "partiel")
    assert {c["code"] for c in d["cryptos"]} == {"A", "B"}
    assert len(d["courbe"]["t"]) == len(d["courbe"]["robot"]) == len(d["courbe"]["achat_simple"]) >= 1
    texte = json.dumps(d).lower()
    for interdit in ("api_key", "secret", "token", "fill_id", "deadline_ns"):
        assert interdit not in texte
