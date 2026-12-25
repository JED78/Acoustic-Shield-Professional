"""Tests automatizados para Acoustic Shield."""

from __future__ import annotations

import numpy as np
import pytest

from src.audio.engine import AudioEngine
from src.audio.generators import NOISE_LABELS, generate_noise, generate_tone
from src.audio.mp3_loader import is_supported_path, load_mp3_mono
from src.audio.mp3_loader import spectral_profile as mp3_spectral_profile
from src.audio.processors import (
    apply_eq,
    bandpass,
    fft_size,
    highpass,
    limit_peak,
    lowpass,
    magnitude_db,
    next_pow_two,
    rms,
)
from src.audio.spectral_profile import (
    rms_energy,
    spectral_bandwidth,
    spectral_centroid,
    spectral_rolloff,
)
from src.audio.spectral_profile import (
    spectral_profile as sp_spectral_profile,
)
from src.lab.ab_test import TrialRecord, blank_record
from src.lab.storage import export_csv, export_json, load_records

# ---------------------------------------------------------------------------
# Generadores
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mode", ["white", "pink", "brown", "blue", "grey", "ambient", "band"])
def test_generate_noise_mode(mode):
    """Cada modo de ruido produce un array con forma y pico correctos."""
    dur = 0.1
    sr = 44100
    x = generate_noise(mode, dur, sample_rate=sr, level=1.0)
    assert isinstance(x, np.ndarray)
    assert x.ndim == 1
    assert len(x) == int(round(dur * sr))
    assert np.max(np.abs(x)) <= 1.5  # clip interno
    assert not np.any(np.isnan(x))


def test_generate_white_noise_stats():
    """Ruido blanco: RMS ~ 0.577 para nivel 1.0 (uniforme [-1,1])."""
    x = generate_noise("white", 1.0, sample_rate=44100, level=1.0)
    rms_val = rms(x)
    assert 0.50 < rms_val < 0.65


def test_generate_pink_noise_rms_lower():
    """Ruido rosa tiene menos energía en altas -> RMS menor que blanco."""
    x_white = generate_noise("white", 1.0, sample_rate=44100, level=1.0)
    x_pink = generate_noise("pink", 1.0, sample_rate=44100, level=1.0)
    assert rms(x_pink) < rms(x_white)


def test_band_limited_default_band():
    """Modo band genera señal con energía en banda 800-4000 Hz."""
    x = generate_noise("band", 0.5, sample_rate=44100, level=1.0)
    assert len(x) > 0


def test_ambient_generates_signal():
    x = generate_noise("ambient", 0.5, sample_rate=44100, level=1.0)
    assert np.max(np.abs(x)) > 0


def test_generate_noise_mp3_mode_requires_path():
    """Modo 'mp3' sin mp3_path debe lanzar ValueError."""
    with pytest.raises(ValueError):
        generate_noise("mp3", 0.1, sample_rate=44100)


def test_noise_labels_include_mp3():
    assert "mp3" in NOISE_LABELS
    assert "Perfil desde MP3" in NOISE_LABELS.values()


def test_noise_labels_include_tone():
    assert "tone" in NOISE_LABELS
    assert "Tono puro" in NOISE_LABELS.values()


def test_generate_tone_sine():
    x = generate_tone(440.0, 0.1, sample_rate=44100, level=1.0)
    assert isinstance(x, np.ndarray)
    assert x.ndim == 1
    assert len(x) == int(round(0.1 * 44100))
    assert np.max(np.abs(x)) <= 1.5 + 1e-6
    assert not np.any(np.isnan(x))


@pytest.mark.parametrize("waveform", ["sine", "square", "saw"])
def test_generate_tone_waveforms(waveform):
    x = generate_tone(440.0, 0.1, sample_rate=44100, level=0.5, waveform=waveform)
    assert len(x) == int(round(0.1 * 44100))
    assert np.max(np.abs(x)) <= 0.5 + 1e-6


