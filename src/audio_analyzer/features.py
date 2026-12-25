"""Extracción completa de características espectrales y temporales de señales de audio."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

try:
    import librosa
except ImportError:  # exe recortado sin librosa: se usan los fallbacks NumPy/SciPy
    librosa = None  # type: ignore[assignment]

import numpy as np
import scipy.signal as signal
from scipy.fft import rfft, rfftfreq

from ..logger import logger

DEFAULT_N_FFT = 2048
DEFAULT_HOP_LENGTH = 512
DEFAULT_SR = 44100

BAND_EDGES_HZ = [
    (20, 60, "sub_bass"),
    (60, 250, "bass"),
    (250, 500, "low_mid"),
    (500, 2000, "mid"),
    (2000, 4000, "high_mid"),
    (4000, 6000, "presence"),
    (6000, 20000, "brilliance"),
]


def _fallback_spectral_features(y: np.ndarray, sr: int, n_fft: int, hop: int):
    window = np.hanning(n_fft)
    frames = []
    for start in range(0, max(1, len(y) - n_fft + 1), hop):
        frame = np.zeros(n_fft, dtype=np.float64)
        chunk = np.asarray(y[start : start + n_fft], dtype=np.float64)
        frame[: len(chunk)] = chunk
        frames.append(np.abs(np.fft.rfft(frame * window)))
    spec = np.asarray(frames) + np.finfo(float).eps
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    total = spec.sum(axis=1)
    centroid = (spec * freqs).sum(axis=1) / total
    cumulative = np.cumsum(spec, axis=1)
    rolloff = freqs[
        np.minimum((cumulative >= total[:, None] * 0.95).argmax(axis=1), len(freqs) - 1)
    ]
    bandwidth = np.sqrt((spec * (freqs[None, :] - centroid[:, None]) ** 2).sum(axis=1) / total)
    rms = np.sqrt(np.mean(spec**2, axis=1))
    return centroid, rolloff, bandwidth, rms


@dataclass
class AnalysisResult:
    """Resultado completo del análisis de una señal de audio."""

    duration: float
    sample_rate: int
    n_samples: int
    n_channels: int

    rms: float
    rms_dbfs: float
    rms_per_frame: np.ndarray
    rms_times: np.ndarray

    peak: float
    peak_dbfs: float
    clipped_samples: int

    fft_magnitude: np.ndarray
    fft_frequencies: np.ndarray
    psd: np.ndarray
    psd_frequencies: np.ndarray

    spectral_centroid: np.ndarray
    spectral_centroid_mean: float
    spectral_centroid_times: np.ndarray

    spectral_rolloff: np.ndarray
    spectral_rolloff_mean: float
    spectral_rolloff_times: np.ndarray

    spectral_bandwidth: np.ndarray
    spectral_bandwidth_mean: float
    spectral_bandwidth_times: np.ndarray

    band_energy: dict[str, float]
    band_energy_percent: dict[str, float]

    waveform_envelope: np.ndarray
    waveform_times: np.ndarray

    spectrogram: np.ndarray
    spectrogram_frequencies: np.ndarray
    spectrogram_times: np.ndarray

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k, v in d.items():
            if isinstance(v, np.ndarray):
                d[k] = v.tolist()
        return d

    def summary(self) -> dict[str, Any]:
        return {
            "duration": self.duration,
            "sample_rate": self.sample_rate,
            "n_samples": self.n_samples,
            "rms_dbfs": round(self.rms_dbfs, 2),
            "peak_dbfs": round(self.peak_dbfs, 2),
            "centroid_hz": round(self.spectral_centroid_mean, 1),
            "rolloff_hz": round(self.spectral_rolloff_mean, 1),
            "bandwidth_hz": round(self.spectral_bandwidth_mean, 1),
            "clipped_samples": self.clipped_samples,
            "band_distribution": {k: round(v, 3) for k, v in self.band_energy_percent.items()},
        }


def _compute_rms(
    y: np.ndarray, hop_length: int, sr: int = DEFAULT_SR
) -> tuple[np.ndarray, np.ndarray]:
    try:
        rms = np.squeeze(librosa.feature.rms(y=y, hop_length=hop_length))
    except Exception:
        rms = _fallback_spectral_features(y, sr, DEFAULT_N_FFT, hop_length)[3]
    times = np.arange(len(rms)) * hop_length / sr
    return rms, times


def _compute_fft_psd(
    y: np.ndarray, sr: int, n_fft: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    n = len(y)
    win = signal.windows.hann(n_fft)
    y_padded = np.pad(y, (0, max(0, n_fft - n)), mode="constant")
    n_frames = 1 + (len(y_padded) - n_fft) // n_fft if len(y_padded) >= n_fft else 1
    # Vectorizado: reshape y FFT por frames en una sola operación
    frames = y_padded[: n_frames * n_fft].reshape(n_frames, n_fft) * win
    fft_frames = rfft(frames, axis=1)
    fft_mag = np.mean(np.abs(fft_frames), axis=0)
    freqs = rfftfreq(n_fft, 1.0 / sr)

    f, psd = signal.welch(y, fs=sr, nperseg=n_fft, window="hann")
    return fft_mag, freqs, psd, f


def _compute_spectral_features(
    y: np.ndarray, sr: int, n_fft: int, hop_length: int
) -> tuple[
    np.ndarray,
    np.ndarray,
    float,
    np.ndarray,
    np.ndarray,
    float,
    np.ndarray,
    np.ndarray,
    float,
]:
    try:
        centroid = np.squeeze(
            librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=n_fft, hop_length=hop_length)
        )
        rolloff = np.squeeze(
            librosa.feature.spectral_rolloff(
                y=y, sr=sr, n_fft=n_fft, hop_length=hop_length, roll_percent=0.95
            )
        )
        bandwidth = np.squeeze(
            librosa.feature.spectral_bandwidth(y=y, sr=sr, n_fft=n_fft, hop_length=hop_length)
        )
    except Exception:
        centroid, rolloff, bandwidth, _ = _fallback_spectral_features(y, sr, n_fft, hop_length)
    centroid_times = np.arange(len(centroid)) * hop_length / sr
    centroid_mean = float(np.mean(centroid)) if len(centroid) else 0.0
    rolloff_times = np.arange(len(rolloff)) * hop_length / sr
    rolloff_mean = float(np.mean(rolloff)) if len(rolloff) else 0.0

    bandwidth_times = np.arange(len(bandwidth)) * hop_length / sr
    bandwidth_mean = float(np.mean(bandwidth)) if len(bandwidth) else 0.0

    return (
        centroid,
        centroid_times,
        centroid_mean,
        rolloff,
        rolloff_times,
        rolloff_mean,
        bandwidth,
        bandwidth_times,
        bandwidth_mean,
    )


def _compute_band_energy(
    psd: np.ndarray, freqs: np.ndarray
) -> tuple[dict[str, float], dict[str, float]]:
    band_energy = {}
    for low, high, name in BAND_EDGES_HZ:
        mask = (freqs >= low) & (freqs < high)
        if np.any(mask):
            band_energy[name] = float(np.sum(psd[mask]))
        else:
            band_energy[name] = 0.0
    total = sum(band_energy.values())
    band_pct = {k: (v / total if total > 0 else 0.0) for k, v in band_energy.items()}
    return band_energy, band_pct


def _compute_waveform_envelope(
    y: np.ndarray, sr: int, n_blocks: int = 1000
) -> tuple[np.ndarray, np.ndarray]:
    n = len(y)
    block_size = max(1, n // n_blocks)
    n_blocks_actual = n // block_size
    # Vectorizado: reshape y max absoluto por bloque
    trimmed = y[: n_blocks_actual * block_size].reshape(n_blocks_actual, block_size)
    env = np.max(np.abs(trimmed), axis=1)
    times = np.arange(n_blocks_actual) * block_size / sr
    return env, times


def _compute_spectrogram(
    y: np.ndarray, sr: int, n_fft: int, hop_length: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    try:
        S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop_length))
        S_db = librosa.amplitude_to_db(S, ref=np.max)
        freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)
        times = librosa.frames_to_time(np.arange(S_db.shape[1]), sr=sr, hop_length=hop_length)
    except Exception:
        frames = []
        window = np.hanning(n_fft)
        for start in range(0, max(1, len(y) - n_fft + 1), hop_length):
            frame = np.zeros(n_fft, dtype=np.float64)
            chunk = np.asarray(y[start : start + n_fft], dtype=np.float64)
            frame[: len(chunk)] = chunk
            frames.append(np.abs(np.fft.rfft(frame * window)))
        S = np.asarray(frames).T + np.finfo(float).eps
        S_db = 20.0 * np.log10(S / np.max(S))
        freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
        times = np.arange(S.shape[1], dtype=np.float64) * hop_length / sr
    return S_db, freqs, times


def analyze_signal(
    y: np.ndarray,
    sr: int = DEFAULT_SR,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int = DEFAULT_HOP_LENGTH,
) -> AnalysisResult:
    """Análisis espectral y temporal completo de una señal mono.

    Parameters
    ----------
    y: np.ndarray, shape=(n_samples,)
        Señal de audio mono float32/float64 en rango [-1, 1].
    sr: int
        Frecuencia de muestreo.
    n_fft: int
        Tamaño de ventana FFT.
    hop_length: int
        Salto entre frames para características temporales.

    Returns
    -------
    AnalysisResult
        Dataclass con todas las características extraídas.
    """
    try:
        y = np.asarray(y, dtype=np.float64)
        if y.ndim > 1:
            y = np.mean(y, axis=0)

        n_samples = len(y)
        duration = n_samples / float(sr)

        rms_val = float(np.sqrt(np.mean(y**2))) if n_samples else 0.0
        rms_dbfs = 20.0 * np.log10(rms_val) if rms_val > 0 else -np.inf

        peak = float(np.max(np.abs(y))) if n_samples else 0.0
        peak_dbfs = 20.0 * np.log10(peak) if peak > 0 else -np.inf
        clipped = int(np.sum(np.abs(y) >= 0.999))

        rms_per_frame, rms_times = _compute_rms(y, hop_length, sr=sr)

        fft_mag, fft_freqs, psd, psd_freqs = _compute_fft_psd(y, sr, n_fft)

        (
            centroid,
            centroid_times,
            centroid_mean,
            rolloff,
            rolloff_times,
            rolloff_mean,
            bandwidth,
            bandwidth_times,
            bandwidth_mean,
        ) = _compute_spectral_features(y, sr, n_fft, hop_length)

        band_energy, band_pct = _compute_band_energy(psd, psd_freqs)

        env, env_times = _compute_waveform_envelope(y, sr)

        spec, spec_freqs, spec_times = _compute_spectrogram(y, sr, n_fft, hop_length)

        return AnalysisResult(
            duration=duration,
            sample_rate=sr,
            n_samples=n_samples,
            n_channels=1,
            rms=rms_val,
            rms_dbfs=rms_dbfs,
            rms_per_frame=rms_per_frame,
            rms_times=rms_times,
            peak=peak,
            peak_dbfs=peak_dbfs,
            clipped_samples=clipped,
            fft_magnitude=fft_mag,
            fft_frequencies=fft_freqs,
            psd=psd,
            psd_frequencies=psd_freqs,
            spectral_centroid=centroid,
            spectral_centroid_mean=centroid_mean,
            spectral_centroid_times=centroid_times,
            spectral_rolloff=rolloff,
            spectral_rolloff_mean=rolloff_mean,
            spectral_rolloff_times=rolloff_times,
            spectral_bandwidth=bandwidth,
            spectral_bandwidth_mean=bandwidth_mean,
            spectral_bandwidth_times=bandwidth_times,
            band_energy=band_energy,
            band_energy_percent=band_pct,
            waveform_envelope=env,
            waveform_times=env_times,
            spectrogram=spec,
            spectrogram_frequencies=spec_freqs,
            spectrogram_times=spec_times,
        )
    except Exception:
        logger.exception("Error analyzing signal")
        raise


def analyze_file(
    path: str,
    target_sr: int = DEFAULT_SR,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int = DEFAULT_HOP_LENGTH,
) -> AnalysisResult:
    """Analiza un archivo de audio directamente.

    Parameters
    ----------
    path: str
        Ruta al archivo.
    target_sr: int
        Frecuencia de muestreo objetivo para análisis.
    n_fft: int
        Tamaño de ventana FFT.
    hop_length: int
        Salto entre frames.

    Returns
    -------
    AnalysisResult
        Análisis completo de la señal.
    """
    from .decoder import load_audio

    audio = load_audio(path, target_sr=target_sr, mono=True, peak_norm=False)
    return analyze_signal(audio.to_mono(), sr=audio.sample_rate, n_fft=n_fft, hop_length=hop_length)
