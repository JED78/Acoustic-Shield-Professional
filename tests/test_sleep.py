"""Tests para Fase 10 — Sleep Mode (T10.1, T10.2)."""

from __future__ import annotations

import pytest

from src.sleep import (
    SLEEP_VERSION,
    SleepConfig,
    SleepModeEngine,
    SleepSession,
    SleepState,
)


def test_sleep_config_defaults():
    cfg = SleepConfig()
    assert cfg.duration_s == 3600.0
    assert cfg.fade_out_s == 300.0
    assert cfg.night_mode is True
    assert cfg.brightness == 0.2
    assert cfg.master_volume == 0.3
    assert cfg.ambient_sources == ["rain", "ocean", "wind", "forest", "ambient"]
    assert set(cfg.proportions.keys()) == set(cfg.ambient_sources)


def test_sleep_config_validation_duration():
    with pytest.raises(ValueError, match="duration_s debe ser > 0"):
        SleepConfig(duration_s=0)
    with pytest.raises(ValueError, match="duration_s debe ser > 0"):
        SleepConfig(duration_s=-1)


def test_sleep_config_validation_fade_out():
    with pytest.raises(ValueError, match="fade_out_s no puede ser negativo"):
        SleepConfig(fade_out_s=-1)
    with pytest.raises(ValueError, match="fade_out_s no puede exceder duration_s"):
        SleepConfig(duration_s=100, fade_out_s=200)


def test_sleep_config_validation_brightness():
    with pytest.raises(ValueError, match="brightness debe estar en"):
        SleepConfig(brightness=1.5)
    with pytest.raises(ValueError, match="brightness debe estar en"):
        SleepConfig(brightness=-0.1)


def test_sleep_config_validation_master_volume():
    with pytest.raises(ValueError, match="master_volume debe estar en"):
        SleepConfig(master_volume=1.5)
    with pytest.raises(ValueError, match="master_volume debe estar en"):
        SleepConfig(master_volume=-0.1)


def test_sleep_config_to_dict_from_dict_roundtrip():
    cfg = SleepConfig(
        profile_id="p1",
        duration_s=1800.0,
        fade_out_s=120.0,
        night_mode=False,
        brightness=0.5,
        master_volume=0.4,
        ambient_sources=["rain", "ocean"],
        proportions={"rain": 0.6, "ocean": 0.4},
    )
    data = cfg.to_dict()
    cfg2 = SleepConfig.from_dict(data)
    assert cfg2.profile_id == "p1"
    assert cfg2.duration_s == 1800.0
    assert cfg2.fade_out_s == 120.0
    assert cfg2.night_mode is False
    assert cfg2.brightness == 0.5
    assert cfg2.master_volume == 0.4
    assert cfg2.ambient_sources == ["rain", "ocean"]
    assert cfg2.proportions == {"rain": 0.6, "ocean": 0.4}


def test_sleep_session_to_dict_from_dict():
    cfg = SleepConfig()
    sess = SleepSession(config=cfg, elapsed_s=10.0, state=SleepState.PLAYING, current_volume=0.5)
    data = sess.to_dict()
    sess2 = SleepSession.from_dict(data)
    assert abs(sess2.elapsed_s - 10.0) < 1e-9
    assert sess2.state == SleepState.PLAYING
    assert abs(sess2.current_volume - 0.5) < 1e-9
    assert sess2.config.duration_s == cfg.duration_s


def test_engine_start_session():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=100.0, fade_out_s=20.0)
    sess = eng.start(cfg)
    assert sess.config.duration_s == 100.0
    assert sess.state == "idle"  # start devuelve en idle, luego se actualiza a playing con update
    assert eng.is_active() is False
    assert eng.get_remaining_s() == 100.0


def test_engine_update_before_fade():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=100.0, fade_out_s=20.0)
    eng.start(cfg)

    # Avanzar 30 segundos (antes de fade-out que empieza en 80s)
    eng.update(30.0)
    assert eng.get_elapsed_s() == 30.0
    assert eng.get_current_volume() == 1.0
    assert eng.get_volume_envelope() == 1.0
    assert eng.is_active() is True
    assert eng.get_remaining_s() == 70.0


def test_engine_update_during_fade():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=100.0, fade_out_s=20.0)
    eng.start(cfg)

    # Avanzar a 90s (dentro del fade-out: 10s en fade de 20s -> vol = 0.5)
    eng.update(90.0)
    assert abs(eng.get_elapsed_s() - 90.0) < 1e-9
    # t_in_fade = 90 - 80 = 10, fade=20 -> vol = 1 - 10/20 = 0.5
    assert abs(eng.get_current_volume() - 0.5) < 1e-3


def test_engine_update_completes_session():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=100.0, fade_out_s=20.0)
    eng.start(cfg)

    # Avanzar más allá de la duración total
    eng.update(110.0)
    assert eng.is_active() is False
    assert eng.is_stopped() is True
    assert eng.get_current_volume() == 0.0
    assert eng.get_remaining_s() == 0.0
    sess = eng.get_session()
    assert sess is not None
    assert sess.state == "completed"


def test_engine_stop_immediate():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=100.0, fade_out_s=20.0)
    eng.start(cfg)
    eng.update(50.0)
    assert eng.is_active() is True

    eng.stop()
    assert eng.is_active() is False
    assert eng.is_stopped() is True
    assert eng.get_current_volume() == 0.0
    sess = eng.get_session()
    assert sess is not None
    assert sess.state == "stopped"


def test_engine_render_returns_signal_when_active():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=10.0, fade_out_s=5.0, master_volume=0.5)
    eng.start(cfg)
    eng.update(1.0)  # activa playing
    signal = eng.render(0.1)
    assert signal is not None
    assert len(signal) > 0
    assert signal.dtype == float
    # Pico no debe exceder 0.95 (limit_peak)
    assert abs(signal).max() <= 0.95 + 1e-6


def test_engine_render_empty_when_idle_or_stopped():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=10.0, fade_out_s=0.0)
    eng.start(cfg)
    # idle - no update called
    sig = eng.render(0.1)
    assert len(sig) == 0

    # playing
    eng.update(1.0)
    sig = eng.render(0.1)
    assert len(sig) > 0

    # stopped
    eng.stop()
    sig = eng.render(0.1)
    assert len(sig) == 0


def test_engine_night_mode_and_brightness_config():
    cfg = SleepConfig(night_mode=True, brightness=0.1)
    assert cfg.night_mode is True
    assert cfg.brightness == 0.1

    cfg2 = SleepConfig(night_mode=False, brightness=0.8)
    assert cfg2.night_mode is False
    assert cfg2.brightness == 0.8


def test_engine_render_segments():
    eng = SleepModeEngine(sample_rate=44100)
    cfg = SleepConfig(duration_s=6.0, fade_out_s=1.0)
    eng.start(cfg)
    eng.update(1.0)
    segs = eng.render_segments(n_segments=3, segment_duration=2.0)
    assert len(segs) == 3
    for s in segs:
        assert len(s) > 0


def test_sleep_version_exported():
    assert SLEEP_VERSION == "1.0.0"


def test_sleep_state_constants():
    assert SleepState.IDLE == "idle"
    assert SleepState.PLAYING == "playing"
    assert SleepState.FADING == "fading"
    assert SleepState.STOPPED == "stopped"
    assert SleepState.COMPLETED == "completed"
