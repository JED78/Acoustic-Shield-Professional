"""Persistencia local SQLite: configuración, perfiles, favoritos, historial y resultados (T13.1-T13.2)."""

from __future__ import annotations

import gc
import json
import os
import sqlite3
import threading
from typing import Any

from .migrations import all_migrations


class Database:
    """Capa de persistencia sobre SQLite."""

    def __init__(self, path: str) -> None:
        self.path = os.path.abspath(path)
        self.conn: sqlite3.Connection | None = None
        self._lock = threading.RLock()
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        if not hasattr(self, "_lock"):
            self._lock = threading.RLock()
        if self.conn is None:
            self.conn = sqlite3.connect(self.path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            # WAL + synchronous NORMAL: commits mucho más rápidos sin perder
            # consistencia (el modo FULL fsync por commit domina en Windows).
            try:
                self.conn.execute("PRAGMA journal_mode=WAL")
                self.conn.execute("PRAGMA synchronous=NORMAL")
            except Exception:
                pass
        return self.conn

    def initialize(self) -> None:
        """Crea tablas y aplica migraciones pendientes."""
        if not hasattr(self, "_lock"):
            self._lock = threading.RLock()
        with self._lock:
            conn = self._connect()
            cur = conn.cursor()
            cur.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY)")
            row = cur.execute("SELECT MAX(version) as v FROM schema_version").fetchone()
            current = row["v"] if row and row["v"] is not None else 0
            for version, statements in sorted(all_migrations(), key=lambda m: m[0]):
                if version > current:
                    for stmt in statements:
                        cur.execute(stmt)
                    cur.execute(
                        "INSERT OR IGNORE INTO schema_version (version) VALUES (?)", (version,)
                    )
                    current = version
            conn.commit()

    def close(self) -> None:
        if not hasattr(self, "_lock"):
            self._lock = threading.RLock()
        with self._lock:
            if self.conn is not None:
                try:
                    self.conn.close()
                except Exception:
                    pass
                self.conn = None
            gc.collect()  # liberar recursos en Windows

    # --- config ---
    def get_config(self, key: str, default: Any = None) -> Any:
        with self._lock:
            conn = self._connect()
            row = conn.execute("SELECT value FROM config WHERE key = ?", (key,)).fetchone()
            if row is None:
                return default
            try:
                return json.loads(row["value"])
            except (json.JSONDecodeError, TypeError):
                return default

    def set_config(self, key: str, value: Any) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT OR REPLACE INTO config(key, value) VALUES (?, ?)",
                (key, json.dumps(value)),
            )
            conn.commit()

    def get_all_config(self) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            rows = conn.execute("SELECT key, value FROM config").fetchall()
            result: dict[str, Any] = {}
            for row in rows:
                try:
                    result[row["key"]] = json.loads(row["value"])
                except (json.JSONDecodeError, TypeError):
                    result[row["key"]] = row["value"]
            return result

    # --- perfiles ---
    def save_profile(self, profile_id: str, name: str, data: dict[str, Any]) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT OR REPLACE INTO profiles(id, name, data) VALUES (?, ?, ?)",
                (profile_id, name, json.dumps(data)),
            )
            conn.commit()

    def load_profile(self, profile_id: str) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            row = conn.execute(
                "SELECT name, data FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
            if row is None:
                return None
            try:
                return {"id": profile_id, "name": row["name"], "data": json.loads(row["data"])}
            except (json.JSONDecodeError, TypeError):
                return {"id": profile_id, "name": row["name"], "data": {}}

    def list_profiles(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            rows = conn.execute("SELECT id, name, data FROM profiles ORDER BY name").fetchall()
            result: list[dict[str, Any]] = []
            for row in rows:
                try:
                    data = json.loads(row["data"])
                except (json.JSONDecodeError, TypeError):
                    data = {}
                result.append({"id": row["id"], "name": row["name"], "data": data})
            return result

    def delete_profile(self, profile_id: str) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
            conn.commit()

    # --- favoritos ---
    def add_favorite(self, fav_id: str, name: str, kind: str) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT OR REPLACE INTO favorites(id, name, kind) VALUES (?, ?, ?)",
                (fav_id, name, kind),
            )
            conn.commit()

    def remove_favorite(self, fav_id: str) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute("DELETE FROM favorites WHERE id = ?", (fav_id,))
            conn.commit()

    def list_favorites(self, kind: str | None = None) -> list[dict[str, str]]:
        with self._lock:
            conn = self._connect()
            if kind:
                rows = conn.execute(
                    "SELECT id, name, kind FROM favorites WHERE kind = ? ORDER BY name", (kind,)
                ).fetchall()
            else:
                rows = conn.execute("SELECT id, name, kind FROM favorites ORDER BY name").fetchall()
            return [{"id": row["id"], "name": row["name"], "kind": row["kind"]} for row in rows]

    # --- sesiones y resultados ---
    def save_session(
        self, session_id: str, name: str, started_at: str, completed_at: str | None
    ) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT OR REPLACE INTO sessions(id, name, started_at, completed_at) VALUES (?, ?, ?, ?)",
                (session_id, name, started_at, completed_at),
            )
            conn.commit()

    def save_session_result(
        self, result_id: str, session_id: str, trial: str, field: str, value: float
    ) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT OR REPLACE INTO session_results(id, session_id, trial, field, value) VALUES (?, ?, ?, ?, ?)",
                (result_id, session_id, trial, field, float(value)),
            )
            conn.commit()

    def get_session_results(self, session_id: str) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            rows = conn.execute(
                "SELECT id, session_id, trial, field, value FROM session_results WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def list_sessions(self) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            rows = conn.execute(
                "SELECT id, name, started_at, completed_at FROM sessions ORDER BY started_at"
            ).fetchall()
            return [dict(row) for row in rows]

    # --- preferencias ---
    def get_preference(self, key: str, default: Any = None) -> Any:
        with self._lock:
            conn = self._connect()
            row = conn.execute("SELECT value FROM preferences WHERE key = ?", (key,)).fetchone()
            if row is None:
                return default
            try:
                return json.loads(row["value"])
            except (json.JSONDecodeError, TypeError):
                return default

    def set_preference(self, key: str, value: Any) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT OR REPLACE INTO preferences(key, value) VALUES (?, ?)",
                (key, json.dumps(value)),
            )
            conn.commit()

    def list_preferences(self) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            rows = conn.execute("SELECT key, value FROM preferences").fetchall()
            result: dict[str, Any] = {}
            for row in rows:
                try:
                    result[row["key"]] = json.loads(row["value"])
                except (json.JSONDecodeError, TypeError):
                    result[row["key"]] = row["value"]
            return result

    # --- versiones ---
    def get_versions(self) -> dict[str, str]:
        with self._lock:
            conn = self._connect()
            rows = conn.execute("SELECT component, version FROM versions").fetchall()
            return {row["component"]: row["version"] for row in rows}

    def set_version(self, component: str, version: str) -> None:
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT OR REPLACE INTO versions(component, version) VALUES (?, ?)",
                (component, version),
            )
            conn.commit()
