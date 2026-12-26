"""Tests de SafetyEngine para Acoustic Shield Professional."""

import numpy as np
import pytest

from src.safety_engine.safety import (
    MAX_FREQUENCY_HZ,
    MIN_FREQUENCY_HZ,
    SafetyConfig,
    SafetyEngine,
)

# ---------------------------------------------------------------------------
# Creación y propiedades
# ---------------------------------------------------------------------------


def test_safety_engine_creation():
    eng = SafetyEngine()
    assert eng.running is False
    assert eng.emergency is False
    assert eng.current_level == 0.0


def test_safety_engine_with_custom_config():
    cfg = SafetyConfig(max_level=0.9, rms_threshold=0.15)
    eng = SafetyEngine(config=cfg)
    assert eng.running is False


# ---------------------------------------------------------------------------
# configure (Configuration Guard)
# ---------------------------------------------------------------------------


def test_configure_valid():
    eng = SafetyEngine()
    eng.configure(level=0.5, mode="pink", eq=[(1000.0, 3.0)])
    assert eng.running is False


def test_configure_mode_empty_raises():
    eng = SafetyEngine()
    with pytest.raises(ValueError):
        eng.configure(level=0.5, mode="", eq=[])


def test_configure_level_out_of_range_raises():
    eng = SafetyEngine()
    with pytest.raises(ValueError):
        eng.configure(level=1.6, mode="pink", eq=[])


def test_configure_eq_band_out_of_range_raises():
    eng = SafetyEngine()
    with pytest.raises(ValueError):
        eng.configure(level=0.5, mode="pink", eq=[(5.0, 3.0)])  # 5 Hz < 10 Hz mínimo


def test_configure_eq_gain_out_of_range_raises():
    eng = SafetyEngine()
    with pytest.raises(ValueError):
        eng.configure(level=0.5, mode="pink", eq=[(1000.0, 25.0)])


# ---------------------------------------------------------------------------
# start / stop / emergency_stop
# ---------------------------------------------------------------------------


def test_start_sets_running_and_soft_ramp():
    eng = SafetyEngine()
    eng.start(level=0.5)
    assert eng.running is True
    assert eng.emergency is False
    assert 0.0 <= eng.current_level <= 0.85


def test_start_after_emergency_raises():
    eng = SafetyEngine()
    eng.start(level=0.3)
    eng.emergency_stop(reason="test")
    with pytest.raises(RuntimeError):
        eng.start(level=0.5)


def test_stop_soft():
    eng = SafetyEngine()
    eng.start(level=0.5)
    eng.stop(reason="user_stop")
    assert eng.running is False
    assert eng.current_level == 0.0


def test_emergency_stop():
    eng = SafetyEngine()
    eng.start(level=0.5)
    eng.emergency_stop(reason="test")
    assert eng.emergency is True
    assert eng.running is False
    assert eng.current_level == 0.0


# ---------------------------------------------------------------------------
# apply
# ---------------------------------------------------------------------------


def test_apply_returns_zeros_when_emergency():
    eng = SafetyEngine()
    sig = np.ones(1024, dtype=np.float64) * 0.5
    eng.emergency_stop(reason="pre")
    out = eng.apply(sig, sample_rate=44100)
    assert np.all(out == 0.0)


