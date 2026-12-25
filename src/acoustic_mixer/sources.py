"""Fuentes de mezclador: modos de ruido y generadores naturales.

Las fuentes se agrupan en:
- Modos de ruido (white, pink, brown, grey, blue, band, ambient): delegados
  en ``src.audio.generators.generate_noise``.
- Fuentes naturales (rain, ocean, wind, forest): generadores propios.
"""

from __future__ import annotations

import numpy as np

from ..audio.generators import (
    BROWN_SLOPE,
    GREY_SLOPE,
    PINK_SLOPE,
    _colored_noise,
    generate_noise,
)

# Modos de ruido disponibles mediante generate_noise
KNOWN_MODES = ("white", "pink", "brown", "grey", "blue", "band", "ambient")

# Fuentes naturales (lluvia, océano, viento, bosque)
NATURAL_GENERATORS = ("rain", "ocean", "wind", "forest")

# Todos los IDs de fuente soportados por el mezclador
SOURCE_IDS = KNOWN_MODES + NATURAL_GENERATORS

# Nombres legibles de cada fuente
SOURCE_NAMES = {
    "white": "Ruido blanco",
    "pink": "Ruido rosa",
    "brown": "Ruido marrón",
    "grey": "Ruido gris",
    "blue": "Ruido azul",
    "band": "Banda limitada",
    "ambient": "Ambiente",
    "rain": "Lluvia",
    "ocean": "Océano",
    "wind": "Viento",
    "forest": "Bosque",
}

# Restricciones de frecuencia por fuente (azul se limita a <= max_freq)
SOURCE_RESTRICTIONS: dict[str, dict[str, float]] = {
    "blue": {"max_freq": 15000.0},
}

# Alícuotas por defecto para el generador de mezcla de la fuente "forest"
FOREST_WEIGHTS = (0.7, 0.3)


def _natural_rain(n: int, sample_rate: float) -> np.ndarray:
    """Lluvia: ruido blanco filtrado a ~2.5 kHz con modulación lenta."""
    rng = np.random.default_rng()
    x = _colored_noise(rng, n, 0.0, sample_rate)
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate)
    spec[freqs > 2500.0] = 0.0
    x = np.fft.irfft(spec, n=n)
    t = np.arange(n, dtype=np.float64) / sample_rate
    env = 0.6 + 0.4 * np.sin(2.0 * np.pi * 0.2 * t + rng.uniform(0.0, 2.0 * np.pi))
    return x * env


def _natural_ocean(n: int, sample_rate: float) -> np.ndarray:
    """Océano: ruido marrón modulado por LFO lenta (~0.1 Hz)."""
    rng = np.random.default_rng()
    x = _colored_noise(rng, n, BROWN_SLOPE, sample_rate)
    t = np.arange(n, dtype=np.float64) / sample_rate
    env = 0.5 + 0.5 * np.sin(2.0 * np.pi * 0.1 * t + rng.uniform(0.0, 2.0 * np.pi))
    return x * env


def _natural_wind(n: int, sample_rate: float) -> np.ndarray:
    """Viento: ruido rosa modulado por LFO rápida (~0.5 Hz)."""
    rng = np.random.default_rng()
    x = _colored_noise(rng, n, PINK_SLOPE, sample_rate)
    t = np.arange(n, dtype=np.float64) / sample_rate
    env = 0.5 + 0.5 * np.sin(2.0 * np.pi * 0.5 * t + rng.uniform(0.0, 2.0 * np.pi))
    return x * env


def _natural_forest(n: int, sample_rate: float) -> np.ndarray:
    """Bosque: mezcla de ruido marrón y gris."""
    rng_brown = np.random.default_rng()
    rng_gray = np.random.default_rng()
    x = FOREST_WEIGHTS[0] * _colored_noise(rng_brown, n, BROWN_SLOPE, sample_rate)
    x = x + FOREST_WEIGHTS[1] * _colored_noise(rng_gray, n, GREY_SLOPE, sample_rate)
    return x


def _natural_generator(mode: str):
    """Devuelve el generador natural asociado a ``mode``."""
    return {
        "rain": _natural_rain,
        "ocean": _natural_ocean,
        "wind": _natural_wind,
        "forest": _natural_forest,
    }[mode]


def apply_source_restriction(mode: str, x: np.ndarray, sample_rate: float) -> np.ndarray:
    """Aplica las restricciones de frecuencia de una fuente (ej. azul <= 15 kHz)."""
    restriction = SOURCE_RESTRICTIONS.get(mode)
    if restriction is None or len(x) == 0:
        return x
    max_freq = float(restriction["max_freq"])
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(len(x), d=1.0 / sample_rate)
    spec[freqs > max_freq] = 0.0
    return np.fft.irfft(spec, n=len(x))


def generate_source(
    mode: str,
    duration_s: float,
    sample_rate: float = 44100,
    level: float = 1.0,
) -> np.ndarray:
    """Genera el buffer de una fuente por su ID.

    Parámetros:
    - mode: ID de la fuente (ver SOURCE_IDS).
    - duration_s: duración de la señal.
    - sample_rate: frecuencia de muestreo.
    - level: amplitud (0..1). El buffer resultante queda normalizado en pico.
    """
    if mode not in SOURCE_IDS:
        raise ValueError(f"Modo de fuente desconocido: {mode!r}")
    n = max(1, int(round(duration_s * sample_rate)))
    if mode in KNOWN_MODES:
        x = generate_noise(mode, duration_s, sample_rate=sample_rate, level=level)
    else:
        x = _natural_generator(mode)(n, sample_rate)
    x = np.asarray(x, dtype=np.float64)
    # Aplicar restricciones de frecuencia (ej. azul: max 15 kHz)
    x = apply_source_restriction(mode, x, sample_rate)
    if len(x) == 0:
        return x
    peak = float(np.max(np.abs(x)))
    if peak > 0:
        x = x / peak
    level = float(np.clip(level, 0.0, 1.5))
    return np.clip(x * level, -1.5, 1.5)
