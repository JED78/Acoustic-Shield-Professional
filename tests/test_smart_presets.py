"""Tests de Smart Presets (T8.1-T8.2)."""

from __future__ import annotations

from src.profiles.manager import ProfileManager
from src.profiles.model import Profile
from src.smart_presets import (
    PreferenceProfile,
    SmartPresetEngine,
    build_notes,
    generate_reason,
)


def make_manager() -> ProfileManager:
    mgr = ProfileManager()
    mgr.create(
        name="Blanco",
        sources=["white"],
        proportions={"white": 1.0},
        duration_s=30.0,
        profile_id="p1",
    )
    mgr.create(
        name="Lluvia", sources=["rain"], proportions={"rain": 1.0}, duration_s=60.0, profile_id="p2"
    )
    mgr.create(
        name="Inválido", sources=["noexiste"], proportions={"noexiste": 1.0}, profile_id="p3"
    )
    return mgr


def test_preference_profile_defaults():
    pref = PreferenceProfile()
    assert pref.user_preferences == {}
    assert pref.ratings == {}
    assert pref.history == []
    assert pref.durations == {}
    assert pref.last_used == {}


def test_preference_profile_roundtrip():
    pref = PreferenceProfile(
        user_preferences={"white": 0.8},
        ratings={"p1": 8.0},
        history=["p1"],
        durations={"p1": 30.0},
    )
    data = pref.to_dict()
    clone = PreferenceProfile.from_dict(data)
    assert clone == pref


def test_set_preference_and_record_use():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    engine.set_preference("white", 0.9)
    engine.record_use("p1", 45.0)
    pref = engine.preference
    assert pref is not None
    assert pref.user_preferences["white"] == 0.9
    assert "p1" in pref.history
    assert pref.durations["p1"] == 45.0


def test_set_preference_profile_data():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    engine.set_preference_data(
        user_preferences={"white": 0.9},
        ratings={"p1": 9.0},
        history=["p1"],
        durations={"p1": 30.0},
    )
    assert engine.preference is not None
    assert engine.preference.user_preferences["white"] == 0.9
    assert engine.preference.ratings["p1"] == 9.0


def test_recommend_filters_invalid():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    recs = engine.recommend()
    ids = [r.profile_id for r in recs]
    assert "p1" in ids and "p2" in ids
    assert "p3" not in ids  # perfil inválido


def test_recommend_order_by_score():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    # p1 (blanco) tiene rating alto y preference
    engine.set_preference_data(
        user_preferences={"white": 0.9}, ratings={"p1": 10.0}, history=["p1"]
    )
    recs = engine.recommend(n=1)
    assert len(recs) == 1
    assert recs[0].profile_id == "p1"
    assert recs[0].score > 0.9


def test_recommend_only_applicable_false_keeps_invalid():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    recs = engine.recommend(only_applicable=False)
    assert any(r.profile_id == "p3" and not r.applicable for r in recs)


def test_is_safe_duration_restriction():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    max_dur = engine.max_duration_s()
    assert max_dur is not None
    big = mgr.create(name="Big", sources=["white"], proportions={"white": 1.0}, duration_s=7200.0)
    small = mgr.get("p1")
    assert engine.is_safe(small) is True
    assert engine.is_safe(big) is False


def test_is_safe_invalid_profile():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    bad = mgr.create(name="Bad", sources=["noexiste"], proportions={"noexiste": 1.0})
    assert engine.is_safe(bad) is False


def test_explain_uses_reason():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    recs = engine.recommend(n=1)
    rec = recs[0]
    text = engine.explain(rec)
    assert "Blanco" in text or "white" in text
    assert "Puntuación" in text or "afinidad" in text


def test_generate_reason_basic():
    profile = Profile(id="x", name="X", sources=["white"], proportions={"white": 1.0})
    reason = generate_reason(profile, None, 0.7)
    assert "Puntuación" in reason
    assert "fuentes" in reason
    notes = build_notes(profile, None)
    assert notes == []


def test_build_notes_with_problems():
    profile = Profile(id="x", name="X", sources=["noexiste"], proportions={"noexiste": 1.0})
    notes = build_notes(profile, ["fuente desconocida: 'noexiste'"])
    assert any("noexiste" in n for n in notes)
    assert any("recomienda" in n for n in notes)


def test_record_rating_affects_score():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    engine.record_rating("p1", 2.0)
    engine.record_rating("p2", 10.0)
    recs = engine.recommend(n=1)
    # p2 con rating alto -> mayor score que p1 con rating bajo
    assert recs[0].profile_id == "p2"


def test_preference_profile_export_import():
    mgr = make_manager()
    engine = SmartPresetEngine(mgr)
    engine.set_preference("white", 0.5)
    data = engine.get_preference_dict()
    engine2 = SmartPresetEngine(make_manager())
    engine2.load_preference_dict(data)
    assert engine2.preference is not None
    assert engine2.preference.user_preferences["white"] == 0.5
