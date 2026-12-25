"""Analizador acústico (F6.5): UNA visualización activa, fuente etiquetada."""

from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...visualization.analysis_worker import SpectrumSnapshot
from ...visualization.fallback import EqWidget, LevelMeters
from ...visualization.gl_widgets import create_chart
from ..components.widgets import Badge
from ..i18n import translator_for

KINDS = [
    ("spectrum", "FFT"),
    ("waveform", "Osciloscopio"),
    ("spectrogram", "Espectrograma 2D"),
    ("waterfall", "Waterfall 3D"),
    ("meters", "Medidores"),
]


class AnalizadorPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        lay = QVBoxLayout(self)
        title = QLabel("Analizador acústico")
        title.setObjectName("Title")
        lay.addWidget(title)

        bar = QHBoxLayout()
        self.cmb_chart = QComboBox()
        self.cmb_chart.setAccessibleName("Visualización activa")
        for _key, label in KINDS:
            self.cmb_chart.addItem(label)
        bar.addWidget(self.cmb_chart)
        self.btn_full = QPushButton("Pantalla completa")
        self.btn_full.setAccessibleName("Alternar pantalla completa")
        self.btn_reset_cam = QPushButton("Reset cámara")
        bar.addWidget(self.btn_full)
        bar.addWidget(self.btn_reset_cam)
        self.badge_source = Badge("Fuente: Salida digital final")
        bar.addWidget(self.badge_source)
        bar.addStretch(1)
        lay.addLayout(bar)

        use_gl = bool(getattr(ctx, "use_opengl", False))
        self.charts: dict[str, QWidget] = {}
        self.stack = QStackedWidget()
        self.stack.setAccessibleName("Lienzo de visualización")
        for key, _label in KINDS:
            if key == "meters":
                w: QWidget = LevelMeters()
            else:
                w = create_chart(key, use_opengl=use_gl)
            self.charts[key] = w
            self.stack.addWidget(w)
        lay.addWidget(self.stack, 1)

        self.cmb_chart.currentIndexChanged.connect(self._on_kind_changed)
        self.btn_full.clicked.connect(self._toggle_fullscreen)
        self.btn_reset_cam.clicked.connect(self._reset_camera)
        self._on_kind_changed(0)
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)

    # -- API para MainWindow ---------------------------------------------------
    def active_key(self) -> str:
        return KINDS[self.cmb_chart.currentIndex()][0]

    def active_chart(self) -> QWidget:
        return self.charts[self.active_key()]

    def feed(self, snapshot: SpectrumSnapshot | None, history: np.ndarray) -> None:
        w = self.active_chart()
        if w is None:
            return
        if isinstance(w, EqWidget):
            w.update_data(snapshot, history)
        elif hasattr(w, "update_data"):
            w.update_data(snapshot, history)
        if snapshot is not None:
            self.badge_source.setText(self.tr.translate(f"Fuente: {snapshot.source_label}"))

    def set_source_label(self, text: str) -> None:
        self.badge_source.setText(self.tr.translate(f"Fuente: {text}"))

    # -- internos ---------------------------------------------------------------
    def _on_kind_changed(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)

    def _reset_camera(self) -> None:
        wf = self.charts.get("waterfall")
        if wf is not None and hasattr(wf, "reset_camera"):
            wf.reset_camera()

    def _toggle_fullscreen(self) -> None:
        win = self.window()
        if win.isFullScreen():
            win.showNormal()
        else:
            win.showFullScreen()
