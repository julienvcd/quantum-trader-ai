"""Stratégies de référence. Leur rôle : fixer la barre que tout moteur
plus sophistiqué devra battre, net de frais et hors échantillon.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class BuyAndHold:
    name: str = "buy_and_hold"
    lookback: int = 1

    def target(self, history: pd.DataFrame) -> float:
        return 1.0


@dataclass
class Cash:
    name: str = "cash"
    lookback: int = 1

    def target(self, history: pd.DataFrame) -> float:
        return 0.0


@dataclass
class SMATrend:
    """Long si clôture > SMA(n) * (1 + band), sort si clôture < SMA(n) * (1 - band).

    La bande d'hystérésis limite les allers-retours, cruciaux quand un
    aller-retour taker coûte ~1,6 % au palier 1 Kraken.
    """

    n: int = 50
    band: float = 0.0
    name: str = field(default="")
    _state: float = field(default=0.0, repr=False)

    def __post_init__(self) -> None:
        if not self.name:
            self.name = f"sma_trend_{self.n}_b{self.band:g}"

    @property
    def lookback(self) -> int:
        return self.n

    def target(self, history: pd.DataFrame) -> float:
        closes = history["close"]
        if len(closes) < self.n:
            return 0.0
        sma = closes.iloc[-self.n:].mean()
        c = closes.iloc[-1]
        if c > sma * (1 + self.band):
            self._state = 1.0
        elif c < sma * (1 - self.band):
            self._state = 0.0
        return self._state

    def reset(self) -> None:
        self._state = 0.0


@dataclass
class TSMomentum:
    """Momentum en série temporelle : long si le rendement sur n bougies est > 0."""

    n: int = 30
    name: str = field(default="")

    def __post_init__(self) -> None:
        if not self.name:
            self.name = f"tsmom_{self.n}"

    @property
    def lookback(self) -> int:
        return self.n + 1

    def target(self, history: pd.DataFrame) -> float:
        c = history["close"]
        if len(c) <= self.n:
            return 0.0
        return 1.0 if c.iloc[-1] > c.iloc[-1 - self.n] else 0.0

    def reset(self) -> None:
        pass
