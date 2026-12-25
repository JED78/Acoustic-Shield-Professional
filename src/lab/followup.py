"""Registro de seguimiento del efecto residual (T7.3)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

ALLOWED_MINUTES = (5, 15, 30, 60)


@dataclass
class FollowUpRecord:
    """Valoración de efecto residual transcurridos X minutos tras la sesión."""

    trial: str  # "A", "B" o "control"
    minutes_after: int  # 5, 15, 30 o 60
    timestamp: str
    annoyance: float = 0.0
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
    def from_dict(data: dict[str, Any]) -> FollowUpRecord:
        defaults = {
            "trial": "",
            "minutes_after": 5,
            "timestamp": "",
            "annoyance": 0.0,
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
        return FollowUpRecord(**{k: merged[k] for k in FollowUpRecord.__dataclass_fields__})

    def is_valid_interval(self) -> bool:
        return self.minutes_after in ALLOWED_MINUTES


def blank_followup(trial: str, minutes_after: int) -> FollowUpRecord:
    return FollowUpRecord(
        trial=trial,
        minutes_after=minutes_after,
        timestamp="",
        annoyance=0.0,
        comfort=0.0,
        relaxation=0.0,
        concentration=0.0,
        sleep_quality=0.0,
        duration_rating=0.0,
        adverse_effects="",
        observations="",
    )
