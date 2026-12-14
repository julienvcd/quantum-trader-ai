"""Interface de stratégie commune au backtest et au paper trading.

`target(history)` reçoit UNIQUEMENT des bougies clôturées (index croissant),
et renvoie l'exposition cible en fraction du capital, dans [0, 1].
"""
from __future__ import annotations

from typing import Protocol

import pandas as pd


class Strategy(Protocol):
    name: str
    lookback: int

    def target(self, history: pd.DataFrame) -> float: ...
