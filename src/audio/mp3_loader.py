"""Carga y decodificación de archivos MP3 para uso en Acoustic Shield.

Usa `librosa` con backend `soundfile` para decodificar MP3 a PCM mono float32.
Compatibilidad con la estructura existente del proyecto.
"""

from __future__ import annotations

import os

import librosa
import numpy as np

from ..logger import logger
from .spectral_profile import DEFAULT_N_FFT
from .spectral_profile import spectral_profile as compute_spectral_profile

DEFAULT_SAMPLE_RATE = 44100
SUPPORTED_EXTENSIONS = {".mp3", ".m4a", ".aac"}


def is_supported_path(path: str) -> bool:
    """Devuelve True si la extensión del archivo es un formato de audio compatible."""
    return any(path.lower().endswith(ext) for ext in SUPPORTED_EXTENSIONS)


def load_mp3_mono(path: str, sample_rate: int = DEFAULT_SAMPLE_RATE) -> tuple[np.ndarray, int]:
    """Carga un archivo MP3 y devuelve una señal mono float32.

    Parameters
    ----------
    path: str
        Ruta al archivo MP3.
    sample_rate: int, opcional
        Frecuencia de muestreo objetivo. Si el archivo tiene una tasa distinta,
        se resamplea a este valor.

    Returns
    -------
    signal: np.ndarray, shape=(n_samples,), dtype=float32
        Señal de audio mono normalizada en pico.
    sr: int
        Frecuencia de muestreo devuelta.

    Raises
    ------
    FileNotFoundError
        Si el archivo no existe.
    ValueError
        Si el archivo no es un formato compatible o no se pudo decodificar.
        Si sample_rate <= 0.
    """
    if sample_rate <= 0:
        raise ValueError(f"sample_rate debe ser > 0, recibido: {sample_rate}")
    try:
        if not is_supported_path(path):
            raise ValueError(
                f"Formato no compatible: {path}. "
                f"Formatos admitidos: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )

        if not os.path.exists(path):
            raise FileNotFoundError(f"Archivo no encontrado: {path}")

        # Preferir soundfile evita importar el camino numba de librosa en
        # Python recientes; librosa queda como respaldo para contenedores que
        # soundfile no pueda decodificar.
        try:
            import soundfile as sf

            y, sr = sf.read(path, dtype="float32", always_2d=False)
            y = np.asarray(y, dtype=np.float32)
            if y.ndim > 1:
                y = np.mean(y, axis=1, dtype=np.float32)
            if int(sr) != sample_rate:
                from scipy.signal import resample_poly

                y = resample_poly(y, sample_rate, int(sr)).astype(np.float32)
                sr = sample_rate
        except Exception:
            y, sr = librosa.load(path, sr=sample_rate, mono=True)

        # Asegurar float32
        y = np.asarray(y, dtype=np.float32)

        # Normalizar en pico a ±1.0
        peak = float(np.max(np.abs(y))) if y.size else 0.0
        if peak > 0:
            y = y / peak

        return y, sr

    except FileNotFoundError:
        logger.exception("Error loading MP3: %s", path)
        raise
    except Exception as exc:
        logger.exception("Error loading MP3: %s", path)
        raise ValueError(f"Falló la carga del archivo MP3: {exc}") from exc


def spectral_profile(
    path: str,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    n_fft: int = DEFAULT_N_FFT,
    hop_length: int | None = None,
) -> dict:
    """Extrae un perfil espectral completo de un archivo MP3.

    Usa `compute_spectral_profile` de `spectral_profile.py` para las
    características espectrales estándar, y librosa para la información
    adicional (mel, tiempos).

    Returns
    -------
    profile: dict
        Incluye las claves de `spectral_profile.spectral_profile` más
        "mel" (matriz 128 x n_frames) y "sample_rate".
    """
    try:
        y, sr = load_mp3_mono(path, sample_rate=sample_rate)

        # Perfil espectral con las funciones de spectral_profile.py
        profile = compute_spectral_profile(y, sr=sr, n_fft=n_fft, hop_length=hop_length)

        # Información adicional con librosa
        mel = librosa.feature.mel_spectrogram(
            y=y, sr=sr, n_fft=n_fft, hop_length=hop_length
        ).astype(np.float64)

        profile["mel"] = mel
        profile["sample_rate"] = int(sr)
        return profile

    except Exception:
        logger.exception("Error computing spectral profile for: %s", path)
        raise
