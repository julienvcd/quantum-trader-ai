"""Rapport « exposition protégée » : le filtre de tendance réduit-il vraiment
les drawdowns d'un portefeuille BTC/ETH/SOL, et à quel coût ?

Ce rapport ne cherche pas d'alpha. Il mesure :
  - le drawdown maximal et son IC bootstrap (blocs de 60 jours, chemins appariés) ;
  - le comportement épisode par épisode, pendant chaque chute > 30 % du buy-and-hold ;
  - le coût : rendement, Sharpe (IC bootstrap de la différence), frais, nombre d'ordres ;
  - deux hypothèses d'exécution (taker prudente / maker optimiste).
"""
from __future__ import annotations

import math
from decimal import Decimal

import numpy as np
import pandas as pd

from ..backtest.metrics import block_bootstrap_sharpe_diff, max_drawdown, sharpe
from ..research import _md_table
from .backtest import ExecModel, PortfolioResult, buy_and_hold, run_portfolio_backtest
from .strategy import ProtectedExposure

D = Decimal
PPY = 365.0


def _pct(x: float, nd: int = 1) -> str:
    return f"{100 * x:.{nd}f} %".replace(".", ",")


def stats(res: PortfolioResult) -> dict:
    eq = res.equity
    r = res.returns
    years = (eq.index[-1] - eq.index[0]) / pd.Timedelta(days=365)
    tot = eq.iloc[-1] / float(res.broker.initial_cash) - 1
    cagr = (1 + tot) ** (1 / years) - 1 if tot > -1 else -1.0
    mdd = max_drawdown(eq)
    roll = eq / eq.shift(365) - 1
    return {"total": tot, "cagr": cagr, "sharpe": sharpe(r, PPY), "mdd": mdd, "calmar": cagr / abs(mdd) if mdd < 0 else float("nan"),
            "vol": float(r.std(ddof=1) * math.sqrt(PPY)), "pire_12m": float(roll.min()), "ordres": len(res.broker.fills),
            "ordres_par_an": len(res.broker.fills) / years, "frais": float(res.broker.fees_paid),
            "frais_pct_capital_moyen_an": float(res.broker.fees_paid) / float(eq.mean()) / years,
            "expo": float(res.exposure.mean()), "annees": years}


def bootstrap_mdd_diff(r_a: pd.Series, r_b: pd.Series, block: int = 60, n: int = 2000, seed: int = 11) -> dict:
    """IC90 de MDD(a) - MDD(b) sur chemins rééchantillonnés par blocs circulaires appariés.
    Positif = a perd moins que b dans le pire creux."""
    a, b = r_a.to_numpy(), r_b.to_numpy()
    T = len(a)
    rng = np.random.default_rng(seed)
    nb = math.ceil(T / block)
    out = np.empty(n)
    for k in range(n):
        starts = rng.integers(0, T, nb)
        idx = (starts[:, None] + np.arange(block)[None, :]).ravel()[:T] % T
        ea, eb = np.cumprod(1 + a[idx]), np.cumprod(1 + b[idx])
        out[k] = (ea / np.maximum.accumulate(ea) - 1).min() - (eb / np.maximum.accumulate(eb) - 1).min()
    obs = max_drawdown((1 + r_a).cumprod()) - max_drawdown((1 + r_b).cumprod())
    return {"diff": obs, "ic90": (float(np.quantile(out, 0.05)), float(np.quantile(out, 0.95))), "p_moins_de_perte": float((out > 0).mean())}


