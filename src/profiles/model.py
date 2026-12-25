"""Modelo de perfil acústico (T5.1).

Define la estructura de datos completa para un perfil de sesión:
id, nombre, descripción, fuentes, proporciones, DSP, ecualización, duración,
versión, categoría, etiquetas, favoritos y marcas de tiempo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

PROFILE_VERSION = "1.0.0"


@dataclass
class Profile:
    """Perfil acústico: definición completa de una sesión de sonido."""

    id: str
    name: str
    description: str = ""
    sources: list[str] = field(default_factory=list)
    proportions: dict[str, float] = field(default_factory=dict)
    dsp: dict[str, Any] = field(default_factory=dict)
    eq: dict[str, Any] = field(default_factory=dict)
    duration_s: float = 0.0
    version: str = PROFILE_VERSION
    category: str = "General"
    tags: list[str] = field(default_factory=list)
    favorites: bool = False
    created: str = ""
    updated: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "sources": list(self.sources),
            "proportions": {str(k): float(v) for k, v in self.proportions.items()},
            "dsp": dict(self.dsp),
            "eq": dict(self.eq),
            "duration_s": float(self.duration_s),
            "version": self.version,
            "category": self.category,
            "tags": list(self.tags),
            "favorites": bool(self.favorites),
            "created": self.created,
            "updated": self.updated,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Profile:
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            description=str(data.get("description", "")),
            sources=[str(s) for s in data.get("sources", []) or []],
            proportions={str(k): float(v) for k, v in (data.get("proportions", {}) or {}).items()},
            dsp=dict(data.get("dsp", {}) or {}),
            eq=dict(data.get("eq", {}) or {}),
            duration_s=float(data.get("duration_s", 0.0)),
            version=str(data.get("version", PROFILE_VERSION)),
            category=str(data.get("category", "General")),
            tags=[str(t) for t in data.get("tags", []) or []],
            favorites=bool(data.get("favorites", False)),
            created=str(data.get("created", "")),
            updated=str(data.get("updated", "")),
        )


def validate_profile(profile: Profile, known_source_ids: list[str] | None = None) -> list[str]:
    """Valida un perfil y devuelve la lista de problemas (vacía = válido)."""
    problems: list[str] = []
    if not profile.id.strip():
        problems.append("id vacío")
    if not profile.name.strip():
        problems.append("nombre vacío")
    if not profile.version.strip():
        problems.append("versión vacía")
    if profile.duration_s < 0:
        problems.append("duration_s negativo")

    if known_source_ids is not None:
        known = set(known_source_ids)
        for sid in profile.sources:
            if sid not in known:
                problems.append(f"fuente desconocida: {sid!r}")

    if profile.sources:
        if not profile.proportions:
            problems.append("faltan proporciones para las fuentes")
        else:
            total = float(sum(profile.proportions.values()))
            if abs(total - 1.0) > 1e-6:
                problems.append(f"proporciones deben sumar 1.0 (suma={total:.4f})")

    problems.extend(_validate_eq_bands(profile.eq))
    problems.extend(_validate_dsp(profile.dsp))

    return problems


def _validate_eq_bands(eq: Any) -> list[str]:
    """Valida estructura de ecualización."""
    problems: list[str] = []
    if not isinstance(eq, dict):
        problems.append("eq debe ser un diccionario")
        return problems
    for freq, gain in eq.items():
        try:
            f = float(freq)
            g = float(gain)
        except (TypeError, ValueError):
            continue
        if f < 0 or f > 20000:
            problems.append(f"eq frecuencia fuera de rango: {f}")
        if abs(g) > 24:
            problems.append(f"eq ganancia fuera de rango: {g}")
    return problems


def _validate_dsp(dsp: Any) -> list[str]:
    """Valida estructura de DSP."""
    problems: list[str] = []
    if not isinstance(dsp, dict):
        problems.append("dsp debe ser un diccionario")
        return problems
    for key, val in dsp.items():
        if key in ("cutoff_hz", "freq_hz") and not (0 < float(val) < 20000):
            problems.append(f"dsp.{key} fuera de rango: {val}")
    return problems
