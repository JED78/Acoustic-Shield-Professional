"""Hardware real (marker `hardware`): tono por el dispositivo por defecto → tap.

No se ejecuta por defecto (`-m "not hardware"`). Se salta sin dispositivos.
"""

from __future__ import annotations

import time

import pytest

pytestmark = pytest.mark.hardware


def test_real_output_tone_reaches_tap():
    import sounddevice as sd

    outs = [d for d in sd.query_devices() if d.get("max_output_channels", 0) > 0]
    if not outs:
        pytest.skip("sin dispositivos de salida")

    from src.audio.engine import AudioEngine
    from src.visualization import TapBridge
    from src.visualization.analysis_worker import AnalysisConfig

    eng = AudioEngine()
    eng.safety.config.soft_ramp_s = 0.05
    bridge = TapBridge(AnalysisConfig(smoothing=0.0))
    bridge.attach(eng)
    bridge.start_worker()
    try:
        eng.start(
            mode="tone", level=0.15, eq=[], adaptive=False, freq=880.0, waveform="sine", fake=False
        )
        time.sleep(2.0)
        assert bridge.wait_idle(timeout=2.0)
        snap = bridge.latest()
        assert snap is not None
        assert abs(snap.peak_freq_hz - 880.0) <= 60.0
        assert snap.rms_linear > 1e-4
        assert eng.underrun_count == 0
    finally:
        eng.stop()
        bridge.stop_worker()
        bridge.detach()
