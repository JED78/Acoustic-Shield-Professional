"""Paquete de visualización V3: tap de audio → análisis → render (GL/fallback)."""

from __future__ import annotations

from .analysis_worker import AnalysisConfig, SpectrumSnapshot, analyze_frame
from .audio_frame import AnalysisSource, AudioFrame, PlaybackState
from .capabilities import GLCapabilities, probe
from .data_bridge import HISTORY_FRAMES, TapBridge
from .frame_buffer import FrameRingBuffer
from .render_scheduler import RenderScheduler

__all__ = [
    "AnalysisConfig",
    "AnalysisSource",
    "AudioFrame",
    "FrameRingBuffer",
    "GLCapabilities",
    "HISTORY_FRAMES",
    "PlaybackState",
    "RenderScheduler",
    "SpectrumSnapshot",
    "TapBridge",
    "analyze_frame",
    "probe",
]
