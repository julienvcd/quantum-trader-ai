"""Rapport sur données Kraken réelles : validation de l'échantillonnage + backtests.

Usage : python scripts/run_real_report.py --data data --out rapport.md [--holdout]
Prérequis : qtai fetch-ohlc (1440) et qtai fetch-daily-sampled pour chaque paire.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from qtai.backtest.costs import CostModel
from qtai.data import storage
from qtai.data.quality import check_ohlc
from qtai.data.sampled import day_prices_to_bars
from qtai.research import _md_table
from qtai.research_long import intraday_cost_ratio, run_long_report

PAIRS = ["XBTEUR", "ETHEUR", "SOLEUR"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data"); ap.add_argument("--out", default="rapport_reel.md")
    ap.add_argument("--holdout", action="store_true"); ap.add_argument("--json")
    a = ap.parse_args()
    a.data = Path(a.data)
    series, vrows, qrows = {}, [], []
    for pair in PAIRS:
        p = storage.load(a.data, "day_prices", pair).rename(columns={"open_time": "day"})
        bars = day_prices_to_bars(p)
        ohlc = storage.load(a.data, "ohlc", pair, 1440)
        m = p.merge(ohlc[["open_time", "open"]], left_on="day", right_on="open_time")
        dev = (m["price"] / m["open"] - 1).abs()
        vrows.append({"paire": pair, "jours_comparés": len(m), "écart_médian_pct": round(100 * dev.median(), 3),
                      "écart_p99_pct": round(100 * dev.quantile(0.99), 3), "écart_max_pct": round(100 * dev.max(), 3)})
        rep = check_ohlc(bars, 1440)
        qrows.append({"paire": pair, "jours": len(bars), "debut": bars["open_time"].iloc[0].date(),
                      "fin": bars["open_time"].iloc[-1].date(), "trous": rep.issues["gaps"],
                      "jours_manquants": sum(rep.details["gap_missing_bars"]), "délai_médian_1re_transaction_s": round(p["lag_s"].median(), 1),
                      "jours_délai>1h": int((p["lag_s"] > 3600).sum()), "rendements_extrêmes": rep.issues["return_outliers"]})
        series[pair] = bars
    md, summaries = run_long_report(series, CostModel(), use_holdout=a.holdout)
    head = ["## Données", "", "Historique journalier reconstruit par échantillonnage de /0/public/Trades à minuit UTC.", "",
            _md_table(qrows, list(qrows[0].keys())), "", "### Validation contre les bougies OHLC officielles Kraken (720 derniers jours)", "",
            "Écart entre le prix échantillonné et l'ouverture officielle de la bougie journalière :", "",
            _md_table(vrows, list(vrows[0].keys())), ""]
    irows = []
    for pair in PAIRS:
        for iv in (60, 240, 1440):
            b = storage.load(a.data, "ohlc", pair, iv)
            if b.empty:
                continue
            r = intraday_cost_ratio(b, 0.0172)
            irows.append({"paire": pair, "bougie_min": iv, "n": r["n"], "mouvement_médian_pct": round(100 * r["mediane_mouvement"], 2),
                          "part_bougies_>_1,72_%": f"{100 * r['part_au_dessus_cout']:.1f} %"})
    head += ["### Mouvement par bougie vs coût d'un aller-retour taker (1,72 %)", "", _md_table(irows, list(irows[0].keys())), ""]
    lines = md.split("\n")
    full = "\n".join(lines[:5] + head + lines[5:])
    Path(a.out).write_text(full)
    if a.json:
        Path(a.json).write_text(json.dumps(summaries, default=str, indent=1))
    print(full)


if __name__ == "__main__":
    main()
