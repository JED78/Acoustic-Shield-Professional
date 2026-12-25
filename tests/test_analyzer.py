"""Tests automatizados para el Analizador Acústico (Fase 6)."""

from __future__ import annotations

import shutil
import subprocess

import numpy as np
import pytest
import soundfile as sf

from src.audio_analyzer import (
    AnalysisResult,
    DecodingError,
    UnsupportedFormatError,
    analyze_file,
    analyze_signal,
    available_decoders,
    compare_files,
    derive_profile,
    derive_profile_from_file,
    get_visual_data,
    load_audio,
    load_audio_info,
)
from src.audio_analyzer.decoder import SUPPORTED_EXTENSIONS
from src.profiles.model import Profile

SR = 44100


def make_sine_wav(path, freq=440.0, duration=0.5, amp=0.5):
    t = np.linspace(0, duration, int(SR * duration), endpoint=False)
    x = amp * np.sin(2 * np.pi * freq * t)
    sf.write(path, x, SR)
    return path


# ---------------------------------------------------------------------------
# T6.1: importar formatos
# ---------------------------------------------------------------------------


def test_supported_extensions_contains_all_formats():
    for ext in (".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"):
        assert ext in SUPPORTED_EXTENSIONS


def test_available_decoders_keys():
    dec = available_decoders()
    for key in ("soundfile", "librosa", "pydub/ffmpeg", "wave"):
        assert key in dec


def test_get_decoder_info_structure():
    from src.audio_analyzer import get_decoder_info

    info = get_decoder_info()
    assert info["supported_extensions"] == sorted(SUPPORTED_EXTENSIONS)
    assert "default_sample_rate" in info
    assert "primary_for" in info


def test_load_wav(tmp_path):
    path = str(tmp_path / "test.wav")
    make_sine_wav(path)
    audio = load_audio(path, target_sr=None, mono=True)
    assert audio.sample_rate == SR
    assert audio.channels == 1
    assert audio.duration > 0.4
    assert audio.samples.shape[0] > 0


def test_load_flac(tmp_path):
    path = str(tmp_path / "test.flac")
    t = np.linspace(0, 0.2, int(SR * 0.2), endpoint=False)
    x = 0.3 * np.sin(2 * np.pi * 300 * t)
    sf.write(path, x, SR, format="FLAC")
    audio = load_audio(path, target_sr=None, mono=True)
    assert audio.sample_rate == SR
    assert audio.duration > 0.1


def test_unsupported_extension_raises(tmp_path):
    path = str(tmp_path / "test.txt")
    with open(path, "w") as f:
        f.write("hello")
    with pytest.raises(UnsupportedFormatError):
        load_audio(path)


def test_nonexistent_file_raises():
    with pytest.raises(FileNotFoundError):
        load_audio("C:/no/existe.wav")


def test_invalid_file_raises_decoding_error(tmp_path):
    path = str(tmp_path / "bad.wav")
    with open(path, "w") as f:
        f.write("not audio")
    with pytest.raises(DecodingError):
        load_audio(path)


def test_load_audio_info_wav(tmp_path):
    path = str(tmp_path / "info.wav")
    make_sine_wav(path)
    info = load_audio_info(path)
    assert info["sample_rate"] == SR
    assert info["channels"] == 1


def test_load_mp3_with_ffmpeg(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg no disponible")
    path = str(tmp_path / "test.mp3")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=0.5",
            "-c:a",
            "libmp3lame",
            path,
        ],
        capture_output=True,
        check=True,
    )
    audio = load_audio(path, target_sr=None, mono=True)
    assert audio.sample_rate == 44100
    assert audio.samples.shape[0] > 0


def test_load_m4a_with_ffmpeg(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg no disponible")
    path = str(tmp_path / "test.m4a")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=0.5",
            "-c:a",
            "aac",
            path,
        ],
        capture_output=True,
        check=True,
    )
    audio = load_audio(path, target_sr=None, mono=True)
    assert audio.samples.shape[0] > 0


# ---------------------------------------------------------------------------
# T6.2: extraer características
# ---------------------------------------------------------------------------


def test_analyze_signal_sine():
    t = np.linspace(0, 0.5, int(SR * 0.5), endpoint=False)
    x = 0.5 * np.sin(2 * np.pi * 440 * t)
    res = analyze_signal(x, sr=SR, n_fft=1024, hop_length=256)
    assert isinstance(res, AnalysisResult)
    assert res.sample_rate == SR
    assert res.n_samples == len(x)
    assert res.duration > 0.4
    assert res.rms > 0
    assert res.peak <= 1.0
    assert res.clipped_samples == 0
    assert abs(res.spectral_centroid_mean - 440.0) < 10.0
    assert len(res.band_energy_percent) == 7
    total = sum(res.band_energy_percent.values())
    assert abs(total - 1.0) < 1e-6


