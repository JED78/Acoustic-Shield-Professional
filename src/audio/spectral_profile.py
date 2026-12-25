"""Extracción de perfiles y características espectrales a partir de señales de audio.

Proporciona funciones para calcular características espectrales estándar
(centroide, rolloff, bandwidth, RMS) a partir de señales de audio
representadas como arrays numpy.

Todas las funciones usan `librosa` para las características avanzadas
(centroide, rolloff, bandwidth) y numpy para la FFT.
"""

from __future__ import annotations

import librosa
import numpy as np

from ..logger import logger

DEFAULT_N_FFT = 2048
DEFAULT_HOP_LENGTH = 512
DEFAULT_SR = 44100


def _numpy_features(
    y: np.ndarray, sr: int, n_fft: int, hop: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Fallback sin numba/librosa para entornos Python nuevos."""
    y = np.asarray(y, dtype=np.float64)
    if y.size == 0:
        y = np.zeros(1, dtype=np.float64)
    window = np.hanning(n_fft)
    frames = []
    for start in range(0, max(1, len(y) - n_fft + 1), hop):
        frame = np.zeros(n_fft, dtype=np.float64)
        chunk = y[start : start + n_fft]
        frame[: len(chunk)] = chunk
        frames.append(np.abs(np.fft.rfft(frame * window)))
    spec = np.asarray(frames)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    energy = spec + np.finfo(float).eps
    total = energy.sum(axis=1)
    centroid = (energy * freqs).sum(axis=1) / total
    cumulative = np.cumsum(energy, axis=1)
    rolloff = freqs[
        np.minimum((cumulative >= total[:, None] * 0.95).argmax(axis=1), len(freqs) - 1)
    ]
    bandwidth = np.sqrt((energy * (freqs[None, :] - centroid[:, None]) ** 2).sum(axis=1) / total)
    rms = []
    for start in range(0, max(1, len(y) - n_fft + 1), hop):
        chunk = y[start : start + n_fft]
        rms.append(float(np.sqrt(np.mean(chunk**2))) if len(chunk) else 0.0)
    rms = np.asarray(rms, dtype=np.float64)
    return centroid, rolloff, bandwidth, rms


def spectral_centroid(
    y: np.ndarray,
    sr: int = DEFAULT_SR,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int | None = None,
) -> np.ndarray:
    """Centroide espectral (centro de masa de la energía) por frame.

    Parameters
    ----------
    y: np.ndarray, shape=(n_samples,), dtype=float64
        Señal de audio mono.
    sr: int
        Frecuencia de muestreo.
    n_fft: int
        Tamaño de la ventana FFT por frame.
    hop_length: int | None
        Salto entre frames. Si None, se usa el valor por defecto.

    Returns
    -------
    centroid: np.ndarray, shape=(n_frames,), float64
        Centroide espectral en Hz por frame.
    """
    try:
        centroid = librosa.feature.spectral_centroid(y=y, sr=sr, n_fft=n_fft, hop_length=hop_length)
        return np.asarray(centroid, dtype=np.float64)
    except Exception:
        return _numpy_features(y, sr, n_fft, hop_length or DEFAULT_HOP_LENGTH)[0][None, :]


def spectral_rolloff(
    y: np.ndarray,
    sr: int = DEFAULT_SR,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int | None = None,
    rolloff_percent: float = 0.95,
) -> np.ndarray:
    """Frecuencia de rolloff (por debajo del X% de la energía está).

    Parameters
    ----------
    y: np.ndarray, shape=(n_samples,)
    sr: int
    n_fft: int
    hop_length: int | None
    rolloff_percent: float
        Percentil de energía (0.95 = 95%).

    Returns
    -------
    rolloff: np.ndarray, shape=(n_frames,)
    """
    try:
        rolloff = librosa.feature.spectral_rolloff(
            y=y,
            sr=sr,
            n_fft=n_fft,
            hop_length=hop_length,
            roll_percent=rolloff_percent,  # librosa >=1.0
        )
        return np.asarray(rolloff, dtype=np.float64)
    except Exception:
        return _numpy_features(y, sr, n_fft, hop_length or DEFAULT_HOP_LENGTH)[1][None, :]


def spectral_bandwidth(
    y: np.ndarray,
    sr: int = DEFAULT_SR,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int | None = None,
) -> np.ndarray:
    """Ancho de banda espectral (desviación estándar de la distribución de frecuencia).

    Parameters
    ----------
    y: np.ndarray
    sr: int
    n_fft: int
    hop_length: int | None

    Returns
    -------
    bandwidth: np.ndarray, shape=(n_frames,)
    """
    try:
        bandwidth = librosa.feature.spectral_bandwidth(
            y=y, sr=sr, n_fft=n_fft, hop_length=hop_length
        )
        return np.asarray(bandwidth, dtype=np.float64)
    except Exception:
        return _numpy_features(y, sr, n_fft, hop_length or DEFAULT_HOP_LENGTH)[2][None, :]


def rms_energy(
    y: np.ndarray,
    sr: int = DEFAULT_SR,
    hop_length: int | None = None,
) -> np.ndarray:
    """RMS (root mean square) de la señal por frame (energía percibida).

    Parameters
    ----------
    y: np.ndarray
    sr: int
    hop_length: int | None

    Returns
    -------
    rms: np.ndarray, shape=(n_frames,)
    """
    try:
        hop = hop_length if hop_length is not None else DEFAULT_HOP_LENGTH
        rms = librosa.feature.rms(y=y, hop_length=hop)  # librosa >=1.0: sin 'sr'
        return np.asarray(np.squeeze(rms), dtype=np.float64)
    except Exception:
        return _numpy_features(y, sr, DEFAULT_N_FFT, hop)[3]


def spectral_profile(
    y: np.ndarray,
    sr: int = DEFAULT_SR,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int | None = None,
) -> dict[str, np.ndarray]:
    """Extrae un conjunto completo de características espectrales de una señal.

    Features incluidas:
    - centroid: centroide espectral
    - rolloff: frecuencia de rolloff (95%)
    - bandwidth: ancho de banda espectral
    - rms: energía RMS por frame
    - times: tiempos de cada frame

    Parameters
    ----------
    y: np.ndarray, shape=(n_samples,), dtype=float64
        Señal de audio mono.
    sr: int
        Frecuencia de muestreo.
    n_fft: int
        Tamaño de la ventana FFT por frame.
    hop_length: int | None
        Salto entre frames. Si None, se usa el valor por defecto.

    Returns
    -------
    profile: dict
        {
            "centroid": np.ndarray shape=(n_frames,), float64,
            "rolloff": np.ndarray shape=(n_frames,), float64,
            "bandwidth": np.ndarray shape=(n_frames,), float64,
            "rms": np.ndarray shape=(n_frames,), float64,
            "times": np.ndarray shape=(n_frames,), float64,
        }
    """
    try:
        centroid = np.squeeze(spectral_centroid(y, sr=sr, n_fft=n_fft, hop_length=hop_length))
        rolloff = np.squeeze(spectral_rolloff(y, sr=sr, n_fft=n_fft, hop_length=hop_length))
        bandwidth = np.squeeze(spectral_bandwidth(y, sr=sr, n_fft=n_fft, hop_length=hop_length))
        rms_vals = rms_energy(y, sr=sr, hop_length=hop_length)
        # tiempos de frames
        n_frames = max(1, len(rms_vals))
        times = (
            np.arange(n_frames, dtype=np.float64)
            * (hop_length if hop_length is not None else DEFAULT_HOP_LENGTH)
            / float(sr)
        )

        return {
            "centroid": centroid,
            "rolloff": rolloff,
            "bandwidth": bandwidth,
            "rms": rms_vals,
            "times": times,
        }
    except Exception:
        logger.exception("Error computing full spectral profile")
        raise
