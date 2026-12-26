"""Tests de UI de biblioteca de sonidos (T05)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog

from src.sound_library import SoundLibraryManager
from src.ui.dialogs.library_dialog import SoundEditDialog
from src.ui.pages.biblioteca import BibliotecaPage


class FakeLibrary:
    def __init__(self) -> None:
        self.mgr = SoundLibraryManager()
        self.mgr.seed_categories()
        self.saved_paths: list[str] = []

    def categories(self):
        return self.mgr.categories()

    def items(self):
        return self.mgr.items()

    def get_item(self, item_id):
        return self.mgr.get_item(item_id)

    def update_item(self, item_id, **kw):
        return self.mgr.update_item(item_id, **kw)

    def set_favorite(self, item_id, favorite):
        return self.mgr.set_favorite(item_id, favorite)

    def save(self, path):
        self.saved_paths.append(path)
        self.mgr.save(path)

    def import_library(self, data):
        self.mgr.import_library(data)


class FakeCtx:
    def __init__(self) -> None:
        self.library = FakeLibrary()
        self.profiles = None
        self.language = "es"


def test_sound_edit_dialog_save_updates_library(qapp) -> None:
    ctx = FakeCtx()
    item = ctx.library.mgr.add_item(
        name="Viejo",
        category_id="cat_ambient",
        source_id="white",
        duration_s=10.0,
        tags=["a"],
        license="CC0",
    )
    dlg = SoundEditDialog(ctx, item)
    dlg.txt_name.setText("Nuevo nombre")
    dlg.txt_tags.setText("agua, suave")
    dlg.chk_favorite.setChecked(True)
    dlg._save()

    stored = ctx.library.mgr.get_item(item.id)
    assert stored.name == "Nuevo nombre"
    assert stored.tags == ["agua", "suave"]
    assert stored.favorites is True
    assert ctx.library.saved_paths


def test_biblioteca_export_and_import_library(qapp, tmp_path, monkeypatch) -> None:
    ctx = FakeCtx()
    ctx.library.mgr.add_item(
        name="Lluvia", category_id="cat_nature", source_id="rain", license="CC0"
    )
    page = BibliotecaPage(ctx)

    export_path = tmp_path / "export.json"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        staticmethod(lambda *args, **kwargs: (str(export_path), "")),
    )
    page._export_library()
    assert export_path.exists()
    data = json.loads(export_path.read_text(encoding="utf-8"))
    assert len(data["items"]) == 1

    ctx2 = FakeCtx()
    page2 = BibliotecaPage(ctx2)
    import_path = tmp_path / "import.json"
    import_path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        staticmethod(lambda *args, **kwargs: (str(import_path), "")),
    )
    page2._import_library()
    assert len(ctx2.library.mgr.items()) == 1
    assert ctx2.library.mgr.items()[0].name == "Lluvia"
    assert ctx2.library.saved_paths
