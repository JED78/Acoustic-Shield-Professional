"""Captura opcional de micrófono (T13.3): visible y sin almacenar por defecto."""

from __future__ import annotations

import numpy as np

from ..logger import logger

try:  # sounddevice es opcional; si falta, la captura devuelve silencio
    import sounddevice as sd

    _SD_AVAILABLE = True
except Exception:  # pragma: no cover - depende del entorno
    sd = None
    _SD_AVAILABLE = False


class MicrophoneCapture:
    """Captura de micrófono opcional. No almacena grabaciones ambientales por defecto."""

    def __init__(self, sample_rate: int = 44100) -> None:
        self.sample_rate = sample_rate
        self.enabled = False
        self.stored_recordings: list = []
        self._max_stored = 10

    def is_available(self) -> bool:
        return _SD_AVAILABLE

    def capture(self, duration_s: float) -> np.ndarray:
        n = max(1, int(self.sample_rate * float(duration_s)))
        if not self.enabled or not _SD_AVAILABLE:
            return np.zeros(n, dtype=float)
        try:
            recording = sd.rec(n, samplerate=self.sample_rate, channels=1, dtype="float32")
            sd.wait()
            return np.asarray(recording[:, 0], dtype=float)
        except Exception as exc:  # pragma: no cover - depende del hardware
            logger.warning("No se pudo capturar audio del micrófono: %s", exc)
            return np.zeros(n, dtype=float)

    def capture_visible(self, duration_s: float) -> np.ndarray:
        """Captura visible al usuario. No se guarda automáticamente."""
        return self.capture(duration_s)

    def capture_and_store(self, duration_s: float, store: bool = False) -> np.ndarray:
        """Captura y almacena solo si store=True y el micrófono está habilitado."""
        data = self.capture(duration_s)
        if store and self.enabled:
            self.stored_recordings.append(data.copy())
            if len(self.stored_recordings) > self._max_stored:
                self.stored_recordings.pop(0)
        return data
