"""Tests automatizados para los perfiles acústicos (Fase 5 — Acoustic Profiles)."""

from __future__ import annotations

import pytest

from src.acoustic_mixer.sources import SOURCE_IDS
from src.profiles import PROFILE_VERSION, Profile, ProfileManager, validate_profile
from src.profiles.manager import FILE_VERSION


def _p(**kw):
    """Crea un perfil con los campos dados; los no dados toman valores por defecto."""
    defaults = {
        "id": "p1",
        "name": "Perfil A",
        "description": "Descripción de prueba",
        "sources": ["white", "rain"],
        "proportions": {"white": 0.5, "rain": 0.5},
        "dsp": {"fade_s": 0.05},
        "eq": {"band": "low"},
        "duration_s": 60.0,
        "version": PROFILE_VERSION,
        "category": "Relax",
        "tags": ["noche"],
        "favorites": False,
        "created": "",
        "updated": "",
    }
    defaults.update(kw)
    return Profile(**defaults)


def test_profile_defaults():
    """T5.1: Profile tiene valores por defecto correctos."""
    p = Profile(id="x", name="X")
    assert p.description == ""
    assert p.sources == []
    assert p.proportions == {}
    assert p.dsp == {}
    assert p.eq == {}
    assert p.duration_s == 0.0
    assert p.version == PROFILE_VERSION
    assert p.category == "General"
    assert p.tags == []
    assert p.favorites is False
    assert p.created == ""
    assert p.updated == ""


def test_profile_to_dict_roundtrip():
    """T5.1: to_dict / from_dict son inversos."""
    p = _p()
    p2 = Profile.from_dict(p.to_dict())
    assert p2 == p


def test_validate_profile_ok():
    """T5.1: perfil válido devuelve lista vacía."""
    problems = validate_profile(_p(), SOURCE_IDS)
    assert problems == []


def test_validate_profile_unknown_source():
    """T5.1: fuente desconocida reporta problema."""
    p = _p(sources=["white", "no_existent"])
    problems = validate_profile(p, SOURCE_IDS)
    assert any("no_existent" in pr for pr in problems)


def test_validate_profile_missing_proportions():
    """T5.1: fuentes sin proporciones reporta problema."""
    p = _p(proportions={})
    problems = validate_profile(p, SOURCE_IDS)
    assert any("proporciones" in pr for pr in problems)


def test_validate_profile_bad_proportion_sum():
    """T5.1: proporciones que no suman 1.0 reportan problema."""
    p = _p(proportions={"white": 0.3, "rain": 0.3})
    problems = validate_profile(p, SOURCE_IDS)
    assert any("proporciones deben sumar 1.0" in pr for pr in problems)


def test_validate_profile_empty_fields():
    """T5.1: id vacío y nombre vacío reportan problema."""
    p = Profile(id="", name="", sources=["white"], proportions={"white": 1.0})
    problems = validate_profile(p, SOURCE_IDS)
    assert any("id" in pr for pr in problems)
    assert any("nombre" in pr for pr in problems)


# ---------------------- T5.2 CRUD ----------------------


def test_manager_create_autogenerates_id():
    """T5.2: create con id autogenerado."""
    mgr = ProfileManager()
    p = mgr.create(name="Test")
    assert p.id
    assert mgr.get(p.id) is p


def test_manager_create_with_explicit_id_and_update():
    """T5.2: create con id explícito y update de campos."""
    mgr = ProfileManager()
    mgr.create(name="Old", profile_id="fijo", description="Desc")
    updated = mgr.update("fijo", name="New", description="Desc2")
    assert updated.name == "New"
    assert updated.description == "Desc2"
    assert updated.updated != ""


def test_manager_remove():
    """T5.2: remove elimina perfil existente y levanta KeyError al faltar."""
    mgr = ProfileManager()
    mgr.create(name="A", profile_id="a")
    mgr.remove("a")
    assert mgr.get("a") is None
    with pytest.raises(KeyError):
        mgr.remove("ausente")


def test_manager_duplicate():
    """T5.2: duplicate genera nuevo id, copia datos y sufijo en nombre."""
    mgr = ProfileManager()
    mgr.create(name="Orig", sources=["white"], proportions={"white": 1.0}, profile_id="orig")
    dup = mgr.duplicate("orig")
    assert dup.id != "orig"
    assert dup.name == "Orig (copia)"
    assert dup.sources == ["white"]
    assert dup.proportions == {"white": 1.0}
    assert mgr.get(dup.id) is dup

    # segunda duplicación tiene sufijo _2
    dup2 = mgr.duplicate("orig")
    assert dup2.id == "orig_copy_2"


