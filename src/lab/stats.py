"""Estadísticas descriptivas para resultados de laboratorio (T7.4)."""

from __future__ import annotations

from statistics import mean, variance
from typing import Any, NamedTuple

RATING_FIELDS = [
    "annoyance_before",
    "annoyance_after",
    "comfort",
    "relaxation",
    "concentration",
    "sleep_quality",
    "duration_rating",
]


class RatingStats(NamedTuple):
    """Estadísticas resumidas de una escala para un conjunto de records."""

    n: int
    mean: float
    variance: float | None = None
    min: float = 0.0
    max: float = 10.0


class PreferenceSummary(NamedTuple):
    """Preferencias mayoritarias entre trials A, B y control (por comfort)."""

    n_a: int
    n_b: int
    n_control: int
    preferred: str  # "A", "B", "control" o "tie"
    margin: float  # comfort medio de la preferida menos la mejor alternativa


class AdverseEffectsSummary(NamedTuple):
    """Resumen de efectos adversos reportados."""

    n_total: int
    by_type: dict[str, int]
    most_common: list[str]


class DurationStats(NamedTuple):
    """Estadísticas de duración (real vs percibida)."""

    n: int
    mean_real: float
    mean_perceived: float
    mean_ratio: float


def stats_for_field(records: list[Any], field: str) -> RatingStats:
    """n, media, varianza, min y max de una escala dada."""
    values = [float(getattr(r, field)) for r in records if getattr(r, field) is not None]
    if not values:
        return RatingStats(n=0, mean=0.0, variance=None)
    return RatingStats(
        n=len(values),
        mean=mean(values),
        variance=variance(values) if len(values) > 1 else None,
        min=min(values),
        max=max(values),
    )


def stats_by_trial(records: list[Any]) -> dict[str, dict[str, RatingStats]]:
    """Estadísticas de cada escala agrupadas por trial (una sola pasada)."""
    by_trial: dict[str, dict[str, list[float]]] = {}
    for r in records:
        trial_vals = by_trial.setdefault(r.trial, {f: [] for f in RATING_FIELDS})
        for f in RATING_FIELDS:
            v = getattr(r, f, None)
            if v is not None:
                trial_vals[f].append(float(v))
    return {
        trial: {f: stats_for_field_from_vals(vals, f) for f, vals in fields.items()}
        for trial, fields in by_trial.items()
    }


def stats_for_field_from_vals(vals: list[float], field: str) -> RatingStats:
    if not vals:
        return RatingStats(n=0, mean=0.0, variance=None)
    return RatingStats(
        n=len(vals),
        mean=mean(vals),
        variance=variance(vals) if len(vals) > 1 else None,
        min=min(vals),
        max=max(vals),
    )


def preference_summary(records: list[Any]) -> PreferenceSummary:
    """Elige el trial con mejor comfort medio; ignora 'control' si es inferior."""
    n_a = sum(1 for r in records if r.trial == "A")
    n_b = sum(1 for r in records if r.trial == "B")
    n_control = sum(1 for r in records if r.trial == "control")

    means: dict[str, float] = {}
    for trial in ("A", "B", "control"):
        subset = [r for r in records if r.trial == trial]
        if not subset:
            continue
        means[trial] = mean([float(r.comfort) for r in subset])

    if not means:
        return PreferenceSummary(0, 0, 0, "tie", 0.0)

    best = max(means.items(), key=lambda kv: kv[1])
    others = [(t, m) for t, m in means.items() if t != best[0]]
    if others and best[1] - max(m for _, m in others) <= 1e-9:
        return PreferenceSummary(n_a=n_a, n_b=n_b, n_control=n_control, preferred="tie", margin=0.0)
    margin = best[1] - max(m for _, m in others)
    preferred = best[0]
    return PreferenceSummary(
        n_a=n_a, n_b=n_b, n_control=n_control, preferred=preferred, margin=margin
    )


def parse_adverse_effects(text: str) -> list[str]:
    """Separa los efectos adversos por comas."""
    if not text:
        return []
    return [e.strip() for e in text.split(",") if e.strip()]


def adverse_effects_summary(records: list[Any]) -> AdverseEffectsSummary:
    """Recuento de efectos adversos en todos los registros."""
    by_type: dict[str, int] = {}
    for r in records:
        for effect in parse_adverse_effects(getattr(r, "adverse_effects", "") or ""):
            by_type[effect] = by_type.get(effect, 0) + 1
    total = sum(by_type.values())
    most_common = sorted(by_type.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    return AdverseEffectsSummary(
        n_total=total, by_type=by_type, most_common=[e for e, _ in most_common]
    )


def duration_stats(records: list[Any]) -> DurationStats:
    """Estadísticas de duración: media real, media percibida y ratio medio."""
    reals = [float(r.duration_s) for r in records if getattr(r, "duration_s", 0.0) > 0]
    perceived = [
        float(r.duration_rating) for r in records if getattr(r, "duration_rating", 0.0) > 0
    ]
    paired = [
        float(r.duration_rating) / float(r.duration_s)
        for r in records
        if getattr(r, "duration_s", 0.0) > 0 and getattr(r, "duration_rating", 0.0) > 0
    ]
    return DurationStats(
        n=len(records),
        mean_real=mean(reals) if reals else 0.0,
        mean_perceived=mean(perceived) if perceived else 0.0,
        mean_ratio=mean(paired) if paired else 0.0,
    )


def compare_trials_a_vs_b(
    records_a: list[Any],
    records_b: list[Any],
) -> dict[str, float]:
    """Diferencias de media (A - B) por cada escala de valoración."""
    diffs: dict[str, float] = {}
    for f in RATING_FIELDS:
        vals_a = [float(getattr(r, f)) for r in records_a if getattr(r, f) is not None]
        vals_b = [float(getattr(r, f)) for r in records_b if getattr(r, f) is not None]
        if vals_a and vals_b:
            diffs[f] = mean(vals_a) - mean(vals_b)
        else:
            diffs[f] = 0.0
    return diffs
