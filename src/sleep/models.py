"""Modelos de configuración y sesión para Modo Descanso (Sleep Mode)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

SLEEP_VERSION = "1.0.0"

# Fuentes ambientales suaves recomendadas para modo descanso
DEFAULT_SLEEP_SOURCES = ["rain", "ocean", "wind", "forest", "ambient"]
DEFAULT_SLEEP_PROPORTIONS = {
    "rain": 0.3,
    "ocean": 0.25,
    "wind": 0.2,
    "forest": 0.15,
    "ambient": 0.1,
}


@dataclass
class SleepConfig:
    """Configuración del modo descanso."""

    profile_id: str = ""
    duration_s: float = 3600.0  # 1 hora por defecto
    fade_out_s: float = 300.0  # 5 minutos de fade-out
    night_mode: bool = True
    brightness: float = 0.2  # 0.0 - 1.0
    master_volume: float = 0.3  # 0.0 - 1.0, volumen inicial bajo
    ambient_sources: list[str] = field(default_factory=lambda: list(DEFAULT_SLEEP_SOURCES))
    proportions: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_SLEEP_PROPORTIONS))

    def __post_init__(self) -> None:
        if self.duration_s <= 0:
            raise ValueError("duration_s debe ser > 0")
        if self.fade_out_s < 0:
            raise ValueError("fade_out_s no puede ser negativo")
        if self.fade_out_s > self.duration_s:
            raise ValueError("fade_out_s no puede exceder duration_s")
        if not 0.0 <= self.brightness <= 1.0:
            raise ValueError("brightness debe estar en [0.0, 1.0]")
        if not 0.0 <= self.master_volume <= 1.0:
            raise ValueError("master_volume debe estar en [0.0, 1.0]")

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "duration_s": float(self.duration_s),
            "fade_out_s": float(self.fade_out_s),
            "night_mode": bool(self.night_mode),
            "brightness": float(self.brightness),
            "master_volume": float(self.master_volume),
            "ambient_sources": list(self.ambient_sources),
            "proportions": {str(k): float(v) for k, v in self.proportions.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SleepConfig:
        return cls(
            profile_id=str(data.get("profile_id", "")),
            duration_s=float(data.get("duration_s", 3600.0)),
            fade_out_s=float(data.get("fade_out_s", 300.0)),
            night_mode=bool(data.get("night_mode", True)),
            brightness=float(data.get("brightness", 0.2)),
            master_volume=float(data.get("master_volume", 0.3)),
            ambient_sources=[
                str(s) for s in data.get("ambient_sources", DEFAULT_SLEEP_SOURCES) or []
            ],
            proportions={str(k): float(v) for k, v in (data.get("proportions", {}) or {}).items()},
        )


class SleepState:
    """Estados posibles de la sesión de descanso."""

    IDLE = "idle"
    PLAYING = "playing"
    FADING = "fading"
    STOPPED = "stopped"
    COMPLETED = "completed"


@dataclass
class SleepSession:
    """Estado actual de una sesión de modo descanso."""

    config: SleepConfig
    started_at: str = field(default_factory=lambda: datetime.now().isoformat())
    elapsed_s: float = 0.0
    state: str = SleepState.IDLE
    current_volume: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "config": self.config.to_dict(),
            "started_at": self.started_at,
            "elapsed_s": float(self.elapsed_s),
            "state": self.state,
            "current_volume": float(self.current_volume),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SleepSession:
        cfg_data = data.get("config", {})
        config = SleepConfig.from_dict(cfg_data)
        return cls(
            config=config,
            started_at=str(data.get("started_at", datetime.now().isoformat())),
            elapsed_s=float(data.get("elapsed_s", 0.0)),
            state=str(data.get("state", SleepState.IDLE)),
            current_volume=float(data.get("current_volume", 0.0)),
        )