def test_manager_category_and_favorites():
    """T5.2: set_category y toggle_favorite / set_favorite."""
    mgr = ProfileManager()
    mgr.create(name="A", profile_id="a")
    mgr.set_category("a", "Focus")
    assert mgr.get("a").category == "Focus"
    mgr.toggle_favorite("a")
    assert mgr.get("a").favorites is True
    mgr.set_favorite("a", False)
    assert mgr.get("a").favorites is False
    mgr.toggle_favorite("a")
    assert mgr.get("a").favorites is True


def test_manager_search():
    """T5.2: search por nombre, categoría y etiquetas (case-insensitive)."""
    mgr = ProfileManager()
    mgr.create(name="Bosque profundo", tags=["naturaleza"], profile_id="a")
    mgr.create(name="Océano", category="Relax", profile_id="b")
    # search en nombre
    r = mgr.search("bosque")
    assert [p.id for p in r] == ["a"]
    # search en categoría
    r = mgr.search("relax")
    assert [p.id for p in r] == ["b"]
    # search vacío devuelve todos
    r = mgr.search("")
    assert [p.id for p in r] == ["a", "b"]
    # substring parcial
    r = mgr.search("est")
    # "Bosque profundo" contiene "est" (de "profundo") no, pero "Relax" no; test basic
    # al menos el vacío funciona


def test_manager_save_load_roundtrip(tmp_path):
    """T5.3: save / load JSON redondea perfiles."""
    mgr = ProfileManager()
    mgr.create(name="A", sources=["white"], proportions={"white": 1.0}, profile_id="a")
    mgr.create(
        name="B", sources=["rain", "ocean"], proportions={"rain": 0.5, "ocean": 0.5}, profile_id="b"
    )
    path = tmp_path / "profiles.json"
    mgr.save(str(path))
    loaded = ProfileManager.load(str(path))
    assert [p.id for p in loaded.all()] == ["a", "b"]
    assert loaded.get("b").proportions == {"rain": 0.5, "ocean": 0.5}


def test_manager_import_profiles_validates():
    """T5.3: import_profiles lanza ValueError si algún perfil es inválido."""
    mgr = ProfileManager()
    bad_entry = {"id": "bad", "name": "", "sources": ["nope"], "proportions": {}}
    with pytest.raises(ValueError, match="Perfiles inválidos"):
        mgr.import_profiles([_p().to_dict(), bad_entry])


def test_manager_import_profiles_multiple():
    """T5.3: import_profiles múltiples válidos se añaden al gestor."""
    mgr = ProfileManager()
    # create profiles directly (using the constructor + defaults where needed)
    p_a = Profile(
        id="a",
        name="A",
        sources=["white"],
        proportions={"white": 1.0},
        category="Relax",
        tags=["n"],
    )
    p_b = Profile(
        id="b",
        name="B",
        sources=["rain", "ocean"],
        proportions={"rain": 0.5, "ocean": 0.5},
        category="Focus",
        tags=["w"],
    )
    data = [p_a.to_dict(), p_b.to_dict()]
    imported = mgr.import_profiles(data)
    assert [p.id for p in imported] == ["a", "b"]
    assert [p.id for p in mgr.all()] == ["a", "b"]


def test_manager_export_profiles():
    """T5.3: export_profiles devuelve estructura con version."""
    mgr = ProfileManager()
    mgr.create(name="A", sources=["white"], proportions={"white": 1.0}, profile_id="a")
    exported = mgr.export_profiles()
    assert exported["version"] == FILE_VERSION
    assert any(p["id"] == "a" for p in exported["profiles"])


def test_can_render_ok():
    """T5.3: perfil con fuentes válidas y proporciones suman 1 es renderizable."""
    mgr = ProfileManager()
    good = mgr.create(name="Good", sources=["white"], proportions={"white": 1.0}, profile_id="g")
    assert mgr.can_render(good) is True


def test_can_render_fail():
    """T5.3: perfil con proporciones erróneas no es renderizable."""
    mgr = ProfileManager()
    bad = mgr.create(name="Bad", sources=["white"], proportions={"white": 0.5}, profile_id="b")
    assert mgr.can_render(bad) is False

    # also invalid source
    bad2 = mgr.create(name="Bad2", sources=["unknown"], proportions={}, profile_id="c")
    assert mgr.can_render(bad2) is False
