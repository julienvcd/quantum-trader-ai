"""Paper trading du portefeuille protégé sur données publiques réelles Kraken.

AUCUN ordre n'est envoyé : aucun endpoint privé, aucune clé. `assert_simulation()`
est vérifié à la construction et à chaque exécution.

Conçu pour être lancé périodiquement (cron, toutes les heures) OU en boucle :
chaque exécution reprend l'état persistant et rattrape ce qui s'est passé depuis
la précédente, à partir des transactions publiques. Une panne de quelques heures
ne fausse donc pas la simulation.

Cycle :
  1. ordres en attente : un ordre limite (maker, 0,40 %) est réputé exécuté si
     le volume public échangé STRICTEMENT au-delà de son prix (sous le prix
     pour un achat, au-dessus pour une vente) atteint sa quantité, entre sa pose
     et son échéance. Règle prudente : elle suppose que nous sommes derniers
     dans la file au même prix. Sinon, à l'échéance, il est annulé et exécuté
     en taker (0,80 % + demi-spread + slippage) au prix de la première
     transaction publique après l'échéance ;
  2. nouvelle bougie journalière clôturée -> nouvelle décision (une par jour) ;
  3. ventes d'abord, achats ensuite (quand plus aucune vente n'est en attente) ;
  4. marquage : capital, buy-and-hold équipondéré de référence, drawdown ;
     écriture du statut en français (statut.md, statut.html).
"""
from __future__ import annotations

import fcntl
import json
import logging
import time
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal
from pathlib import Path

import pandas as pd

from ..backtest.costs import CostModel
from ..config import assert_simulation
from .broker import PFill, PortfolioBroker
from .strategy import ProtectedExposure, plan_orders

log = logging.getLogger(__name__)
D = Decimal
ZERO = D(0)


class AlreadyRunning(RuntimeError):
    pass


@dataclass
class PaperConfig:
    pairs: tuple[str, ...] = ("XBTEUR", "ETHEUR", "SOLEUR")
    initial_cash: Decimal = D("1000")
    weighting: str = "equal"
    n: int = 50
    band: float = 0.02
    rebalance_band: Decimal = D("0.10")
    maker_fee: Decimal = D("0.0040")  # palier 1 Kraken Pro, vérifié le 2026-12-14
    taker_fee: Decimal = D("0.0080")
    taker_costs: CostModel = field(default_factory=lambda: CostModel(fee=D("0.0080"), half_spread=D("0.0001"), slippage=D("0.0005")))
    maker_timeout_h: float = 4.0
    max_quote_age_s: float = 15.0
    max_bar_age_days: int = 2


