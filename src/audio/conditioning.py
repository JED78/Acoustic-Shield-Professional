"""Filtros de acondicionamiento de señal portados de OpenV2K (sin GNU Radio)."""

from __future__ import annotations

import math

import numpy as np


def dc_blocker(x: np.ndarray, r: float = 0.999) -> np.ndarray:
    y = np.empty_like(x, dtype=np.float64)
    x1 = y1 = 0.0
    for i, v in enumerate(x):
        x0 = float(v)
        y0 = x0 - x1 + r * y1
        y[i] = y0
        x1, y1 = x0, y0
    return y.astype(np.float32)


def notch(x: np.ndarray, sr: float, f0: float = 60.0, q: float = 6.0) -> np.ndarray:
    w0 = 2 * math.pi * f0 / sr
    alpha = math.sin(w0) / (2 * q)
    cw = math.cos(w0)
    b0, b1, b2 = 1.0, -2 * cw, 1.0
    a0 = 1 + alpha
    a1, a2 = -2 * cw, 1 - alpha
    b0 /= a0
    b1 /= a0
    b2 /= a0
    a1 /= a0
    a2 /= a0
    y = np.empty_like(x, dtype=np.float64)
    x1 = x2 = y1 = y2 = 0.0
    for i, v in enumerate(x):
        x0 = float(v)
        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        y[i] = y0
        x2, x1 = x1, x0
        y2, y1 = y1, y0
    return y.astype(np.float32)


def half_wave_rect(x: np.ndarray) -> np.ndarray:
    out = x.copy()
    out[out <= 0] = -0.05
    return out.astype(np.float32)


def decimator(x: np.ndarray, sr: float, fc: float = 4000.0) -> np.ndarray:
    alpha = 1 - math.exp(-2 * math.pi * fc / sr)
    y = np.empty_like(x, dtype=np.float64)
    s = 0.0
    for i, v in enumerate(x):
        s = s + alpha * (float(v) - s)
        y[i] = s
    return y.astype(np.float32)


def noise_gate(x: np.ndarray, threshold_db: float = -30.0, window: int = 480) -> np.ndarray:
    thresh = 10 ** (threshold_db / 10.0)
    alpha = 1.0 / max(1, window)
    power = 0.0
    out = x.copy().astype(np.float64)
    for i, v in enumerate(x):
        s = float(v)
        power = (1 - alpha) * power + alpha * s * s
        out[i] = s if power >= thresh else 0.0
    return out.astype(np.float32)


def envelope_follower(
    x: np.ndarray, sr: float, tc: float = 0.005, thresh: float = 0.003
) -> np.ndarray:
    alpha = 1 - math.exp(-1.0 / (sr * tc))
    env = 0.0
    out = x.copy().astype(np.float64)
    for i, v in enumerate(x):
        s = float(v)
        env = alpha * abs(s) + (1 - alpha) * env
        out[i] = s if env > thresh else 0.0
    return out.astype(np.float32)


def spectral_subtraction(x: np.ndarray, sr: float) -> np.ndarray:
    af = 1 - math.exp(-1.0 / (sr * 0.005))
    an = 1 - math.exp(-1.0 / (sr * 2.0))
    env = 0.0
    noise = 1e-8
    out = x.copy().astype(np.float64)
    for i, v in enumerate(x):
        s = float(v)
        env = af * abs(s) + (1 - af) * env
        if env < noise * 2.0:
            noise = an * env + (1 - an) * noise
        snr = env / (noise + 1e-10)
        gain = snr / (snr + 1.0)
        out[i] = s * gain
    return out.astype(np.float32)


def fricative_suppressor(
    x: np.ndarray, sr: float, zcr_lo: float = 0.08, zcr_hi: float = 0.25, min_gain: float = 0.15
) -> np.ndarray:
    alpha = 1 - math.exp(-1.0 / (sr * 0.010))
    zcr = prev = 0.0
    out = x.copy().astype(np.float64)
    for i, v in enumerate(x):
        s = float(v)
        crossed = 1.0 if (s >= 0.0) != (prev >= 0.0) else 0.0
        zcr = alpha * crossed + (1 - alpha) * zcr
        prev = s
        if zcr <= zcr_lo:
            gain = 1.0
        elif zcr >= zcr_hi:
            gain = min_gain
        else:
            t = (zcr - zcr_lo) / (zcr_hi - zcr_lo)
            gain = 1.0 - t * (1.0 - min_gain)
        out[i] = s * gain
    return out.astype(np.float32)


def schmitt(x: np.ndarray, hi: float = 0.01, lo: float = -0.01) -> np.ndarray:
    state = -0.5
    out = np.empty_like(x, dtype=np.float64)
    for i, v in enumerate(x):
        s = float(v)
        if s > hi:
            state = 0.5
        elif s < lo:
            state = -0.5
        out[i] = state
    return out.astype(np.float32)


def hilbert_envelope(x: np.ndarray, sr: float) -> np.ndarray:
    a_env = 1 - math.exp(-1.0 / (sr * 0.020))
    a_mean = 1 - math.exp(-1.0 / (sr * 0.500))
    env = mean = 0.0
    out = np.empty_like(x, dtype=np.float64)
    for i, v in enumerate(x):
        s = float(v)
        env = a_env * abs(s) + (1 - a_env) * env
        mean = a_mean * env + (1 - a_mean) * mean
        out[i] = env - mean
    return out.astype(np.float32)


def zero_cross_pulse_count(x: np.ndarray) -> int:
    count = 0
    last = 0.0
    for v in x:
        curr = float(v)
        if (last < 0.0 <= curr) or (last >= 0.0 > curr):
            count += 1
        last = curr
    return count


def duty_cycle(x: np.ndarray, pulse_width_us: float, sr: float) -> float:
    pulses = zero_cross_pulse_count(x)
    total = len(x) / sr
    if total <= 0:
        return 0.0
    return pulses * (pulse_width_us * 1e-6) / total
