"""Modelos de datos para Smart Presets (T8.1-T8.2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PreferenceProfile:
    """Preferencias y comportamiento del usuario (local, no enviado a ningún servidor)."""

    user_preferences: dict[str, float] = field(default_factory=dict)
    """Peso de preferencia por fuente (0.0..1.0)."""

    ratings: dict[str, float] = field(default_factory=dict)
    """Valoración 0-10 por id de perfil."""

    history: list[str] = field(default_factory=list)
    """Ids de perfiles usados, en orden de uso."""

    durations: dict[str, float] = field(default_factory=dict)
    """Duración preferida (segundos) por id de perfil."""

    last_used: dict[str, float] = field(default_factory=dict)
    """Timestamp (monotónico) del último uso por id de perfil."""

    def to_dict(self) -> dict[str, Any]:
        return {
            "user_preferences": dict(self.user_preferences),
            "ratings": dict(self.ratings),
            "history": list(self.history),
            "durations": dict(self.durations),
            "last_used": dict(self.last_used),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PreferenceProfile:
        return cls(
            user_preferences={
                str(k): float(v) for k, v in (data.get("user_preferences") or {}).items()
            },
            ratings={str(k): float(v) for k, v in (data.get("ratings") or {}).items()},
            history=[str(h) for h in (data.get("history") or [])],
            durations={str(k): float(v) for k, v in (data.get("durations") or {}).items()},
            last_used={str(k): float(v) for k, v in (data.get("last_used") or {}).items()},
        )


@dataclass
class PresetRecommendation:
    """Una recomendación de preset con su explicación (opcional)."""

    profile_id: str
    profile_name: str
    score: float
    reason: str
    applicable: bool = True
    safety_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "profile_name": self.profile_name,
            "score": float(self.score),
            "reason": self.reason,
            "applicable": bool(self.applicable),
            "safety_notes": list(self.safety_notes),
        }
