"""Gestor de la Biblioteca de Sonidos (T9.1-T9.2).

Ofrece CRUD de categorías y items, búsqueda por categoría/etiqueta/nombre,
marcación de favoritos, importación/exportación JSON y control de licencias.
"""

from __future__ import annotations

import json
import hashlib
import os
import uuid
from datetime import UTC, datetime
from typing import Any

import numpy as np

from .models import LIBRARY_VERSION, Category, SoundItem

# Categorías predeterminadas (seed).
DEFAULT_CATEGORIES: list[Category] = [
    Category(
        id="cat_ambient",
        name="Ambiente",
        description="Entornos de ruido ambiental y paisajes sonoros",
        tags=["naturaleza", "fondo"],
    ),
    Category(
        id="cat_nature",
        name="Naturaleza",
        description="Sonidos de lluvia, océano, viento, bosque",
        tags=["agua", "aire", "planta"],
    ),
    Category(
        id="cat_noise",
        name="Ruido",
        description="Ruidos de color (blanco, rosa, marrón, gris, azul)",
        tags=["dsp", "filtro"],
    ),
]


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class SoundLibraryManager:
    """Gestor de biblioteca de sonidos."""

    def __init__(self) -> None:
        self._categories: dict[str, Category] = {}
        self._items: dict[str, SoundItem] = {}
        self._seeded = False

    # ------------------------------------------------------------------
    # Semillas de categoría
    # ------------------------------------------------------------------
    def seed_categories(self) -> None:
        """Crea las categorías por defecto si no existen."""
        if self._seeded:
            return
        for cat in DEFAULT_CATEGORIES:
            self._categories[cat.id] = cat
        self._seeded = True

    # ------------------------------------------------------------------
    # Categorías (CRUD)
    # ------------------------------------------------------------------
    def add_category(
        self,
        name: str,
        description: str = "",
        tags: list[str] | None = None,
        category_id: str | None = None,
    ) -> Category:
        cid = category_id or f"cat_{uuid.uuid4().hex[:8]}"
        if cid in self._categories:
            raise ValueError(f"Categoría duplicada: {cid}")
        cat = Category(id=cid, name=name, description=description, tags=tags or [])
        self._categories[cid] = cat
        return cat

    def get_category(self, category_id: str) -> Category:
        if category_id not in self._categories:
            raise KeyError(f"Categoría no encontrada: {category_id}")
        return self._categories[category_id]

    def remove_category(self, category_id: str) -> None:
        if category_id not in self._categories:
            raise KeyError(f"Categoría no encontrada: {category_id}")
        # No eliminar items asociados (se dejaran huérfanos con categoría inexistente)
        del self._categories[category_id]

    def update_category(
        self,
        category_id: str,
        name: str | None = None,
        description: str | None = None,
        tags: list[str] | None = None,
    ) -> Category:
        cat = self.get_category(category_id)
        if name is not None:
            cat.name = name
        if description is not None:
            cat.description = description
        if tags is not None:
            cat.tags = list(tags)
        cat.updated = _now()
        self._categories[category_id] = cat
        return cat

    def categories(self) -> list[Category]:
        return list(self._categories.values())

    # ------------------------------------------------------------------
    # Items (CRUD)
    # ------------------------------------------------------------------
    def add_item(
        self,
        name: str,
        category_id: str,
        source_id: str = "",
        description: str = "",
        duration_s: float = 0.0,
        tags: list[str] | None = None,
        license: str = "",
        license_url: str = "",
        path: str = "",
        preview: bool = False,
        item_id: str | None = None,
        file_hash: str = "",
    ) -> SoundItem:
        self.get_category(category_id)  # valida que exista la categoría
        iid = item_id or f"snd_{uuid.uuid4().hex[:8]}"
        if iid in self._items:
            raise ValueError(f"Ítem duplicado: {iid}")
        # Deduplicar por ruta o hash de archivo: no crear entradas repetidas.
        if path:
            if not file_hash:
                file_hash = _sha256_file(path)
            for existing in self._items.values():
                if existing.path == path or (existing.file_hash and existing.file_hash == file_hash):
                    return existing
        item = SoundItem(
            id=iid,
            name=name,
            category_id=category_id,
            description=description,
            source_id=source_id,
            duration_s=duration_s,
            tags=tags or [],
            license=license,
            license_url=license_url,
            path=path,
            file_hash=file_hash,
            preview=preview,
        )
        self._items[iid] = item
        return item

    def get_item(self, item_id: str) -> SoundItem:
        if item_id not in self._items:
            raise KeyError(f"Ítem no encontrado: {item_id}")
        return self._items[item_id]

    def remove_item(self, item_id: str) -> None:
        if item_id not in self._items:
            raise KeyError(f"Ítem no encontrado: {item_id}")
        del self._items[item_id]

    def update_item(
        self,
        item_id: str,
        name: str | None = None,
        category_id: str | None = None,
        description: str | None = None,
        source_id: str | None = None,
        duration_s: float | None = None,
        tags: list[str] | None = None,
        license: str | None = None,
        license_url: str | None = None,
        path: str | None = None,
        preview: bool | None = None,
    ) -> SoundItem:
        item = self.get_item(item_id)
        if name is not None:
            item.name = name
        if category_id is not None:
            self.get_category(category_id)  # valida
            item.category_id = category_id
        if description is not None:
            item.description = description
        if source_id is not None:
            item.source_id = source_id
        if duration_s is not None:
            item.duration_s = float(duration_s)
        if tags is not None:
            item.tags = list(tags)
        if license is not None:
            item.license = license
        if license_url is not None:
            item.license_url = license_url
        if path is not None:
            item.path = path
        if preview is not None:
            item.preview = bool(preview)
        item.updated = _now()
        self._items[item_id] = item
        return item

    def items(self) -> list[SoundItem]:
        return list(self._items.values())

    def items_by_category(self, category_id: str) -> list[SoundItem]:
        return [i for i in self._items.values() if i.category_id == category_id]

    def toggle_favorite(self, item_id: str) -> bool:
        item = self.get_item(item_id)
        item.favorites = not item.favorites
        item.updated = _now()
        self._items[item_id] = item
        return item.favorites

    def set_favorite(self, item_id: str, favorite: bool) -> bool:
        item = self.get_item(item_id)
        item.favorites = bool(favorite)
        item.updated = _now()
        self._items[item_id] = item
        return item.favorites

    def favorites(self) -> list[SoundItem]:
        return [i for i in self._items.values() if i.favorites]

    # ------------------------------------------------------------------
    # Búsqueda
    # ------------------------------------------------------------------
    def search(
        self,
        query: str = "",
        category_id: str | None = None,
        tag: str | None = None,
        source_id: str | None = None,
        favorites_only: bool = False,
    ) -> list[SoundItem]:
        results: list[SoundItem] = []
        q = query.lower()
        for item in self._items.values():
            if category_id is not None and item.category_id != category_id:
                continue
            if source_id is not None and item.source_id != source_id:
                continue
            if tag is not None and tag not in item.tags:
                continue
            if favorites_only and not item.favorites:
                continue
            if q:
                haystack = " ".join(
                    [item.name, item.description, item.source_id] + item.tags
                ).lower()
                if q not in haystack:
                    continue
            results.append(item)
        return results

    # ------------------------------------------------------------------
    # Preview / low-volume play
    # ------------------------------------------------------------------
    def preview_item(
        self,
        item_id: str,
        sample_rate: float = 44100.0,
        duration_s: float | None = None,
        low_volume: float = 0.2,
    ) -> np.ndarray | None:
        """Genera previsualización a bajo volumen para un item.

        Escala la señal del item a `low_volume` (default 0.2 ≈ -14 dB)
        y aplica limit_peak(0.95) para evitar saturaciones.
        """
        item = self.get_item(item_id)
        from .preview import preview_item

        return preview_item(
            item,
            sample_rate=sample_rate,
            duration_s=duration_s,
            low_volume=low_volume,
        )

    # ------------------------------------------------------------------
    # Import / Export JSON
    # ------------------------------------------------------------------
    def export_library(self) -> dict[str, Any]:
        return {
            "version": LIBRARY_VERSION,
            "categories": [c.to_dict() for c in self._categories.values()],
            "items": [i.to_dict() for i in self._items.values()],
        }

    def import_library(self, data: dict[str, Any]) -> None:
        """Importa categorías e items. Valida referencias de categoría."""
        cats_data = data.get("categories", [])
        items_data = data.get("items", [])

        # Primero las categorías
        new_cats: dict[str, Category] = {}
        for cd in cats_data:
            cat = Category.from_dict(cd)
            if not cat.id:
                cat.id = f"cat_{uuid.uuid4().hex[:8]}"
            new_cats[cat.id] = cat
        self._categories.update(new_cats)

        # Luego los items (validando que la categoría exista)
        for idata in items_data:
            item = SoundItem.from_dict(idata)
            if not item.id:
                item.id = f"snd_{uuid.uuid4().hex[:8]}"
            if item.category_id not in self._categories:
                raise ValueError(f"Ítem {item.id}: categoría inexistente {item.category_id!r}")
            self._items[item.id] = item

    def save(self, path: str) -> None:
        payload = self.export_library()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> SoundLibraryManager:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        mgr = cls()
        mgr.import_library(data)
        return mgr

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self):
        return iter(self._items.values())
