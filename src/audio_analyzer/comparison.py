"""Comparador visual entre dos archivos de audio."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from ..logger import logger
from .decoder import AudioFile, load_audio
from .features import AnalysisResult


@dataclass
class ComparisonResult:
    """Resultado de comparar dos archivos de audio."""

    file_a: AudioFile
    file_b: AudioFile
    analysis_a: AnalysisResult
    analysis_b: AnalysisResult

    centroid_diff_hz: float
    rolloff_diff_hz: float
    bandwidth_diff_hz: float
    rms_a: float
    rms_b: float
    rms_diff: float
    band_l1_diff: float
    spectral_similarity: float
    spectrogram_correlation: float
    dominant_band_a: str
    dominant_band_b: str

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k, v in d.items():
            if isinstance(v, np.ndarray):
                d[k] = v.tolist()
        return d

    def summary(self) -> dict[str, Any]:
        return {
            "file_a": self.analysis_a.summary(),
            "file_b": self.analysis_b.summary(),
            "centroid_diff_hz": round(self.centroid_diff_hz, 1),
            "rolloff_diff_hz": round(self.rolloff_diff_hz, 1),
            "bandwidth_diff_hz": round(self.bandwidth_diff_hz, 1),
            "rms_diff": round(self.rms_diff, 4),
            "band_l1_diff": round(self.band_l1_diff, 4),
            "spectral_similarity": round(self.spectral_similarity, 3),
            "spectrogram_correlation": round(self.spectrogram_correlation, 3),
        }


def _dominant_band(band_pct: dict[str, float]) -> str:
    if not band_pct:
        return ""
    return max(band_pct, key=lambda k: band_pct[k])


def _spectral_similarity(a: AnalysisResult, b: AnalysisResult) -> float:
    """Similitud espectral: proporción de bins donde las magnitudes coinciden."""
    n = min(len(a.fft_magnitude), len(b.fft_magnitude))
    if n == 0:
        return 0.0
    ma = a.fft_magnitude[:n]
    mb = b.fft_magnitude[:n]
    tol = max(np.max(ma), np.max(mb)) * 0.1 if max(np.max(ma), np.max(mb)) > 0 else 1.0
    if tol <= 0:
        tol = 1.0
    match = np.mean(np.abs(ma - mb) <= tol)
    return float(np.clip(match, 0.0, 1.0))


def _spectrogram_correlation(a: AnalysisResult, b: AnalysisResult) -> float:
    """Correlación media entre frames de espectrograma (Pearson)."""
    na = min(len(a.spectrogram), len(b.spectrogram))
    if na == 0:
        return 0.0
    va = a.spectrogram[:, :na].ravel()
    vb = b.spectrogram[:, :na].ravel()
    va = va - va.mean()
    vb = vb - vb.mean()
    denom = np.linalg.norm(va) * np.linalg.norm(vb)
    if denom == 0:
        return 0.0
    return float(np.clip(np.corrcoef(va, vb)[0, 1] if va.size else 0.0, -1.0, 1.0))


def compare_files(
    path_a: str,
    path_b: str,
    target_sr: int | None = None,
    n_fft: int = 2048,
    hop_length: int = 512,
) -> ComparisonResult:
    """Compara dos archivos de audio.

    Parameters
    ----------
    path_a, path_b: str
        Rutas de los archivos.
    target_sr: int | None
        Frecuencia objetivo para decodificar (None = original).
    n_fft: int
        Tamaño de ventana FFT.
    hop_length: int
        Salto entre frames.

    Returns
    -------
    ComparisonResult
        Incluye análisis de ambos archivos y métricas de comparación.
    """
    try:
        if not path_a or not path_b:
            raise ValueError("Las dos rutas son obligatorias")
        audio_a = load_audio(path_a, target_sr=target_sr, mono=True, peak_norm=False)
        audio_b = load_audio(path_b, target_sr=target_sr, mono=True, peak_norm=False)
        analysis_a = analyze_for_file(audio_a, n_fft=n_fft, hop_length=hop_length)
        analysis_b = analyze_for_file(audio_b, n_fft=n_fft, hop_length=hop_length)

        centroid_diff = abs(analysis_a.spectral_centroid_mean - analysis_b.spectral_centroid_mean)
        rolloff_diff = abs(analysis_a.spectral_rolloff_mean - analysis_b.spectral_rolloff_mean)
        bandwidth_diff = abs(
            analysis_a.spectral_bandwidth_mean - analysis_b.spectral_bandwidth_mean
        )
        rms_diff = abs(analysis_a.rms - analysis_b.rms)

        band_l1 = 0.0
        keys = set(analysis_a.band_energy_percent) | set(analysis_b.band_energy_percent)
        for k in keys:
            va = analysis_a.band_energy_percent.get(k, 0.0)
            vb = analysis_b.band_energy_percent.get(k, 0.0)
            band_l1 += abs(va - vb)

        return ComparisonResult(
            file_a=audio_a,
            file_b=audio_b,
            analysis_a=analysis_a,
            analysis_b=analysis_b,
            centroid_diff_hz=centroid_diff,
            rolloff_diff_hz=rolloff_diff,
            bandwidth_diff_hz=bandwidth_diff,
            rms_a=analysis_a.rms,
            rms_b=analysis_b.rms,
            rms_diff=rms_diff,
            band_l1_diff=band_l1,
            spectral_similarity=_spectral_similarity(analysis_a, analysis_b),
            spectrogram_correlation=_spectrogram_correlation(analysis_a, analysis_b),
            dominant_band_a=_dominant_band(analysis_a.band_energy_percent),
            dominant_band_b=_dominant_band(analysis_b.band_energy_percent),
        )
    except Exception as exc:
        logger.exception("Error comparing files")
        raise ValueError(f"Error comparando archivos: {exc}") from exc


def analyze_for_file(audio: AudioFile, n_fft: int = 2048, hop_length: int = 512):
    """Analiza una AudioFile ya cargada (separa para reuso)."""
    from .features import analyze_signal

    return analyze_signal(audio.to_mono(), sr=audio.sample_rate, n_fft=n_fft, hop_length=hop_length)


def get_visual_data(result: ComparisonResult) -> dict[str, Any]:
    """Devuelve datos para una comparación visual entre dos archivos.

    Returns
    -------
    dict
        Claves: env_a, env_b, wave_a, wave_b, fft_mag_a, fft_mag_b,
        band_percent_a, band_percent_b.
    """
    return {
        "env_a": result.analysis_a.waveform_envelope.tolist(),
        "env_b": result.analysis_b.waveform_envelope.tolist(),
        "wave_a": result.analysis_a.fft_magnitude.tolist(),
        "wave_b": result.analysis_b.fft_magnitude.tolist(),
        "band_percent_a": result.analysis_a.band_energy_percent,
        "band_percent_b": result.analysis_b.band_energy_percent,
    }
