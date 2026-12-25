"""Capturas reales offscreen de las 6 secciones + Dashboard (F13.3/F15).

Uso: python scripts/capturas.py
Genera PNGs con el backend simulado y el fallback QPainter (esta máquina no
expone contexto OpenGL en modo offscreen; en escritorio real se usa GL).
No se fingen capturas: si falla, lo dice.
"""

from __future__ import annotations

import os
import pathlib
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

OUT = pathlib.Path(__file__).resolve().parent.parent / "capturas"
NAMES = [
    "01_dashboard",
    "02_estudio",
    "03_analizador",
    "04_biblioteca",
    "05_laboratorio",
]


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from src.ui.main_window import MainWindow
    from src.ui.themes.theme import apply_theme

    app = QApplication(sys.argv[:1])
    apply_theme(app)
    OUT.mkdir(exist_ok=True)
    win = MainWindow(fake_audio=True, force_fallback=True)
    win.resize(1280, 800)
    win.show()
    app.processEvents()
    win.play_tone(1000.0)
    for _ in range(6):
        win.pump_fake()
        app.processEvents()
    for idx, name in enumerate(NAMES):
        win.goto(idx)
        win.pump_fake(timeout_s=0.5)
        app.processEvents()
        pix = win.grab()
        path = OUT / f"{name}.png"
        pix.save(str(path))
    # Waterfall inmersivo (fallback 2.5D en offscreen) en pantalla completa lógica
    win.goto(2)
    win.page_analizador.cmb_chart.setCurrentIndex(3)
    win.pump_fake(timeout_s=0.5)
    app.processEvents()
    pix = win.grab()
    path = OUT / "07_waterfall_inmersivo.png"
    pix.save(str(path))
    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
