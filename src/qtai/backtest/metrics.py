"""Indicateurs de performance nets de frais et tests de robustesse."""
from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np
import pandas as pd

from .engine import BacktestResult

_N = NormalDist()


def periods_per_year(index: pd.DatetimeIndex) -> float:
    if len(index) < 2:
        return 365.0
    step = pd.Series(index).diff().median()
    return pd.Timedelta(days=365) / step  # crypto : 24/7


def max_drawdown(equity: pd.Series) -> float:
    peak = equity.cummax()
    return float((equity / peak - 1.0).min()) if len(equity) else 0.0


def sharpe(returns: pd.Series, ppy: float) -> float:
    sd = returns.std(ddof=1)
    if not sd or np.isnan(sd):
        return 0.0
    return float(returns.mean() / sd * math.sqrt(ppy))


def summarize(res: BacktestResult) -> dict:
    eq = res.equity
    r = res.returns
    ppy = periods_per_year(eq.index)
    years = max((eq.index[-1] - eq.index[0]) / pd.Timedelta(days=365), 1e-9) if len(eq) > 1 else 1e-9
    total = eq.iloc[-1] / res.initial_cash - 1.0
    cagr = (eq.iloc[-1] / res.initial_cash) ** (1 / years) - 1.0 if eq.iloc[-1] > 0 else -1.0
    days = max(years * 365, 1e-9)
    downside = r[r < 0].std(ddof=1)
    turnover = sum(float(f.notional) for f in res.fills) / res.initial_cash
    mdd = max_drawdown(eq)
    return {
        "strategie": res.strategy,
        "debut": eq.index[0].isoformat() if len(eq) else None,
        "fin": eq.index[-1].isoformat() if len(eq) else None,
        "capital_final": round(float(eq.iloc[-1]), 2),
        "rendement_total_pct": round(100 * total, 2),
        "cagr_pct": round(100 * cagr, 2),
        "rendement_moyen_jour_pct": round(100 * ((1 + total) ** (1 / days) - 1), 4) if total > -1 else -100.0,
        "volatilite_annuelle_pct": round(100 * r.std(ddof=1) * math.sqrt(ppy), 2),
        "sharpe": round(sharpe(r, ppy), 3),
        "sortino": round(float(r.mean() / downside * math.sqrt(ppy)), 3) if downside and not np.isnan(downside) else 0.0,
        "max_drawdown_pct": round(100 * mdd, 2),
        "calmar": round(cagr / abs(mdd), 3) if mdd < 0 else None,
        "nb_ordres": len(res.fills),
        "rotation_x_capital": round(turnover, 2),
        "frais_payes": round(res.fees_paid, 2),
        "slippage_spread_payes": round(res.slippage_paid, 2),
        "exposition_moyenne_pct": round(100 * float(res.exposure.mean()), 1),
    }


def block_bootstrap_sharpe_diff(r_a: pd.Series, r_b: pd.Series, ppy: float, block: int = 20, n: int = 2000, seed: int = 7) -> dict:
    """IC à 90 % de Sharpe(a) - Sharpe(b) par bootstrap par blocs circulaires
    (préserve l'autocorrélation et la dépendance entre les deux séries)."""
    a, b = r_a.to_numpy(), r_b.to_numpy()
    T = len(a)
    if T < 2 * block:
        return {"diff": float("nan"), "ic90": (float("nan"), float("nan")), "p_a_gt_b": float("nan")}
    rng = np.random.default_rng(seed)
    nb = math.ceil(T / block)
    diffs = np.empty(n)
    for k in range(n):
        starts = rng.integers(0, T, nb)
        idx = (starts[:, None] + np.arange(block)[None, :]).ravel()[:T] % T
        sa, sb = a[idx], b[idx]
        da = sa.mean() / sa.std(ddof=1) if sa.std(ddof=1) > 0 else 0.0
        db = sb.mean() / sb.std(ddof=1) if sb.std(ddof=1) > 0 else 0.0
        diffs[k] = (da - db) * math.sqrt(ppy)
    obs = sharpe(r_a, ppy) - sharpe(r_b, ppy)
    return {"diff": round(obs, 3), "ic90": (round(float(np.quantile(diffs, 0.05)), 3), round(float(np.quantile(diffs, 0.95)), 3)),
            "p_a_gt_b": round(float((diffs > 0).mean()), 3)}


def deflated_sharpe_ratio(returns: pd.Series, n_trials: int, trials_sr_var: float) -> float:
    """Deflated Sharpe Ratio (Bailey & López de Prado, 2014), par période.

    Probabilité que le vrai Sharpe soit > 0 après correction pour le nombre
    d'essais, l'asymétrie et l'aplatissement. `trials_sr_var` : variance des
    Sharpe (par période) des essais. Hypothèses : rendements stationnaires.
    """
    r = returns.dropna()
    T = len(r)
    if T < 10 or r.std(ddof=1) == 0:
        return float("nan")
    sr = r.mean() / r.std(ddof=1)
    skew = float(r.skew())
    kurt = float(r.kurt()) + 3.0
    if n_trials > 1 and trials_sr_var > 0:
        g = 0.5772156649
        sr0 = math.sqrt(trials_sr_var) * ((1 - g) * _N.inv_cdf(1 - 1 / n_trials) + g * _N.inv_cdf(1 - 1 / (n_trials * math.e)))
    else:
        sr0 = 0.0
    denom = math.sqrt(max(1e-12, 1 - skew * sr + (kurt - 1) / 4 * sr**2))
    return float(_N.cdf((sr - sr0) * math.sqrt(T - 1) / denom))
