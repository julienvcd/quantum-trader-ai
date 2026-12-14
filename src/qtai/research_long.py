"""Rapport de recherche multi-actifs sur historique journalier long (Kraken réel).

Protocole fixé AVANT de regarder les résultats :
- coûts : taker palier 1 (0,80 %) + demi-spread + slippage, à chaque ordre ;
- partie recherche = 80 % les plus anciens ; holdout = 20 % les plus récents ;
- walk-forward (fenêtre expansive, 4 plis) sur la partie recherche, grilles fixes ;
- comparaison au buy-and-hold ET au cash sur la même période hors échantillon ;
- IC90 bootstrap par blocs de la différence de Sharpe ; Deflated Sharpe avec
  le nombre TOTAL d'essais du rapport (toutes paires, toutes familles) ;
- holdout : la procédure de sélection gelée (paramètre choisi sur toute la
  partie recherche) est évaluée une seule fois.
"""
from __future__ import annotations

from decimal import Decimal

import numpy as np
import pandas as pd

from .backtest.costs import CostModel
from .backtest.engine import run_backtest
from .backtest.metrics import (block_bootstrap_sharpe_diff, deflated_sharpe_ratio, max_drawdown, periods_per_year,
                               sharpe, summarize)
from .backtest.walkforward import split_holdout, walk_forward
from .research import MOM_GRID, SMA_GRID, _md_table
from .strategies.baselines import BuyAndHold, SMATrend, TSMomentum

FAMILIES = [("SMA tendance", lambda p: SMATrend(p[0], p[1]), SMA_GRID),
            ("Momentum", lambda p: TSMomentum(p), MOM_GRID)]
N_TRIALS_PER_PAIR = len(SMA_GRID) + len(MOM_GRID)
# Déclaré le 2026-12-14 avant toute consultation du holdout (voir EXPERIMENTS.md)
FIXED_CANDIDATE = (50, 0.02)


def _pct(x: float) -> str:
    return f"{100 * x:.1f} %"


def _stats(r: pd.Series, ppy: float) -> dict:
    eq = (1 + r).cumprod()
    years = len(r) / ppy
    tot = float(eq.iloc[-1] - 1)
    return {"total": tot, "cagr": (1 + tot) ** (1 / years) - 1 if tot > -1 else -1.0, "sharpe": sharpe(r, ppy),
            "mdd": max_drawdown(eq), "jour": (1 + tot) ** (1 / len(r)) - 1 if tot > -1 else -1.0}


def _best_param(bars: pd.DataFrame, factory, grid, costs) -> tuple[object, float]:
    best, best_s = None, -np.inf
    for p in grid:
        res = run_backtest(bars, factory(p), costs=costs)
        s = sharpe(res.returns, periods_per_year(res.equity.index))
        if s > best_s:
            best, best_s = p, s
    return best, best_s


