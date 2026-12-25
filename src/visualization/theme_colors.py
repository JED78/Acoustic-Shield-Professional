"""Paleta V3 compartida por renderers GL y fallback (DEC-05)."""

from __future__ import annotations

from PySide6.QtGui import QColor

BACKGROUND = "#080B12"
SURFACE = "#101722"
PANEL = "#151D2B"
CYAN = "#00D9FF"
BLUE = "#38BDF8"
VIOLET = "#8B5CF6"
TEXT = "#E2E8F0"
TEXT_DIM = "#94A3B8"
ERROR = "#F87171"
SUCCESS = "#34D399"
DB_FLOOR = -120.0
DB_CEIL = 0.0


def qcolor(hex_str: str) -> QColor:
    return QColor(hex_str)


def db_to_unit(db: float) -> float:
    """dBFS → 0..1 lineal sobre el rango visible [-120, 0]."""
    if db <= DB_FLOOR:
        return 0.0
    return max(0.0, min(1.0, (db - DB_FLOOR) / (DB_CEIL - DB_FLOOR)))


def intensity_color(unit: float) -> QColor:
    """Degradado cian→azul→violeta por intensidad (mismo criterio GL y fallback)."""
    u = max(0.0, min(1.0, float(unit)))
    stops = [(0.0, "#0B2239"), (0.35, "#0369A1"), (0.65, CYAN), (0.85, BLUE), (1.0, VIOLET)]
    for i in range(len(stops) - 1):
        u0, c0 = stops[i]
        u1, c1 = stops[i + 1]
        if u0 <= u <= u1:
            ca, cb = QColor(c0), QColor(c1)
            t = 0.0 if u1 == u0 else (u - u0) / (u1 - u0)
            return QColor(
                round(ca.red() + (cb.red() - ca.red()) * t),
                round(ca.green() + (cb.green() - ca.green()) * t),
                round(ca.blue() + (cb.blue() - ca.blue()) * t),
            )
    return QColor(stops[-1][1])
