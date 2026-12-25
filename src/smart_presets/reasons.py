"""Explicaciones generadas para las recomendaciones (T8.2: explicables y opcionales)."""

from __future__ import annotations

from ..profiles.model import Profile
from .models import PreferenceProfile


def _format_sources(profile: Profile) -> str:
    if not profile.sources:
        return "sin fuentes definidas"
    items = []
    for src in profile.sources:
        prop = profile.proportions.get(src)
        if prop is not None:
            items.append(f"{src} ({prop:.0%})")
        else:
            items.append(src)
    return ", ".join(items)


def generate_reason(
    profile: Profile,
    preference: PreferenceProfile | None,
    score: float,
) -> str:
    """Genera una razón legible para recomendar (o no) un perfil."""
    parts: list[str] = []
    parts.append(f"Puntuación de afinidad: {score:.2f}")

    if preference is not None:
        rating = preference.ratings.get(profile.id)
        if rating is not None:
            parts.append(f"Tu valoración previa: {rating:.1f}/10")
        if profile.id in preference.history:
            parts.append("ya usado anteriormente")
        preferred = [
            src
            for src, w in preference.user_preferences.items()
            if w > 0.5 and src in profile.sources
        ]
        if preferred:
            parts.append("coincide con tus preferencias (" + ", ".join(preferred) + ")")

    if profile.category:
        parts.append(f"categoría: {profile.category}")
    if profile.tags:
        parts.append("etiquetas: " + ", ".join(profile.tags))

    parts.append("fuentes: " + _format_sources(profile))
    if profile.duration_s > 0:
        parts.append(f"duración definida: {profile.duration_s:.0f} s")

    return ". ".join(parts)


def build_notes(profile: Profile, problems: list[str] | None) -> list[str]:
    """Notas de seguridad asociadas a un perfil (vacío si no hay problemas)."""
    notes: list[str] = []
    if problems:
        notes.extend(problems)
        notes.append("No se recomienda reproducir este perfil sin revisarlo.")
    if profile.duration_s > 3600:
        notes.append("Duración larga: considera descansos periódicos.")
    return notes