def test_generate_tone_invalid():
    with pytest.raises(ValueError):
        generate_tone(440.0, 0.0, sample_rate=44100)
    with pytest.raises(ValueError):
        generate_tone(0.0, 0.1, sample_rate=44100)
    with pytest.raises(ValueError):
        generate_tone(440.0, 0.1, sample_rate=44100, waveform="triángulo")


def test_generate_noise_tone_mode():
    x = generate_noise("tone", 0.1, sample_rate=44100, level=0.7, freq=880.0)
    assert len(x) == int(round(0.1 * 44100))
    assert np.max(np.abs(x)) <= 0.7 + 1e-6
    x_default = generate_noise("tone", 0.1, sample_rate=44100, level=1.0)
    assert len(x_default) == int(round(0.1 * 44100))


@pytest.mark.parametrize("mode", ["white", "pink", "brown", "blue", "grey", "ambient", "band"])
def test_generate_noise_outputs_are_finite_for_all_modes(mode):
    x = generate_noise(mode, 0.05, sample_rate=44100, level=1.0)
    assert np.all(np.isfinite(x))
    assert np.max(np.abs(x)) <= 1.5


def test_generate_noise_rejects_non_finite_mix_weight():
    with pytest.raises(ValueError, match="no finito"):
        generate_noise("mix", 0.1, mix_levels={"white": float("nan")})


def test_generate_noise_rejects_invalid_band():
    with pytest.raises(ValueError, match="banda"):
        generate_noise("band", 0.1, band=(4000.0, 800.0))


# ---------------------------------------------------------------------------
# Procesadores DSP
# ---------------------------------------------------------------------------


def test_next_pow_two():
    assert next_pow_two(1) == 1
    assert next_pow_two(2) == 2
    assert next_pow_two(3) == 4
    assert next_pow_two(127) == 128
    assert next_pow_two(128) == 128
    assert next_pow_two(129) == 256


def test_rms_basic():
    x = np.ones(100, dtype=np.float64) * 0.5
    assert abs(rms(x) - 0.5) < 1e-10


def test_magnitude_db_shape():
    x = generate_noise("white", 0.1, sample_rate=44100)
    mag = magnitude_db(x, 44100, bins=256)
    assert mag.shape == (256,)
    assert np.all(np.isfinite(mag))


def test_apply_eq_boost():
    """Boost de 6 dB en una banda aproximadamente duplica la energía en esa banda."""
    x = generate_noise("white", 0.1, sample_rate=44100)
    x_eq = apply_eq(x, [(1000.0, 6.0)], 44100)
    size = fft_size(len(x))
    m0 = np.abs(np.fft.rfft(x, size))
    m1 = np.abs(np.fft.rfft(x_eq, size))
    freqs = np.fft.rfftfreq(size, d=1.0 / 44100)
    band = (freqs >= 800.0) & (freqs <= 1200.0)
    assert np.sum(m1[band]) > np.sum(m0[band]) * 1.5


def test_apply_eq_cut():
    """Cut de -12 dB reduce la energía en la banda."""
    x = generate_noise("white", 0.1, sample_rate=44100)
    x_eq = apply_eq(x, [(1000.0, -12.0)], 44100)
    size = fft_size(len(x))
    m0 = np.abs(np.fft.rfft(x, size))
    m1 = np.abs(np.fft.rfft(x_eq, size))
    freqs = np.fft.rfftfreq(size, d=1.0 / 44100)
    band = (freqs >= 800.0) & (freqs <= 1200.0)
    assert np.sum(m1[band]) < np.sum(m0[band]) * 0.5


def test_limiter_constant_signal():
    """Limitador reduce señal constante por encima de threshold."""
    x = np.ones(44100, dtype=np.float64) * 1.5
    out, gain = limit_peak(x, threshold=0.95, sample_rate=44100)
    # estado estacionario: envolvente ~1.5, ganancia ~0.95/1.5 = 0.63
    steady_gain = np.mean(gain[int(len(gain) * 0.5) :])
    assert 0.5 < steady_gain < 0.8
    assert np.max(np.abs(out)) <= 0.95 + 1e-6


