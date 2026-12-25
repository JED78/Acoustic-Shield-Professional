"""Procesamiento DSP: ecualización, filtros, FFT, limitador."""

from __future__ import annotations

import numpy as np
from scipy import signal as _signal

from ..logger import logger

_EQ_MASK_CACHE: dict[tuple, np.ndarray] = {}


def _eq_mask_key(bands: list[tuple[float, float]], sample_rate: float, size: int) -> tuple:
    return (
        tuple(round(f, 6) for f, _ in bands),
        tuple(round(g, 6) for _, g in bands),
        round(sample_rate, 2),
        size,
    )


def _build_eq_mask(freqs: np.ndarray, bands: list[tuple[float, float]]) -> np.ndarray:
    out = np.zeros_like(freqs)
    for f0, gain_db in bands:
        half = max(f0 * 0.25, 10.0)
        lo = f0 - half
        hi = f0 + half
        ramp = min(half * 0.5, (hi - lo) / 2.0)
        m = np.zeros_like(freqs)
        inside = (freqs >= lo) & (freqs <= hi)
        m[inside] = 1.0
        if ramp > 0:
            lower = (freqs >= lo) & (freqs <= lo + ramp)
            upper = (freqs >= hi - ramp) & (freqs <= hi)
            m[lower] = (freqs[lower] - lo) / ramp
            m[upper] = (hi - freqs[upper]) / ramp
        out += m * (10.0 ** (gain_db / 20.0) - 1.0)
    return out + 1.0


def next_pow_two(n: int) -> int:
    """Devuelve el siguiente número potencia de dos >= n."""
    if n <= 1:
        return 1
    return 1 << int(n - 1).bit_length()


def fft_size(n: int) -> int:
    """Tamaño de FFT (potencia de dos) suficiente para n muestras."""
    return next_pow_two(n)


def _fft_bins(x: np.ndarray, sample_rate: float):
    size = fft_size(len(x))
    spec = np.fft.rfft(x, size)
    freqs = np.fft.rfftfreq(size, d=1.0 / sample_rate)
    return spec, freqs


def _apply_mask(x: np.ndarray, mask, sample_rate: float) -> np.ndarray:
    n = len(x)
    size = fft_size(n)
    spec = np.fft.rfft(x, size)
    freqs = np.fft.rfftfreq(size, d=1.0 / sample_rate)
    spec = spec * mask(freqs)
    out = np.fft.irfft(spec, n=size)[:n]
    return np.asarray(out, dtype=np.float64)


def apply_eq(
    x: np.ndarray,
    bands: list[tuple[float, float]],
    sample_rate: float,
) -> np.ndarray:
    """Aplica ecualización gráfica mediante máscaras de frecuencia.

    Cada banda se define como (frecuencia central en Hz, ganancia en dB).
    """
    try:
        size = fft_size(len(x))
        key = _eq_mask_key(bands, sample_rate, size)
        mask_arr = _EQ_MASK_CACHE.get(key)
        if mask_arr is None:
            freqs = np.fft.rfftfreq(size, d=1.0 / sample_rate)
            mask_arr = _build_eq_mask(freqs, bands)
            _EQ_MASK_CACHE[key] = mask_arr

        def mask(freqs: np.ndarray) -> np.ndarray:
            return mask_arr

        return _apply_mask(x, mask, sample_rate)
    except Exception:
        logger.exception("Error applying EQ")
        raise


def lowpass(x: np.ndarray, f_c: float, sample_rate: float) -> np.ndarray:
    def mask(freqs: np.ndarray) -> np.ndarray:
        return (freqs < f_c).astype(np.float64)

    return _apply_mask(x, mask, sample_rate)


def highpass(x: np.ndarray, f_c: float, sample_rate: float) -> np.ndarray:
    def mask(freqs: np.ndarray) -> np.ndarray:
        return (freqs > f_c).astype(np.float64)

    return _apply_mask(x, mask, sample_rate)


def bandpass(x: np.ndarray, f_low: float, f_high: float, sample_rate: float) -> np.ndarray:
    def mask(freqs: np.ndarray) -> np.ndarray:
        return ((freqs >= f_low) & (freqs <= f_high)).astype(np.float64)

    return _apply_mask(x, mask, sample_rate)