def test_analyze_signal_noise():
    rng = np.random.default_rng(0)
    x = rng.normal(0, 0.1, int(SR * 0.5))
    res = analyze_signal(x, sr=SR, n_fft=1024, hop_length=256)
    assert res.rms > 0
    assert 0 < res.peak <= 1.0


def test_analyze_signal_fields():
    t = np.linspace(0, 0.2, int(SR * 0.2), endpoint=False)
    x = 0.5 * np.sin(2 * np.pi * 1000 * t)
    res = analyze_signal(x, sr=SR, n_fft=512, hop_length=128)
    assert res.fft_magnitude.shape[0] == 257
    assert res.psd.shape[0] > 0
    assert len(res.spectral_centroid) > 0
    assert len(res.rms_per_frame) > 0
    assert len(res.waveform_envelope) > 0
    assert res.spectrogram.shape[0] > 0
    assert res.spectrogram.shape[1] > 0


def test_analyze_file_wav(tmp_path):
    path = str(tmp_path / "sig.wav")
    make_sine_wav(path)
    res = analyze_file(path, n_fft=1024, hop_length=256)
    assert isinstance(res, AnalysisResult)
    assert res.sample_rate == SR
    assert res.spectral_centroid_mean > 0


def test_summary_contains_expected_keys():
    t = np.linspace(0, 0.1, int(SR * 0.1), endpoint=False)
    x = 0.5 * np.sin(2 * np.pi * 440 * t)
    res = analyze_signal(x, sr=SR, n_fft=1024, hop_length=256)
    s = res.summary()
    for key in (
        "duration",
        "sample_rate",
        "n_samples",
        "rms_dbfs",
        "peak_dbfs",
        "centroid_hz",
        "rolloff_hz",
        "bandwidth_hz",
        "band_distribution",
    ):
        assert key in s


# ---------------------------------------------------------------------------
# T6.3: comparador visual y perfil derivado
# ---------------------------------------------------------------------------


def test_compare_files_two_sines(tmp_path):
    path_a = str(tmp_path / "a.wav")
    path_b = str(tmp_path / "b.wav")
    make_sine_wav(path_a, freq=440.0, amp=0.5)
    make_sine_wav(path_b, freq=880.0, amp=0.2)  # distinta amplitud para rms_diff
    result = compare_files(path_a, path_b, n_fft=1024, hop_length=256)
    assert abs(result.centroid_diff_hz) > 100
    assert 0.0 < result.spectral_similarity < 1.0
    assert result.rms_diff > 0
    assert result.band_l1_diff > 0


def test_get_visual_data_keys(tmp_path):
    path_a = str(tmp_path / "a.wav")
    path_b = str(tmp_path / "b.wav")
    make_sine_wav(path_a, freq=440.0)
    make_sine_wav(path_b, freq=880.0)
    result = compare_files(path_a, path_b, n_fft=1024, hop_length=256)
    data = get_visual_data(result)
    for key in ("env_a", "env_b", "wave_a", "wave_b", "band_percent_a", "band_percent_b"):
        assert key in data


def test_derive_profile_from_analysis():
    t = np.linspace(0, 0.5, int(SR * 0.5), endpoint=False)
    noise = np.random.default_rng(1).normal(0, 0.1, len(t))
    x = 0.5 * np.sin(2 * np.pi * 440 * t) + 0.2 * noise
    res = analyze_signal(x, sr=SR, n_fft=1024, hop_length=256)
    profile = derive_profile(res, name="Derivado de prueba")
    assert isinstance(profile, Profile)
    assert profile.sources  # no vacío
    for src in profile.sources:
        from src.acoustic_mixer.sources import SOURCE_IDS

        assert src in SOURCE_IDS
    total = sum(profile.proportions.values())
    assert abs(total - 1.0) < 1e-6
    from src.audio_analyzer import validate_derived_profile

    problems = validate_derived_profile(profile)
    assert problems == []


def test_derive_profile_from_file(tmp_path):
    path = str(tmp_path / "sig.wav")
    make_sine_wav(path)
    profile = derive_profile_from_file(path)
    assert isinstance(profile, Profile)
    assert abs(sum(profile.proportions.values()) - 1.0) < 1e-6


def test_compare_summary_keys(tmp_path):
    path_a = str(tmp_path / "a.wav")
    path_b = str(tmp_path / "b.wav")
    make_sine_wav(path_a, freq=440.0)
    make_sine_wav(path_b, freq=880.0)
    result = compare_files(path_a, path_b, n_fft=1024, hop_length=256)
    s = result.summary()
    for key in (
        "file_a",
        "file_b",
        "centroid_diff_hz",
        "rolloff_diff_hz",
        "rms_diff",
        "band_l1_diff",
        "spectral_similarity",
        "spectrogram_correlation",
    ):
        assert key in s
