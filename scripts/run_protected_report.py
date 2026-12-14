"""Rapport « exposition protégée » sur données Kraken réelles (journalier échantillonné).

Usage : python scripts/run_protected_report.py --data data --out reports/exposition_protegee.md
Prérequis : qtai fetch-daily-sampled pour XBTEUR, ETHEUR, SOLEUR.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from decimal import Decimal

from qtai.backtest.costs import CostModel
from qtai.backtest.engine import run_backtest
from qtai.backtest.metrics import deflated_sharpe_ratio, max_drawdown, sharpe
from qtai.backtest.walkforward import split_holdout
from qtai.research import _md_table
from qtai.research_long import FAMILIES
from qtai.data import storage
from qtai.data.sampled import day_prices_to_bars
from qtai.portfolio.instruments import DEFAULT_INSTRUMENTS
from qtai.portfolio.research import _pct, compare, drawdown_episodes

PAIRS = ["XBTEUR", "ETHEUR", "SOLEUR"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data"); ap.add_argument("--out", default="exposition_protegee.md")
    a = ap.parse_args()
    bars = {p: day_prices_to_bars(storage.load(Path(a.data), "day_prices", p).rename(columns={"open_time": "day"})) for p in PAIRS}
    inst = DEFAULT_INSTRUMENTS
    warm = pd.Timedelta(days=62)
    two = {p: bars[p] for p in ("XBTEUR", "ETHEUR")}
    research, _ = split_holdout(bars["XBTEUR"], 0.2)
    cut = research["open_time"].iloc[-1]
    start2 = max(b["open_time"].iloc[0] for b in two.values()) + warm
    start3 = max(b["open_time"].iloc[0] for b in bars.values()) + warm
    lines = ["# Exposition crypto protégée : rapport sur données Kraken réelles", "",
             "Stratégie : SMA(50) avec bande de 2 % par paire, décision journalière à la clôture (minuit UTC), "
             "exécution à l'ouverture suivante ; poche en cash quand le filtre est négatif ; rééquilibrage seulement "
             "si l'écart atteint 10 points (ou entrée/sortie complète). Capital 1 000 €. Minimums Kraken appliqués.", "",
             "Exécution « taker » (prudente) : 0,80 % + demi-spread 1 pb + slippage 5 pb par ordre. "
             "« maker » (optimiste) : 0,40 % au prix d'ouverture, en supposant tous les ordres limites exécutés.", "",
             "**Avertissement** : toutes ces données ont déjà été vues (le holdout a été consulté le 2026-12-14). "
             "Ce rapport est descriptif, il ne constitue pas un test hors échantillon vierge.", ""]
    secs = [("A. BTC + ETH, toute la période", two, start2, None),
            (f"B. BTC + ETH, partie recherche seule (jusqu'au {cut.date()})", two, start2, cut),
            (f"C. BTC + ETH, après la partie recherche (depuis le {cut.date()}, déjà vue)", two, cut, None),
            ("D. BTC + ETH + SOL (depuis l'arrivée de SOL)", bars, start3, None)]
    summaries = {}
    for label, b, s, e in secs:
        out, sm = compare(b, inst, s, e, label)
        lines += out
        summaries[label] = sm
    # Deflated Sharpe : 63 essais du rapport précédent + 2 variantes de portefeuille.
    # Variance des Sharpe d'essais : celle des 21 essais SMA/momentum sur BTC (même famille de règles).
    btc = bars["XBTEUR"]
    trial_sr = []
    for _, factory, grid in FAMILIES:
        for prm in grid:
            trial_sr.append(sharpe(run_backtest(btc, factory(prm), costs=CostModel(fee=Decimal("0.008"))).returns, 365.0))
    tv = float(pd.Series(trial_sr).var() / 365.0)
    drows = []
    for label, *_ in secs:
        r = summaries[label]["_runs"]["protégé equal (taker)"].returns
        drows.append({"période": label,
                      "DSR (65 essais)": f"{deflated_sharpe_ratio(r, 65, tv):.2f}"})
    lines += ["## Deflated Sharpe (protégé équipondéré, taker)", "",
              "Probabilité que le vrai Sharpe soit positif après correction pour 65 essais. "
              "Attention : ce n'est PAS un test contre le buy-and-hold, et SMA(50, 2 %) a été choisie après avoir vu ces données.", "",
              _md_table(drows, ["période", "DSR (65 essais)"]), ""]
    # Rendement par année civile
    ra = summaries[secs[0][0]]["_runs"]
    yrows = []
    for y in range(2016, 2027):
        row = {"année": y}
        for name in ("B&H (taker)", "protégé equal (taker)"):
            e = ra[name].equity
            e = e[e.index.year == y]
            prev = ra[name].equity[ra[name].equity.index.year < y]
            base = prev.iloc[-1] if len(prev) else e.iloc[0]
            row[name] = _pct(e.iloc[-1] / base - 1, 0)
            row[f"max DD {name.split(' ')[0]}"] = _pct(max_drawdown(e / base), 0)
        yrows.append(row)
    lines += ["## Année par année (BTC + ETH, taker)", "", _md_table(yrows, list(yrows[0].keys())), ""]
    # Durée de paper trading utile
    smA = summaries[secs[0][0]]
    eqA = smA["_runs"]["B&H (taker)"].equity
    yearsA = smA["B&H (taker)"]["annees"]
    eps = drawdown_episodes(eqA, 0.30)
    rate = smA["protégé equal (taker)"]["ordres_par_an"]
    lines += ["## Combien de temps de paper trading serait significatif ?", "",
              f"- Le portefeuille protégé passe en moyenne **{rate:.0f} ordres par an** (toutes paires). "
              f"Trois mois de paper trading donnent donc environ {rate / 4:.0f} ordres : assez pour valider l'exécution "
              "(ordres limites exécutés ou non, frais réels, minimums, robustesse aux pannes), pas pour juger la stratégie.",
              f"- La protection ne se juge que pendant une vraie chute. Sur {yearsA:.1f} ans, le buy-and-hold BTC+ETH a connu "
              f"{len(eps)} chutes de plus de 30 %, soit une tous les {yearsA / max(len(eps), 1):.1f} ans environ. "
              "Un paper trading de quelques mois a de bonnes chances de n'en contenir aucune.",
              "- Le paper trading ne peut donc pas confirmer la protection : il confirme que le système fait en conditions "
              "réelles ce que fait le backtest. La preuve de la protection reste historique, avec un petit nombre d'épisodes.", ""]
    Path(a.out).write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