class ProtectedPaperTrader:
    def __init__(self, rest, state_dir: Path, instruments: dict, cfg: PaperConfig | None = None) -> None:
        assert_simulation()
        self.rest = rest
        self.cfg = cfg or PaperConfig()
        self.inst = instruments
        self.dir = Path(state_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.dir / "protege_etat.json"
        self.journal_path = self.dir / "protege_journal.jsonl"
        self.equity_path = self.dir / "protege_equity.csv"
        self.strategy = ProtectedExposure(self.cfg.weighting, self.cfg.n, self.cfg.band)
        self.broker = PortfolioBroker(cash=self.cfg.initial_cash)
        self.bh = PortfolioBroker(cash=self.cfg.initial_cash)  # référence buy-and-hold équipondérée
        self.started_at: str | None = None
        self.last_bar: str | None = None
        self.decision: dict | None = None
        self.pending: list[dict] = []
        self.warmed = False
        self._lock_fh = None
        self._load()

    # -- persistance -----------------------------------------------------------
    def acquire_lock(self) -> None:
        self._lock_fh = open(self.dir / "protege.lock", "w")
        try:
            fcntl.flock(self._lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise AlreadyRunning("une instance du paper trading protégé tourne déjà") from exc

    @staticmethod
    def _dump_broker(b: PortfolioBroker) -> dict:
        return {"cash": str(b.cash), "positions": {p: str(q) for p, q in b.positions.items()}, "initial_cash": str(b.initial_cash),
                "fees_paid": str(b.fees_paid), "fills": [f.to_dict() for f in b.fills]}

    @staticmethod
    def _load_broker(d: dict) -> PortfolioBroker:
        b = PortfolioBroker(cash=D(d["cash"]), positions={p: D(q) for p, q in d["positions"].items()}, initial_cash=D(d["initial_cash"]),
                            fees_paid=D(d["fees_paid"]))
        b.fills = [PFill.from_dict(f) for f in d["fills"]]
        return b

    def _load(self) -> None:
        if not self.state_path.exists():
            return
        st = json.loads(self.state_path.read_text())
        self.broker = self._load_broker(st["broker"])
        self.bh = self._load_broker(st["bh"])
        self.started_at = st["started_at"]
        self.last_bar = st["last_bar"]
        self.decision = st["decision"]
        self.pending = st["pending"]
        self.strategy.signals = {p: float(v) for p, v in st["signals"].items()}
        self.warmed = True

    def _save(self) -> None:
        st = {"version": 1, "mode": "simulation", "config": {"pairs": list(self.cfg.pairs), "weighting": self.cfg.weighting,
                                                             "n": self.cfg.n, "band": self.cfg.band,
                                                             "rebalance_band": str(self.cfg.rebalance_band)},
              "started_at": self.started_at, "last_bar": self.last_bar, "decision": self.decision, "pending": self.pending,
              "signals": self.strategy.signals, "broker": self._dump_broker(self.broker), "bh": self._dump_broker(self.bh)}
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, indent=1))
        tmp.replace(self.state_path)

    def _journal(self, rec: dict) -> None:
        rec = {"ts": pd.Timestamp.now(tz="UTC").isoformat(), **rec}
        with self.journal_path.open("a") as fh:
            fh.write(json.dumps(rec, default=str, ensure_ascii=False) + "\n")

    # -- données -----------------------------------------------------------------
    def _quotes(self) -> dict[str, dict]:
        out = {}
        for p in self.cfg.pairs:
            q = self.rest.ticker(p)
            if time.time() - q["received_time"] > self.cfg.max_quote_age_s or q["bid"] <= 0 or q["ask"] <= q["bid"]:
                raise RuntimeError(f"cotation obsolète ou incohérente pour {p}: {q}")
            out[p] = q
        return out

    def _trades_between(self, pair: str, start_ns: int, end_ns: int, max_pages: int = 30) -> pd.DataFrame:
        frames, since = [], str(start_ns)
        for _ in range(max_pages):
            df, last = self.rest.trades(pair, since=since, count=1000)
            if df.empty:
                break
            frames.append(df)
            if df["event_time"].iloc[-1].value >= end_ns or last == since:
                break
            since = last
        if not frames:
            return pd.DataFrame(columns=["event_time", "price", "volume"])
        t = pd.concat(frames).drop_duplicates("trade_id")
        return t[(t["event_time"].astype("int64") >= start_ns)]

    # -- 1. ordres en attente -------------------------------------------------------
    def _settle_pending(self, now_ns: int) -> None:
        still = []
        for o in self.pending:
            placed, deadline = int(o["placed_ns"]), int(o["deadline_ns"])
            t = self._trades_between(o["pair"], int(o.get("cursor_ns", placed)), min(now_ns, deadline + 3_600_000_000_000))
            limit = D(o["limit"])
            win = t[t["event_time"].astype("int64") <= deadline]
            px = win["price"].map(lambda x: D(str(x)))
            through = win[(px < limit) if o["side"] == "buy" else (px > limit)]
            vol = D(o.get("through_vol", "0")) + sum((D(str(v)) for v in through["volume"]), ZERO)
            o["through_vol"] = str(vol)
            if len(win):
                o["cursor_ns"] = str(int(win["event_time"].iloc[-1].value) + 1)
            qty = D(o["qty"])
            if vol >= qty:
                self._fill(o, qty, limit, self.cfg.maker_fee, "maker", pd.Timestamp(int(through["event_time"].iloc[-1].value), tz="UTC") if len(through) else None)
                continue
            if now_ns < deadline:
                still.append(o)
                continue
            after = t[t["event_time"].astype("int64") > deadline]
            if after.empty:
                if now_ns - deadline > 3_600_000_000_000:  # aucune transaction 1 h après l'échéance : on prend le ticker
                    ref = None
                else:
                    still.append(o)
                    continue
            else:
                ref = D(str(after["price"].iloc[0]))
            if ref is None:
                q = self._quotes()[o["pair"]]
                ref = q["ask"] if o["side"] == "buy" else q["bid"]
            price = self.cfg.taker_costs.fill_price(ref, o["side"])
            self._fill(o, qty, price, self.cfg.taker_fee, "taker", None)
        self.pending = still

    def _fill(self, o: dict, qty: Decimal, price: Decimal, fee: Decimal, liq: str, when) -> None:
        inst = self.inst[o["pair"]]
        if o["side"] == "buy":
            cap = (self.broker.cash / (price * (1 + fee))).quantize(D(1).scaleb(-inst.qty_decimals), rounding=ROUND_DOWN)
            qty = min(qty, cap)
        else:
            qty = min(qty, self.broker.positions.get(o["pair"], ZERO))
        if qty <= 0 or qty * price < inst.cost_min or qty < inst.qty_min:
            self._journal({"evt": "ordre_abandonne", "ordre": o, "raison": "sous les minimums Kraken après ajustement"})
            return
        ts = (when or pd.Timestamp.now(tz="UTC")).isoformat()
        f = self.broker.execute(o["id"], o["pair"], o["side"], qty, price, fee, ts, liq)
        if f:
            self._journal({"evt": "execution", **f.to_dict()})

    # -- 2-3. décision et ordres ----------------------------------------------------------
    def _histories(self) -> dict[str, pd.DataFrame]:
        return {p: self.rest.ohlc(p, 1440)[0] for p in self.cfg.pairs}

    def _place(self, side: str, quotes: dict, now: pd.Timestamp) -> int:
        mids = {p: (q["bid"] + q["ask"]) / 2 for p, q in quotes.items()}
        orders = plan_orders(self.decision["targets"], self.broker.positions, mids, self.broker.cash, self.cfg.maker_fee,
                             self.cfg.rebalance_band, self.inst, side=side)
        for o in orders:
            q = quotes[o.pair]
            limit = q["bid"] if side == "buy" else q["ask"]  # ordre passif posé au meilleur prix de notre côté
            rec = {"id": f"{self.decision['id']}:{o.pair}:{side}", "pair": o.pair, "side": side, "qty": str(o.qty), "limit": str(limit),
                   "placed_ns": str(now.value), "deadline_ns": str(now.value + int(self.cfg.maker_timeout_h * 3600e9)),
                   "through_vol": "0"}
            self.pending.append(rec)
            self._journal({"evt": "ordre_limite_simule", **rec})
        return len(orders)

    def _start_bh(self, quotes: dict, now: pd.Timestamp) -> None:
        w = D(1) / D(len(self.cfg.pairs))
        for p in self.cfg.pairs:
            px = self.cfg.taker_costs.fill_price(quotes[p]["ask"], "buy")
            fee = self.cfg.taker_fee
            qty = (self.cfg.initial_cash * w / (px * (1 + fee))).quantize(D(1).scaleb(-self.inst[p].qty_decimals), rounding=ROUND_DOWN)
            self.bh.execute(f"bh:{p}", p, "buy", qty, px, fee, now.isoformat(), "taker")

    def run_once(self) -> dict:
        assert_simulation()
        now = pd.Timestamp.now(tz="UTC")
        quotes = self._quotes()
        if self.started_at is None:
            self.started_at = now.isoformat()
            self._start_bh(quotes, now)
            self._journal({"evt": "demarrage", "capital": str(self.cfg.initial_cash), "paires": list(self.cfg.pairs)})
        self._settle_pending(now.value)
        hist = self._histories()
        newest = max(h["open_time"].iloc[-1] for h in hist.values())
        if not self.warmed:
            self.strategy.warm_up({p: h.iloc[:-1] for p, h in hist.items()})  # état d'hystérésis jusqu'à la veille
            self.warmed = True
        if (now - (newest + pd.Timedelta(days=1))) > pd.Timedelta(days=self.cfg.max_bar_age_days):
            self._journal({"evt": "alerte", "message": f"dernière bougie journalière trop ancienne ({newest}) : aucune décision"})
        elif (self.last_bar is None or newest > pd.Timestamp(self.last_bar)) and not self.pending:
            targets = self.strategy.target(hist)
            smas = {p: float(h["close"].iloc[-self.cfg.n:].mean()) for p, h in hist.items() if len(h) >= self.cfg.n}
            self.decision = {"id": f"protege:{(newest + pd.Timedelta(days=1)).date().isoformat()}", "bar": newest.isoformat(),
                             "targets": targets, "signals": dict(self.strategy.signals), "phase": "sell",
                             "closes": {p: float(h["close"].iloc[-1]) for p, h in hist.items()},
                             "seuil_achat": {p: v * (1 + self.cfg.band) for p, v in smas.items()},
                             "seuil_vente": {p: v * (1 - self.cfg.band) for p, v in smas.items()}}
            self.last_bar = newest.isoformat()
            self._journal({"evt": "decision", **self.decision})
        if self.decision and not self.pending:
            if self.decision["phase"] == "sell":
                if self._place("sell", quotes, now) == 0:
                    self.decision["phase"] = "buy"
            if self.decision["phase"] == "buy" and not self.pending:
                self._place("buy", quotes, now)
                self.decision["phase"] = "done"
        mids = {p: (q["bid"] + q["ask"]) / 2 for p, q in quotes.items()}
        eq, bh_eq = self.broker.equity(mids), self.bh.equity(mids)
        self._append_equity(now, eq, bh_eq, mids)
        self.broker.check_conservation()
        self._save()
        from .status import write_status
        write_status(self.dir)
        return {"equity": str(eq), "bh_equity": str(bh_eq), "pending": len(self.pending), "decision": self.decision}

    def _append_equity(self, now, eq, bh_eq, mids) -> None:
        new = not self.equity_path.exists()
        with self.equity_path.open("a") as fh:
            if new:
                fh.write("ts,equity,bh_equity,cash," + ",".join(f"px_{p}" for p in self.cfg.pairs) + "\n")
            fh.write(f"{now.isoformat()},{eq:.2f},{bh_eq:.2f},{self.broker.cash:.2f}," + ",".join(f"{mids[p]}" for p in self.cfg.pairs) + "\n")

    def run(self, poll_s: float = 900.0, max_steps: int | None = None) -> None:
        self.acquire_lock()
        steps = 0
        while max_steps is None or steps < max_steps:
            try:
                log.info("cycle: %s", self.run_once())
            except Exception as exc:  # journalisé, jamais silencieux ; on réessaie au cycle suivant
                log.exception("erreur paper protégé: %s", exc)
                self._journal({"evt": "erreur", "erreur": repr(exc)})
            steps += 1
            if max_steps is None or steps < max_steps:
                time.sleep(poll_s)
