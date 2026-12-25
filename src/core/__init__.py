"""Core shared utilities for Acoustic Shield."""

from __future__ import annotations

from .config import AppConfig
from .errors import AcousticShieldError, ErrorCategory
from .events import Event, EventBus

__all__ = [
    "AppConfig",
    "AcousticShieldError",
    "ErrorCategory",
    "EventBus",
    "Event",
]