def limit_peak(
    x: np.ndarray,
    threshold: float = 0.95,
    lookahead_s: float = 0.005,
    sample_rate: float = 44100.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Limitador con lookahead y envolvente unipolar (estilo óptico)."""
    sig = np.asarray(x, dtype=np.float64)
    la = max(0, int(round(lookahead_s * sample_rate)))
    env = np.abs(sig)
    a = 0.7
    env_s = _signal.lfilter([1.0 - a], [1.0, -a], env)
    gain = np.minimum(1.0, threshold / np.maximum(env_s, 1e-10))
    out = sig.copy()
    if la > 0:
        out[:-la] = sig[:-la] * gain[la:]
        out[-la:] = sig[-la:] * gain[-la:]
    else:
        out = sig * gain
    # Suavizar transición en el borde del lookahead para evitar clics
    if la > 0 and len(out) > la * 2:
        fade = np.linspace(0.0, 1.0, la)
        out[-la * 2 : -la] *= fade
        out[-la:] *= fade[-1]
    return out, gain


def rms(x: np.ndarray) -> float:
    if len(x) == 0:
        return 0.0
    return float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)))


def magnitude_db(x: np.ndarray, sample_rate: float, bins: int = 256) -> np.ndarray:
    """Magnitud en dB para un buffer mono."""
    if len(x) == 0:
        return np.zeros(bins)
    size = fft_size(len(x))
    spec = np.fft.rfft(x, size)
    mag = np.abs(spec)
    mag_db = 20.0 * np.log10(np.maximum(mag, 1e-12))
    if len(mag_db) > bins:
        idx = np.linspace(0, len(mag_db) - 1, bins).astype(int)
        mag_db = mag_db[idx]
    return mag_db


# ---------------------------------------------------------------------------
# V3: análisis espectral riguroso (ventana Hann, dBFS, escala log)
# ---------------------------------------------------------------------------

DB_FLOOR = -120.0


def _hann(n: int) -> np.ndarray:
    if n <= 1:
        return np.ones(max(n, 1), dtype=np.float64)
    return np.hanning(n)


def spectrum_dbfs(
    x: np.ndarray,
    sample_rate: float,
    n_fft: int = 2048,
    n_bins: int = 128,
    fmin: float = 20.0,
    fmax: float = 20000.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Espectro logarítmico en dBFS para visualización científica.

    - Toma los últimos ``n_fft`` muestras, aplica ventana Hann.
    - Normaliza la amplitud de cada bin lineal a escala de senoide de
      amplitud 1.0 (dBFS): ``amp = 2*|X| / sum(window)``.
    - Promedia la potencia dentro de cada bin logarítmico (no elige muestras).
    Devuelve (frecuencias_centrales_hz, db_por_bin) con suelo en DB_FLOOR.
    El silencio produce DB_FLOOR en todos los bins (sin actividad ficticia).
    """
    sig = np.asarray(x, dtype=np.float64).ravel()
    n_fft = int(n_fft)
    if n_fft < 16 or sample_rate <= 0:
        raise ValueError("n_fft>=16 y sample_rate>0 requeridos")
    if len(sig) == 0:
        edges = np.geomspace(fmin, fmax, n_bins + 1)
        centers = np.sqrt(edges[:-1] * edges[1:])
        return centers, np.full(n_bins, DB_FLOOR)
    seg = sig[-n_fft:] if len(sig) > n_fft else sig
    win = _hann(len(seg))
    spec = np.fft.rfft(seg * win, n=n_fft)
    gain_ref = float(np.sum(win)) or 1.0
    amp = 2.0 * np.abs(spec) / gain_ref
    amp[0] *= 0.5
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sample_rate)
    fmax = min(float(fmax), sample_rate / 2.0)
    edges = np.geomspace(float(fmin), fmax, n_bins + 1)
    centers = np.sqrt(edges[:-1] * edges[1:])
    power = amp**2
    out = np.full(n_bins, DB_FLOOR)
    for b in range(n_bins):
        sel = power[(freqs >= edges[b]) & (freqs < edges[b + 1])]
        if sel.size:
            out[b] = 10.0 * np.log10(max(float(np.mean(sel)), 1e-24))
    return centers, np.clip(out, DB_FLOOR, 0.0)


def linear_spectrum_dbfs(
    x: np.ndarray, sample_rate: float, n_fft: int = 2048
) -> tuple[np.ndarray, np.ndarray]:
    """Espectro lineal (sin rebinning log) en dBFS, para detección de picos."""
    sig = np.asarray(x, dtype=np.float64).ravel()
    seg = sig[-int(n_fft) :] if len(sig) > n_fft else sig
    if len(seg) == 0:
        return np.fft.rfftfreq(int(n_fft), d=1.0 / sample_rate), np.full(
            int(n_fft) // 2 + 1, DB_FLOOR
        )
    win = _hann(len(seg))
    spec = np.fft.rfft(seg * win, n=int(n_fft))
    amp = 2.0 * np.abs(spec) / (float(np.sum(win)) or 1.0)
    if len(amp):
        amp[0] *= 0.5
    db = 20.0 * np.log10(np.maximum(amp, 1e-12))
    return np.fft.rfftfreq(int(n_fft), d=1.0 / sample_rate), np.clip(db, DB_FLOOR, 0.0)


def eq_response(freqs: np.ndarray, bands: list[tuple[float, float]]) -> np.ndarray:
    """Respuesta analítica en dB de la EQ: misma máscara que `apply_eq`."""
    f = np.asarray(freqs, dtype=np.float64)
    lin = _build_eq_mask(f, bands)
    return 20.0 * np.log10(np.maximum(lin, 1e-12))