def drawdown_episodes(eq: pd.Series, threshold: float = 0.30) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Épisodes (pic, creux) où la courbe chute de plus de `threshold` depuis son plus haut."""
    eps, peak_t, peak_v = [], eq.index[0], eq.iloc[0]
    trough_t, trough_v, in_dd = None, None, False
    for t, v in eq.items():
        if v >= peak_v:
            if in_dd and trough_v / peak_v - 1 <= -threshold:
                eps.append((peak_t, trough_t))
            peak_t, peak_v, in_dd, trough_t, trough_v = t, v, False, None, None
        else:
            in_dd = True
            if trough_v is None or v < trough_v:
                trough_t, trough_v = t, v
    if in_dd and trough_v is not None and trough_v / peak_v - 1 <= -threshold:
        eps.append((peak_t, trough_t))
    return eps


def episode_table(bh: PortfolioResult, strat: dict[str, PortfolioResult], threshold: float = 0.30) -> list[dict]:
    rows = []
    for p, t in drawdown_episodes(bh.equity, threshold):
        row = {"pic B&H": p.date(), "creux B&H": t.date(), "jours": (t - p).days,
               "chute B&H": _pct(bh.equity[t] / bh.equity[p] - 1)}
        for name, r in strat.items():
            w = r.equity[p:t]
            row[f"pire creux {name}"] = _pct(max_drawdown(w))
            row[f"variation {name}"] = _pct(w.iloc[-1] / w.iloc[0] - 1)
        rows.append(row)
    return rows


def compare(bars: dict[str, pd.DataFrame], instruments: dict, start: pd.Timestamp, end: pd.Timestamp | None,
            label: str) -> tuple[list[str], dict]:
    sub = {p: (b[b["open_time"] <= end] if end is not None else b) for p, b in bars.items()}
    runs: dict[str, PortfolioResult] = {}
    for liq in ("taker", "maker"):
        em = ExecModel(liquidity=liq)
        runs[f"B&H ({liq})"] = run_portfolio_backtest(sub, buy_and_hold(), instruments, exec_model=em, start=start)
        for w in ("equal", "inv_vol"):
            runs[f"protégé {w} ({liq})"] = run_portfolio_backtest(sub, ProtectedExposure(w), instruments, exec_model=em, start=start)
    rows, summary = [], {}
    bh = runs["B&H (taker)"]
    for name, r in runs.items():
        s = stats(r)
        ref = runs[f"B&H ({name.split('(')[1][:-1]})"]
        rr, br = r.returns, ref.returns.reindex(r.returns.index).fillna(0.0)
        boot = block_bootstrap_sharpe_diff(rr, br, PPY) if not name.startswith("B&H") else None
        mb = bootstrap_mdd_diff(rr, br) if not name.startswith("B&H") else None
        summary[name] = {**s, "boot_sharpe": boot, "boot_mdd": mb}
        rows.append({"variante": name, "rendement total": _pct(s["total"], 0), "CAGR": _pct(s["cagr"]), "Sharpe": f"{s['sharpe']:.2f}",
                     "max DD": _pct(s["mdd"]), "pire 12 mois": _pct(s["pire_12m"]), "Calmar": f"{s['calmar']:.2f}",
                     "ordres/an": f"{s['ordres_par_an']:.1f}", "frais/an (% capital moyen)": _pct(s["frais_pct_capital_moyen_an"], 2),
                     "expo moy.": _pct(s["expo"], 0),
                     "ΔSharpe vs B&H [IC90]": "" if boot is None else f"{boot['diff']:+.2f} [{boot['ic90'][0]:+.2f} ; {boot['ic90'][1]:+.2f}]",
                     "ΔmaxDD vs B&H [IC90]": "" if mb is None else f"{100 * mb['diff']:+.0f} pts [{100 * mb['ic90'][0]:+.0f} ; {100 * mb['ic90'][1]:+.0f}]"})
    first = bh.equity.index[0].date()
    last = bh.equity.index[-1].date()
    out = [f"## {label}", "", f"Paires : {', '.join(bars)}. Période évaluée : {first} → {last}.", "",
           _md_table(rows, list(rows[0].keys())), ""]
    ep = episode_table(bh, {"égal": runs["protégé equal (taker)"], "vol": runs["protégé inv_vol (taker)"]})
    if ep:
        out += [f"Épisodes où le buy-and-hold équipondéré a chuté de plus de 30 % ({len(ep)} épisodes, exécution taker) :", "",
                _md_table(ep, list(ep[0].keys())), ""]
    summary["_episodes"] = ep
    summary["_runs"] = runs
    return out, summary