def analyse_pair(pair: str, bars: pd.DataFrame, costs: CostModel, n_trials_total: int, use_holdout: bool) -> tuple[list[str], dict]:
    research, holdout = split_holdout(bars, 0.2)
    ppy = 365.0
    bh = run_backtest(research, BuyAndHold(), costs=costs)
    out = [f"## {pair}", "",
           f"{len(bars)} jours : recherche du {research['open_time'].iloc[0].date()} au {research['open_time'].iloc[-1].date()}, "
           f"holdout du {holdout['open_time'].iloc[0].date()} au {holdout['open_time'].iloc[-1].date()}.", ""]
    rows, summary = [], {"pair": pair}
    for label, factory, grid in FAMILIES:
        wf = walk_forward(research, factory, grid, n_folds=4, costs=costs)
        oos = wf.oos_returns
        bh_r = bh.returns.reindex(oos.index).fillna(0.0)
        s, b = _stats(oos, ppy), _stats(bh_r, ppy)
        boot = block_bootstrap_sharpe_diff(oos, bh_r, ppy)
        tv = pd.Series(wf.trial_sharpes).var() / ppy
        dsr = deflated_sharpe_ratio(oos, n_trials=n_trials_total, trials_sr_var=float(tv))
        # nombre d'ordres OOS approximatif : changements d'exposition
        rows.append({"famille": label, "periode_OOS": f"{oos.index[0].date()} → {oos.index[-1].date()}",
                     "strat_total": _pct(s["total"]), "B&H_total": _pct(b["total"]),
                     "strat_sharpe": f"{s['sharpe']:.2f}", "B&H_sharpe": f"{b['sharpe']:.2f}",
                     "strat_maxDD": _pct(s["mdd"]), "B&H_maxDD": _pct(b["mdd"]),
                     "diff_sharpe_IC90": f"{boot['diff']} [{boot['ic90'][0]} ; {boot['ic90'][1]}]",
                     "P(strat>B&H)": boot["p_a_gt_b"], "DSR": f"{dsr:.2f}",
                     "params_choisis": ", ".join(str(c["param"]) for c in wf.chosen)})
        summary[label] = {"oos": s, "bh": b, "boot": boot, "dsr": dsr, "chosen": [c["param"] for c in wf.chosen]}
    out += [_md_table(rows, list(rows[0].keys())), ""]

    # Candidat déclaré a priori (avant consultation du holdout) : SMA 50, bande 2 %, sur toute la partie recherche
    fixed = SMATrend(*FIXED_CANDIDATE)
    fr = run_backtest(research, fixed, costs=costs).returns.iloc[1:]
    br = bh.returns.reindex(fr.index).fillna(0.0)
    fs, fb = _stats(fr, ppy), _stats(br, ppy)
    boot = block_bootstrap_sharpe_diff(fr, br, ppy)
    trial_sr = []
    for _, factory, grid in FAMILIES:
        for p in grid:
            trial_sr.append(sharpe(run_backtest(research, factory(p), costs=costs).returns, ppy))
    dsr = deflated_sharpe_ratio(fr, n_trials=n_trials_total, trials_sr_var=float(pd.Series(trial_sr).var() / ppy))
    summary["fixe"] = {"strat": fs, "bh": fb, "boot": boot, "dsr": dsr}
    out += [f"Candidat fixé a priori SMA{FIXED_CANDIDATE} sur toute la partie recherche : total {_pct(fs['total'])} "
            f"(B&H {_pct(fb['total'])}), Sharpe {fs['sharpe']:.2f} (B&H {fb['sharpe']:.2f}), max DD {_pct(fs['mdd'])} "
            f"(B&H {_pct(fb['mdd'])}), diff Sharpe {boot['diff']} IC90 {boot['ic90']}, DSR {dsr:.2f}.", ""]

    if use_holdout:
        hrows = [summarize(run_backtest(holdout, BuyAndHold(), costs=costs))]
        for label, factory, grid in FAMILIES:
            p, _ = _best_param(research, factory, grid, costs)
            strat = factory(p)
            lb = int(getattr(strat, "lookback", 1)) + 1
            full = pd.concat([research.iloc[-lb:], holdout]).reset_index(drop=True)
            res = run_backtest(full, strat, costs=costs, warmup=lb)
            sm = summarize(res)
            sm["strategie"] = f"{label} {p} (gelé)"
            hrows.append(sm)
            summary[f"holdout_{label}"] = sm
        lb = FIXED_CANDIDATE[0] + 1
        full = pd.concat([research.iloc[-lb:], holdout]).reset_index(drop=True)
        sm = summarize(run_backtest(full, SMATrend(*FIXED_CANDIDATE), costs=costs, warmup=lb))
        sm["strategie"] = f"SMA {FIXED_CANDIDATE} fixé a priori"
        hrows.append(sm)
        summary["holdout_fixe"] = sm
        summary["holdout_bh"] = hrows[0]
        out += ["### Holdout (consulté une seule fois)", "",
                _md_table(hrows, ["strategie", "rendement_total_pct", "cagr_pct", "sharpe", "max_drawdown_pct", "nb_ordres",
                                  "frais_payes", "exposition_moyenne_pct"]), ""]
    return out, summary


def fee_sensitivity(pair: str, bars: pd.DataFrame) -> list[dict]:
    research, _ = split_holdout(bars, 0.2)
    rows = []
    for fee in ("0", "0.0010", "0.0040", "0.0080"):
        c = CostModel(fee=Decimal(fee))
        for strat in (SMATrend(50, 0.02), TSMomentum(20)):
            s = summarize(run_backtest(research, strat, costs=c))
            rows.append({"paire": pair, "frais_par_ordre": f"{100 * float(fee):.2f} %", "strategie": s["strategie"],
                         "rendement_total_pct": s["rendement_total_pct"], "sharpe": s["sharpe"],
                         "nb_ordres": s["nb_ordres"], "frais_payes": s["frais_payes"]})
    return rows


def intraday_cost_ratio(bars: pd.DataFrame, round_trip: float) -> dict:
    """Part des bougies dont le mouvement |close/open - 1| dépasse le coût d'un aller-retour."""
    m = (bars["close"] / bars["open"] - 1).abs()
    return {"n": len(m), "mediane_mouvement": float(m.median()), "part_au_dessus_cout": float((m > round_trip).mean())}


def run_long_report(series: dict[str, pd.DataFrame], costs: CostModel, use_holdout: bool = False) -> tuple[str, list[dict]]:
    n_total = N_TRIALS_PER_PAIR * len(series)
    lines = ["# Rapport de recherche sur données Kraken réelles (journalier)", "",
             f"Coûts par ordre : frais {costs.fee if costs.fee is not None else 'grille palier 1 (0,80 % taker)'}, "
             f"demi-spread {costs.half_spread}, slippage {costs.slippage}. Exécution à l'ouverture suivante.",
             f"Essais comptés pour le Deflated Sharpe : {n_total} ({N_TRIALS_PER_PAIR} par paire).", ""]
    summaries = []
    for pair, bars in series.items():
        sec, sm = analyse_pair(pair, bars, costs, n_total, use_holdout)
        lines += sec
        summaries.append(sm)
    rows = []
    for pair, bars in series.items():
        rows += fee_sensitivity(pair, bars)
    lines += ["## Sensibilité aux frais (partie recherche, paramètres fixés a priori)", "", _md_table(rows, list(rows[0].keys())), ""]
    return "\n".join(lines), summaries
