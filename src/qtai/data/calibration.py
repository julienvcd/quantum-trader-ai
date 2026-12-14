"""Calibrage des coûts d'exécution à partir du carnet réel enregistré.

On mesure, pour un ordre au marché de taille donnée, le coût total par rapport
au mid : demi-spread + impact (parcours des niveaux du carnet). Ce coût
remplace les hypothèses forfaitaires du `CostModel` (frais exclus).
"""
from __future__ import annotations

from decimal import Decimal

import pandas as pd

from ..exchange.orderbook import OrderBook


def market_impact_bps(book: OrderBook, notional: Decimal, side: str) -> float | None:
    """Coût en points de base vs mid d'un ordre au marché de `notional` (devise de cotation).
    None si la profondeur visible ne suffit pas (on ne l'extrapole pas)."""
    mid = book.mid()
    if mid is None or mid <= 0:
        return None
    levels = sorted(book.asks.items()) if side == "buy" else sorted(book.bids.items(), reverse=True)
    remaining, qty_total, cost_total = Decimal(notional), Decimal(0), Decimal(0)
    for price, qty in levels:
        take_notional = min(remaining, price * qty)
        q = take_notional / price
        qty_total += q
        cost_total += take_notional
        remaining -= take_notional
        if remaining <= 0:
            break
    if remaining > 0 or qty_total == 0:
        return None
    avg = cost_total / qty_total
    sign = 1 if side == "buy" else -1
    return float(sign * (avg - mid) / mid * 10_000)


def sample_book(book: OrderBook, ts: pd.Timestamp, notionals=(Decimal("100"), Decimal("1000"))) -> dict | None:
    bb, ba, mid = book.best_bid(), book.best_ask(), book.mid()
    if mid is None or book.is_crossed():
        return None
    row = {"symbol": book.symbol, "received_time": ts, "bid": float(bb), "ask": float(ba),
           "half_spread_bps": float((ba - bb) / 2 / mid * 10_000)}
    for n in notionals:
        row[f"impact_buy_{int(n)}_bps"] = market_impact_bps(book, n, "buy")
        row[f"impact_sell_{int(n)}_bps"] = market_impact_bps(book, n, "sell")
    return row


def calibrate(samples: pd.DataFrame, notional: int = 1000) -> pd.DataFrame:
    """Statistiques par symbole et recommandation (en fraction) pour CostModel.

    Recommandation prudente : half_spread = médiane du demi-spread,
    slippage = p90 de (impact - demi-spread), plancher à 0.
    """
    rows = []
    for sym, g in samples.groupby("symbol"):
        imp = pd.concat([g[f"impact_buy_{notional}_bps"], g[f"impact_sell_{notional}_bps"]]).dropna()
        extra = (imp - pd.concat([g["half_spread_bps"], g["half_spread_bps"]]).loc[imp.index]).clip(lower=0) if len(imp) else imp
        rows.append({
            "symbol": sym, "echantillons": len(g),
            "periode": f"{g['received_time'].min()} -> {g['received_time'].max()}",
            "demi_spread_median_bps": round(g["half_spread_bps"].median(), 3),
            "demi_spread_p90_bps": round(g["half_spread_bps"].quantile(0.9), 3),
            f"impact_{notional}_median_bps": round(imp.median(), 3) if len(imp) else None,
            f"impact_{notional}_p99_bps": round(imp.quantile(0.99), 3) if len(imp) else None,
            "profondeur_insuffisante_pct": round(100 * (1 - len(imp) / (2 * len(g))), 2),
            "reco_half_spread": round(g["half_spread_bps"].median() / 10_000, 6),
            "reco_slippage": round(float(extra.quantile(0.9)) / 10_000, 6) if len(extra) else None,
        })
    return pd.DataFrame(rows)
