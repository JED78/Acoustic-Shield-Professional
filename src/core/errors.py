"""Centralized error taxonomy for Acoustic Shield Professional.

All modules should raise/catch subclasses of AcousticShieldError so the UI
can present consistent messages and the SafetyEngine can log structured events.
"""

from __future__ import annotations

from enum import Enum, auto
from typing import Any


class ErrorCategory(Enum):
    """High-level category for logging / telemetry (no external telemetry)."""

    AUDIO_DEVICE = auto()
    AUDIO_FORMAT = auto()
    CONFIGURATION = auto()
    SAFETY_VIOLATION = auto()
    DSP_PROCESSING = auto()
    FILE_IO = auto()
    PERSISTENCE = auto()
    INTERNAL = auto()
    USER_CANCELLED = auto()


class AcousticShieldError(Exception):
    """Base exception with structured context."""

    def __init__(
        self,
        message: str,
        category: ErrorCategory = ErrorCategory.INTERNAL,
        user_message: str | None = None,
        **context: Any,
    ):
        super().__init__(message)
        self.category = category
        self.user_message = user_message or message
        self.context = context

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}("
            f"category={self.category.name}, "
            f"message={self.args[0]!r}, "
            f"user_message={self.user_message!r}, "
            f"context={self.context})"
        )


# ---------------------------------------------------------------------------
# Specific error types
# ---------------------------------------------------------------------------


class AudioDeviceError(AcousticShieldError):
    def __init__(self, message: str, **ctx):
        super().__init__(message, category=ErrorCategory.AUDIO_DEVICE, **ctx)


class AudioFormatError(AcousticShieldError):
    def __init__(self, message: str, **ctx):
        super().__init__(message, category=ErrorCategory.AUDIO_FORMAT, **ctx)


class ConfigurationError(AcousticShieldError):
    def __init__(self, message: str, **ctx):
        super().__init__(message, category=ErrorCategory.CONFIGURATION, **ctx)


class SafetyViolationError(AcousticShieldError):
    """Raised when the SafetyEngine blocks an operation."""

    def __init__(self, message: str, **ctx):
        super().__init__(message, category=ErrorCategory.SAFETY_VIOLATION, **ctx)


class DSPProcessingError(AcousticShieldError):
    def __init__(self, message: str, **ctx):
        super().__init__(message, category=ErrorCategory.DSP_PROCESSING, **ctx)


class FileIOError(AcousticShieldError):
    def __init__(self, message: str, **ctx):
        super().__init__(message, category=ErrorCategory.FILE_IO, **ctx)


class PersistenceError(AcousticShieldError):
    def __init__(self, message: str, **ctx):
        super().__init__(message, category=ErrorCategory.PERSISTENCE, **ctx)


# ---------------------------------------------------------------------------
# Helper for UI
# ---------------------------------------------------------------------------


def to_user_message(exc: BaseException) -> str:
    """Extract a user-friendly message from any exception."""
    if isinstance(exc, AcousticShieldError):
        return exc.user_message
    return str(exc)
