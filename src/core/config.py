"""Centralized configuration for Acoustic Shield Professional.

All safety-reverent constants live here so they can be audited in one place.
Nothing here may be changed from the UI in a way that bypasses the SafetyEngine.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.safety_engine.safety import SafetyConfig

# ---------------------------------------------------------------------------
# Frequencies
# ---------------------------------------------------------------------------

# Guard rails: Acoustic Shield never intentionally generates ultrasound
# (> 20 kHz) nor infrasound (< 20 Hz) in its masking output.
FREQ_MIN_HZ: float = 20.0
FREQ_MAX_HZ: float = 20000.0

# Default EQ bands (Hz) used across the app.
EQ_BAND_FREQS: tuple[float, ...] = (
    31.0,
    62.0,
    125.0,
    250.0,
    500.0,
    1000.0,
    2000.0,
    4000.0,
    8000.0,
    16000.0,
)

# Supported sample rates.
SAMPLE_RATES: tuple[int, ...] = (44100, 48000)


# ---------------------------------------------------------------------------
# Audio engine
# ---------------------------------------------------------------------------


@dataclass
class AudioConfig:
    sample_rate: int = 44100
    buffer_s: float = 2.0
    fade_s: float = 0.05
    limiter_threshold: float = 0.95
    limiter_lookahead_s: float = 0.005


# ---------------------------------------------------------------------------
# Safety
# ---------------------------------------------------------------------------
# Única fuente de verdad: `src.safety_engine.safety.SafetyConfig` (import arriba).


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

APP_NAME: str = "Acoustic Shield Professional"
APP_SUBTITLE: str = "Advanced Acoustic Relief & Research Platform"
APP_VERSION: str = "1.0.0"


@dataclass
class AppConfig:
    audio: AudioConfig = field(default_factory=AudioConfig)
    safety: SafetyConfig = field(default_factory=SafetyConfig)
    app_name: str = APP_NAME
    app_version: str = APP_VERSION

    def validate(self) -> list[str]:
        """Return a list of human-readable configuration problems (empty = ok)."""
        problems: list[str] = []
        if not (SAMPLE_RATES[0] <= self.audio.sample_rate <= SAMPLE_RATES[-1]):
            problems.append(f"sample_rate fuera de rango: {self.audio.sample_rate}")
        if not (0.0 < self.audio.buffer_s <= 10.0):
            problems.append(f"buffer_s fuera de rango: {self.audio.buffer_s}")
        if not (0.0 <= self.audio.fade_s <= 2.0):
            problems.append(f"fade_s fuera de rango: {self.audio.fade_s}")
        if not (0.0 < self.audio.limiter_threshold <= 1.0):
            problems.append(f"limiter_threshold fuera de rango: {self.audio.limiter_threshold}")
        if self.safety.min_freq_hz < FREQ_MIN_HZ:
            problems.append("freq_min_hz por debajo del mínimo seguro")
        if self.safety.max_freq_hz > FREQ_MAX_HZ:
            problems.append("freq_max_hz por encima del máximo seguro")
        return problems


def get_default_config() -> AppConfig:
    """Devuelve una nueva instancia de configuración por defecto."""
    return AppConfig()


DEFAULT_CONFIG = get_default_config()
