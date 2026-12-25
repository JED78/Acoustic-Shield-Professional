"""Modo Descanso (Sleep Mode) — controles de ambientes suaves, temporizador
y apagado progresivo para sesiones de audio nocturnas."""

from __future__ import annotations

from .engine import SleepModeEngine
from .models import SLEEP_VERSION, SleepConfig, SleepSession, SleepState

__all__ = [
    "SleepConfig",
    "SleepSession",
    "SleepState",
    "SleepModeEngine",
    "SLEEP_VERSION",
]