def test_apply_frequency_guard_low():
    eng = SafetyEngine()
    sr = 44100
    n = int(1.0 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    sig = np.sin(2.0 * np.pi * 5.0 * t).astype(np.float64)
    eng.start(level=0.5)
    out = eng.apply(sig, sample_rate=sr)
    mid = out[len(out) // 4 : 3 * len(out) // 4]
    assert np.all(np.abs(mid) < 1e-2), f"Baja frecuencia no atenuada: {np.max(np.abs(mid))}"


def test_apply_frequency_guard_high():
    eng = SafetyEngine()
    sr = 44100
    n = int(1.0 * sr)
    t = np.arange(n, dtype=np.float64) / sr
    sig = np.sin(2.0 * np.pi * 20_005.0 * t).astype(np.float64)
    eng.start(level=0.5)
    out = eng.apply(sig, sample_rate=sr)
    mid = out[len(out) // 4 : 3 * len(out) // 4]
    assert np.all(np.abs(mid) < 1e-2), f"Alta frecuencia no atenuada: {np.max(np.abs(mid))}"


def test_apply_peak_limiter():
    eng = SafetyEngine()
    eng.start(level=1.0)
    sig = np.ones(1024, dtype=np.float64) * 1.5
    out = eng.apply(sig, sample_rate=44100)
    assert np.max(np.abs(out)) <= 0.85 + 1e-6


# ---------------------------------------------------------------------------
# set_level / sync_level (Volume Guard)
# ---------------------------------------------------------------------------


def test_set_level_volume_jump_limit():
    eng = SafetyEngine()
    eng.start(level=0.3)
    accepted = eng.set_level(0.7)
    # current_level tras start es 0.0; límite de salto es 0.20 -> 0.20
    assert accepted == pytest.approx(0.20, abs=1e-6), f"accepted={accepted}"


def test_set_level_within_limit():
    eng = SafetyEngine()
    eng.start(level=0.3)
    accepted = eng.set_level(0.1)
    assert accepted == pytest.approx(0.1, abs=1e-6)


def test_sync_level_direct():
    eng = SafetyEngine()
    eng.start(level=0.3)
    eng.sync_level(0.4)
    assert eng.current_level == 0.4


# ---------------------------------------------------------------------------
# on_device_error
# ---------------------------------------------------------------------------


def test_on_device_error_sets_state_and_emergency():
    eng = SafetyEngine()
    eng.on_device_error("test_device_fail")
    snap = eng.snapshot()
    assert snap["device_error"] is True
    assert snap["emergency"] is True
    assert snap["running"] is False


def test_on_device_error_calls_emergency_callback():
    started = []

    def capture_emergency(reason):
        started.append(reason)

    eng = SafetyEngine(on_emergency=capture_emergency)
    eng.on_device_error("mic_disconnect")
    assert len(started) >= 1
    assert "device_error" in started[0]


# ---------------------------------------------------------------------------
# install_crash_protection / snapshot
# ---------------------------------------------------------------------------


def test_install_crash_protection():
    eng = SafetyEngine()
    eng.install_crash_protection()  # atexit handler registrado


def test_snapshot_after_start():
    eng = SafetyEngine()
    eng.start(level=0.4)
    snap = eng.snapshot()
    assert snap["running"] is True
    assert snap["emergency"] is False
    assert snap["level"] == 0.0  # tras start, current_level=0.0


def test_snapshot_after_emergency():
    eng = SafetyEngine()
    eng.start(level=0.5)
    eng.emergency_stop(reason="test")
    snap = eng.snapshot()
    assert snap["emergency"] is True
    assert snap["running"] is False
    assert snap["level"] == 0.0


def test_snapshot_contains_expected_keys():
    eng = SafetyEngine()
    snap = eng.snapshot()
    expected = {
        "running",
        "emergency",
        "level",
        "rms",
        "clipping",
        "device_error",
        "session_elapsed_s",
        "watchdog_failures",
        "soft_gain",
    }
    assert set(snap.keys()) == expected


def test_min_max_frequency_constants():
    assert MIN_FREQUENCY_HZ == 20.0
    assert MAX_FREQUENCY_HZ == 20_000.0


def test_safety_config_defaults():
    cfg = SafetyConfig()
    assert cfg.max_level == 0.5
    assert cfg.rms_threshold == 0.20
    assert cfg.session_limit_s == 3600.0
    assert cfg.volume_jump_limit == 0.20


def test_reconfigure_valid_applies_limits():
    eng = SafetyEngine()
    cfg = SafetyConfig(max_level=0.8, session_limit_s=1800.0, volume_jump_limit=0.1)
    eng.reconfigure(cfg)
    assert eng.config.max_level == 0.8
    assert eng.config.session_limit_s == 1800.0
    assert eng.config.volume_jump_limit == 0.1


def test_reconfigure_while_running_raises():
    eng = SafetyEngine()
    eng.start(level=0.3)
    with pytest.raises(RuntimeError):
        eng.reconfigure(SafetyConfig(max_level=0.9))


def test_reconfigure_invalid_max_level_raises():
    eng = SafetyEngine()
    with pytest.raises(ValueError):
        eng.reconfigure(SafetyConfig(max_level=0.0))
    with pytest.raises(ValueError):
        eng.reconfigure(SafetyConfig(max_level=1.5))


def test_reconfigure_invalid_session_raises():
    eng = SafetyEngine()
    with pytest.raises(ValueError):
        eng.reconfigure(SafetyConfig(session_limit_s=0.0))
