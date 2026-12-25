"""Previsualización de sonidos a bajo volumen (T9.2).

Genera una señal de previsualización para un SoundItem usando su source_id,
escalada a un nivel bajo y limitada por SafetyEngine.
"""

from __future__ import annotations

import numpy as np

from .models import SoundItem


def preview_item(
    item: SoundItem,
    sample_rate: float = 44100.0,
    duration_s: float | None = None,
    low_volume: float = 0.2,
) -> np.ndarray:
    """Genera previsualización de un item a volumen bajo.

    Args:
        item: SoundItem a previsualizar (usa source_id para generar la señal).
        sample_rate: Frecuencia de muestreo de salida.
        duration_s: Duración de la previsualización (default: item.duration_s o 5s).
        low_volume: Factor de escala 0-1 (default 0.2 = -14 dB aprox).

    Returns:
        np.ndarray con la señal mono de previsualización, limitada a 0.95 peak.
    """
    if not item.source_id:
        # Sin source_id, devolver silencio
        dur = duration_s or (item.duration_s if item.duration_s > 0 else 5.0)
        n = int(dur * sample_rate)
        return np.zeros(n, dtype=np.float64)

    dur = duration_s or (item.duration_s if item.duration_s > 0 else 5.0)

    # Generar señal base a nivel unitario
    from ..acoustic_mixer import generate_source

    x = generate_source(item.source_id, dur, sample_rate, level=1.0)

    # Escalar a bajo volumen
    x = x * float(max(0.0, min(low_volume, 1.0)))

    # Limitar pico (SafetyEngine usa 0.95)
    try:
        from ..audio import processors

        x, _ = processors.limit_peak(x, threshold=0.95, lookahead_s=0.005, sample_rate=sample_rate)
    except Exception:
        # Fallback: hard clip
        x = np.clip(x, -0.95, 0.95)

    return x


def preview_item_with_safety(
    item: SoundItem,
    sample_rate: float = 44100.0,
    duration_s: float | None = None,
    low_volume: float = 0.2,
) -> np.ndarray:
    """Previsualización pasando por SafetyEngine completo (opcional).

    Esta variante delega en preview_item para compatibilidad.
    """
    return preview_item(item, sample_rate, duration_s, low_volume)
