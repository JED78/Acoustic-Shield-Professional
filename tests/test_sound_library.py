"""Tests de Sound Library (T9.1-T9.2)."""

from __future__ import annotations

import numpy as np
import pytest

from src.sound_library import (
    LIBRARY_VERSION,
    Category,
    SoundItem,
    SoundLibraryManager,
)


def make_manager() -> SoundLibraryManager:
    mgr = SoundLibraryManager()
    mgr.seed_categories()
    # Items de prueba
    mgr.add_item(
        name="Lluvia suave",
        category_id="cat_nature",
        source_id="rain",
        duration_s=60.0,
        tags=["agua", "suave"],
        license="CC0",
    )
    mgr.add_item(
        name="Ruido blanco",
        category_id="cat_noise",
        source_id="white",
        duration_s=30.0,
        tags=["dsp", "blanco"],
        license="MIT",
    )
    mgr.add_item(
        name="Océano",
        category_id="cat_nature",
        source_id="ocean",
        duration_s=120.0,
        tags=["agua", "profundo"],
        license="CC-BY",
    )
    return mgr


def test_library_version():
    assert LIBRARY_VERSION == "1.0.0"


def test_category_defaults():
    cat = Category(id="c1", name="Test", description="desc", tags=["a", "b"])
    assert cat.id == "c1"
    assert cat.name == "Test"
    assert cat.description == "desc"
    assert cat.tags == ["a", "b"]


def test_category_roundtrip():
    cat = Category(id="c1", name="Test", description="desc", tags=["a"])
    data = cat.to_dict()
    clone = Category.from_dict(data)
    assert clone == cat


def test_sounditem_defaults():
    item = SoundItem(
        id="i1",
        name="Test",
        category_id="c1",
        source_id="white",
        duration_s=10.0,
        tags=["t1"],
        license="CC0",
        license_url="url",
        path="/tmp/x.wav",
        preview=True,
        favorites=False,
    )
    assert item.id == "i1"
    assert item.source_id == "white"
    assert item.preview is True
    assert item.favorites is False


def test_sounditem_roundtrip():
    item = SoundItem(
        id="i1",
        name="Test",
        category_id="c1",
        source_id="rain",
        duration_s=10.0,
        tags=["a"],
        license="CC0",
        license_url="u",
        path="p",
        preview=True,
        favorites=True,
    )
    data = item.to_dict()
    clone = SoundItem.from_dict(data)
    assert clone == item


def test_seed_categories():
    mgr = SoundLibraryManager()
    mgr.seed_categories()
    assert len(mgr.categories()) == 3
    # Llamar dos veces no duplica
    mgr.seed_categories()
    assert len(mgr.categories()) == 3


def test_add_category():
    mgr = SoundLibraryManager()
    cat = mgr.add_category(name="TestCat", description="desc", tags=["t1"])
    assert cat.id in mgr._categories
    assert mgr.get_category(cat.id).name == "TestCat"


def test_add_duplicate_category_raises():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Test", category_id="c1")
    with pytest.raises(ValueError):
        mgr.add_category(name="Test", category_id="c1")


def test_remove_category():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Test", category_id="c1")
    mgr.remove_category("c1")
    with pytest.raises(KeyError):
        mgr.get_category("c1")


def test_update_category():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Old", category_id="c1")
    cat = mgr.update_category("c1", name="New", description="d", tags=["x"])
    assert cat.name == "New"
    assert cat.description == "d"
    assert cat.tags == ["x"]


def test_add_item():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Cat", category_id="c1")
    item = mgr.add_item(name="Item", category_id="c1", source_id="white")
    assert item.id in mgr._items
    assert mgr.get_item(item.id).name == "Item"


def test_add_item_invalid_category_raises():
    mgr = SoundLibraryManager()
    with pytest.raises(KeyError):
        mgr.add_item(name="Item", category_id="nonexist")