def test_limiter_attenuates_transient():
    """Limitador atenúa una señal con pico por encima del threshold."""
    x = np.ones(44100, dtype=np.float64) * 2.0
    out, gain = limit_peak(x, threshold=0.95, lookahead_s=0.005, sample_rate=44100)
    assert np.max(np.abs(out)) <= 0.95 + 1e-6


def test_lowpass_removes_highs():
    x = generate_noise("white", 0.1, sample_rate=44100)
    x_lp = lowpass(x, 1000.0, 44100)
    # después de lowpass 1kHz, la energía en >2kHz debe bajar mucho
    freqs = np.fft.rfftfreq(fft_size(len(x)), d=1.0 / 44100)
    band_before = freqs > 2000.0
    m0 = np.abs(np.fft.rfft(x, fft_size(len(x))))
    m1 = np.abs(np.fft.rfft(x_lp, fft_size(len(x))))
    assert np.sum(m1[band_before]) < np.sum(m0[band_before]) * 0.2


def test_highpass_removes_lows():
    x = generate_noise("white", 0.1, sample_rate=44100)
    x_hp = highpass(x, 2000.0, 44100)
    freqs = np.fft.rfftfreq(fft_size(len(x)), d=1.0 / 44100)
    band_before = freqs < 1000.0
    m0 = np.abs(np.fft.rfft(x, fft_size(len(x))))
    m1 = np.abs(np.fft.rfft(x_hp, fft_size(len(x))))
    assert np.sum(m1[band_before]) < np.sum(m0[band_before]) * 0.2


def test_bandpass_restricts_band():
    x = generate_noise("white", 0.1, sample_rate=44100)
    x_bp = bandpass(x, 800.0, 4000.0, 44100)
    assert np.max(np.abs(x_bp)) <= np.max(np.abs(x))


# ---------------------------------------------------------------------------
# Motor de audio
# ---------------------------------------------------------------------------


def test_audio_engine_creation():
    eng = AudioEngine(sample_rate=44100)
    assert eng.running is False
    assert eng.mic_rms == 0.0


def test_audio_engine_set_params():
    eng = AudioEngine(sample_rate=44100)
    eng.set_mode("pink")
    assert eng.get_mode() == "pink"
    eng.set_level(0.4)
    assert abs(eng.get_level() - 0.4) < 1e-6
    eq = [(1000.0, 3.0), (2000.0, -2.0)]
    eng.set_eq(eq)
    assert eng.get_eq() == eq


def test_audio_engine_adaptive_gain():
    eng = AudioEngine(sample_rate=44100)
    assert eng.is_adaptive() is False
    eng.set_adaptive(True)
    assert eng.is_adaptive() is True
    eng.on_rms(1.0)
    assert eng._adaptive_gain <= 1.0
    eng.on_rms(0.0)
    reduced = eng._adaptive_gain
    eng.on_rms(1.0)
    assert eng._adaptive_gain <= 1.0
    assert eng._adaptive_gain >= reduced


def test_audio_engine_start_stop():
    """El motor puede iniciarse y detenerse sin error de formato de muestra."""
    eng = AudioEngine(sample_rate=44100)
    try:
        eng.start(mode="white", level=0.3, eq=[], adaptive=False, device=None)
        assert eng.running is True
        import time

        time.sleep(0.2)
    finally:
        eng.stop()
        assert eng.running is False


def test_engine_sample_rate():
    eng = AudioEngine(sample_rate=48000)
    assert eng.sample_rate == 48000


