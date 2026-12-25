"""Analizador acústico: extracción de características y análisis de audio."""

from __future__ import annotations

from .comparison import (
    ComparisonResult,
    compare_files,
    get_visual_data,
)
from .decoder import (
    AudioFile,
    DecodingError,
    UnsupportedFormatError,
    available_decoders,
    get_decoder_info,
    load_audio,
    load_audio_info,
)
from .derive import (
    derive_profile,
    derive_profile_from_file,
    validate_derived_profile,
)
from .features import (
    AnalysisResult,
    analyze_file,
    analyze_signal,
)

__all__ = [
    "AudioFile",
    "UnsupportedFormatError",
    "DecodingError",
    "AnalysisResult",
    "ComparisonResult",
    "available_decoders",
    "get_decoder_info",
    "load_audio",
    "load_audio_info",
    "analyze_signal",
    "analyze_file",
    "compare_files",
    "get_visual_data",
    "derive_profile",
    "derive_profile_from_file",
    "validate_derived_profile",
]
