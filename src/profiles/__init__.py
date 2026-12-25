"""Perfiles acústicos: modelo y gestor (Fase 5 — Acoustic Profiles)."""

from __future__ import annotations

from .manager import ProfileManager
from .model import PROFILE_VERSION, Profile, validate_profile

__all__ = [
    "Profile",
    "ProfileManager",
    "PROFILE_VERSION",
    "validate_profile",
]
