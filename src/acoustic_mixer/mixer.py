"""Mezclador acústico: combinación de fuentes con controles independientes.

Cada fuente tiene intensidad, silencio y activación propios. Los cambios se
aplican con transiciones suaves (fade lineal) para evitar clics, y la mezcla
final pasa por un limitador de pico para prevenir saturación.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .sources import SOURCE_IDS, generate_source

try:  # procesadores DSP del proyecto
    from ..audio.processors import limit_peak
except ImportError:  # pragma: no cover - fallback si no hay paquete audio

    def limit_peak(x, threshold=0.95, lookahead_s=0.005, sample_rate=44100.0):  # type: ignore[no-redef]
        out = np.asarray(x, dtype=np.float64)
        peak = float(np.max(np.abs(out))) if len(out) else 0.0
        if peak > threshold:
            out = out * (threshold / max(peak, 1e-10))
        return out, np.ones_like(out)


MAX_PEAK = 0.95


@dataclass
class SourceState:
    """Estado de una fuente en el mezclador."""

    source_id: str
    intensity: float = 1.0
    enabled: bool = True
    muted: bool = False
    current_gain: float = field(init=False, default=0.0)
    target_gain: float = field(init=False, default=0.0)
    fade_remaining: int = field(init=False, default=0)

    def __post_init__(self) -> None:
        self.intensity = float(np.clip(self.intensity, 0.0, 1.0))
        self.target_gain = self._compute_target()
        self.current_gain = self.target_gain

    def _compute_target(self) -> float:
        if not self.enabled or self.muted:
            return 0.0
        return float(np.clip(self.intensity, 0.0, 1.0))

    def set_intensity(self, intensity: float) -> None:
        self.intensity = float(np.clip(intensity, 0.0, 1.0))
        self.target_gain = self._compute_target()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        self.target_gain = self._compute_target()

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)
        self.target_gain = self._compute_target()


class AcousticMixer:
    """Mezcla múltiples fuentes acústicas con controles independientes.

    Atributos públicos de instancia:
    - sample_rate: frecuencia de muestreo (Hz).
    - master_volume: volumen maestro (0..1.5).
    - transition_steps: número de render() hasta completar cada transición.
    """

    def __init__(
        self,
        sample_rate: float = 44100,
        master_volume: float = 1.0,
        transition_steps: int = 20,
    ) -> None:
        self.sample_rate = float(sample_rate)
        self.master_volume = float(np.clip(master_volume, 0.0, 1.5))
        self.transition_steps = max(1, int(transition_steps))
        self._sources: dict[str, SourceState] = {}

    # ------------------------------------------------------------------
    # Gestión de fuentes
    # ------------------------------------------------------------------
    def add_source(
        self,
        source_id: str,
        intensity: float = 1.0,
        enabled: bool = True,
        muted: bool = False,
    ) -> SourceState:
        """Añade o reemplaza una fuente con los controles iniciales dados."""
        if source_id not in SOURCE_IDS:
            raise ValueError(f"Fuente desconocida: {source_id!r}")
        state = SourceState(
            source_id=source_id,
            intensity=intensity,
            enabled=enabled,
            muted=muted,
        )
        self._sources[source_id] = state
        return state

    def remove_source(self, source_id: str) -> None:
        self._sources.pop(source_id, None)

    def source(self, source_id: str) -> SourceState | None:
        return self._sources.get(source_id)

    def sources(self) -> dict[str, SourceState]:
        return dict(self._sources)

    def set_source_intensity(self, source_id: str, intensity: float) -> None:
        state = self.source(source_id)
        if state is None:
            raise KeyError(f"Fuente no registrada: {source_id!r}")
        state.set_intensity(intensity)
        state.fade_remaining = max(state.fade_remaining, self.transition_steps)

    def set_source_enabled(self, source_id: str, enabled: bool) -> None:
        state = self.source(source_id)
        if state is None:
            raise KeyError(f"Fuente no registrada: {source_id!r}")
        state.set_enabled(enabled)
        state.fade_remaining = max(state.fade_remaining, self.transition_steps)

    def set_source_muted(self, source_id: str, muted: bool) -> None:
        state = self.source(source_id)
        if state is None:
            raise KeyError(f"Fuente no registrada: {source_id!r}")
        state.set_muted(muted)
        state.fade_remaining = max(state.fade_remaining, self.transition_steps)

    def set_master_volume(self, volume: float) -> None:
        self.master_volume = float(np.clip(volume, 0.0, 1.5))

    # ------------------------------------------------------------------
    # Transiciones suaves
    # ------------------------------------------------------------------
    def _update_gains(self) -> None:
        for state in self._sources.values():
            if state.fade_remaining <= 0:
                if abs(state.target_gain - state.current_gain) > 1e-12:
                    state.fade_remaining = self.transition_steps
                continue
            step = (state.target_gain - state.current_gain) / max(
                state.fade_remaining, self.transition_steps
            )
            state.current_gain += step
            state.fade_remaining -= 1
            if state.fade_remaining <= 0:
                state.current_gain = state.target_gain

    # ------------------------------------------------------------------
    # Renderizado
    # ------------------------------------------------------------------
    def render(self, duration_s: float) -> np.ndarray:
        """Renderiza ``duration_s`` segundos de mezcla (mono, float64)."""
        self._update_gains()
        n = max(1, int(round(duration_s * self.sample_rate)))
        total = np.zeros(n, dtype=np.float64)
        for state in self._sources.values():
            if not state.enabled or state.muted or state.current_gain <= 0:
                continue
            sig = generate_source(
                state.source_id,
                duration_s,
                sample_rate=self.sample_rate,
                level=state.current_gain,
            )
            total = total + sig
        # Volumen maestro
        total = total * float(self.master_volume)
        # Prevención de saturación: limitador de pico sobre la mezcla final
        total, _gain = limit_peak(
            total, threshold=MAX_PEAK, lookahead_s=0.005, sample_rate=self.sample_rate
        )
        return np.clip(total, -MAX_PEAK, MAX_PEAK)

    # ------------------------------------------------------------------
    # Persistencia (JSON)
    # ------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": 1,
            "sample_rate": self.sample_rate,
            "master_volume": self.master_volume,
            "transition_steps": self.transition_steps,
            "sources": [
                {
                    "source_id": state.source_id,
                    "intensity": state.intensity,
                    "enabled": state.enabled,
                    "muted": state.muted,
                }
                for state in self._sources.values()
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AcousticMixer:
        mixer = cls(
            sample_rate=float(data.get("sample_rate", 44100)),
            master_volume=float(data.get("master_volume", 1.0)),
            transition_steps=int(data.get("transition_steps", 20)),
        )
        sources = data.get("sources", [])
        if not isinstance(sources, list):
            sources = []
        for entry in sources:
            sid = str(entry["source_id"])
            mixer.add_source(
                source_id=sid,
                intensity=float(entry.get("intensity", 1.0)),
                enabled=bool(entry.get("enabled", True)),
                muted=bool(entry.get("muted", False)),
            )
        return mixer

    def save(self, path: str) -> None:
        """Guarda la configuración del mezclador en un fichero JSON."""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> AcousticMixer:
        """Carga una configuración de mezclador desde JSON."""
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)
