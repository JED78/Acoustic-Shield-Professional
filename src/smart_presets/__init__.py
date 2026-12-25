"""Smart Presets — sistema de recomendaciones locales, explicables y opcionales (T8.1-T8.2)."""

from .engine import SmartPresetEngine
from .models import PreferenceProfile, PresetRecommendation
from .reasons import build_notes, generate_reason

__all__ = [
    "PreferenceProfile",
    "PresetRecommendation",
    "SmartPresetEngine",
    "generate_reason",
    "build_notes",
]
