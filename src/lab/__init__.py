"""Laboratorio de pruebas A/B de enmascaramiento acústico."""

from __future__ import annotations

from .ab_test import TrialRecord, blank_record
from .followup import FollowUpRecord, blank_followup
from .history import HistoryManager
from .research import ControlType, ExperimentConfig, ExperimentSession, ResearchEngine
from .stats import (
    AdverseEffectsSummary,
    DurationStats,
    PreferenceSummary,
    RatingStats,
    adverse_effects_summary,
    compare_trials_a_vs_b,
    duration_stats,
    preference_summary,
    stats_by_trial,
    stats_for_field,
)

__all__ = [
    "TrialRecord",
    "blank_record",
    "FollowUpRecord",
    "blank_followup",
    "ControlType",
    "ExperimentConfig",
    "ExperimentSession",
    "ResearchEngine",
    "RatingStats",
    "PreferenceSummary",
    "AdverseEffectsSummary",
    "DurationStats",
    "HistoryManager",
    "stats_for_field",
    "stats_by_trial",
    "preference_summary",
    "adverse_effects_summary",
    "compare_trials_a_vs_b",
    "duration_stats",
]
