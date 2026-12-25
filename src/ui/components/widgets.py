"""Componentes nuevos V3 (F8.2): botones, tarjetas mínimas, badges, medidor compacto."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton, QWidget


class Card(QWidget):
    def __init__(self, title: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        from PySide6.QtWidgets import QVBoxLayout

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(14, 12, 14, 12)
        if title:
            lbl = QLabel(title)
            lbl.setObjectName("Title")
            lbl.setStyleSheet("font-size:13px;")
            self._layout.addWidget(lbl)

    def add(self, widget: QWidget) -> None:
        self._layout.addWidget(widget)


class PrimaryButton(QPushButton):
    def __init__(self, text: str, parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Primary")
        self.setAccessibleName(text)


class DangerButton(QPushButton):
    def __init__(self, text: str, parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Danger")
        self.setAccessibleName(text)


class Badge(QLabel):
    def __init__(self, text: str = "", parent=None) -> None:
        super().__init__(text, parent)
        self.setObjectName("Badge")


class CompactMeter(QProgressBar):
    """Medidor compacto de nivel RMS (0..-60 dBFS → 0..100 %)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setRange(0, 100)
        self.setTextVisible(False)
        self.setFixedHeight(10)
        self.setAccessibleName("Nivel de salida (RMS)")

    def set_level_dbfs(self, dbfs: float) -> None:
        if dbfs <= -60.0:
            self.setValue(0)
        else:
            self.setValue(int(max(0.0, min(100.0, (dbfs + 60.0) / 60.0 * 100))))