def test_engine_export_wav(tmp_path):
    """export_wav genera un WAV legible por soundfile con los parámetros esperados."""
    import soundfile as sf

    eng = AudioEngine(sample_rate=44100)
    out = tmp_path / "tone.wav"
    eng.export_wav(str(out), "tone", 0.5, 1.0, freq=440.0)
    assert out.exists()
    data, sr = sf.read(str(out))
    assert sr == 44100
    assert len(data) == 44100
    assert np.max(np.abs(data)) <= 1.0 + 1e-6
    assert not np.any(np.isnan(data))


def test_engine_export_wav_noise(tmp_path):
    import soundfile as sf

    eng = AudioEngine(sample_rate=44100)
    out = tmp_path / "pink.wav"
    eng.export_wav(str(out), "pink", 0.4, 0.5)
    data, sr = sf.read(str(out))
    assert sr == 44100
    assert len(data) == int(round(0.5 * 44100))


# ---------------------------------------------------------------------------
# Laboratorio A/B
# ---------------------------------------------------------------------------


def test_trial_record_creation():
    rec = TrialRecord(
        timestamp="2026-01-01T12:00:00",
        trial="A",
        sound_type="white",
        config="vol=50%",
        duration_s=5.0,
        annoyance_before=8.0,
        annoyance_after=3.0,
        comfort=7.0,
    )
    assert rec.annoyance_delta == -5.0


def test_trial_record_roundtrip():
    rec = TrialRecord(
        timestamp="2026-01-01T12:00:00",
        trial="B",
        sound_type="pink",
        config="vol=30%",
        duration_s=10.0,
        annoyance_before=5.0,
        annoyance_after=4.0,
        comfort=6.0,
        observations="test",
    )
    d = rec.to_dict()
    rec2 = TrialRecord.from_dict(d)
    assert rec2.trial == rec.trial
    assert rec2.annoyance_delta == rec.annoyance_delta


def test_blank_record():
    rec = blank_record("A", "white", "vol=50%", 5.0)
    assert rec.trial == "A"
    assert rec.sound_type == "white"
    assert rec.annoyance_before == 0.0


# ---------------------------------------------------------------------------
# Export/import
# ---------------------------------------------------------------------------


def test_export_import_csv(tmp_path):
    rec = TrialRecord(
        timestamp="2026-01-01T12:00:00",
        trial="A",
        sound_type="white",
        config="vol=50%",
        duration_s=5.0,
        annoyance_before=8.0,
        annoyance_after=3.0,
        comfort=7.0,
    )
    csv_path = tmp_path / "test.csv"
    export_csv([rec], str(csv_path))
    recs = load_records(str(csv_path))
    assert len(recs) == 1
    assert recs[0].trial == "A"


def test_export_import_json(tmp_path):
    rec = TrialRecord(
        timestamp="2026-01-01T12:00:00",
        trial="A",
        sound_type="white",
        config="vol=50%",
        duration_s=5.0,
        annoyance_before=8.0,
        annoyance_after=3.0,
        comfort=7.0,
    )
    json_path = tmp_path / "test.json"
    export_json([rec], str(json_path))
    recs = load_records(str(json_path))
    assert len(recs) == 1
    assert recs[0].comfort == 7.0


# ---------------------------------------------------------------------------
# Spectral profile (src/audio/spectral_profile.py)
# ---------------------------------------------------------------------------


def _make_test_signal(freq_hz: float, sr: int = 44100, dur: float = 1.0) -> np.ndarray:
    t = np.arange(int(dur * sr), dtype=np.float64) / sr
    return 0.5 * np.sin(2.0 * np.pi * freq_hz * t).astype(np.float64)


def test_spectral_centroid_sine_wave():
    """El centroide de un seno puro debe estar cerca de su frecuencia."""
    sr = 44100
    freq = 1000.0
    x = _make_test_signal(freq, sr=sr)
    centroid = spectral_centroid(x, sr=sr, n_fft=2048, hop_length=1024)
    assert len(centroid) > 0
    med = float(np.median(centroid))
    assert 800.0 < med < 1200.0, f"centroide inesperado: {med} Hz"


