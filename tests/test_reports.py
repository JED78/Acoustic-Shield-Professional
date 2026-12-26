"""Tests del motor de informes (Fase 12 — Report Engine)."""

import importlib.util
import types
from datetime import UTC, datetime

import pytest

from src.lab import ControlType, ExperimentSession, TrialRecord
from src.lab.research import ResearchEngine
from src.reports import (
    Report,
    build_report,
    build_report_from_engine,
    export_csv,
    export_html,
    export_json,
    generate_pdf,
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _make_session(
    session_id: str, profile_a: str, profile_b: str, profile_control: str | None
) -> ExperimentSession:
    session = ExperimentSession(
        id=session_id,
        started_at=_now(),
        config=type(
            "Config",
            (),
            {
                "profile_a": profile_a,
                "profile_b": profile_b,
                "profile_control": profile_control,
            },
        )(),
    )
    return session


def _add_trial(
    session,
    trial: str,
    sound_type: str,
    duration_s: float,
    ab: float,
    comfort: float,
    duration_rating: float = 0.0,
    adverse_effects: str = "",
    observations: str = "",
) -> TrialRecord:
    record = TrialRecord(
        timestamp=_now(),
        trial=trial,
        sound_type=sound_type,
        config="cfg",
        duration_s=duration_s,
        annoyance_before=ab,
        annoyance_after=ab - 2.0,
        comfort=comfort,
        relaxation=comfort - 0.5,
        concentration=comfort - 1.0,
        sleep_quality=comfort - 0.8,
        duration_rating=duration_rating,
        adverse_effects=adverse_effects,
        observations=observations,
    )
    session.add_trial(
        ControlType.A if trial == "A" else ControlType.B if trial == "B" else ControlType.CONTROL,
        record,
    )
    return record


def test_imports_from_reports_package():
    assert Report is not None
    assert build_report is not None
    assert export_csv is not None
    assert export_json is not None
    assert export_html is not None
    assert generate_pdf is not None


def test_build_report_empty_sessions():
    report = build_report([], title="Vacío")
    assert report.title == "Vacío"
    assert report.n_sessions == 0
    assert report.period_start == ""
    assert report.period_end == ""
    assert report.limitations


def test_build_report_periodo_y_sesiones():
    s1 = ExperimentSession(
        id="s1",
        started_at="2026-01-01T10:00:00Z",
        completed_at="2026-01-01T11:00:00Z",
        config=_config("p1", "p2", "silence"),
    )
    s2 = ExperimentSession(
        id="s2", started_at="2026-01-02T09:00:00Z", config=_config("p3", "p1", None)
    )
    _add_trial(s1, "A", "white", 60.0, 7.0, 8.0)
    _add_trial(s1, "B", "pink", 60.0, 6.0, 6.0)
    _add_trial(s1, "control", "sin_sonido", 60.0, 5.0, 5.0)
    _add_trial(s2, "A", "white", 30.0, 5.0, 7.0)

    report = build_report([s1, s2])
    assert report.n_sessions == 2
    assert report.period_start == "2026-01-01T10:00:00Z"
    assert report.period_end == "2026-01-02T09:00:00Z"
    assert set(report.profiles_used) == {"p1", "p2", "p3", "silence"}


def _config(profile_a: str, profile_b: str, profile_control):
    return types.SimpleNamespace(
        profile_a=profile_a, profile_b=profile_b, profile_control=profile_control
    )


def test_report_rating_stats_present():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    _add_trial(s, "B", "pink", 60.0, 6.0, 5.0)
    report = build_report([s])
    assert "comfort" in report.rating_stats
    assert "annoyance_before" in report.rating_stats
    assert "relaxation" in report.rating_stats
    assert report.rating_stats["comfort"]["n"] == 2


def test_report_trial_stats_per_trial():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 9.0)
    _add_trial(s, "control", "sin_sonido", 60.0, 4.0, 4.0)
    report = build_report([s])
    assert "A" in report.trial_stats
    assert "control" in report.trial_stats
    assert report.trial_stats["A"]["comfort"]["mean"] == 9.0


def test_report_comfort_evolution():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    report = build_report([s])
    assert len(report.comfort_evolution) == 1
    assert report.comfort_evolution[0].trial == "A"
    assert report.comfort_evolution[0].comfort == 8.0


def test_report_duration_stats():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 30.0, 5.0, 5.0, duration_rating=45.0)
    _add_trial(s, "B", "pink", 30.0, 5.0, 5.0, duration_rating=30.0)
    report = build_report([s])
    assert report.duration_stats["n"] == 2
    assert report.duration_stats["mean_real"] == 30.0
    assert report.duration_stats["mean_perceived"] == 37.5