def test_add_item_preserves_file_hash(tmp_path):
    mgr = SoundLibraryManager()
    mgr.add_category(name="Cat", category_id="c1")
    p = tmp_path / "audio.wav"
    p.write_bytes(b"sound-data")
    item = mgr.add_item(name="Audio", category_id="c1", path=str(p))
    assert item.file_hash
    assert item.file_hash == mgr.get_item(item.id).file_hash


def test_add_item_deduplicates_by_path(tmp_path):
    mgr = SoundLibraryManager()
    mgr.add_category(name="Cat", category_id="c1")
    p = tmp_path / "audio.wav"
    p.write_bytes(b"sound-data")
    first = mgr.add_item(name="Primero", category_id="c1", path=str(p))
    second = mgr.add_item(name="Segundo", category_id="c1", path=str(p))
    assert second.id == first.id
    assert len(mgr.items()) == 1
    assert second.name == "Primero"


def test_add_item_deduplicates_by_file_hash():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Cat", category_id="c1")
    first = mgr.add_item(name="Uno", category_id="c1", path="/tmp/a.wav", file_hash="abc123")
    second = mgr.add_item(name="Dos", category_id="c1", path="/tmp/b.wav", file_hash="abc123")
    assert second.id == first.id
    assert len(mgr.items()) == 1


def test_remove_item():
    mgr = make_manager()
    item_id = mgr.items()[0].id
    mgr.remove_item(item_id)
    with pytest.raises(KeyError):
        mgr.get_item(item_id)


def test_update_item():
    mgr = make_manager()
    item_id = mgr.items()[0].id
    mgr.update_item(item_id, name="Nuevo", description="desc", tags=["x"])
    item = mgr.get_item(item_id)
    assert item.name == "Nuevo"
    assert item.description == "desc"
    assert item.tags == ["x"]


def test_items_by_category():
    mgr = make_manager()
    nature = mgr.items_by_category("cat_nature")
    assert len(nature) == 2
    assert all(i.category_id == "cat_nature" for i in nature)


def test_toggle_favorite():
    mgr = make_manager()
    item_id = mgr.items()[0].id
    assert mgr.get_item(item_id).favorites is False
    mgr.toggle_favorite(item_id)
    assert mgr.get_item(item_id).favorites is True
    mgr.toggle_favorite(item_id)
    assert mgr.get_item(item_id).favorites is False


def test_set_favorite():
    mgr = make_manager()
    item_id = mgr.items()[0].id
    mgr.set_favorite(item_id, True)
    assert mgr.get_item(item_id).favorites is True
    mgr.set_favorite(item_id, False)
    assert mgr.get_item(item_id).favorites is False


def test_favorites_list():
    mgr = make_manager()
    item_id = mgr.items()[0].id
    mgr.set_favorite(item_id, True)
    favs = mgr.favorites()
    assert len(favs) == 1
    assert favs[0].id == item_id


def test_search_empty_query_returns_all():
    mgr = make_manager()
    results = mgr.search()
    assert len(results) == 3


def test_search_by_query():
    mgr = make_manager()
    results = mgr.search(query="lluvia")
    assert len(results) == 1
    assert results[0].name == "Lluvia suave"


def test_search_by_category():
    mgr = make_manager()
    results = mgr.search(category_id="cat_nature")
    assert len(results) == 2
    assert all(r.category_id == "cat_nature" for r in results)


def test_search_by_tag():
    mgr = make_manager()
    results = mgr.search(tag="agua")
    assert len(results) == 2
    assert all("agua" in r.tags for r in results)


def test_search_by_source():
    mgr = make_manager()
    results = mgr.search(source_id="white")
    assert len(results) == 1
    assert results[0].source_id == "white"


def test_search_favorites_only():
    mgr = make_manager()
    mgr.set_favorite(mgr.items()[0].id, True)
    results = mgr.search(favorites_only=True)
    assert len(results) == 1
    assert results[0].favorites is True


def test_export_import_roundtrip(tmp_path):
    mgr = make_manager()
    mgr.set_favorite(mgr.items()[0].id, True)
    # export
    data = mgr.export_library()
    assert data["version"] == LIBRARY_VERSION
    assert len(data["categories"]) == 3
    assert len(data["items"]) == 3
    # import into new manager
    mgr2 = SoundLibraryManager()
    mgr2.import_library(data)
    assert len(mgr2.categories()) == 3
    assert len(mgr2.items()) == 3
    # favorites preserved
    assert mgr2.favorites()[0].name == "Lluvia suave"