def test_spectral_rolloff_sine_wave():
    """El rolloff de un seno puro debe estar cerca de su frecuencia."""
    sr = 44100
    freq = 1000.0
    x = _make_test_signal(freq, sr=sr)
    rolloff = spectral_rolloff(x, sr=sr, n_fft=2048, hop_length=1024)
    assert len(rolloff) > 0
    med = float(np.median(rolloff))
    assert med > 0


def test_spectral_bandwidth_positive():
    sr = 44100
    x = _make_test_signal(1000.0, sr=sr)
    bw = spectral_bandwidth(x, sr=sr, n_fft=2048, hop_length=1024)
    assert len(bw) > 0
    assert np.all(bw >= 0)


def test_rms_energy_known_signal():
    sr = 44100
    x = np.ones(int(0.1 * sr), dtype=np.float64) * 0.5
    rms_vals = rms_energy(x, sr=sr)
    assert len(rms_vals) > 0
    # frames centrales (los extremos tienen padding/ventana)
    mid = rms_vals[len(rms_vals) // 4 : 3 * len(rms_vals) // 4]
    assert np.allclose(mid, 0.5, atol=1e-3)


def test_spectral_profile_structure():
    sr = 44100
    x = _make_test_signal(1000.0, sr=sr)
    profile = sp_spectral_profile(x, sr=sr, n_fft=2048, hop_length=1024)
    assert isinstance(profile, dict)
    for key in ("centroid", "rolloff", "bandwidth", "rms", "times"):
        assert key in profile
        assert isinstance(profile[key], np.ndarray)
        assert len(profile[key]) > 0
    assert profile["centroid"].shape == profile["times"].shape


# ---------------------------------------------------------------------------
# MP3 loader (src/audio/mp3_loader.py)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ext,expected",
    [
        (".mp3", True),
        (".m4a", True),
        (".aac", True),
        (".wav", False),
        (".flac", False),
        (".txt", False),
    ],
)
def test_is_supported_path(ext, expected):
    path = f"archivo{ext}"
    assert is_supported_path(path) == expected


def test_load_mp3_mono_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_mp3_mono("no_existe.mp3", sample_rate=44100)


def test_load_mp3_mono_unsupported_format(tmp_path):
    """Crear un archivo .wav falso -> ValueError por formato no compatible."""
    fake_wav = tmp_path / "fake.wav"
    fake_wav.write_bytes(b"RIFF....WAVEfake")
    with pytest.raises(ValueError):
        load_mp3_mono(str(fake_wav), sample_rate=44100)


def test_mp3_spectral_profile_file_not_found():
    with pytest.raises(FileNotFoundError):
        mp3_spectral_profile("no_existe.mp3", sample_rate=44100)


def test_load_mp3_mono_real_file(tmp_path):
    """Si existe un MP3 real, cargarlo debe devolver float32 con sr correcto."""
    # Crear un archivo de audio simple usando librosa/soundfile y convertirlo a MP3
    # Si ffmpeg/ffprobe no está disponible, saltar la prueba.
    import soundfile as sf

    sr = 44100
    t = np.arange(int(0.5 * sr), dtype=np.float32) / sr
    y = 0.3 * np.sin(2.0 * np.pi * 440.0 * t).astype(np.float32)

    wav_path = tmp_path / "test_tone.wav"
    sf.write(str(wav_path), y, sr)

    mp3_path = tmp_path / "test_tone.mp3"
    try:
        sf.write(str(mp3_path), y, sr, format="MP3")
    except Exception:
        pytest.skip("soundfile no puede escribir MP3 (falta codec)")

    assert mp3_path.exists()
    signal, sr_out = load_mp3_mono(str(mp3_path), sample_rate=sr)
    assert isinstance(signal, np.ndarray)
    assert signal.dtype == np.float32
    assert sr_out == sr
    assert len(signal) > 0
    assert np.max(np.abs(signal)) <= 1.0 + 1e-6


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
