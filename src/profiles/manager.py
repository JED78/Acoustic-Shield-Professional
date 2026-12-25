"""Gestor de perfiles acústicos: CRUD, clasificación, favoritos, búsqueda (T5.2)
e importación/exportación con validación previa a la reproducción (T5.3)."""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from typing import Any

from .model import Profile, validate_profile

try:
    from ..acoustic_mixer.sources import SOURCE_IDS
except ImportError:
    from src.acoustic_mixer.sources import SOURCE_IDS

FILE_VERSION = 1


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


class ProfileManager:
    """Colección de perfiles con operaciones CRUD y persistencia JSON."""

    def __init__(self, profiles: list[Profile] | None = None) -> None:
        self._profiles: list[Profile] = list(profiles or [])

    # -- utilidades internas -------------------------------------------
    def _require(self, profile_id: str) -> Profile:
        for p in self._profiles:
            if p.id == profile_id:
                return p
        raise KeyError(f"Perfil no encontrado: {profile_id!r}")

    def _unique_id(self, base: str) -> str:
        candidate = base
        n = 2
        while any(p.id == candidate for p in self._profiles):
            candidate = f"{base}_{n}"
            n += 1
        return candidate

    # -- CRUD -----------------------------------------------------------
    def create(
        self,
        name: str,
        description: str = "",
        sources: list[str] | None = None,
        proportions: dict[str, float] | None = None,
        dsp: dict[str, Any] | None = None,
        eq: dict[str, Any] | None = None,
        duration_s: float = 0.0,
        category: str = "General",
        tags: list[str] | None = None,
        favorites: bool = False,
        profile_id: str | None = None,
    ) -> Profile:
        pid = profile_id or uuid.uuid4().hex[:12]
        now = _now_iso()
        profile = Profile(
            id=pid,
            name=name,
            description=description,
            sources=list(sources or []),
            proportions=dict(proportions or {}),
            dsp=dict(dsp or {}),
            eq=dict(eq or {}),
            duration_s=float(duration_s),
            category=category,
            tags=list(tags or []),
            favorites=bool(favorites),
            created=now,
            updated=now,
        )
        self._profiles.append(profile)
        return profile

    def add(self, profile: Profile) -> Profile:
        self._profiles.append(profile)
        return profile

    def get(self, profile_id: str) -> Profile | None:
        for p in self._profiles:
            if p.id == profile_id:
                return p
        return None

    def remove(self, profile_id: str) -> None:
        for i, p in enumerate(self._profiles):
            if p.id == profile_id:
                self._profiles.pop(i)
                return
        raise KeyError(f"Perfil no encontrado: {profile_id!r}")

    def update(self, profile_id: str, **fields) -> Profile:
        profile = self._require(profile_id)
        for key, value in fields.items():
            if hasattr(profile, key):
                setattr(profile, key, value)
        profile.updated = _now_iso()
        return profile

    def duplicate(self, profile_id: str) -> Profile:
        original = self._require(profile_id)
        copy = Profile.from_dict(original.to_dict())
        copy.id = self._unique_id(f"{original.id}_copy")
        copy.name = f"{original.name} (copia)"
        copy.created = _now_iso()
        copy.updated = _now_iso()
        copy.favorites = False
        self._profiles.append(copy)
        return copy

    def set_category(self, profile_id: str, category: str) -> Profile:
        profile = self._require(profile_id)
        profile.category = str(category)
        profile.updated = _now_iso()
        return profile

    def toggle_favorite(self, profile_id: str) -> Profile:
        profile = self._require(profile_id)
        profile.favorites = not profile.favorites
        profile.updated = _now_iso()
        return profile

    def set_favorite(self, profile_id: str, value: bool) -> Profile:
        profile = self._require(profile_id)
        profile.favorites = bool(value)
        profile.updated = _now_iso()
        return profile

    # -- búsqueda -------------------------------------------------------
    def search(self, query: str) -> list[Profile]:
        q = (query or "").strip().lower()
        if not q:
            return list(self._profiles)
        results = []
        for p in self._profiles:
            haystack = " ".join([p.id, p.name, p.description, p.category, " ".join(p.tags)])
            if q in haystack.lower():
                results.append(p)
        return results

    def all(self) -> list[Profile]:
        return list(self._profiles)

    def __len__(self) -> int:
        return len(self._profiles)

    def __iter__(self):
        return iter(self._profiles)

    # -- validación ------------------------------------------------------
    def validate(self, profile: Profile) -> list[str]:
        return validate_profile(profile, SOURCE_IDS)

    def can_render(self, profile: Profile) -> bool:
        return not self.validate(profile)

    def assert_renderable(self, profile: Profile) -> None:
        problems = self.validate(profile)
        if problems:
            raise ValueError("Perfil no reproducible: " + "; ".join(problems))

    # -- import / export -------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": FILE_VERSION,
            "profiles": [p.to_dict() for p in self._profiles],
        }

    @classmethod
    def from_dict(cls, data: Any) -> ProfileManager:
        if isinstance(data, list):
            entries = data
        elif isinstance(data, dict):
            entries = data.get("profiles") or []
        else:
            entries = []
        mgr = cls()
        for entry in entries:
            if isinstance(entry, dict):
                mgr._profiles.append(Profile.from_dict(entry))
        return mgr

    def export_profiles(self) -> dict[str, Any]:
        return self.to_dict()

    def import_profiles(self, data: Any) -> list[Profile]:
        if isinstance(data, dict) and "profiles" in data:
            entries = data.get("profiles") or []
        elif isinstance(data, dict):
            entries = [data]
        elif isinstance(data, list):
            entries = data
        else:
            raise ValueError("Formato de importación no reconocido")

        imported: list[Profile] = []
        problems: list[str] = []
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                problems.append(f"entrada {i}: no es un objeto")
                continue
            try:
                profile = Profile.from_dict(entry)
            except Exception as exc:
                problems.append(f"entrada {i}: {exc}")
                continue
            for problem in self.validate(profile):
                problems.append(f"entrada {i} ({profile.id or 'sin id'}): {problem}")
            imported.append(profile)

        if problems:
            raise ValueError("Perfiles inválidos: " + "; ".join(problems))

        for profile in imported:
            self._profiles.append(profile)
        return imported

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> ProfileManager:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)
