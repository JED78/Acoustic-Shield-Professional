"""Planificador de render: 60 fps (profesional/inmersivo) o 30 fps (básico/ahorro).

Timer single-shot: solo pinta si hay datos nuevos y el widget es visible.
Nunca un bucle ilimitado ni timers por página activos con la ventana oculta.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer


class RenderScheduler(QObject):
    def __init__(self, on_tick: Callable[[], None], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._on_tick = on_tick
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fire)
        self._fps = 60
        self._running = False
        self._visible_check: Callable[[], bool] | None = None
        self._has_new = False

    @property
    def fps(self) -> int:
        return self._fps

    def set_fps(self, fps: int) -> None:
        self._fps = max(5, min(120, int(fps)))

    def set_mode(self, mode: str) -> None:
        self._fps = 30 if mode == "basic" else 60

    def set_visible_check(self, check: Callable[[], bool] | None) -> None:
        self._visible_check = check

    def start(self) -> None:
        self._running = True
        self._arm()

    def stop(self) -> None:
        self._running = False
        self._timer.stop()

    def request(self) -> None:
        """Marca frame nuevo; se pinta en el siguiente tick (no síncrono)."""
        self._has_new = True
        if self._running and not self._timer.isActive():
            self._arm()

    def _arm(self) -> None:
        self._timer.start(max(1, int(round(1000.0 / self._fps))))

    def _fire(self) -> None:
        if not self._running:
            return
        visible = self._visible_check() if self._visible_check is not None else True
        if visible and self._has_new:
            self._has_new = False
            self._on_tick()
        if self._running:
            self._arm()
