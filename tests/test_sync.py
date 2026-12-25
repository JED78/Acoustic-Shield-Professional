"""Tests de sincronización F11 (prompt §14): señales conocidas vía tap, sin altavoces."""

from __future__ import annotations

import time

import numpy as np
import pytest

from src.audio import processors
from src.audio.engine import AudioEngine
from src.visualization import TapBridge
from src.visualization.analysis_worker import AnalysisConfig, analyze_frame
from src.visualization.audio_frame import AudioFrame

SR = 44100
CFG = AnalysisConfig(n_fft=2048, n_bins=128, smoothing=0.0)


def _frame(samples: np.ndarray, session: int = 1, seq: int = 1) -> AudioFrame:
    return AudioFrame(
        session_id=session,
        seq=seq,
        timestamp=time.perf_counter(),
        playback_pos_s=0.0,
        sample_rate=float(SR),
        samples=np.asarray(samples, dtype=np.float32).reshape(-1, 1),
    )


def _sine(freq: float, amp: float = 0.5, seconds: float = 1.0) -> np.ndarray:
    t = np.arange(int(SR * seconds)) / SR
    return (amp * np.sin(2 * np.pi * freq * t)).astype(np.float64)


def _collect(
    bridge: TapBridge, engine: AudioEngine, min_rms: float = 1e-4, timeout_s: float = 15.0
):
    """Tira de bloques del backend simulado hasta tener un snapshot con señal."""
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        engine.pull_block(2048)
        bridge.pump_sync()
        snap = bridge.latest()
        if snap is not None and snap.rms_linear >= min_rms:
            return snap
    raise AssertionError("sin señal en el tap tras el timeout")


@pytest.fixture()
def rig():
    eng = AudioEngine(sample_rate=SR)
    # Rampa suave corta: medimos en régimen permanente (sin ella, la rampa
    # 0→nivel se suma al nivel del generador durante los primeros segundos).
    eng.safety.config.soft_ramp_s = 0.05
    bridge = TapBridge(CFG)
    bridge.attach(eng)
    yield eng, bridge
    try:
        eng.stop()
    except Exception:
        pass
    bridge.detach()


# --- 11.1/11.2 señales conocidas (frames directos, deterministas) -------------


def test_sine_440_peak():
    snap = analyze_frame(_frame(_sine(440.0)), CFG)
    assert abs(snap.peak_freq_hz - 440.0) <= 45.0  # ±~2 bins de 2048@44100
    assert snap.peak_dbfs > -12.0  # amplitud 0.5 ≈ -6 dBFS


def test_sine_1000_peak_not_440():
    snap = analyze_frame(_frame(_sine(1000.0)), CFG)
    assert abs(snap.peak_freq_hz - 1000.0) <= 45.0
    assert abs(snap.peak_freq_hz - 440.0) > 100.0  # regresión bug viejo (siempre 440)


def test_mix_440_880_two_peaks():
    x = _sine(440.0, 0.4) + _sine(880.0, 0.4)
    freqs, db = processors.spectrum_dbfs(x, SR, n_fft=2048, n_bins=128)
    assert len(freqs) == 128

    def db_near(target: float) -> float:
        idx = int(np.argmin(np.abs(freqs - target)))
        return float(np.max(db[max(0, idx - 1) : idx + 2]))

    assert db_near(440.0) > -25.0
    assert db_near(880.0) > -25.0


def test_attenuation_6db():
    loud = analyze_frame(_frame(_sine(440.0, 0.5)), CFG)
    quiet = analyze_frame(_frame(_sine(440.0, 0.25)), CFG)  # mitad = −6.02 dB
    diff = loud.rms_dbfs - quiet.rms_dbfs
    assert abs(diff - 6.02) <= 0.5


def test_eq_band_boost_and_cut():
    x = _sine(1000.0, 0.4, seconds=2.0)
    base = analyze_frame(_frame(x), CFG).peak_dbfs
    boosted = processors.apply_eq(x, [(1000.0, 12.0)], SR)
    cut = processors.apply_eq(x, [(1000.0, -12.0)], SR)
    assert analyze_frame(_frame(boosted), CFG).peak_dbfs > base + 3.0
    assert analyze_frame(_frame(cut), CFG).peak_dbfs < base - 3.0
    # La respuesta analítica coincide en signo con lo aplicado
    resp = processors.eq_response(np.array([1000.0]), [(1000.0, 12.0)])
    assert resp[0] > 3.0


def test_silence_floor_no_fake_peaks():
    snap = analyze_frame(_frame(np.zeros(SR)), CFG)
    assert snap.rms_linear == 0.0
    assert snap.peak_dbfs <= -100.0
    assert np.all(snap.dbfs <= processors.DB_FLOOR + 1e-9)


