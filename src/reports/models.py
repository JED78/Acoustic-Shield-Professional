"""Modelo de informes de investigación y laboratorio (T12.1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

REPORT_VERSION = "1.0.0"


@dataclass
class ComfortPoint:
    """Punto de comodidad en el tiempo para evolución."""

    timestamp: str
    trial: str
    comfort: float


@dataclass
class Report:
    """Informe consolidado de sesiones de laboratorio (T12.1)."""

    version: str = REPORT_VERSION
    title: str = "Informe de Investigación A/B"
    period_start: str = ""
    period_end: str = ""
    n_sessions: int = 0
    profiles_used: list[str] = field(default_factory=list)
    rating_stats: dict[str, dict[str, Any]] = field(default_factory=dict)
    trial_stats: dict[str, dict[str, dict[str, Any]]] = field(default_factory=dict)
    comfort_evolution: list[ComfortPoint] = field(default_factory=list)
    duration_stats: dict[str, Any] = field(default_factory=dict)
    adverse_effects: dict[str, Any] = field(default_factory=dict)
    comparison_ab: dict[str, float] = field(default_factory=dict)
    observations: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "title": self.title,
            "period_start": self.period_start,
            "period_end": self.period_end,
            "n_sessions": self.n_sessions,
            "profiles_used": list(self.profiles_used),
            "rating_stats": dict(self.rating_stats),
            "trial_stats": {k: dict(v) for k, v in self.trial_stats.items()},
            "comfort_evolution": [
                {"timestamp": p.timestamp, "trial": p.trial, "comfort": p.comfort}
                for p in self.comfort_evolution
            ],
            "duration_stats": dict(self.duration_stats),
            "adverse_effects": dict(self.adverse_effects),
            "comparison_ab": dict(self.comparison_ab),
            "observations": list(self.observations),
            "limitations": list(self.limitations),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Report:
        ce = [
            ComfortPoint(
                timestamp=str(p.get("timestamp", "")),
                trial=str(p.get("trial", "")),
                comfort=float(p.get("comfort", 0.0)),
            )
            for p in (data.get("comfort_evolution", []) or [])
        ]
        return cls(
            version=str(data.get("version", REPORT_VERSION)),
            title=str(data.get("title", "Informe de Investigación A/B")),
            period_start=str(data.get("period_start", "")),
            period_end=str(data.get("period_end", "")),
            n_sessions=int(data.get("n_sessions", 0)),
            profiles_used=[str(p) for p in (data.get("profiles_used", []) or [])],
            rating_stats=dict(data.get("rating_stats", {}) or {}),
            trial_stats={k: dict(v) for k, v in (data.get("trial_stats", {}) or {}).items()},
            comfort_evolution=ce,
            duration_stats=dict(data.get("duration_stats", {}) or {}),
            adverse_effects=dict(data.get("adverse_effects", {}) or {}),
            comparison_ab={k: float(v) for k, v in (data.get("comparison_ab", {}) or {}).items()},
            observations=[str(o) for o in (data.get("observations", []) or [])],
            limitations=[str(limitation) for limitation in (data.get("limitations", []) or [])],
        )
