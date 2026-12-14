"""Boucle de paper trading sur données publiques réelles Kraken.

Aucun ordre n'est jamais envoyé : il n'existe aucun code d'ordre réel dans
ce socle, et `assert_simulation()` est vérifié au démarrage.

Fonctionnement, identique au backtest :
  - à chaque nouvelle bougie CLÔTURÉE (REST OHLC), la stratégie décide ;
  - l'exécution simulée se fait au meilleur ask (achat) / bid (vente) réel
    du ticker Kraken à ce moment, plus un slippage, plus les frais taker ;
  - état et journal persistés (reprise après redémarrage, décisions idempotentes) ;
  - un verrou empêche deux instances simultanées.
"""
from __future__ import annotations

import fcntl
import json
import logging
import time
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pandas as pd

from ..backtest.broker import SimBroker
from ..backtest.costs import CostModel
from ..config import assert_simulation
from ..exchange.kraken_rest import KrakenPublicREST

log = logging.getLogger(__name__)


class AlreadyRunning(RuntimeError):
    pass


class PaperTrader:
    def __init__(self, rest: KrakenPublicREST, pair: str, interval_min: int, strategy, state_dir: Path,
                 initial_cash: Decimal = Decimal("1000"), costs: CostModel | None = None, max_quote_age_s: float = 10.0,
                 broker_kwargs: dict | None = None) -> None:
        assert_simulation()
        self.rest = rest
        self.pair = pair
        self.interval = interval_min
        self.strategy = strategy
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        # spread réel pris dans le ticker : on n'ajoute que le slippage
        base = costs or CostModel()
        self.costs = replace(base, half_spread=Decimal(0))
        self.max_quote_age_s = max_quote_age_s
        self.state_path = self.state_dir / f"paper_{pair}_{strategy.name}.json"
        self.journal_path = self.state_dir / f"paper_{pair}_{strategy.name}.jsonl"
        self.broker = SimBroker(cash=initial_cash, costs=self.costs, **(broker_kwargs or {}))
        self.last_bar: pd.Timestamp | None = None
        self.history = pd.DataFrame()
        self._lock_fh = None
        self._load()

    # -- persistance --------------------------------------------------------
    def acquire_lock(self) -> None:
        self._lock_fh = open(self.state_dir / f"paper_{self.pair}.lock", "w")
        try:
            fcntl.flock(self._lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise AlreadyRunning(f"une instance paper tourne déjà pour {self.pair}") from exc

    def _load(self) -> None:
        if not self.state_path.exists():
            return
        st = json.loads(self.state_path.read_text())
        self.broker.cash = Decimal(st["cash"])
        self.broker.position = Decimal(st["position"])
        self.broker.initial_cash = Decimal(st["initial_cash"])
        self.broker.fees_paid = Decimal(st["fees_paid"])
        self.broker._seen = set(st["seen"])
        self.last_bar = pd.Timestamp(st["last_bar"]) if st.get("last_bar") else None
        if hasattr(self.strategy, "_state") and "strategy_state" in st:
            self.strategy._state = st["strategy_state"]

    def _save(self) -> None:
        st = {
            "cash": str(self.broker.cash), "position": str(self.broker.position),
            "initial_cash": str(self.broker.initial_cash), "fees_paid": str(self.broker.fees_paid),
            "seen": sorted(self.broker._seen)[-1000:],
            "last_bar": self.last_bar.isoformat() if self.last_bar is not None else None,
            "strategy_state": getattr(self.strategy, "_state", None),
        }
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, indent=1))
        tmp.replace(self.state_path)

    def _journal(self, rec: dict) -> None:
        with self.journal_path.open("a") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")

    # -- une itération --------------------------------------------------------
    def step(self) -> dict | None:
        bars, _ = self.rest.ohlc(self.pair, self.interval)
        if bars.empty:
            return None
        newest = bars["open_time"].iloc[-1]
        if self.last_bar is not None and newest <= self.last_bar:
            return None  # pas de nouvelle bougie clôturée
        self.history = bars
        lb = int(getattr(self.strategy, "lookback", 1)) + 1
        tgt = float(self.strategy.target(bars.iloc[-lb:]))
        q = self.rest.ticker(self.pair)
        age = time.time() - q["received_time"]
        decision_id = f"{self.strategy.name}:{(newest + pd.Timedelta(minutes=self.interval)).isoformat()}"
        rec = {"ts": pd.Timestamp.now(tz="UTC").isoformat(), "bar_open": newest.isoformat(), "decision_id": decision_id,
               "target": tgt, "bid": str(q["bid"]), "ask": str(q["ask"])}
        if age > self.max_quote_age_s or q["bid"] <= 0 or q["ask"] < q["bid"]:
            rec["skipped"] = "cotation obsolète ou incohérente"
            self._journal(rec)
            return rec
        now = pd.Timestamp.now(tz="UTC")
        mid = (q["bid"] + q["ask"]) / 2
        cur = self.broker.position * mid / self.broker.equity(mid) if self.broker.equity(mid) > 0 else 0
        ref = q["ask"] if tgt > cur else q["bid"]
        fill = self.broker.rebalance(decision_id, tgt, ref, now)
        self.last_bar = newest
        rec.update({"fill": None if fill is None else {"side": fill.side, "qty": str(fill.qty), "price": str(fill.price), "fee": str(fill.fee)},
                    "cash": str(self.broker.cash), "position": str(self.broker.position), "equity": str(self.broker.equity(mid))})
        self._journal(rec)
        self._save()
        return rec

    def run(self, poll_s: float = 30.0, max_steps: int | None = None) -> None:
        self.acquire_lock()
        steps = 0
        while max_steps is None or steps < max_steps:
            try:
                rec = self.step()
                if rec:
                    log.info("décision: %s", rec)
            except Exception as exc:  # on journalise et on continue (pas d'arrêt silencieux)
                log.exception("erreur boucle paper: %s", exc)
                self._journal({"ts": pd.Timestamp.now(tz="UTC").isoformat(), "error": repr(exc)})
            steps += 1
            time.sleep(poll_s)