# --- 11.1 vía engine real (fake) + tap ------------------------------------------


def test_engine_tone_440_via_tap(rig):
    eng, bridge = rig
    eng.start(mode="tone", level=0.5, eq=[], adaptive=False, freq=440.0, waveform="sine", fake=True)
    snap = _collect(bridge, eng)
    assert snap.source_label == "Salida digital final"
    assert abs(snap.peak_freq_hz - 440.0) <= 60.0


def test_engine_tone_1000_via_tap(rig):
    eng, bridge = rig
    eng.start(
        mode="tone", level=0.5, eq=[], adaptive=False, freq=1000.0, waveform="sine", fake=True
    )
    snap = _collect(bridge, eng)
    assert abs(snap.peak_freq_hz - 1000.0) <= 60.0


def test_engine_level_attenuation_6db(rig):
    eng, bridge = rig
    eng.start(mode="white", level=0.4, eq=[], adaptive=False, fake=True)
    loud = _collect(bridge, eng)
    # deja estabilizar el soft-start y promedia varios snapshots
    vals = [loud.rms_dbfs]
    for _ in range(8):
        eng.pull_block(2048)
        bridge.pump_sync()
        s = bridge.latest()
        if s is not None:
            vals.append(s.rms_dbfs)
    loud_db = float(np.median(vals))
    eng.stop()
    eng.start(mode="white", level=0.2, eq=[], adaptive=False, fake=True)
    quiet = _collect(bridge, eng)
    vals = [quiet.rms_dbfs]
    for _ in range(8):
        eng.pull_block(2048)
        bridge.pump_sync()
        s = bridge.latest()
        if s is not None:
            vals.append(s.rms_dbfs)
    quiet_db = float(np.median(vals))
    assert abs((loud_db - quiet_db) - 6.02) <= 1.0


def test_mixer_audible_via_tap(rig):
    from src.acoustic_mixer import AcousticMixer

    eng, bridge = rig
    mixer = AcousticMixer(sample_rate=SR)
    mixer.add_source("rain", intensity=0.8, enabled=True)
    eng.set_mixer(mixer)
    eng.start(mode="white", level=0.5, eq=[], adaptive=False, fake=True)
    snap = _collect(bridge, eng, min_rms=5e-4)
    assert snap.rms_linear > 0


# --- 11.6/11.7/11.8 pausa, sesión, cambio de fuente ------------------------------


def test_pause_freezes_position(rig):
    eng, bridge = rig
    eng.start(mode="tone", level=0.5, eq=[], freq=440.0, fake=True)
    _collect(bridge, eng)
    pos_before = eng.playback_position_s
    eng.pause()
    for _ in range(5):
        eng.pull_block(1024)
    assert eng.playback_position_s == pos_before
    eng.resume()
    _collect(bridge, eng)
    assert eng.playback_position_s > pos_before


def test_stop_then_restart_new_session(rig):
    eng, bridge = rig
    eng.start(mode="tone", level=0.5, eq=[], freq=440.0, fake=True)
    s1 = _collect(bridge, eng)
    eng.stop()
    eng.start(mode="tone", level=0.5, eq=[], freq=1000.0, fake=True)
    s2 = _collect(bridge, eng)
    assert s2.session_id != s1.session_id
    assert abs(s2.peak_freq_hz - 1000.0) <= 60.0  # no mezcla sesiones


def test_callback_budget(rig):
    eng, bridge = rig
    eng.start(mode="white", level=0.4, eq=[], adaptive=False, fake=True)
    _collect(bridge, eng)  # calienta productor/segmentos
    times = []
    for _ in range(30):
        t0 = time.perf_counter()
        eng.pull_block(1024)
        times.append(time.perf_counter() - t0)
    assert float(np.mean(times)) * 1000.0 < 20.0  # media < 20 ms (presupuesto §11)


def test_device_failure_controlled(rig, monkeypatch):
    eng, _bridge = rig
    import sounddevice as sd

    def _boom(*a, **k):
        raise RuntimeError("sin dispositivos (simulado)")

    monkeypatch.setattr(sd, "query_devices", _boom)
    with pytest.raises(RuntimeError):
        eng.start(mode="white", level=0.3, eq=[], adaptive=False, fake=False)
    assert eng.running is False


def test_no_old_bridge_slots():
    """Regresión 11.14: no sobrevive ningún slot de datos inventados."""
    import pathlib

    src = pathlib.Path(__file__).resolve().parent.parent / "src"
    forbidden = ["getSpectrum", "getBandEnergy", "getLiveNodes", "QWebChannel", "echarts"]
    offenders = []
    for path in src.rglob("*.py"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for token in forbidden:
            if token in text:
                offenders.append(f"{path.name}:{token}")
    assert offenders == []
