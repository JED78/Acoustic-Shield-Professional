"""Modelo de datos centralizado audio→visualización (V3, prompt §7)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum

import numpy as np


class AnalysisSource(Enum):
    """Qué señal representa un frame. Nunca confundir salida digital con ambiente."""

    FINAL_OUTPUT = "Salida digital final"
    PRE_DSP = "Señal pre-DSP"
    ORIGINAL = "Señal original"
    MICROPHONE = "Micrófono"
    FILE = "Archivo de audio"


class PlaybackState(Enum):
    PLAYING = "playing"
    PAUSED = "paused"
    STOPPED = "stopped"


@dataclass(frozen=True)
class AudioFrame:
    """Un bloque PCM tal como sale del motor (tras volumen/limitador/safety)."""

    session_id: int
    seq: int
    timestamp: float  # time.perf_counter() en origen
    playback_pos_s: float
    sample_rate: float
    samples: np.ndarray  # float32, forma (n_samples, n_channels)
    state: PlaybackState = PlaybackState.PLAYING
    source: AnalysisSource = AnalysisSource.FINAL_OUTPUT
    _created_perf: float = field(default_factory=time.perf_counter, repr=False)

    def __post_init__(self) -> None:
        arr = np.asarray(self.samples, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(-1, 1)
        if arr.ndim != 2:
            raise ValueError("samples debe ser (n_samples, n_channels)")
        object.__setattr__(self, "samples", np.ascontiguousarray(arr))

    @property
    def n_channels(self) -> int:
        return int(self.samples.shape[1]) if self.samples.size else 0

    @property
    def duration_s(self) -> float:
        return float(len(self.samples) / self.sample_rate) if self.sample_rate else 0.0
