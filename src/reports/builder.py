"""Constructor de informes a partir de sesiones de laboratorio (T12.1)."""

from __future__ import annotations

from typing import Any

from src.lab.research import ExperimentSession
from src.lab.stats import (
    RATING_FIELDS,
    DurationStats,
    RatingStats,
    adverse_effects_summary,
    compare_trials_a_vs_b,
    duration_stats,
    stats_for_field,
)

from .models import ComfortPoint, Report

DEFAULT_LIMITATIONS = [
    "No se aplicó filtrado de señal (SNR) ni calibración de dispositivos; los valores son reportes subjetivos en escala 0-10.",
    "Los seguimientos residuales son opcionales (intervalos 5/15/30/60 min).",
    "Los perfiles comparados son sintéticos generados por pruebas automatizadas; no sustituyen ensayos clínicos con audiólogo.",
    "No se midieron efectos de fase ni decorrelación entre canales de audio.",
]


def _rs_to_dict(st: RatingStats) -> dict[str, Any]:
    return {"n": st.n, "mean": st.mean, "variance": st.variance, "min": st.min, "max": st.max}


def _ds_to_dict(st: DurationStats) -> dict[str, Any]:
    return {
        "n": st.n,
        "mean_real": st.mean_real,
        "mean_perceived": st.mean_perceived,
        "mean_ratio": st.mean_ratio,
    }


def _group_by_trial(records: list[Any]) -> dict[str, list[Any]]:
    grouped: dict[str, list[Any]] = {}
    for r in records:
        grouped.setdefault(r.trial, []).append(r)
    return grouped


def build_report(
    sessions: list[ExperimentSession],
    title: str = "Informe de Investigación A/B",
) -> Report:
    """Construye un informe consolidado a partir de sesiones A/B."""
    if not sessions:
        return Report(title=title, limitations=list(DEFAULT_LIMITATIONS))

    starts = [s.started_at for s in sessions if s.started_at]
    ends = [s.completed_at or s.started_at for s in sessions if s.completed_at or s.started_at]
    period_start = min(starts) if starts else ""
    period_end = max(ends) if ends else ""

    profiles: list[str] = []
    seen = set()
    for s in sessions:
        for p in (s.config.profile_a, s.config.profile_b, s.config.profile_control):
            if p and p not in seen:
                seen.add(p)
                profiles.append(p)

    records = [r for s in sessions for r in s.trials.values()]

    rating_stats = {f: _rs_to_dict(stats_for_field(records, f)) for f in RATING_FIELDS}
    trial_stats = {
        t: {f: _rs_to_dict(stats_for_field(subset, f)) for f in RATING_FIELDS}
        for t, subset in _group_by_trial(records).items()
    }

    points: list[ComfortPoint] = []
    for r in records:
        points.append(ComfortPoint(r.timestamp, r.trial, float(r.comfort)))
    for s in sessions:
        for _mins, fu_list in (s.followups or {}).items():
            for fu in fu_list:
                points.append(ComfortPoint(fu.timestamp, fu.trial, float(fu.comfort)))
    points.sort(key=lambda p: p.timestamp)

    ae = adverse_effects_summary(records)
    adverse_effects = {
        "n_total": ae.n_total,
        "by_type": dict(ae.by_type),
        "most_common": list(ae.most_common),
    }

    records_a = [r for r in records if r.trial == "A"]
    records_b = [r for r in records if r.trial == "B"]
    comparison_ab = compare_trials_a_vs_b(records_a, records_b)

    observations: list[str] = []
    for r in records:
        if r.observations.strip():
            observations.append(r.observations.strip())
    for s in sessions:
        for _mins, fu_list in (s.followups or {}).items():
            for fu in fu_list:
                if fu.observations.strip():
                    observations.append(fu.observations.strip())

    return Report(
        title=title,
        period_start=period_start,
        period_end=period_end,
        n_sessions=len(sessions),
        profiles_used=profiles,
        rating_stats=rating_stats,
        trial_stats=trial_stats,
        comfort_evolution=points,
        duration_stats=_ds_to_dict(duration_stats(records)),
        adverse_effects=adverse_effects,
        comparison_ab=comparison_ab,
        observations=observations,
        limitations=list(DEFAULT_LIMITATIONS),
    )


def build_report_from_engine(engine: Any, title: str = "Informe de Investigación A/B") -> Report:
    """Construye un informe a partir de todas las sesiones de un ResearchEngine."""
    return build_report(list(engine.sessions.values()), title=title)
