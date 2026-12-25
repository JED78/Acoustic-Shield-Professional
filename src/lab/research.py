"""Motor de investigación: laboratorio A/B, seguimiento residual y análisis estadístico (T7.1-T7.4)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC
from enum import Enum, auto
from typing import Any

from .ab_test import TrialRecord
from .followup import ALLOWED_MINUTES, FollowUpRecord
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
)


class ControlType(Enum):
    """Tipos de condición en un experimento A/B."""

    A = auto()
    B = auto()
    CONTROL = auto()


_TRIAL_KEY = {
    ControlType.A: "A",
    ControlType.B: "B",
    ControlType.CONTROL: "control",
}


def trial_key(trial_type: ControlType) -> str:
    """Clave textual de la condición ('A', 'B' o 'control')."""
    return _TRIAL_KEY[trial_type]


@dataclass
class ExperimentConfig:
    """Configuración de un experimento A/B."""

    id: str
    profile_a: str  # id del perfil acústico
    profile_b: str  # id del perfil acústico (distinto de profile_a)
    profile_control: str | None = None  # id del perfil "silencio" o None
    order: list[ControlType] = field(
        default_factory=lambda: [ControlType.A, ControlType.B, ControlType.CONTROL]
    )
    session_name: str = ""
    description: str = ""


@dataclass
class ExperimentSession:
    """Una sesión de experimento A/B en ejecución."""

    id: str
    config: ExperimentConfig
    trials: dict[ControlType, TrialRecord] = field(default_factory=dict)
    followups: dict[int, list[FollowUpRecord]] = field(
        default_factory=lambda: {m: [] for m in ALLOWED_MINUTES}
    )
    started_at: str = ""
    completed_at: str | None = None

    def add_trial(self, trial_type: ControlType, record: TrialRecord) -> None:
        self.trials[trial_key(trial_type)] = record

    def add_followup(self, minutes: int, record: FollowUpRecord) -> None:
        if minutes in self.followups:
            self.followups[minutes].append(record)

    def get_trial_record(self, trial_type: ControlType) -> TrialRecord | None:
        return self.trials.get(trial_key(trial_type))

    def get_followups(self, minutes: int) -> list[FollowUpRecord]:
        return self.followups.get(minutes, [])


class ResearchEngine:
    """Motor que gestiona sesiones A/B, registro de trials y followups, y generación de estadísticas."""

    def __init__(self) -> None:
        self.sessions: dict[str, ExperimentSession] = {}

    def start_session(
        self,
        profile_a: str,
        profile_b: str,
        profile_control: str | None = None,
        session_name: str = "",
    ) -> ExperimentSession:
        """Crea y registra una nueva sesión A/B."""
        session_id = uuid.uuid4().hex[:12]
        order = [ControlType.A, ControlType.B, ControlType.CONTROL]
        if profile_control is None:
            # quitar control si no hay perfil de silencio
            order = [ControlType.A, ControlType.B]

        config = ExperimentConfig(
            id=session_id,
            profile_a=profile_a,
            profile_b=profile_b,
            profile_control=profile_control,
            order=order,
            session_name=session_name,
        )
        session = ExperimentSession(
            id=session_id,
            config=config,
            started_at=self._now(),
        )
        self.sessions[session_id] = session
        return session

    def _now(self) -> str:
        from datetime import datetime

        return datetime.now(UTC).isoformat()

    def record_trial(
        self,
        session_id: str,
        trial_type: ControlType,
        sound_type: str,
        config: str,
        duration_s: float,
        annoyance_before: float,
        annoyance_after: float,
        **kwargs: Any,
    ) -> TrialRecord:
        """Registra un trial y lo guarda en la sesión."""
        session = self.sessions.get(session_id)
        if session is None:
            raise ValueError(f"Sesión {session_id} no existe")

        record = TrialRecord(
            timestamp=self._now(),
            trial=trial_key(trial_type),
            sound_type=sound_type,
            config=config,
            duration_s=duration_s,
            annoyance_before=annoyance_before,
            annoyance_after=annoyance_after,
            **{
                k: kwargs.get(k, 0.0)
                for k in (
                    "comfort",
                    "relaxation",
                    "concentration",
                    "sleep_quality",
                    "duration_rating",
                    "adverse_effects",
                    "observations",
                )
            },
        )
        session.add_trial(trial_type, record)
        return record

    def record_followup(
        self,
        session_id: str,
        minutes: int,
        trial_type: ControlType,
        timestamp: str,
        annoyance: float,
        comfort: float,
        relaxation: float,
        concentration: float,
        sleep_quality: float,
        duration_rating: float,
        adverse_effects: str = "",
        observations: str = "",
    ) -> FollowUpRecord:
        """Registra un seguimiento residual en X minutos."""
        if minutes not in ALLOWED_MINUTES:
            raise ValueError(f"minutos_after debe ser uno de {ALLOWED_MINUTES}")

        record = FollowUpRecord(
            trial=trial_key(trial_type),
            minutes_after=minutes,
            timestamp=timestamp,
            annoyance=annoyance,
            comfort=comfort,
            relaxation=relaxation,
            concentration=concentration,
            sleep_quality=sleep_quality,
            duration_rating=duration_rating,
            adverse_effects=adverse_effects,
            observations=observations,
        )
        session = self.sessions.get(session_id)
        if session:
            session.add_followup(minutes, record)
        else:
            raise ValueError(f"Sesión {session_id} no encontrada")
        return record

    def complete_session(self, session_id: str) -> None:
        """Marca la sesión como completada."""
        session = self.sessions.get(session_id)
        if session:
            session.completed_at = self._now()

    # --- estadísticas ---

    def get_stats_by_trial(self, session_id: str) -> dict[str, dict[str, RatingStats]]:
        """Estadísticas por escala agrupadas por trial."""
        session = self.sessions.get(session_id)
        if session is None:
            return {}
        return stats_by_trial(list(session.trials.values()))

    def get_preference_summary(self, session_id: str) -> PreferenceSummary:
        """Resumen de preferencias (mejor comfort)."""
        session = self.sessions.get(session_id)
        if session is None:
            return PreferenceSummary(0, 0, 0, "tie", 0.0)
        return preference_summary(list(session.trials.values()))

    def get_adverse_effects_summary(self, session_id: str) -> AdverseEffectsSummary:
        """Resumen de efectos adversos."""
        session = self.sessions.get(session_id)
        if session is None:
            return AdverseEffectsSummary(0, {}, [])
        return adverse_effects_summary(list(session.trials.values()))

    def get_duration_stats(self, session_id: str) -> DurationStats:
        """Estadísticas de duración para la sesión."""
        session = self.sessions.get(session_id)
        if session is None:
            return DurationStats(0, 0.0, 0.0, 0.0)
        return duration_stats(list(session.trials.values()))

    def compare_ab(self, session_id: str) -> dict[str, float]:
        """Diferencias de media A vs B por escala."""
        session = self.sessions.get(session_id)
        if session is None:
            return {}
        # separar trials A y B
        records_a = [r for r in session.trials.values() if r.trial == "A"]
        records_b = [r for r in session.trials.values() if r.trial == "B"]
        return compare_trials_a_vs_b(records_a, records_b)

    def get_followups(self, session_id: str, minutes: int) -> list[FollowUpRecord]:
        """Obtiene todos los followups para un intervalo."""
        session = self.sessions.get(session_id)
        if session is None:
            return []
        return session.get_followups(minutes)

    def export_session(self, session_id: str) -> dict[str, Any]:
        """Exporta la sesión completa (dict) para persistencia."""
        session = self.sessions.get(session_id)
        if session is None:
            return {}
        return {
            "session_id": session.id,
            "config": {
                "profile_a": session.config.profile_a,
                "profile_b": session.config.profile_b,
                "profile_control": session.config.profile_control,
                "order": [t.name for t in session.config.order],
            },
            "started_at": session.started_at,
            "completed_at": session.completed_at,
            "trials": {t: r.to_dict() for t, r in session.trials.items()},
            "followups": {
                str(m): [r.to_dict() for r in session.get_followups(m)] for m in ALLOWED_MINUTES
            },
        }
