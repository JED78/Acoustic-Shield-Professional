"""Generadores de ruido y sonidos ambientales.

Todos los generadores devuelven un array mono float64 normalizado en pico.
"""

from __future__ import annotations

import numpy as np

from ..logger import logger

DEFAULT_SAMPLE_RATE = 44100
PINK_SLOPE = -0.5  # amplitud ~ f^-0.5
BROWN_SLOPE = -2.0  # amplitud ~ f^-2
BLUE_SLOPE = 2.0  # amplitud ~ f^+2
GREY_SLOPE = -1.0  # aproximación de ruido gris

NOISE_LABELS = {
    "white": "Ruido blanco",
    "pink": "Ruido rosa",
    "brown": "Ruido marrón",
    "blue": "Ruido azul",
    "grey": "Ruido gris",
    "band": "Banda limitada",
    "ambient": "Ambiente relajante",
    "mix": "Mezcla personalizada",
    "mp3": "Perfil desde MP3",
    "tone": "Tono puro",
}

BAND_LIMITED_DEFAULTS = (800.0, 4000.0)


def _slope_for(mode: str) -> float:
    """Devuelve la pendiente espectral asociada a un modo de ruido."""
    slopes = {
        "white": 0.0,
        "blanco": 0.0,
        "pink": PINK_SLOPE,
        "rosa": PINK_SLOPE,
        "brown": BROWN_SLOPE,
        "marron": BROWN_SLOPE,
        "marrón": BROWN_SLOPE,
        "blue": BLUE_SLOPE,
        "azul": BLUE_SLOPE,
        "grey": GREY_SLOPE,
        "gris": GREY_SLOPE,
    }
    try:
        return slopes[str(mode).lower()]
    except KeyError as exc:
        raise ValueError(f"Modo no válido para mezcla: {mode!r}") from exc


def _colored_noise(
    rng: np.random.Generator, n: int, slope: float, sample_rate: float
) -> np.ndarray:
    """Ruido coloreado por pendiente espectral en el dominio de la FFT."""
    if n <= 0 or not np.isfinite(sample_rate) or sample_rate <= 0:
        raise ValueError("n debe ser positivo y sample_rate debe ser finito y positivo")
    white = rng.uniform(-1.0, 1.0, n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate)
    spec = spec * np.power(np.maximum(freqs, 1e-12), slope)
    spec[0] = 0.0
    return np.fft.irfft(spec, n=n)


def _band_limited(
    rng: np.random.Generator, n: int, f_low: float, f_high: float, sample_rate: float
) -> np.ndarray:
    if not all(np.isfinite(value) for value in (f_low, f_high, sample_rate)):
        raise ValueError("Los límites de banda y sample_rate deben ser finitos")
    if sample_rate <= 0 or f_low < 0 or f_high <= f_low or f_high > sample_rate / 2:
        raise ValueError("La banda debe cumplir 0 <= f_low < f_high <= Nyquist")
    white = rng.uniform(-1.0, 1.0, n)
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, d=1.0 / sample_rate)
    edge = 40.0
    m = np.clip((freqs - (f_low - edge)) / (2.0 * edge), 0.0, 1.0) * np.clip(
        ((f_high + edge) - freqs) / (2.0 * edge), 0.0, 1.0
    )
    spec = spec * m
    spec[0] = 0.0
    return np.fft.irfft(spec, n=n)


def _ambient(rng: np.random.Generator, n: int, sample_rate: float) -> np.ndarray:
    """Mezcla suave con modulación lenta para un carácter relajante."""
    base = _colored_noise(rng, n, -1.0, sample_rate)
    t = np.arange(n, dtype=np.float64) / sample_rate
    env = 0.6 + 0.4 * np.sin(2.0 * np.pi * 0.07 * t + rng.uniform(0, 2 * np.pi))
    return base * env


