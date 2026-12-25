"""Tests de persistencia y privacidad (Fase 13)."""

from __future__ import annotations

import os
import tempfile

from src.persistence import (
    PERSISTENCE_VERSION,
    Database,
    MicrophoneCapture,
    backup_database,
    delete_all_data,
    is_microphone_available,
    recover_from_corruption,
    restore_database,
    validate_database,
)
from src.persistence.backup import EXPECTED_TABLES


def _tmp_path(suffix: str = ".db") -> str:
    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    return path


def test_imports_from_persistence_package():
    assert Database is not None
    assert MicrophoneCapture is not None
    assert PERSISTENCE_VERSION == "1.0.0"


def test_database_creates_schema_tables():
    path = _tmp_path()
    try:
        db = Database(path)
        tables = set(EXPECTED_TABLES)
        conn = db._connect()
        names = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert tables.issubset(names)
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_migrations_applied():
    path = _tmp_path()
    try:
        db = Database(path)
        db.get_versions()
        conn = db._connect()
        row = conn.execute("SELECT MAX(version) as v FROM schema_version").fetchone()
        assert row["v"] == 1
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_config_set_get_roundtrip():
    path = _tmp_path()
    try:
        db = Database(path)
        db.set_config("tema", "oscuro")
        db.set_config("volumen", 0.7)
        assert db.get_config("tema") == "oscuro"
        assert db.get_config("volumen") == 0.7
        assert db.get_config("inexistente", "defecto") == "defecto"
        all_cfg = db.get_all_config()
        assert all_cfg["tema"] == "oscuro"
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_profile_save_load_delete():
    path = _tmp_path()
    try:
        db = Database(path)
        data = {"sources": ["white", "rain"], "proportions": {"white": 0.6, "rain": 0.4}}
        db.save_profile("p1", "Perfil Uno", data)
        loaded = db.load_profile("p1")
        assert loaded is not None
        assert loaded["name"] == "Perfil Uno"
        assert loaded["data"]["sources"] == ["white", "rain"]
        profiles = db.list_profiles()
        assert len(profiles) == 1
        assert profiles[0]["id"] == "p1"
        db.delete_profile("p1")
        assert db.load_profile("p1") is None
        assert len(db.list_profiles()) == 0
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_favorite_add_remove_list():
    path = _tmp_path()
    try:
        db = Database(path)
        db.add_favorite("f1", "Favorito A", "profile")
        db.add_favorite("f2", "Favorito B", "sound")
        all_favs = db.list_favorites()
        assert len(all_favs) == 2
        profiles_only = db.list_favorites(kind="profile")
        assert len(profiles_only) == 1
        assert profiles_only[0]["name"] == "Favorito A"
        db.remove_favorite("f1")
        assert len(db.list_favorites(kind="profile")) == 0
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_session_and_results_save_get():
    path = _tmp_path()
    try:
        db = Database(path)
        db.save_session("s1", "Sesión A/B", "2026-01-01T00:00:00Z", "2026-01-01T00:10:00Z")
        db.save_session_result("r1", "s1", "A", "comfort", 8.0)
        db.save_session_result("r2", "s1", "B", "comfort", 6.0)
        sessions = db.list_sessions()
        assert len(sessions) == 1
        assert sessions[0]["name"] == "Sesión A/B"
        results = db.get_session_results("s1")
        assert len(results) == 2
        fields = {r["trial"] + "_" + r["field"]: r["value"] for r in results}
        assert fields["A_comfort"] == 8.0
        assert fields["B_comfort"] == 6.0
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_preference_set_get():
    path = _tmp_path()
    try:
        db = Database(path)
        db.set_preference("fuente_favorita", "white")
        db.set_preference("rating_minimo", 7)
        assert db.get_preference("fuente_favorita") == "white"
        assert db.get_preference("rating_minimo") == 7
        assert db.get_preference("no_existe", None) is None
        prefs = db.list_preferences()
        assert prefs["fuente_favorita"] == "white"
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_versions_set_get():
    path = _tmp_path()
    try:
        db = Database(path)
        db.set_version("audio_engine", "1.2.0")
        db.set_version("gui", "0.9.0")
        versions = db.get_versions()
        assert versions["audio_engine"] == "1.2.0"
        assert versions["gui"] == "0.9.0"
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_backup_and_restore_roundtrip():
    path = _tmp_path()
    backup_path = _tmp_path()
    try:
        db = Database(path)
        db.set_config("clave", "valor")
        db.save_profile("p1", "Perfil", {"x": 1})
        db.close()
        backup_database(Database(path), backup_path)
        # modificar original y restaurar
        db2 = Database(path)
        db2.set_config("clave", "cambiado")
        db2.close()
        restore_database(Database(path), backup_path)
        db3 = Database(path)
        assert db3.get_config("clave") == "valor"
        assert db3.load_profile("p1") is not None
        db3.close()
    finally:
        for p in (path, backup_path):
            if os.path.exists(p):
                os.remove(p)


def test_delete_all_data_clears_tables():
    path = _tmp_path()
    try:
        db = Database(path)
        db.save_profile("p1", "Perfil", {})
        db.add_favorite("f1", "Fav", "profile")
        delete_all_data(db)
        assert len(db.list_profiles()) == 0
        assert len(db.list_favorites()) == 0
        assert len(db.get_all_config()) == 0
        # esquema sigue intacto
        assert validate_database(db)
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_validate_database_true():
    path = _tmp_path()
    try:
        db = Database(path)
        assert validate_database(db) is True
        db.close()
    finally:
        if os.path.exists(path):
            os.remove(path)


def test_recover_from_corruption_restores_backup():
    path = _tmp_path()
    backup_path = _tmp_path()
    try:
        db = Database(path)
        db.set_config("clave", "valor")
        db.close()
        backup_database(Database(path), backup_path)
        # corromper archivo original (sin abrir conexión sobre él)
        with open(path, "wb") as fh:
            fh.write(b"corrupto")
        rec = Database.__new__(Database)
        rec.path = path
        rec.conn = None
        assert validate_database(rec) is False
        assert recover_from_corruption(rec, backup_path) is True
        db2 = Database(path)
        assert db2.get_config("clave") == "valor"
        db2.close()
    finally:
        for p in (path, backup_path):
            if os.path.exists(p):
                os.remove(p)


def test_recover_from_corruption_rejects_invalid_backup():
    path = _tmp_path()
    backup_path = _tmp_path()
    try:
        db = Database(path)
        db.close()
        with open(path, "wb") as fh:
            fh.write(b"corrupto")
        with open(backup_path, "wb") as fh:
            fh.write(b"backup invalido")
        rec = Database.__new__(Database)
        rec.path = path
        rec.conn = None
        assert recover_from_corruption(rec, backup_path) is False
    finally:
        for p in (path, backup_path):
            if os.path.exists(p):
                os.remove(p)


def test_microphone_available_returns_bool():
    assert isinstance(is_microphone_available(), bool)


def test_microphone_capture_returns_array():
    mic = MicrophoneCapture()
    data = mic.capture(0.1)
    assert data.shape == (int(44100 * 0.1),)
    assert data.dtype == float


def test_microphone_default_does_not_store():
    mic = MicrophoneCapture()
    mic.enabled = True
    mic.capture_and_store(0.05, store=False)
    assert len(mic.stored_recordings) == 0


def test_microphone_stores_when_store_true():
    mic = MicrophoneCapture()
    mic.enabled = True
    mic.capture_and_store(0.05, store=True)
    assert len(mic.stored_recordings) == 1
