"""Migraciones de esquema de la base de datos SQLite (T13.2)."""

from __future__ import annotations

Migration = tuple[int, list[str]]

MIGRATIONS: list[Migration] = [
    (
        1,
        [
            "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY)",
            "CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, name TEXT NOT NULL, data TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS favorites (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, name TEXT NOT NULL, started_at TEXT, completed_at TEXT)",
            "CREATE TABLE IF NOT EXISTS session_results (id TEXT PRIMARY KEY, session_id TEXT NOT NULL, trial TEXT NOT NULL, field TEXT NOT NULL, value REAL NOT NULL, FOREIGN KEY(session_id) REFERENCES sessions(id))",
            "CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS versions (component TEXT PRIMARY KEY, version TEXT NOT NULL)",
            "INSERT OR IGNORE INTO schema_version (version) VALUES (1)",
        ],
    ),
]


def latest_version() -> int:
    return MIGRATIONS[-1][0] if MIGRATIONS else 0


def migration_sql(version: int) -> list[str]:
    for v, statements in MIGRATIONS:
        if v == version:
            return statements
    return []


def all_migrations() -> list[Migration]:
    return list(MIGRATIONS)
