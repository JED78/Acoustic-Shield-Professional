"""Acoustic Shield Professional V3 — entrypoint único (DEC-01).

Sin WebEngine/Web/QML: PySide6 Widgets + OpenGL nativo (o fallback QPainter).
Sin dispositivo de audio, la app abre igual con el motor en reposo.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acoustic Shield Professional V3")
    parser.add_argument(
        "--fake-audio",
        action="store_true",
        help="backend de audio simulado (sin hardware, para tests/demo)",
    )
    parser.add_argument(
        "--force-fallback", action="store_true", help="forzar render QPainter en vez de OpenGL"
    )
    args = parser.parse_args(argv)

    from PySide6.QtWidgets import QApplication

    from src.ui.main_window import MainWindow
    from src.ui.themes.theme import apply_theme

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Acoustic Shield Professional V3")
    apply_theme(app)
    window = MainWindow(
        fake_audio=bool(args.fake_audio), force_fallback=True if args.force_fallback else None
    )
    window.showMaximized()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
