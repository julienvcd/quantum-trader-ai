"""Rapport de recherche reproductible : références vs stratégies de tendance,
net de frais, walk-forward hors échantillon, holdout final optionnel."""
from __future__ import annotations

from decimal import Decimal

import pandas as pd

from .backtest.costs import CostModel
from .backtest.engine import run_backtest
from .backtest.metrics import block_bootstrap_sharpe_diff, deflated_sharpe_ratio, periods_per_year, sharpe, summarize
from .backtest.walkforward import split_holdout, walk_forward
from .strategies.baselines import BuyAndHold, SMATrend, TSMomentum

SMA_GRID = [(n, b) for n in (10, 20, 50, 100, 200) for b in (0.0, 0.02, 0.05)]
MOM_GRID = [5, 10, 20, 30, 60, 90]


def _md_table(rows: list[dict], cols: list[str]) -> str:
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(out)


def run_report(bars: pd.DataFrame, pair: str, interval_min: int, costs: CostModel | None = None,
               holdout_frac: float = 0.2, use_holdout: bool = False, n_folds: int = 4) -> str:
    costs = costs or CostModel()
    research, holdout = split_holdout(bars, holdout_frac)
    lines = [f"# Rapport de recherche {pair} ({interval_min} min)", "",
             f"Données : {len(bars)} bougies, du {bars['open_time'].iloc[0]} au {bars['close_time'].iloc[-1]}.",
             f"Partie recherche : {len(research)} bougies ; holdout final réservé : {len(holdout)} bougies "
             f"({'ÉVALUÉ' if use_holdout else 'non consulté'}).",
             f"Coûts : frais {'grille Kraken palier selon volume 30 j' if costs.fee is None else costs.fee}, "
             f"demi-spread {costs.half_spread}, slippage {costs.slippage}, ordres taker.", "",
             "Simulation sur bougies : exécution à l'ouverture suivante. Ce n'est pas une simulation tick par tick.", ""]

    # 1. In-sample complet (descriptif uniquement : biaisé par construction pour les grilles)
    cols = ["strategie", "rendement_total_pct", "cagr_pct", "rendement_moyen_jour_pct", "sharpe", "max_drawdown_pct",
            "nb_ordres", "frais_payes", "slippage_spread_payes", "exposition_moyenne_pct"]
    rows = [summarize(run_backtest(research, BuyAndHold(), costs=costs))]
    for n, b in [(50, 0.0), (50, 0.02), (200, 0.0)]:
        rows.append(summarize(run_backtest(research, SMATrend(n, b), costs=costs)))
    rows.append(summarize(run_backtest(research, TSMomentum(30), costs=costs)))
    lines += ["## 1. Partie recherche, paramètres fixés a priori (descriptif)", "", _md_table(rows, cols), ""]

    # 2. Walk-forward hors échantillon
    ppy = periods_per_year(pd.DatetimeIndex(research["close_time"]))
    lines += ["## 2. Walk-forward hors échantillon", ""]
    bh = run_backtest(research, BuyAndHold(), costs=costs)
    all_trials: list[float] = []
    for label, factory, grid in [("SMA tendance", lambda p: SMATrend(p[0], p[1]), SMA_GRID),
                                 ("Momentum", lambda p: TSMomentum(p), MOM_GRID)]:
        wf = walk_forward(research, factory, grid, n_folds=n_folds, costs=costs)
        all_trials += wf.trial_sharpes
        oos = wf.oos_returns
        bh_r = bh.returns.reindex(oos.index).fillna(0.0)
        eq = wf.equity()
        tot = eq.iloc[-1] / 1000 - 1
        bh_tot = (1 + bh_r).prod() - 1
        boot = block_bootstrap_sharpe_diff(oos, bh_r, ppy)
        trial_var = pd.Series(wf.trial_sharpes).var() / ppy if len(wf.trial_sharpes) > 1 else 0.0
        dsr = deflated_sharpe_ratio(oos, n_trials=len(grid), trials_sr_var=float(trial_var))
        lines += [f"### {label}", "",
                  f"- Rendement OOS chaîné : {100*tot:.2f} % (buy-and-hold même période : {100*bh_tot:.2f} %)",
                  f"- Sharpe OOS : {sharpe(oos, ppy):.2f} (buy-and-hold : {sharpe(bh_r, ppy):.2f})",
                  f"- Différence de Sharpe vs buy-and-hold : {boot['diff']} ; IC90 bootstrap par blocs {boot['ic90']} ; "
                  f"P(stratégie > B&H) = {boot['p_a_gt_b']}",
                  f"- Deflated Sharpe Ratio (P[Sharpe réel > 0], {len(grid)} essais) : {dsr:.3f}", "",
                  _md_table(wf.chosen, ["pli", "param", "sharpe_train", "test_debut", "test_fin"]), ""]

    # 3. Sensibilité aux frais
    lines += ["## 3. Sensibilité aux frais (SMA 50, bande 2 %)", ""]
    srows = []
    for fee in ("0", "0.0010", "0.0026", "0.0040", "0.0080"):
        c = CostModel(fee=Decimal(fee), half_spread=costs.half_spread, slippage=costs.slippage)
        s = summarize(run_backtest(research, SMATrend(50, 0.02), costs=c))
        s["frais_par_ordre"] = f"{100*float(fee):.2f} %"
        srows.append(s)
    lines += [_md_table(srows, ["frais_par_ordre", "rendement_total_pct", "sharpe", "max_drawdown_pct", "nb_ordres", "frais_payes"]), ""]

    if use_holdout:
        lines += ["## 4. Holdout final (évalué une seule fois)", ""]
        rows = [summarize(run_backtest(holdout, BuyAndHold(), costs=costs))]
        lines += [_md_table(rows, cols), ""]
    return "\n".join(lines)