def generate_noise(
    mode: str,
    duration_s: float,
    sample_rate: float = DEFAULT_SAMPLE_RATE,
    level: float = 1.0,
    rng: np.random.Generator | None = None,
    band: tuple[float, float] = BAND_LIMITED_DEFAULTS,
    mix_levels: dict[str, float] | None = None,
    mp3_path: str | None = None,
    eq_freqs: tuple[float, ...] = (
        31.0,
        62.0,
        125.0,
        250.0,
        500.0,
        1000.0,
        2000.0,
        4000.0,
        8000.0,
        16000.0,
    ),
    freq: float | None = None,
    waveform: str = "sine",
) -> np.ndarray:
    """Genera un buffer mono de ruido según el modo indicado.

    ``level`` multiplica la señal normalizada en pico (0..~1). El resultado
    se mantiene acotado para evitar saturación brusca.

    Para el modo "mp3", se carga el archivo indicado en ``mp3_path``,
    se extrae su perfil espectral y se mapea a bandas de EQ que se aplican
    sobre ruido marrón (recaído suave) para imitar el carácter del archivo.

    Para el modo "tone", se genera un tono seno/cuadrada/sierra en la
    frecuencia ``freq`` (440 Hz por defecto) con la forma de onda ``waveform``.
    """
    if duration_s <= 0:
        raise ValueError(f"duration_s debe ser > 0, recibido: {duration_s}")
    if not np.isfinite(duration_s) or not np.isfinite(sample_rate) or sample_rate <= 0:
        raise ValueError("duration_s y sample_rate deben ser finitos; sample_rate > 0")
    n = max(1, int(round(duration_s * sample_rate)))
    if rng is None:
        rng = np.random.default_rng()
    key = str(mode).lower()

    try:
        if key in ("white", "blanco"):
            x = _colored_noise(rng, n, 0.0, sample_rate)
        elif key in ("pink", "rosa"):
            x = _colored_noise(rng, n, PINK_SLOPE, sample_rate)
        elif key in ("brown", "marron", "marrón"):
            x = _colored_noise(rng, n, BROWN_SLOPE, sample_rate)
        elif key in ("blue", "azul"):
            x = _colored_noise(rng, n, BLUE_SLOPE, sample_rate)
        elif key in ("grey", "gris"):
            x = _colored_noise(rng, n, GREY_SLOPE, sample_rate)
        elif key in ("band", "banda", "bandlimited", "band_limited"):
            x = _band_limited(rng, n, band[0], band[1], sample_rate)
        elif key in ("ambient", "ambiental", "relajante"):
            x = _ambient(rng, n, sample_rate)
        elif key in ("mix", "mixta", "mezcla"):
            levels = mix_levels or {"white": 0.3, "pink": 0.4, "brown": 0.3}
            total = np.zeros(n, dtype=np.float64)
            total_weight = 0.0
            for sub, weight in levels.items():
                weight = float(weight)
                if not np.isfinite(weight):
                    raise ValueError(f"Peso no finito para la mezcla: {sub!r}")
                if weight <= 0:
                    continue
                total += weight * _colored_noise(rng, n, _slope_for(sub), sample_rate)
                total_weight += weight
            x = total / max(total_weight, 1e-9)
        elif key in ("tone", "tono"):
            f = 440.0 if freq is None else float(freq)
            x = generate_tone(f, duration_s, sample_rate=sample_rate, level=1.0, waveform=waveform)
        elif key in ("mp3", "archivo", "perfil"):
            if mp3_path is None:
                raise ValueError("Modo 'mp3' requiere un archivo MP3 válido en mp3_path.")
            x = generate_noise_from_mp3_profile(
                mp3_path,
                duration_s=duration_s,
                sample_rate=sample_rate,
                level=level,
                eq_freqs=eq_freqs,
            )
        else:
            raise ValueError(f"Modo de ruido desconocido: {mode!r}")
    except Exception:
        logger.exception("Error generating noise for mode=%s", mode)
        raise

    x = np.asarray(x, dtype=np.float64)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak > 0:
        x = x / peak
    level = float(level)
    if not np.isfinite(level):
        raise ValueError("level debe ser finito")
    level = float(np.clip(level, 0.0, 1.5))
    if not np.all(np.isfinite(x)):
        raise ValueError("La señal generada contiene NaN o infinitos")
    return np.clip(x * level, -1.5, 1.5)


def generate_tone(
    freq: float,
    duration_s: float,
    sample_rate: float = DEFAULT_SAMPLE_RATE,
    level: float = 1.0,
    waveform: str = "sine",
) -> np.ndarray:
    """Genera un tono puro (seno, cuadrada o sierra) normalizado al nivel dado.

    Devuelve un array mono float64 con pico acotado a +/-1.5.
    """
    if duration_s <= 0:
        raise ValueError(f"duration_s debe ser > 0, recibido: {duration_s}")
    if not np.isfinite(freq) or not np.isfinite(duration_s) or not np.isfinite(sample_rate):
        raise ValueError("freq, duration_s y sample_rate deben ser finitos")
    if sample_rate <= 0:
        raise ValueError("sample_rate debe ser > 0")
    if float(freq) <= 0:
        raise ValueError(f"freq debe ser > 0, recibido: {freq}")
    n = max(1, int(round(duration_s * sample_rate)))
    t = np.arange(n, dtype=np.float64) / sample_rate
    phase = 2.0 * np.pi * float(freq) * t
    key = str(waveform).lower()
    if key in ("sine", "seno"):
        x = np.sin(phase)
    elif key in ("square", "cuadrada"):
        x = np.sign(np.sin(phase))
    elif key in ("saw", "sawtooth", "sierra"):
        x = 2.0 * (t * float(freq) - np.floor(t * float(freq) + 0.5))
    else:
        raise ValueError(f"Forma de onda desconocida: {waveform!r}")
    x = np.asarray(x, dtype=np.float64)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak > 0:
        x = x / peak
    level = float(level)
    if not np.isfinite(level):
        raise ValueError("level debe ser finito")
    level = float(np.clip(level, 0.0, 1.5))
    return np.clip(x * level, -1.5, 1.5)


