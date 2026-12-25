"""Tests del motor de investigación A/B (Fase 7)."""

from datetime import UTC, datetime

import pytest

from src.lab import (
    ControlType,
    ExperimentSession,
    FollowUpRecord,
    ResearchEngine,
    TrialRecord,
    adverse_effects_summary,
    compare_trials_a_vs_b,
    duration_stats,
    preference_summary,
    stats_by_trial,
)
from src.lab.followup import ALLOWED_MINUTES


def _now() -> str:
    return datetime.now(UTC).isoformat()


def test_imports_from_lab_package():
    assert ResearchEngine is not None
    assert ExperimentSession is not None
    assert TrialRecord is not None
    assert FollowUpRecord is not None


def test_start_session_creates_a_b_control():
    engine = ResearchEngine()
    session = engine.start_session("profile_a", "profile_b", "silence", "Exp 1")
    assert session.id.startswith("exp") or len(session.id) == 12
    assert session.config.profile_a == "profile_a"
    assert session.config.profile_b == "profile_b"
    assert session.config.profile_control == "silence"
    assert session.started_at != ""
    assert engine.sessions[session.id] is session


def test_start_session_without_control_removes_control_order():
    engine = ResearchEngine()
    session = engine.start_session("profile_a", "profile_b")
    trials = list(session.config.order)
    assert ControlType.CONTROL not in trials


def test_record_trial_with_full_ratings():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence")
    record = engine.record_trial(
        session.id,
        ControlType.A,
        "white_noise",
        "config-1",
        60.0,
        6.0,
        3.0,
        comfort=8.0,
        relaxation=7.5,
        concentration=6.0,
        sleep_quality=7.0,
        duration_rating=5.0,
        adverse_effects="dolor_leve",
        observations="ok",
    )
    assert record.trial == "A"
    assert record.annoyance_before == 6.0
    assert record.annoyance_after == 3.0
    assert record.annoyance_delta == -3.0
    assert record.comfort == 8.0
    assert record.relaxation == 7.5
    assert record.concentration == 6.0
    assert record.sleep_quality == 7.0
    assert record.duration_rating == 5.0
    assert record.adverse_effects == "dolor_leve"
    assert record.trial in session.trials


def test_record_trial_control_without_sound():
    engine = ResearchEngine()
    session = engine.start_session("a", "b")
    record = engine.record_trial(
        session.id,
        ControlType.CONTROL,
        "sin_sonido",
        "control-config",
        60.0,
        5.0,
        5.0,
    )
    assert record.trial == "control"
    assert record.sound_type == "sin_sonido"
    assert record.annoyance_delta == 0.0


def test_record_followup_valid_intervals():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence")
    for minutes in ALLOWED_MINUTES:
        fu = engine.record_followup(
            session.id,
            minutes,
            ControlType.A,
            _now(),
            annoyance=2.0,
            comfort=8.0,
            relaxation=8.0,
            concentration=7.0,
            sleep_quality=7.0,
            duration_rating=6.0,
        )
        assert fu.minutes_after == minutes
        assert fu.trial == "A"
        assert len(session.get_followups(minutes)) == 1


def test_record_followup_rejects_invalid_interval():
    engine = ResearchEngine()
    session = engine.start_session("a", "b")
    with pytest.raises(ValueError):
        engine.record_followup(session.id, 999, ControlType.A, _now(), 2.0, 8.0, 8.0, 7.0, 7.0, 6.0)


def test_complete_session_sets_timestamp():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence")
    engine.complete_session(session.id)
    assert session.completed_at is not None