def test_report_adverse_effects():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0, adverse_effects="dolor_leve,zumbido")
    _add_trial(s, "B", "pink", 60.0, 6.0, 6.0, adverse_effects="dolor_leve")
    report = build_report([s])
    assert report.adverse_effects["n_total"] == 3
    assert report.adverse_effects["by_type"]["dolor_leve"] == 2


def test_report_comparison_ab():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    _add_trial(s, "B", "pink", 60.0, 5.0, 5.0)
    report = build_report([s])
    assert "comfort" in report.comparison_ab
    assert report.comparison_ab["comfort"] == 3.0


def test_report_observations_collected():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0, observations="sonido agradable")
    report = build_report([s])
    assert "sonido agradable" in report.observations


def test_report_limitations_default():
    report = build_report([])
    assert len(report.limitations) > 0
    assert any("SNR" in lim for lim in report.limitations)


def test_report_to_dict_and_from_dict_roundtrip():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    report = build_report([s], title="Roundtrip")
    data = report.to_dict()
    restored = Report.from_dict(data)
    assert restored.title == report.title
    assert restored.n_sessions == report.n_sessions
    assert restored.period_start == report.period_start
    assert restored.comfort_evolution[0].comfort == report.comfort_evolution[0].comfort


def test_build_report_from_engine():
    engine = ResearchEngine()
    session = engine.start_session("p1", "p2", "silence", "Exp Engine")
    engine.record_trial(
        session.id, ControlType.A, "white", "c1", 60.0, 6.0, 3.0, comfort=8.0, observations="ok"
    )
    report = build_report_from_engine(engine)
    assert report.n_sessions == 1
    assert report.comparison_ab["comfort"] == 0.0  # sin trials B, diferencia 0
    assert "ok" in report.observations


def test_export_csv(tmp_path):
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    report = build_report([s])
    p = tmp_path / "r.csv"
    export_csv(report, str(p))
    assert p.exists()
    content = p.read_text(encoding="utf-8")
    assert "general" in content
    assert "num_sesiones" in content
    assert "p1" in content


def test_export_json(tmp_path):
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    report = build_report([s])
    p = tmp_path / "r.json"
    export_json(report, str(p))
    assert p.exists()
    content = p.read_text(encoding="utf-8")
    assert '"n_sessions"' in content
    assert '"period_start"' in content


def test_export_html(tmp_path):
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    report = build_report([s])
    p = tmp_path / "r.html"
    export_html(report, str(p))
    assert p.exists()
    content = p.read_text(encoding="utf-8")
    assert "Informe de Investigación A/B" in content
    assert "Valoraciones" in content
    assert "Comparación A vs B" in content
    assert "Limitaciones metodológicas" in content


def test_generate_pdf_requires_reportlab_or_creates_file(tmp_path):
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", None)
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0)
    report = build_report([s])
    p = tmp_path / "r.pdf"
    if importlib.util.find_spec("reportlab") is None:
        with pytest.raises(ImportError):
            generate_pdf(report, str(p))
    else:
        generate_pdf(report, str(p))
        assert p.exists()


def test_report_fields_all_present():
    s = ExperimentSession(
        id="s", started_at="2026-01-01T10:00:00Z", config=_config("p1", "p2", "silence")
    )
    _add_trial(s, "A", "white", 60.0, 7.0, 8.0, duration_rating=60.0)
    _add_trial(s, "B", "pink", 60.0, 6.0, 5.0, duration_rating=45.0)
    report = build_report([s])
    # T12.1 required content blocks
    assert report.period_start
    assert report.period_end
    assert report.n_sessions == 1
    assert "p1" in report.profiles_used
    assert "silence" in report.profiles_used
    assert report.comfort_evolution
    assert report.adverse_effects["n_total"] >= 0
    assert report.limitations


def test_export_report_supports_html_and_pdf(tmp_path):
    from src.ui.main_window import MainWindow

    engine = ResearchEngine()
    session = engine.start_session("p1", "p2", "silence", "Dispatch")
    engine.record_trial(
        session.id, ControlType.A, "white", "c1", 60.0, 7.0, 3.0, comfort=8.0, observations="ok"
    )
    engine.record_trial(
        session.id, ControlType.B, "pink", "c1", 60.0, 5.0, 3.0, comfort=5.0, observations="ok"
    )
    ctx = types.SimpleNamespace(research=engine)

    html_path = tmp_path / "r.html"
    MainWindow.export_report(ctx, str(html_path))
    content = html_path.read_text(encoding="utf-8")
    assert "Informe AcousticShield V3" in content
    assert "Comparación A vs B" in content

    pdf_path = tmp_path / "r.pdf"
    MainWindow.export_report(ctx, str(pdf_path))
    assert pdf_path.exists() and pdf_path.stat().st_size > 0

    csv_path = tmp_path / "r.csv"
    MainWindow.export_report(ctx, str(csv_path))
    assert "num_sesiones" in csv_path.read_text(encoding="utf-8")
