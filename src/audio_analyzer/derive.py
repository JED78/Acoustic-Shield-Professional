"""Generación de perfiles acústicos derivados a partir de un análisis."""

from __future__ import annotations

import numpy as np

from .features import AnalysisResult

try:
    from ..acoustic_mixer.sources import SOURCE_IDS
except Exception:
    from src.acoustic_mixer.sources import SOURCE_IDS

try:
    from src.profiles.model import Profile
except Exception:
    from ..profiles.model import Profile


DEFAULT_MIN_DURATION = 30.0
DEFAULT_MAX_DURATION = 300.0
CONSERVATIVE_LOWPASS_HZ = 8000.0


_BAND_TO_COLOR: dict[str, list[str]] = {
    "sub_bass": ["brown", "white"],
    "bass": ["brown", "pink", "white"],
    "low_mid": ["pink", "grey", "brown"],
    "mid": ["pink", "grey", "white"],
    "high_mid": ["grey", "pink", "band"],
    "presence": ["blue", "grey", "band"],
    "brilliance": ["blue", "grey"],
}


def _conservative_lowpass_freq(analysis: AnalysisResult) -> float:
    """Frecuencia de corte conservadora: evita contenido agudo excesivo."""
    rolloff = analysis.spectral_rolloff_mean
    cutoff = min(CONSERVATIVE_LOWPASS_HZ, max(500.0, rolloff * 0.9))
    return float(round(cutoff, 1))


def _map_bands_to_sources(band_pct: dict[str, float]) -> dict[str, float]:
    """Mapea energía de bandas a fuentes de ruido con ponderación suave."""
    weights: dict[str, float] = {}
    for band, color_list in _BAND_TO_COLOR.items():
        if band not in band_pct:
            continue
        energy = band_pct[band]
        for color in color_list:
            if color not in SOURCE_IDS:
                continue
            weights[color] = weights.get(color, 0.0) + energy / max(len(color_list), 1)
    if not weights:
        weights = {"pink": 0.4, "brown": 0.4, "grey": 0.2}
    return weights


def _top_sources(weights: dict[str, float], max_sources: int = 3) -> dict[str, float]:
    """Selecciona las N fuentes con más peso, normalizadas a suma exactamente 1.0."""
    sorted_items = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
    top = dict(sorted_items[:max_sources])
    total = sum(top.values())
    if total <= 0:
        n = max(len(top), 1)
        return {k: round(1.0 / n, 6) for k in list(top)[:n]}
    # Normaliza para que la suma sea exactamente 1.0 (redondeo a 6 decimales)
    normalized = {k: round(v / total, 6) for k, v in top.items()}
    # Ajusta el último valor para compensar errores de redondeo
    items = list(normalized.items())
    acc = sum(v for _, v in items[:-1])
    items[-1] = (items[-1][0], round(1.0 - acc, 6))
    return dict(items)


def derive_profile(
    analysis: AnalysisResult,
    name: str | None = None,
    source_file: str | None = None,
    duration_s: float | None = None,
) -> Profile:
    """Genera un `Profile` derivado de un análisis de audio.

    Estrategia conservadora:
    - Selecciona hasta 3 fuentes de ruido según la distribución de energía por bandas.
    - Las proporciones se normalizan a suma 1.0.
    - DSP incluye filtro bajo pasa conservador (8 kHz o 90% del rolloff).
    - EQ plano (sin ganancia sobre 0 dB).

    Parameters
    ----------
    analysis: AnalysisResult
        Análisis de la señal fuente.
    name: str | None
        Nombre del perfil derivado.
    source_file: str | None
        Ruta del archivo de origen (para descripción).
    duration_s: float | None
        Duración del perfil. Si None, se usa min(duración fuente, 5 min), con
        piso de 30 s y techo de 5 min.

    Returns
    -------
    Profile
        Perfil válido según `validate_profile`.
    """
    weights = _map_bands_to_sources(analysis.band_energy_percent)
    proportions = _top_sources(weights)

    if duration_s is None:
        duration_s = float(np.clip(analysis.duration, DEFAULT_MIN_DURATION, DEFAULT_MAX_DURATION))

    description_parts = ["Perfil derivado de análisis espectral"]
    if source_file:
        description_parts.append(f"origen: {source_file}")
    description_parts.append(f"corte bajo pasa: {_conservative_lowpass_freq(analysis):.0f} Hz")
    description = ". ".join(description_parts) + "."

    if name is None:
        band_a = _dominant_band_name(analysis.band_energy_percent)
        name = f"Derivado: {band_a}".replace("_", " ").title()

    dsp = {
        "filter_type": "butterworth_lowpass",
        "cutoff_hz": _conservative_lowpass_freq(analysis),
        "order": 2,
    }
    eq = {str(k): 0.0 for k in range(31, 16001, 31) if k <= 16000}

    profile = Profile(
        id="",
        name=name,
        description=description,
        sources=sorted(proportions.keys()),
        proportions=proportions,
        dsp=dsp,
        eq=eq,
        duration_s=duration_s,
        version="1",
        category="derivado",
        tags=["derivado", "auto_generado", "filtro_conservador"],
        favorites=False,
    )
    return profile


def derive_profile_from_file(
    path: str,
    name: str | None = None,
    target_sr: int = 44100,
    n_fft: int = 2048,
    hop_length: int = 512,
    duration_s: float | None = None,
) -> Profile:
    """Analiza un archivo y devuelve el perfil acústico derivado."""
    from .features import analyze_file

    analysis = analyze_file(path, target_sr=target_sr, n_fft=n_fft, hop_length=hop_length)
    return derive_profile(
        analysis,
        name=name,
        source_file=path,
        duration_s=duration_s,
    )


def _dominant_band_name(band_pct: dict[str, float]) -> str:
    if not band_pct:
        return "medio"
    return max(band_pct, key=lambda k: band_pct[k]).replace("_", " ")


def validate_derived_profile(profile: Profile, known_source_ids=None) -> list[str]:
    """Valida que un perfil derivado cumple con las reglas de seguridad."""
    if known_source_ids is None:
        known_source_ids = SOURCE_IDS
    problems: list[str] = []
    if not profile.name:
        problems.append("nombre vacío")
    if not profile.sources:
        problems.append("sin fuentes definidas")
    if set(profile.sources) - set(known_source_ids):
        problems.append("fuentes desconocidas")
    if profile.proportions:
        total = sum(profile.proportions.values())
        if abs(total - 1.0) > 1e-6:
            problems.append(f"proporciones suman {total:.6f}, deben sumar 1.0")
    cutoff = profile.dsp.get("cutoff_hz") if profile.dsp else None
    if cutoff is not None and cutoff > 16000:
        problems.append("corte de filtro superior a 16 kHz (no conservador)")
    return problems
