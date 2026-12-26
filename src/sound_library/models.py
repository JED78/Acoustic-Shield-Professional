"""Modelo de datos para la Biblioteca de Sonidos (T9.1).

Define SoundItem (entrada de biblioteca) y Category (categoría de biblioteca).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

LIBRARY_VERSION = "1.0.0"


@dataclass
class Category:
    """Categoría de la biblioteca."""

    id: str
    name: str
    description: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Category:
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            description=str(data.get("description", "")),
            tags=[str(t) for t in data.get("tags", []) or []],
        )


@dataclass
class SoundItem:
    """Entrada de la biblioteca de sonidos."""

    id: str
    name: str
    category_id: str
    description: str = ""
    source_id: str = ""  # id del modo fuente (white, rain, ...)
    duration_s: float = 0.0
    tags: list[str] = field(default_factory=list)
    license: str = ""
    license_url: str = ""
    path: str = ""  # ruta local del archivo (si existe)
    file_hash: str = ""  # sha256 del archivo local para deduplicación
    preview: bool = False  # previsualización disponible
    favorites: bool = False
    created: str = ""
    updated: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category_id": self.category_id,
            "description": self.description,
            "source_id": self.source_id,
            "duration_s": float(self.duration_s),
            "tags": list(self.tags),
            "license": self.license,
            "license_url": self.license_url,
            "path": self.path,
            "file_hash": self.file_hash,
            "preview": bool(self.preview),
            "favorites": bool(self.favorites),
            "created": self.created,
            "updated": self.updated,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SoundItem:
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            category_id=str(data.get("category_id", "")),
            description=str(data.get("description", "")),
            source_id=str(data.get("source_id", "")),
            duration_s=float(data.get("duration_s", 0.0)),
            tags=[str(t) for t in data.get("tags", []) or []],
            license=str(data.get("license", "")),
            license_url=str(data.get("license_url", "")),
            path=str(data.get("path", "")),
            file_hash=str(data.get("file_hash", "")),
            preview=bool(data.get("preview", False)),
            favorites=bool(data.get("favorites", False)),
            created=str(data.get("created", "")),
            updated=str(data.get("updated", "")),
        )
