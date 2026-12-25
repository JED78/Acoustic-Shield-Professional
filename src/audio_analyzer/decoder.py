"""Decodificador unificado de audio para formatos MP3, WAV, FLAC, OGG, M4A, AAC."""

from __future__ import annotations

import importlib.util
import os
import shutil
import wave
from dataclasses import dataclass
from typing import Any

import numpy as np
import soundfile as sf

from ..logger import logger

SUPPORTED_EXTENSIONS = {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac"}

DEFAULT_SAMPLE_RATE = 44100
DEFAULT_N_FFT = 2048
DEFAULT_HOP_LENGTH = 512


class UnsupportedFormatError(ValueError):
    """Formato de archivo no soportado."""

    pass


class DecodingError(ValueError):
    """Error al decodificar el archivo de audio."""

    pass


@dataclass
class AudioFile:
    """Representa un archivo de audio decodificado."""

    path: str
    format: str
    sample_rate: int
    channels: int
    duration: float
    samples: np.ndarray
    subtype: str = ""
    decoder: str = ""

    @property
    def n_samples(self) -> int:
        return self.samples.shape[0] if self.samples.ndim == 1 else self.samples.shape[1]

    def to_mono(self) -> np.ndarray:
        """Convierte a mono promediando canales."""
        if self.samples.ndim == 1:
            return self.samples.astype(np.float32, copy=False)
        return np.mean(self.samples, axis=0).astype(np.float32, copy=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "format": self.format,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "duration": self.duration,
            "subtype": self.subtype,
            "decoder": self.decoder,
            "n_samples": self.n_samples,
        }


def _has_librosa() -> bool:
    return importlib.util.find_spec("librosa") is not None


def _has_soundfile() -> bool:
    return importlib.util.find_spec("soundfile") is not None


def _has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def _has_pydub() -> bool:
    return importlib.util.find_spec("pydub") is not None


def _has_wave() -> bool:
    return importlib.util.find_spec("wave") is not None


def available_decoders() -> dict[str, bool]:
    """Comprueba la disponibilidad real de cada decodificador.

    Returns
    -------
    dict
        Mapeo nombre -> disponible (True/False). Nombres:
        - "soundfile": WAV/FLAC/OGG/MP3 via libsndfile
        - "librosa": MP3/M4A/AAC/OGG/FLAC/WAV via audioread/soundfile
        - "pydub/ffmpeg": MP3/M4A/AAC/OGG/FLAC/WAV via ffmpeg
        - "wave": WAV/PCM solo (stdlib)
    """
    return {
        "soundfile": _has_soundfile(),
        "librosa": _has_librosa(),
        "pydub/ffmpeg": _has_pydub() and _has_ffmpeg(),
        "wave": _has_wave(),
    }


def get_decoder_info() -> dict[str, Any]:
    """Información detallada de decodificadores y formatos soportados."""
    decoders = available_decoders()
    return {
        "decoders": decoders,
        "supported_extensions": sorted(SUPPORTED_EXTENSIONS),
        "default_sample_rate": DEFAULT_SAMPLE_RATE,
        "primary_for": {
            ".wav": "soundfile" if decoders["soundfile"] else "wave",
            ".flac": "soundfile" if decoders["soundfile"] else "librosa",
            ".ogg": "soundfile" if decoders["soundfile"] else "librosa",
            ".mp3": "librosa"
            if decoders["librosa"]
            else ("pydub/ffmpeg" if decoders["pydub/ffmpeg"] else "none"),
            ".m4a": "pydub/ffmpeg"
            if decoders["pydub/ffmpeg"]
            else ("librosa" if decoders["librosa"] else "none"),
            ".aac": "pydub/ffmpeg"
            if decoders["pydub/ffmpeg"]
            else ("librosa" if decoders["librosa"] else "none"),
        },
    }


def _normalize_peak(y: np.ndarray, peak_norm: bool = True) -> np.ndarray:
    """Normaliza la señal a pico ±1.0 si peak_norm es True."""
    if not peak_norm:
        return y
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    if peak > 0:
        return y / peak
    return y


def _resample_if_needed(
    y: np.ndarray, orig_sr: int, target_sr: int | None
) -> tuple[np.ndarray, int]:
    """Resamplea si target_sr es distinto y no es None."""
    if target_sr is None or orig_sr == target_sr:
        return y, orig_sr
    try:
        import librosa

        y_resampled = librosa.resample(y, orig_sr=orig_sr, target_sr=target_sr)
        return y_resampled.astype(np.float32, copy=False), target_sr
    except Exception as exc:
        logger.warning("Resample failed, keeping original sr: %s", exc)
        return y, orig_sr


def _to_mono_if_needed(y: np.ndarray, mono: bool) -> np.ndarray:
    if not mono:
        return y
    if y.ndim == 1:
        return y
    return np.mean(y, axis=0).astype(np.float32, copy=False)


def _load_with_soundfile(
    path: str, target_sr: int | None, mono: bool, peak_norm: bool
) -> AudioFile:
    info = sf.info(path)
    y, sr = sf.read(path, dtype="float32", always_2d=False)
    y = _to_mono_if_needed(y, mono)
    y, sr = _resample_if_needed(y, sr, target_sr)
    y = _normalize_peak(y, peak_norm)
    return AudioFile(
        path=path,
        format=os.path.splitext(path)[1].lower(),
        sample_rate=sr,
        channels=info.channels,
        duration=info.frames / sr,
        samples=y,
        subtype=info.subtype,
        decoder="soundfile",
    )


def _load_with_librosa(path: str, target_sr: int | None, mono: bool, peak_norm: bool) -> AudioFile:
    import librosa

    sr_target = target_sr if target_sr is not None else DEFAULT_SAMPLE_RATE
    y, sr = librosa.load(path, sr=sr_target, mono=mono)
    y = y.astype(np.float32, copy=False)
    y = _normalize_peak(y, peak_norm)
    duration = len(y) / float(sr)
    return AudioFile(
        path=path,
        format=os.path.splitext(path)[1].lower(),
        sample_rate=sr,
        channels=1 if mono or y.ndim == 1 else 2,
        duration=duration,
        samples=y,
        subtype="",
        decoder="librosa",
    )


def _load_with_pydub(path: str, target_sr: int | None, mono: bool, peak_norm: bool) -> AudioFile:
    from pydub import AudioSegment

    ext = os.path.splitext(path)[1].lower()
    fmt = ext.lstrip(".")
    seg = AudioSegment.from_file(path, format=fmt)
    if mono:
        seg = seg.set_channels(1)
    if target_sr is not None and seg.frame_rate != target_sr:
        seg = seg.set_frame_rate(target_sr)
    y = np.array(seg.get_array_of_samples(), dtype=np.float32)
    if seg.channels == 2:
        y = y.reshape((-1, 2))
    y = y / (2**15 if seg.sample_width == 2 else (2**31 if seg.sample_width == 4 else 1.0))
    y = _to_mono_if_needed(y, mono)
    y = _normalize_peak(y, peak_norm)
    duration = len(seg) / 1000.0
    return AudioFile(
        path=path,
        format=ext,
        sample_rate=seg.frame_rate,
        channels=seg.channels,
        duration=duration,
        samples=y,
        subtype="",
        decoder="pydub/ffmpeg",
    )


def _load_with_wave(path: str, target_sr: int | None, mono: bool, peak_norm: bool) -> AudioFile:
    with wave.open(path, "rb") as wf:
        n_channels = wf.getnchannels()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        sampwidth = wf.getsampwidth()
        frames = wf.readframes(n_frames)

    if sampwidth == 2:
        y = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 3:
        y = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 8388608.0
    elif sampwidth == 4:
        y = np.frombuffer(frames, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise DecodingError(f"Ancho de muestra no soportado: {sampwidth} bytes")

    if n_channels > 1:
        y = y.reshape((-1, n_channels))
    y = _to_mono_if_needed(y, mono)
    y, sr = _resample_if_needed(y, sr, target_sr)
    y = _normalize_peak(y, peak_norm)
    duration = n_frames / float(sr)
    return AudioFile(
        path=path,
        format=".wav",
        sample_rate=sr,
        channels=n_channels,
        duration=duration,
        samples=y,
        subtype=f"PCM_{sampwidth * 8}",
        decoder="wave",
    )


def _try_decoders(
    path: str,
    target_sr: int | None,
    mono: bool,
    peak_norm: bool,
    preferred: list[str],
) -> AudioFile:
    """Intenta decodificadores en orden hasta que uno funciona."""
    ext = os.path.splitext(path)[1].lower()
    last_error: Exception | None = None

    for dec in preferred:
        try:
            if dec == "soundfile" and _has_soundfile():
                return _load_with_soundfile(path, target_sr, mono, peak_norm)
            elif dec == "librosa" and _has_librosa():
                return _load_with_librosa(path, target_sr, mono, peak_norm)
            elif dec == "pydub/ffmpeg" and _has_pydub() and _has_ffmpeg():
                return _load_with_pydub(path, target_sr, mono, peak_norm)
            elif dec == "wave" and _has_wave() and ext == ".wav":
                return _load_with_wave(path, target_sr, mono, peak_norm)
        except Exception as exc:
            last_error = exc
            logger.debug("Decoder %s failed for %s: %s", dec, path, exc)
            continue

    raise DecodingError(
        f"No se pudo decodificar {path} con decodificadores disponibles: {last_error}"
    )


def load_audio(
    path: str,
    target_sr: int | None = DEFAULT_SAMPLE_RATE,
    mono: bool = True,
    peak_norm: bool = True,
) -> AudioFile:
    """Carga un archivo de audio con decodificador óptimo automático.

    Parameters
    ----------
    path: str
        Ruta al archivo de audio.
    target_sr: int | None
        Frecuencia de muestreo objetivo. None = mantener original.
    mono: bool
        Convertir a mono (promedio de canales).
    peak_norm: bool
        Normalizar a pico ±1.0.

    Returns
    -------
    AudioFile
        Objeto con la señal decodificada y metadatos.

    Raises
    ------
    UnsupportedFormatError
        Si la extensión no está en SUPPORTED_EXTENSIONS.
    DecodingError
        Si ningún decodificador pudo leer el archivo.
    FileNotFoundError
        Si el archivo no existe.
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Archivo no encontrado: {path}")

    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"Formato no compatible: {ext}. Formatos admitidos: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    preferred_order = {
        ".wav": ["soundfile", "wave", "librosa", "pydub/ffmpeg"],
        ".flac": ["soundfile", "librosa", "pydub/ffmpeg"],
        ".ogg": ["soundfile", "librosa", "pydub/ffmpeg"],
        ".mp3": ["librosa", "pydub/ffmpeg", "soundfile"],
        ".m4a": ["pydub/ffmpeg", "librosa"],
        ".aac": ["pydub/ffmpeg", "librosa"],
    }.get(ext, ["soundfile", "librosa", "pydub/ffmpeg", "wave"])

    return _try_decoders(path, target_sr, mono, peak_norm, preferred_order)


def load_audio_info(path: str) -> dict[str, Any]:
    """Obtiene metadatos básicos sin decodificar completamente."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Archivo no encontrado: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(f"Formato no compatible: {ext}")

    info: dict[str, Any] = {"path": path, "format": ext}
    try:
        if _has_soundfile():
            sf_info = sf.info(path)
            info.update(
                {
                    "sample_rate": sf_info.samplerate,
                    "channels": sf_info.channels,
                    "duration": sf_info.frames / sf_info.samplerate,
                    "subtype": sf_info.subtype,
                    "frames": sf_info.frames,
                    "decoder": "soundfile",
                }
            )
            return info
    except Exception:
        pass
    try:
        import librosa

        y, sr = librosa.load(path, sr=None, mono=False, duration=0.1)
        info.update(
            {
                "sample_rate": sr,
                "channels": 1 if y.ndim == 1 else y.shape[0],
                "duration": librosa.get_duration(y=y, sr=sr),
                "decoder": "librosa",
            }
        )
        return info
    except Exception:
        pass
    try:
        if _has_pydub() and _has_ffmpeg():
            from pydub import AudioSegment

            seg = AudioSegment.from_file(path, format=ext.lstrip("."))
            info.update(
                {
                    "sample_rate": seg.frame_rate,
                    "channels": seg.channels,
                    "duration": len(seg) / 1000.0,
                    "decoder": "pydub/ffmpeg",
                }
            )
            return info
    except Exception:
        pass
    if ext == ".wav" and _has_wave():
        with wave.open(path, "rb") as wf:
            info.update(
                {
                    "sample_rate": wf.getframerate(),
                    "channels": wf.getnchannels(),
                    "duration": wf.getnframes() / float(wf.getframerate()),
                    "decoder": "wave",
                }
            )
            return info
    raise DecodingError(f"No se pudo obtener info de {path}")
