"""Persistencia y privacidad local (Fase 13).

Exporta Database (SQLite), operaciones de copia de seguridad/restauración y
MicrophoneCapture (captura de micrófono opcional sin almacenar por defecto).
"""

from __future__ import annotations

from .backup import (
    backup_database,
    delete_all_data,
    recover_from_corruption,
    restore_database,
    validate_database,
)
from .db import Database
from .microphone import MicrophoneCapture

PERSISTENCE_VERSION = "1.0.0"


def is_microphone_available() -> bool:
    return MicrophoneCapture().is_available()


__all__ = [
    "Database",
    "PERSISTENCE_VERSION",
    "backup_database",
    "delete_all_data",
    "is_microphone_available",
    "recover_from_corruption",
    "restore_database",
    "validate_database",
    "MicrophoneCapture",
]
