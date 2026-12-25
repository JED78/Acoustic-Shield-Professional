"""Biblioteca de Sonidos (T9.1-T9.2).

Ofrece:
- Categorías y items con búsqueda, favoritos, etiquetas, licencias.
- Previsualización voluntaria a volumen bajo (usando SafetyEngine para limitar).
"""

from __future__ import annotations

from .manager import SoundLibraryManager
from .models import LIBRARY_VERSION, Category, SoundItem
from .preview import preview_item, preview_item_with_safety

__all__ = [
    "SoundLibraryManager",
    "Category",
    "SoundItem",
    "LIBRARY_VERSION",
    "preview_item",
    "preview_item_with_safety",
]
