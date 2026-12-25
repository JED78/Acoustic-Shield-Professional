"""SleepModeEngine — motor de gestión de sesión de modo descanso.

Gestiona el ciclo de vida: iniciar, actualizar tiempo, renderizar audio,
aplicar envelope de volumen progresivo y parada inmediata.
"""

from __future__ import annotations

import numpy as np

from ..acoustic_mixer.sources import generate_source
from .models import SleepConfig, SleepSession, SleepState

try:
    from ..audio.processors import limit_peak  # type: ignore[import]
except Exception:  # pragma: no cover
    limit_peak = None  # type: ignore[assignment]


class SleepModeEngine:
    """Motor de gestión de sesión de modo descanso."""

    def __init__(self, sample_rate: int = 44100) -> None:
        self.sample_rate = sample_rate
        self._session: SleepSession | None = None
        self._buffer: np.ndarray | None = None
        self._original_buffer: np.ndarray | None = None

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def start(self, config: SleepConfig) -> SleepSession:
        """Iniciar o reiniciar sesión con la configuración dada."""
        session_data = {"config": config.to_dict()}
        self._session = SleepSession.from_dict(session_data)
        self._session.state = SleepState.IDLE
        self._buffer = np.array([], dtype=float)
        self._original_buffer = None
        return self._session

    def stop(self) -> None:
        """Parada inmediata de la sesión en curso."""
        if self._session is not None:
            self._session.state = SleepState.STOPPED
            self._session.current_volume = 0.0
            self._buffer = np.array([], dtype=float)
            self._original_buffer = None

    def complete(self) -> None:
        """Marcar sesión como completada (llegada al duration_s)."""
        if self._session is not None:
            self._session.state = SleepState.COMPLETED
            self._session.current_volume = 0.0
            self._buffer = np.array([], dtype=float)
            self._original_buffer = None

    # ------------------------------------------------------------------
    # Actualización por paso de tiempo
    # ------------------------------------------------------------------

    def update(self, dt_s: float) -> None:
        """Avanzar la sesión por dt_s segundos.

        Aplica envelope de volumen progresivo: volumen total hasta
        (duration_s - fade_out_s), luego fade lineal a 0.
        """
        if self._session is None:
            return

        cfg = self._session.config
        elapsed = self._session.elapsed_s + dt_s
        total = cfg.duration_s
        fade = cfg.fade_out_s

        self._session.elapsed_s = elapsed

        if elapsed >= total:
            # Sesión terminada
            self._session.state = SleepState.COMPLETED
            self._session.current_volume = 0.0
            self._buffer = np.array([], dtype=float)
            return

        fade_start = total - fade if fade > 0 else total
        if elapsed < fade_start:
            # Volumen total antes del fade-out
            self._session.state = SleepState.PLAYING
            self._session.current_volume = 1.0
        else:
            # Fase de fade-out progresivo
            self._session.state = SleepState.FADING
            t_in_fade = elapsed - fade_start
            vol = 1.0 - (t_in_fade / fade)
            vol = max(0.0, min(1.0, vol))
            self._session.current_volume = vol

        # Replicar el buffer con el nuevo volumen (fade-out progresivo)
        if self._original_buffer is None and len(self._buffer) > 0:
            self._original_buffer = self._buffer.copy()
        if self._original_buffer is not None and self._session.current_volume > 0.0:
            self._buffer = self._original_buffer * self._session.current_volume
        elif self._session.current_volume <= 0.0:
            self._buffer = (
                np.zeros_like(self._original_buffer)
                if self._original_buffer is not None
                else self._buffer
            )

    # ------------------------------------------------------------------
    # Generación y renderizado de audio
    # ------------------------------------------------------------------

    def render(self, duration_s: float | None = None) -> np.ndarray:
        """Renderizar la señal de audio actual.

        Si la sesión no está activa (idle/fading/completed/stopped),
        retorna un arreglo vacío.
        """
        if self._session is None or self._session.state not in (
            SleepState.PLAYING,
            SleepState.FADING,
        ):
            return np.array([], dtype=float)

        cfg = self._session.config
        dur = duration_s if duration_s is not None else cfg.duration_s
        vol = self._session.current_volume

        # Generar fuente ambiental con el primer modo conocido
        mode = cfg.ambient_sources[0] if cfg.ambient_sources else "white"
        dur_samples = int(dur * self.sample_rate)

        try:
            signal = np.array(
                generate_source(
                    mode=mode,
                    duration_s=dur,
                    sample_rate=self.sample_rate,
                    level=vol * cfg.master_volume,
                ),
                dtype=float,
            )
        except Exception:
            # Fallback: ruido blanco simple
            signal = np.random.uniform(-1, 1, dur_samples).astype(float)

        # Aplicar limit_peak si está disponible (desempaqueta el tuple)
        if limit_peak is not None:
            signal, _ = limit_peak(signal, 0.95)
        else:
            # np.clip simple como fallback (saturación evitada a 0.95)
            signal = np.clip(signal, -0.95, 0.95)

        # Aplicar envelope de volumen actual
        signal = signal * vol

        # Guardar en buffer interno
        self._buffer = signal.astype(float)
        return self._buffer

    def render_segments(
        self, n_segments: int = 1, segment_duration: float | None = None
    ) -> list[np.ndarray]:
        """Renderizar el audio en segmentos consecutivos (útil para bucle).

        Devuelve `n_segments` arreglos de `segment_duration` segundos cada uno.
        """
        if self._session is None or self._session.state not in (
            SleepState.PLAYING,
            SleepState.FADING,
        ):
            return []

        if segment_duration is None:
            segment_duration = self._session.config.duration_s / max(n_segments, 1)

        results: list[np.ndarray] = []
        for _ in range(n_segments):
            seg = self.render(segment_duration)
            results.append(seg)
        return results

    # ------------------------------------------------------------------
    # Propiedades de consulta
    # ------------------------------------------------------------------

    def get_session(self) -> SleepSession | None:
        return self._session

    def is_active(self) -> bool:
        if self._session is None:
            return False
        return self._session.state in (SleepState.PLAYING, SleepState.FADING)

    def is_stopped(self) -> bool:
        if self._session is None:
            return False
        return self._session.state in (SleepState.STOPPED, SleepState.COMPLETED)

    def get_remaining_s(self) -> float:
        if self._session is None:
            return 0.0
        remaining = self._session.config.duration_s - self._session.elapsed_s
        return max(0.0, remaining)

    def get_elapsed_s(self) -> float:
        if self._session is None:
            return 0.0
        return self._session.elapsed_s

    def get_current_volume(self) -> float:
        if self._session is None:
            return 0.0
        return self._session.current_volume

    def get_volume_envelope(self) -> float:
        """Retorna el envelope de volumen actual normalizado a [0, 1]."""
        return self.get_current_volume()
