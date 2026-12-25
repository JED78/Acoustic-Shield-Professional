"""Copias de seguridad, restauración, validación y recuperación de la base de datos (T13.2)."""

from __future__ import annotations

import gc
import os
import shutil
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from .db import Database

EXPECTED_TABLES: list[str] = [
    "schema_version",
    "config",
    "profiles",
    "favorites",
    "sessions",
    "session_results",
    "preferences",
    "versions",
]


def _os_replace(source: Path, target: Path) -> None:
    """`os.replace` con reintentos: en Windows un handle residual o el
    antivirus pueden bloquear el destino unos milisegundos (WinError 5/32)."""
    for attempt in range(20):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == 19:
                raise
            gc.collect()  # soltar conexiones residuales antes de reintentar
            time.sleep(0.05)


def _lock_for(db: Database) -> threading.RLock:
    """Obtiene el lock incluso en objetos reconstruidos durante una recuperación."""
    lock = getattr(db, "_lock", None)
    if lock is None:
        lock = threading.RLock()
        db._lock = lock
    return lock


def backup_database(db: Database, destination: str) -> None:
    """Copia el archivo de base de datos a destino usando backup online de SQLite."""
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
    with _lock_for(db):
        # Abrir una conexión efímera evita dejar el handle de la base origen
        # retenido por SQLite en Windows después de crear la copia.
        src = sqlite3.connect(db.path)
        dst_conn = sqlite3.connect(str(temporary))
        try:
            src.backup(dst_conn)
        finally:
            src.close()
            dst_conn.close()
        _os_replace(temporary, target)
    # Cerrar la conexión origen: quien llama puede pasar una Database temporal
    # y en Windows su handle bloquearía replaces posteriores. La siguiente
    # operación la reabre de forma perezosa (_connect), sin cambio funcional.
    db.close()
    gc.collect()  # liberar recursos en Windows para evitar file-locking


def restore_database(db: Database, backup_path: str) -> None:
    """Restaura la base de datos desde una copia de seguridad."""
    db.close()
    target = Path(db.path)
    temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
    shutil.copy2(backup_path, temporary)
    _os_replace(temporary, target)
    gc.collect()  # liberar recursos en Windows


def delete_all_data(db: Database) -> None:
    """Elimina todos los datos de usuario manteniendo el esquema."""
    with _lock_for(db):
        conn = db._connect()
        conn.execute("DELETE FROM session_results")
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM favorites")
        conn.execute("DELETE FROM profiles")
        conn.execute("DELETE FROM config")
        conn.execute("DELETE FROM preferences")
        conn.execute("DELETE FROM versions")
        conn.commit()


def validate_database(db: Database) -> bool:
    """Devuelve True si la integridad y las tablas esperadas están presentes."""
    with _lock_for(db):
        try:
            conn = db._connect()
            result = conn.execute("PRAGMA integrity_check").fetchone()
            if result is None or str(result[0]).lower() != "ok":
                return False
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
            expected_columns = {
                "schema_version": {"version"},
                "config": {"key", "value"},
                "profiles": {"id", "name", "data"},
                "favorites": {"id", "name", "kind"},
                "sessions": {"id", "name", "started_at", "completed_at"},
                "session_results": {"id", "session_id", "trial", "field", "value"},
                "preferences": {"key", "value"},
                "versions": {"component", "version"},
            }
            for table, cols in expected_columns.items():
                if table not in tables:
                    return False
                actual_cols = {
                    row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
                }
                if not cols.issubset(actual_cols):
                    return False
        except (OSError, sqlite3.Error, TypeError, AttributeError):
            return False
    return True


def recover_from_corruption(db: Database, backup_path: str) -> bool:
    """Si la base está corrupta, restaura desde backup_path y vuelve a validar."""
    if not validate_database(db):
        temporary = Path(db.path).with_name(f".{Path(db.path).name}.{uuid.uuid4().hex}.tmp")
        try:
            db.close()
            shutil.copy2(backup_path, temporary)
            _os_replace(temporary, Path(db.path))
            db.initialize()
            ok = validate_database(db)
        except (OSError, shutil.Error, sqlite3.Error, TypeError, AttributeError):
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            return False
        finally:
            try:
                db.close()
            except (OSError, sqlite3.Error, AttributeError):
                pass
            gc.collect()  # liberar recursos en Windows
        return ok
    return True
