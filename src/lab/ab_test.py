"""Modelo y gestión de pruebas A/B."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class TrialRecord:
    """Resultado de una prueba de una única reproducción."""

    timestamp: str
    trial: str  # "A", "B" o "control"
    sound_type: str
    config: str
    duration_s: float
    annoyance_before: float
    annoyance_after: float
    comfort: float = 0.0
    relaxation: float = 0.0
    concentration: float = 0.0
    sleep_quality: float = 0.0
    duration_rating: float = 0.0
    adverse_effects: str = ""
    observations: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(data: dict[str, Any]) -> TrialRecord:
        defaults = {
            "timestamp": "",
            "trial": "",
            "sound_type": "",
            "config": "",
            "duration_s": 0.0,
            "annoyance_before": 0.0,
            "annoyance_after": 0.0,
            "comfort": 0.0,
            "relaxation": 0.0,
            "concentration": 0.0,
            "sleep_quality": 0.0,
            "duration_rating": 0.0,
            "adverse_effects": "",
            "observations": "",
        }
        merged = dict(defaults)
        merged.update(data)
        return TrialRecord(**{k: merged[k] for k in TrialRecord.__dataclass_fields__})

    @property
    def annoyance_delta(self) -> float:
        return self.annoyance_after - self.annoyance_before


def blank_record(
    trial: str,
    sound_type: str,
    config: str,
    duration_s: float,
) -> TrialRecord:
    return TrialRecord(
        timestamp="",
        trial=trial,
        sound_type=sound_type,
        config=config,
        duration_s=duration_s,
        annoyance_before=0.0,
        annoyance_after=0.0,
        comfort=0.0,
        relaxation=0.0,
        concentration=0.0,
        sleep_quality=0.0,
        duration_rating=0.0,
        adverse_effects="",
        observations="",
    )