def generate_noise_from_mp3_profile(
    mp3_path: str,
    duration_s: float,
    sample_rate: float = DEFAULT_SAMPLE_RATE,
    level: float = 1.0,
    eq_freqs: tuple[float, ...] = (
        31.0,
        62.0,
        125.0,
        250.0,
        500.0,
        1000.0,
        2000.0,
        4000.0,
        8000.0,
        16000.0,
    ),
) -> np.ndarray:
    """Genera ruido cuyo carácter espectral imita el archivo MP3 indicado.

    Procedimiento:
      1. Carga el MP3 como mono float32.
      2. Extrae su perfil espectral (centroid, rolloff, bandwidth, RMS).
      3. Mapea la energía por bandas de frecuencias EQ a ganancias en dB.
      4. Genera ruido marrón base (suave y agradable).
      5. Aplica EQ con las ganancias derivadas.
      6. Aplica limitador de pico y normaliza.

    Returns
    -------
    np.ndarray, shape=(n_samples,), dtype=float64
    """
    from . import mp3_loader, processors

    n = max(1, int(round(duration_s * sample_rate)))
    rng = np.random.default_rng()

    # Generar ruido marrón como base (carácter relajante)
    base = _colored_noise(rng, n, BROWN_SLOPE, sample_rate)

    # Extraer perfil espectral del MP3
    profile = mp3_loader.spectral_profile(mp3_path, sample_rate=int(sample_rate))

    # Derivar bandas de EQ desde el perfil espectral
    eq_bands = _spectral_profile_to_eq_bands(profile, eq_freqs)

    # Aplicar EQ al ruido base
    x = processors.apply_eq(base, eq_bands, sample_rate)

    # Aplicar limitador y normalizar
    x, _ = processors.limit_peak(x, threshold=0.95, lookahead_s=0.005, sample_rate=sample_rate)

    # Ajustar nivel (aplicado fuera por generate_noise, pero aquí nivel seguro)
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    if peak > 0:
        x = x / peak
    level = float(np.clip(level, 0.0, 1.5))
    return np.clip(x * level, -1.5, 1.5)


def _spectral_profile_to_eq_bands(
    profile: dict,
    eq_freqs: tuple[float, ...],
) -> list[tuple[float, float]]:
    """Mapea un perfil espectral a bandas de EQ (frecuencia, dB).

    Para cada frecuencia de banda EQ, se busca la energía promedio en una
    ventana +-25% alrededor de esa frecuencia y se normaliza a dB relativos
    al centroide espectral. El rango de ganancia está acotado a [-12, +12] dB.
    """
    centroid_vals = profile.get("centroid", np.array([1000.0]))
    rolloff_vals = profile.get("rolloff", np.array([4000.0]))
    bandwidth_vals = profile.get("bandwidth", np.array([500.0]))

    centroid = float(np.median(centroid_vals)) if len(centroid_vals) else 1000.0
    rolloff = float(np.median(rolloff_vals)) if len(rolloff_vals) else 4000.0
    bandwidth = float(np.median(bandwidth_vals)) if len(bandwidth_vals) else 500.0

    # Normalizar por el centroide (dB relativos)
    bands: list[tuple[float, float]] = []
    for f0 in eq_freqs:
        # Calcular dB relativo: cuán lejos está esta frecuencia del centroide
        # Usar una función de campana suave centrada en el centroide
        if centroid > 0:
            ratio = f0 / centroid
            # Ganancia: +dB cerca del centroide, -dB lejos
            gain_db = 12.0 * np.exp(-0.5 * (np.log(ratio) ** 2)) - 6.0
            # Considerar rolloff: frecuencias por encima del rolloff se atenúan
            if f0 > rolloff:
                gain_db -= 6.0 * min(1.0, (f0 - rolloff) / max(rolloff, 1.0))
        else:
            gain_db = 0.0

        # Ajuste por ancho de banda: si el audio es muy ancho, más ganancia en altas
        if bandwidth > 2000.0 and f0 > 4000.0:
            gain_db += 3.0

        gain_db = float(np.clip(gain_db, -12.0, 12.0))
        bands.append((float(f0), gain_db))

    return bands
