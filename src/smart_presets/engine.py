"""Motor de recomendaciones Smart Presets (T8.1-T8.2)."""

from __future__ import annotations

import time
from typing import Any

from ..profiles.manager import ProfileManager
from ..profiles.model import Profile, validate_profile
from ..safety_engine.safety import SafetyConfig
from .models import PreferenceProfile, PresetRecommendation
from .reasons import build_notes, generate_reason

try:
    from ..acoustic_mixer.sources import SOURCE_IDS
except ImportError:
    from src.acoustic_mixer.sources import SOURCE_IDS


class SmartPresetEngine:
    """Recomienda perfiles según preferencias, historial y restricciones de Safety."""

    def __init__(
        self,
        recommend: ProfileManager,
        safety_config: SafetyConfig | None = None,
        preference: PreferenceProfile | None = None,
    ) -> None:
        self._manager = recommend
        self._safety_cfg = safety_config or SafetyConfig()
        self._pref = None
        if preference is not None:
            self.set_preference_profile(preference)

    # -- preferencias y datos del usuario ----------------------------
    def set_preference(self, source: str, weight: float) -> None:
        self._ensure_pref()
        self._pref.user_preferences[source] = float(weight)

    def set_preference_profile(self, preference: PreferenceProfile) -> None:
        self._pref = preference

    def set_preference_data(
        self,
        user_preferences: dict[str, float] | None = None,
        ratings: dict[str, float] | None = None,
        history: list[str] | None = None,
        durations: dict[str, float] | None = None,
    ) -> None:
        pref = self._get_pref()
        if user_preferences is not None:
            pref.user_preferences.update({str(k): float(v) for k, v in user_preferences.items()})
        if ratings is not None:
            pref.ratings.update({str(k): float(v) for k, v in ratings.items()})
        if history is not None:
            for h in history:
                if h not in pref.history:
                    pref.history.append(str(h))
        if durations is not None:
            for k, v in durations.items():
                pref.durations[str(k)] = float(v)

    # -- registro de uso y valoraciones --------------------------------
    def record_rating(self, profile_id: str, score: float) -> None:
        self._ensure_pref()
        self._pref.ratings[profile_id] = float(score)

    def record_use(self, profile_id: str, duration_s: float) -> None:
        self._ensure_pref()
        self._pref.history.append(profile_id)
        self._pref.durations[profile_id] = float(duration_s)
        self._pref.last_used[profile_id] = time.monotonic()

    # -- utilidades -----------------------------------------------------
    @property
    def preference(self) -> PreferenceProfile | None:
        if getattr(self, "_pref", None) is not None:
            return self._pref
        return None

    def _ensure_pref(self) -> None:
        if self._pref is None:
            self._pref = PreferenceProfile()

    def _get_pref(self) -> PreferenceProfile:
        self._ensure_pref()
        assert self._pref is not None
        return self._pref

    # -- restricciones de Safety ---------------------------------------
    def max_duration_s(self) -> float | None:
        lim = self._safety_cfg.session_limit_s
        return lim if lim > 0 else None

    def is_safe(self, profile: Profile) -> bool:
        """Comprueba restricciones de Safety Engine para un perfil."""
        if validate_profile(profile, SOURCE_IDS):
            return False
        max_dur = self.max_duration_s()
        if max_dur is not None and profile.duration_s > max_dur:
            return False
        if self._pref is not None and profile.id in self._pref.ratings:
            rating = self._pref.ratings[profile.id]
            if not (0.0 <= rating <= 10.0):
                return False
        return True

    # -- recomendación --------------------------------------------------
    def _score(self, profile: Profile) -> float:
        pref = self._get_pref()
        score = 0.5
        rating = pref.ratings.get(profile.id)
        if rating is not None:
            score += (rating / 10.0) * 0.5
        if profile.id in pref.history:
            score += 0.1
        for src in profile.sources:
            w = pref.user_preferences.get(src, 0.0)
            if w > 0.5:
                score += 0.2
        return score

    def recommend(
        self,
        n: int | None = None,
        max_duration_s: float | None = None,
        only_applicable: bool = True,
    ) -> list[PresetRecommendation]:
        """Devuelve las mejores recomendaciones (top n por puntuación)."""
        candidates: list[tuple] = []
        for profile in self._manager.all():
            problems = validate_profile(profile, SOURCE_IDS)
            if problems:
                if only_applicable:
                    continue
                candidates.append((profile, problems, 0.0))
                continue
            if max_duration_s is not None and profile.duration_s > max_duration_s:
                if only_applicable:
                    continue
                candidates.append((profile, ["duración excede max_duration_s"], 0.0))
                continue
            if not self.is_safe(profile):
                if only_applicable:
                    continue
                candidates.append((profile, ["violación de restricciones de Safety"], 0.0))
                continue
            score = self._score(profile)
            candidates.append((profile, [], score))

        # Ordenar por score descendente; perfiles inválidos van al final.
        def key(item: tuple) -> tuple:
            profile, problems, *rest = item
            if problems:
                return (1, 0.0)
            score = rest[0] if rest else 0.0
            return (0, -score)

        candidates.sort(key=key)
        result: list[PresetRecommendation] = []
        for profile, problems, score in candidates:
            if n is not None and len(result) >= n:
                break
            if problems and only_applicable:
                break
            applicable = not problems
            reason = generate_reason(profile, self.preference, score if applicable else 0.0)
            rec = PresetRecommendation(
                profile_id=profile.id,
                profile_name=profile.name,
                score=float(score if applicable else 0.0),
                reason=reason,
                applicable=applicable,
                safety_notes=build_notes(profile, problems),
            )
            result.append(rec)
        return result

    # -- persistencia de preferencias ----------------------------------
    def get_preference_dict(self) -> dict[str, Any]:
        pref = self._get_pref()
        return pref.to_dict()

    def load_preference_dict(self, data: dict[str, Any]) -> None:
        pref = PreferenceProfile.from_dict(data)
        self.set_preference_profile(pref)

    # -- explicación de una recomendación -------------------------------
    def explain(self, rec: PresetRecommendation) -> str:
        profile = self._manager.get(rec.profile_id)
        if profile is None:
            return rec.reason
        return generate_reason(profile, self.preference, rec.score)
