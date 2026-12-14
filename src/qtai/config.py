"""Configuration et garde-fous du mode de fonctionnement.

Ce socle ne contient AUCUN code d'accès aux endpoints privés de Kraken.
Le mode réel est volontairement non implémenté : toute tentative lève une erreur.
"""
from __future__ import annotations

import enum
import os
from dataclasses import dataclass
from pathlib import Path


class Mode(str, enum.Enum):
    SIMULATION = "simulation"
    LIVE = "live"


class LiveTradingForbidden(RuntimeError):
    """Levée dès qu'un composant tente une opération réelle dans ce socle."""


def current_mode() -> Mode:
    raw = os.environ.get("QTAI_MODE", Mode.SIMULATION.value).strip().lower()
    try:
        mode = Mode(raw)
    except ValueError as exc:
        raise ValueError(f"QTAI_MODE invalide: {raw!r}") from exc
    return mode


def assert_simulation() -> None:
    if current_mode() is not Mode.SIMULATION:
        raise LiveTradingForbidden(
            "Le trading réel n'est pas implémenté dans ce socle et requiert une validation explicite."
        )


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    state_dir: Path

    @classmethod
    def from_env(cls) -> "Settings":
        data = Path(os.environ.get("QTAI_DATA_DIR", "./data"))
        state = Path(os.environ.get("QTAI_STATE_DIR", "./state"))
        return cls(data_dir=data, state_dir=state)
