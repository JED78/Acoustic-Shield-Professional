"""Tests automatizados para el mezclador acústico (Fase 4 — Acoustic Mixer)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from src.acoustic_mixer import (
    NATURAL_GENERATORS,
    SOURCE_IDS,
    AcousticMixer,
    SourceState,
    generate_source,
)


def test_source_ids_include_all_required():
    """T4.1: Todas las fuentes requeridas están registradas."""
    required = [
        "white",
        "pink",
        "brown",
        "grey",
        "blue",
        "band",
        "ambient",
        "rain",
        "ocean",
        "wind",
        "forest",
    ]
    for rid in required:
        assert rid in SOURCE_IDS


def test_generate_source_mode_shapes():
    """T4.1: Cada fuente genera un buffer mono 1-D sin NaN con la longitud esperada."""
    dur = 0.1
    sr = 44100
    for mode in SOURCE_IDS:
        x = generate_source(mode, dur, sample_rate=sr, level=1.0)
        assert isinstance(x, np.ndarray)
        assert x.ndim == 1
        assert len(x) == int(round(dur * sr))
        assert not np.any(np.isnan(x))
        assert np.max(np.abs(x)) <= 1.5


def test_generate_source_not_silent():
    """T4.1: Ninguna fuente genera silencio absoluto."""
    dur = 0.5
    sr = 44100
    for mode in SOURCE_IDS:
        x = generate_source(mode, dur, sample_rate=sr, level=1.0)
        assert np.max(np.abs(x)) > 1e-6


def test_blue_restriction_cuts_high_frequencies():
    """T4.1: El ruido azul respeta su restricción (<= 15 kHz)."""
    dur = 1.0
    sr = 44100
    x_blue = generate_source("blue", dur, sample_rate=sr, level=1.0)
    spec = np.abs(np.fft.rfft(x_blue))
    freqs = np.fft.rfftfreq(len(x_blue), d=1.0 / sr)
    high = spec[freqs > 15000.0].sum()
    total = spec.sum()
    assert high < total * 1e-6  # restricción aplicada (residual ~0)


def test_natural_sources_listed():
    """T4.1: Las fuentes naturales son lluvia, océano, viento y bosque."""
    assert set(NATURAL_GENERATORS) == {"rain", "ocean", "wind", "forest"}


def test_source_state_creation():
    """T4.2: Estado inicial de una fuente."""
    s = SourceState("pink", intensity=0.5, enabled=True, muted=False)
    assert abs(s.current_gain - 0.5) < 1e-12
    assert abs(s.target_gain - 0.5) < 1e-12


def test_source_intensity_control():
    """T4.2: La intensidad de una fuente controla el nivel de salida."""
    mix = AcousticMixer(sample_rate=44100, transition_steps=1)
    mix.add_source("white", intensity=1.0)
    full = np.max(np.abs(mix.render(0.05)))
    mix.set_source_intensity("white", 0.0)
    muted = np.max(np.abs(mix.render(0.05)))
    assert full > 0.1
    assert muted < full * 0.1


def test_source_muted_silences():
    """T4.2: Silenciar una fuente elimina su señal de la mezcla."""
    mix = AcousticMixer(sample_rate=44100, transition_steps=1)
    mix.add_source("white", intensity=1.0)
    before = np.max(np.abs(mix.render(0.05)))
    mix.set_source_muted("white", True)
    after = np.max(np.abs(mix.render(0.05)))
    assert before > 0.1
    assert after < 1e-9


def test_source_disabled_silences():
    """T4.2: Desactivar una fuente elimina su señal de la mezcla."""
    mix = AcousticMixer(sample_rate=44100, transition_steps=1)
    mix.add_source("brown", intensity=1.0)
    before = np.max(np.abs(mix.render(0.05)))
    mix.set_source_enabled("brown", False)
    after = np.max(np.abs(mix.render(0.05)))
    assert before > 0.1
    assert after < 1e-9


def test_master_volume_scales_output():
    """T4.2: El control maestro escala la mezcla final."""
    mix = AcousticMixer(sample_rate=44100, master_volume=1.0, transition_steps=1)
    mix.add_source("white", intensity=1.0)
    full = np.max(np.abs(mix.render(0.05)))
    mix.set_master_volume(0.0)
    silent = np.max(np.abs(mix.render(0.05)))
    mix.set_master_volume(0.5)
    half = np.max(np.abs(mix.render(0.05)))
    assert full > 0.1
    assert silent < 1e-9
    assert half > 0
    assert abs(half - full * 0.5) < full * 0.15


def test_mix_sum_of_sources():
    """T4.2: La mezcla es la suma de las fuentes activas."""
    mix = AcousticMixer(sample_rate=44100, master_volume=1.0, transition_steps=1)
    mix.add_source("white", intensity=1.0)
    mix.add_source("pink", intensity=1.0)
    both = np.max(np.abs(mix.render(0.05)))
    mix.set_source_intensity("pink", 0.0)
    single = np.max(np.abs(mix.render(0.05)))
    assert both >= single


def test_smooth_transition_not_instant():
    """T4.3: Al cambiar la intensidad, la transición no es instantánea."""
    mix = AcousticMixer(sample_rate=44100, transition_steps=10)
    mix.add_source("white", intensity=1.0)
    before = np.max(np.abs(mix.render(0.01)))
    mix.set_source_intensity("white", 0.0)
    after_one = np.max(np.abs(mix.render(0.01)))
    assert before > 0.1
    assert after_one > 0  # aún queda señal en el primer render tras el cambio


def test_smooth_transition_reaches_target():
    """T4.3: Tras suficientes renders, la intensidad alcanza el valor objetivo."""
    mix = AcousticMixer(sample_rate=44100, transition_steps=5)
    mix.add_source("white", intensity=1.0)
    mix.render(0.01)
    mix.set_source_intensity("white", 0.0)
    for _ in range(10):
        mix.render(0.01)
    assert np.max(np.abs(mix.render(0.01))) < 1e-9


def test_saturation_prevention_peak_cap():
    """T4.3: La mezcla final nunca satura por encima del límite de pico."""
    mix = AcousticMixer(sample_rate=44100, master_volume=1.5, transition_steps=1)
    for mode in SOURCE_IDS:
        mix.add_source(mode, intensity=1.0)
    out = mix.render(0.05)
    assert np.max(np.abs(out)) <= 0.95 + 1e-9


def test_mixer_json_save_load_roundtrip(tmp_path: Path):
    """T4.4: Guardado y recuperación de mezclas en JSON."""
    mix = AcousticMixer(sample_rate=44100, master_volume=0.7, transition_steps=8)
    mix.add_source("white", intensity=0.8, enabled=True, muted=False)
    mix.add_source("rain", intensity=0.4, enabled=True, muted=True)
    mix.add_source("forest", intensity=0.2, enabled=False, muted=False)

    path = tmp_path / "mezcla.json"
    mix.save(str(path))
    loaded = AcousticMixer.load(str(path))

    assert loaded.sample_rate == mix.sample_rate
    assert abs(loaded.master_volume - mix.master_volume) < 1e-12
    assert abs(loaded.transition_steps - mix.transition_steps) < 1e-12
    assert set(loaded._sources.keys()) == set(mix._sources.keys())
    for sid, state in mix._sources.items():
        other = loaded._sources[sid]
        assert abs(other.intensity - state.intensity) < 1e-12
        assert other.enabled == state.enabled
        assert other.muted == state.muted


def test_mixer_to_dict_and_from_dict():
    """T4.4: Serialización a dict y reconstrucción."""
    mix = AcousticMixer(sample_rate=22050, master_volume=0.6, transition_steps=12)
    mix.add_source("ocean", intensity=0.3, enabled=True, muted=False)
    d = mix.to_dict()
    assert d["version"] == 1
    assert d["sample_rate"] == 22050
    assert abs(d["master_volume"] - 0.6) < 1e-12
    assert d["transition_steps"] == 12
    assert len(d["sources"]) == 1
    assert d["sources"][0]["source_id"] == "ocean"

    mix2 = AcousticMixer.from_dict(d)
    assert mix2.sample_rate == 22050
    assert abs(mix2.master_volume - 0.6) < 1e-12
    assert mix2.transition_steps == 12
    assert "ocean" in mix2._sources


def test_add_source_unknown_raises():
    mix = AcousticMixer()
    with pytest.raises(ValueError):
        mix.add_source("no_existe")


def test_set_unknown_source_raises():
    mix = AcousticMixer()
    with pytest.raises(KeyError):
        mix.set_source_intensity("no_existe", 0.5)
    with pytest.raises(KeyError):
        mix.set_source_muted("no_existe", True)
    with pytest.raises(KeyError):
        mix.set_source_enabled("no_existe", False)


def test_source_state_clamping():
    s = SourceState("wind", intensity=2.0)
    assert s.intensity == 1.0
    s = SourceState("storm", intensity=-1.0)
    assert s.intensity == 0.0


if __name__ == "__main__":
    import sys

    sys.exit(pytest.main([__file__, "-v"]))
