"""Interface générique d'accès aux données publiques d'une plateforme.

Les opérations privées (soldes, ordres) seront ajoutées dans une interface
séparée, avec garde-fou de mode, quand le trading réel sera validé.
"""
from __future__ import annotations

from typing import Protocol

import pandas as pd


class PublicMarketData(Protocol):
    name: str

    def server_time(self) -> int: ...

    def system_status(self) -> str: ...

    def ohlc(self, pair: str, interval_min: int, since: int | None = None) -> tuple[pd.DataFrame, int]: ...

    def trades(self, pair: str, since: str | None = None, count: int = 1000) -> tuple[pd.DataFrame, str]: ...

    def depth(self, pair: str, count: int = 10) -> dict: ...