def test_import_invalid_category_raises():
    mgr = SoundLibraryManager()
    mgr.seed_categories()
    bad_data = {
        "version": LIBRARY_VERSION,
        "categories": [{"id": "cat_x", "name": "X", "description": "", "tags": []}],
        "items": [
            {
                "id": "i1",
                "name": "Bad",
                "category_id": "cat_missing",
                "description": "",
                "source_id": "",
                "duration_s": 0,
                "tags": [],
                "license": "",
                "license_url": "",
                "path": "",
                "preview": False,
                "favorites": False,
                "created": "",
                "updated": "",
            }
        ],
    }
    with pytest.raises(ValueError):
        mgr.import_library(bad_data)


def test_save_load_json(tmp_path):
    mgr = make_manager()
    mgr.set_favorite(mgr.items()[0].id, True)
    path = tmp_path / "library.json"
    mgr.save(str(path))
    mgr2 = SoundLibraryManager.load(str(path))
    assert len(mgr2.categories()) == 3
    assert len(mgr2.items()) == 3
    assert mgr2.favorites()[0].name == "Lluvia suave"


def test_len_and_iter():
    mgr = make_manager()
    assert len(mgr) == 3
    items = list(mgr)
    assert len(items) == 3


def test_license_fields():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Cat", category_id="c1")
    item = mgr.add_item(
        name="Licensed",
        category_id="c1",
        source_id="white",
        license="CC-BY-4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
    )
    assert item.license == "CC-BY-4.0"
    assert item.license_url == "https://creativecommons.org/licenses/by/4.0/"


def test_preview_flag():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Cat", category_id="c1")
    item = mgr.add_item(name="Previewable", category_id="c1", preview=True)
    assert item.preview is True
    # preview es solo bandera; la reproducción a bajo volumen la gestiona el motor de audio


def test_default_categories_content():
    mgr = SoundLibraryManager()
    mgr.seed_categories()
    cats = {c.id: c for c in mgr.categories()}
    assert "cat_ambient" in cats
    assert "cat_nature" in cats
    assert "cat_noise" in cats
    assert cats["cat_nature"].name == "Naturaleza"


def test_preview_item_no_source():
    mgr = SoundLibraryManager()
    mgr.add_category(name="Cat", category_id="c1")
    item = mgr.add_item(name="No source", category_id="c1", source_id="")
    preview = mgr.preview_item(item.id)
    assert isinstance(preview, np.ndarray)
    assert preview.dtype == np.float64
    # sin source_id, la señal es silencio (varios segundos)
    assert abs(preview).max() == 0.0
    assert len(preview) > 0


def test_preview_item_with_source():
    mgr = make_manager()
    item_id = mgr.items()[0].id
    preview = mgr.preview_item(item_id, low_volume=0.1)
    assert isinstance(preview, np.ndarray)
    assert preview.dtype == np.float64
    # pico <= 0.95
    assert abs(preview).max() <= 0.95 + 1e-6
    # nivel bajo ~ -14 dB (factor 0.2): energia ~0.04 de la original
    # check magnitud no sea nula
    assert abs(preview).max() > 0


def test_preview_item_custom_duration():
    mgr = make_manager()
    item_id = mgr.items()[1].id  # "Ruido blanco" dura 30s
    preview = mgr.preview_item(item_id, duration_s=1.0)
    assert isinstance(preview, np.ndarray)
    n = int(1.0 * 44100)  # 1 segundo a 44.1kHz
    assert len(preview) == n


def test_preview_item_low_volume_zero():
    mgr = make_manager()
    item_id = mgr.items()[0].id
    # volume 0 debe dar silencio
    preview = mgr.preview_item(item_id, low_volume=0.0)
    assert isinstance(preview, np.ndarray)
    assert abs(preview).max() == 0.0