def test_stats_by_trial_returns_n_mean_variance():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence")
    engine.record_trial(
        session.id,
        ControlType.A,
        "white",
        "c1",
        60.0,
        6.0,
        3.0,
        comfort=8.0,
        relaxation=7.0,
        concentration=6.0,
        sleep_quality=7.0,
        duration_rating=5.0,
    )
    engine.record_trial(
        session.id,
        ControlType.B,
        "pink",
        "c2",
        60.0,
        5.0,
        2.0,
        comfort=7.0,
        relaxation=8.0,
        concentration=7.0,
        sleep_quality=8.0,
        duration_rating=4.0,
    )
    engine.record_trial(
        session.id,
        ControlType.CONTROL,
        "sin_sonido",
        "c3",
        60.0,
        4.0,
        4.0,
        comfort=6.0,
        relaxation=5.0,
        concentration=5.0,
        sleep_quality=5.0,
        duration_rating=6.0,
    )

    stats = stats_by_trial(list(session.trials.values()))
    assert "A" in stats and "B" in stats and "control" in stats
    assert stats["A"]["comfort"].n == 1
    assert stats["A"]["comfort"].mean == 8.0
    assert stats["B"]["comfort"].mean == 7.0


def test_preference_summary_picks_best_comfort():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence")
    engine.record_trial(session.id, ControlType.A, "w", "c1", 60.0, 6.0, 3.0, comfort=8.0)
    engine.record_trial(session.id, ControlType.B, "p", "c2", 60.0, 5.0, 2.0, comfort=6.0)
    engine.record_trial(session.id, ControlType.CONTROL, "s", "c3", 60.0, 4.0, 4.0, comfort=5.0)

    pref = preference_summary(list(session.trials.values()))
    assert pref.preferred == "A"
    assert pref.n_a == 1
    assert pref.n_b == 1
    assert pref.n_control == 1
    assert pref.margin == 2.0


def test_adverse_effects_summary_counts_types():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence")
    engine.record_trial(
        session.id, ControlType.A, "w", "c1", 60.0, 6.0, 3.0, adverse_effects="dolor_leve,zumbido"
    )
    engine.record_trial(
        session.id, ControlType.B, "p", "c2", 60.0, 5.0, 2.0, adverse_effects="dolor_leve"
    )

    summary = adverse_effects_summary(list(session.trials.values()))
    assert summary.n_total == 3
    assert summary.by_type["dolor_leve"] == 2
    assert summary.by_type["zumbido"] == 1
    assert summary.most_common[0] == "dolor_leve"


def test_duration_stats():
    engine = ResearchEngine()
    session = engine.start_session("a", "b")
    engine.record_trial(session.id, ControlType.A, "w", "c1", 30.0, 5.0, 2.0, duration_rating=45.0)
    engine.record_trial(session.id, ControlType.B, "p", "c2", 30.0, 5.0, 2.0, duration_rating=30.0)

    ds = duration_stats(list(session.trials.values()))
    assert ds.n == 2
    assert ds.mean_real == 30.0
    assert ds.mean_perceived == 37.5
    assert ds.mean_ratio > 1.0


def test_compare_ab_differences():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence")
    engine.record_trial(session.id, ControlType.A, "w", "c1", 60.0, 6.0, 2.0, comfort=8.0)
    engine.record_trial(session.id, ControlType.B, "p", "c2", 60.0, 5.0, 3.0, comfort=5.0)

    diffs = compare_trials_a_vs_b(
        [r for r in session.trials.values() if r.trial == "A"],
        [r for r in session.trials.values() if r.trial == "B"],
    )
    assert diffs["comfort"] == 3.0


def test_export_session_roundtrip_dict():
    engine = ResearchEngine()
    session = engine.start_session("a", "b", "silence", "Export test")
    engine.record_trial(
        session.id,
        ControlType.A,
        "white",
        "cfg",
        60.0,
        5.0,
        2.0,
        comfort=8.0,
        adverse_effects="ninguno",
    )
    exported = engine.export_session(session.id)
    assert exported["session_id"] == session.id
    assert exported["config"]["profile_a"] == "a"
    assert exported["config"]["profile_b"] == "b"
    assert "trials" in exported and "A" in exported["trials"]
    assert exported["trials"]["A"]["comfort"] == 8.0
