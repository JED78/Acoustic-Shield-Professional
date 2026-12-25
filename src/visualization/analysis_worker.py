"""Worker de análisis: FFT/RMS/peak fuera del callback de audio (prompt §7)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from ..audio import processors
from .audio_frame import AudioFrame


@dataclass(frozen=True)
class AnalysisConfig:
    n_fft: int = 2048
    n_bins: int = 128
    smoothing: float = 0.35  # EMA sobre los dB por bin (0 = sin suavizar)
    fmin: float = 20.0
    fmax: float = 20000.0


@dataclass
class SpectrumSnapshot:
    freqs_hz: np.ndarray
    dbfs: np.ndarray
    peak_freq_hz: float
    peak_dbfs: float
    rms_linear: float
    peak_linear: float
    rms_dbfs: float
    clipping: bool
    per_channel_rms: tuple[float, ...]
    session_id: int
    seq: int
    timestamp: float
    source_label: str
    waveform: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.float32))
    analysis_latency_ms: float = 0.0


def _dbfs_of(linear: float) -> float:
    return float(20.0 * np.log10(max(float(linear), 1e-12)))


def analyze_frame(
    frame: AudioFrame,
    config: AnalysisConfig | None = None,
    prev_dbfs: np.ndarray | None = None,
    prev_session: int | None = None,
) -> SpectrumSnapshot:
    """Analiza un frame (mono del 1er canal para FFT). Puro y testeable sin Qt."""
    t0 = time.perf_counter()
    cfg = config or AnalysisConfig()
    samples = frame.samples
    mono = samples[:, 0].astype(np.float64) if samples.size else np.zeros(0)
    freqs, db = processors.spectrum_dbfs(
        mono,
        frame.sample_rate,
        n_fft=cfg.n_fft,
        n_bins=cfg.n_bins,
        fmin=cfg.fmin,
        fmax=min(cfg.fmax, frame.sample_rate / 2.0),
    )
    if prev_dbfs is not None and prev_session == frame.session_id and cfg.smoothing > 0:
        db = cfg.smoothing * prev_dbfs + (1.0 - cfg.smoothing) * db
    lin_freqs, lin_db = processors.linear_spectrum_dbfs(mono, frame.sample_rate, n_fft=cfg.n_fft)
    valid = lin_freqs >= cfg.fmin
    if np.any(valid):
        idx = int(np.argmax(np.where(valid, lin_db, -np.inf)))
        peak_freq, peak_db = float(lin_freqs[idx]), float(lin_db[idx])
    else:
        peak_freq, peak_db = 0.0, processors.DB_FLOOR
    rms_lin = float(np.sqrt(np.mean(mono**2))) if mono.size else 0.0
    peak_lin = float(np.max(np.abs(mono))) if mono.size else 0.0
    per_ch = tuple(
        float(np.sqrt(np.mean(samples[:, c].astype(np.float64) ** 2))) if samples.size else 0.0
        for c in range(frame.n_channels)
    )
    clipping = bool(samples.size and np.max(np.abs(samples)) >= 0.999)
    return SpectrumSnapshot(
        freqs_hz=freqs,
        dbfs=db,
        peak_freq_hz=peak_freq,
        peak_dbfs=peak_db,
        rms_linear=rms_lin,
        peak_linear=peak_lin,
        rms_dbfs=_dbfs_of(rms_lin),
        clipping=clipping,
        per_channel_rms=per_ch,
        session_id=frame.session_id,
        seq=frame.seq,
        timestamp=frame.timestamp,
        source_label=frame.source.value,
        waveform=samples[:, 0].copy() if samples.size else np.zeros(0, dtype=np.float32),
        analysis_latency_ms=(time.perf_counter() - t0) * 1000.0,
    )
