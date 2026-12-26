"""Dashboard (F15): espectáculo visual sobre datos reales del tap FINAL_OUTPUT.

Dos páginas navegables con flechas ‹ › superpuestas en los bordes: la
principal (ciudad FFT, partículas, cinta y KPIs) y una segunda con waterfall,
historia espectral 3D, espectro y forma de onda en movimiento con el sonido.
Inspirado en las capas de deck.gl pero 100 % nativo: QOpenGLWidget con shaders
propios o fallback QPainter (DEC-02/03 se mantienen; no se reintroduce
WebEngine). Sin datos inventados: todo sale de `SpectrumSnapshot` y la
historia del tap.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ...visualization.analysis_worker import SpectrumSnapshot
from ...visualization.gl_widgets import create_chart
from ..components.widgets import Badge
from ..i18n import translator_for

KPI_DEFS = [
    ("peak_hz", "Frecuencia pico"),
    ("peak_dbfs", "Pico espectral"),
    ("rms_dbfs", "RMS"),
    ("crest", "Factor de cresta"),
    ("latency", "Latencia análisis"),
    ("source", "Fuente"),
    ("state", "Estado"),
]


def _fmt_hz(hz: float) -> str:
    if hz >= 1000:
        return f"{hz / 1000:.2f} kHz"
    return f"{hz:.1f} Hz"


class DashboardPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)

        head = QHBoxLayout()
        title = QLabel("Dashboard")
        title.setObjectName("Title")
        head.addWidget(title)
        self.badge_source = Badge("Fuente: Salida digital final")
        self.badge_source.setAccessibleName("Fuente del Dashboard")
        head.addWidget(self.badge_source)
        self.btn_reset_cam = QPushButton("Reset cámara")
        self.btn_reset_cam.setAccessibleName("Restablecer cámara del Dashboard")
        head.addWidget(self.btn_reset_cam)
        self.btn_full = QPushButton("Pantalla completa")
        self.btn_full.setAccessibleName("Alternar pantalla completa del Dashboard")
        head.addWidget(self.btn_full)
        self.lbl_signal = QLabel("Sin señal: pulsa Reproducir para analizar la salida")
        self.lbl_signal.setAccessibleName("Estado de señal del Dashboard")
        head.addWidget(self.lbl_signal)
        self.lbl_page = QLabel("1 / 2")
        self.lbl_page.setAccessibleName("Página del Dashboard")
        head.addWidget(self.lbl_page)
        head.addStretch(1)
        lay.addLayout(head)

        use_gl = bool(getattr(ctx, "use_opengl", False))
        self.charts: dict[str, QWidget] = {
            "columns3d": create_chart("columns3d", use_opengl=use_gl),
            "particles": create_chart("particles", use_opengl=use_gl),
            "ribbon": create_chart("ribbon", use_opengl=use_gl),
            "waterfall2": create_chart("waterfall", use_opengl=use_gl),
            "history2": create_chart("history3d", use_opengl=use_gl),
            "spectrum2": create_chart("spectrum", use_opengl=use_gl),
            "waveform2": create_chart("waveform", use_opengl=use_gl),
            "spectrogram3": create_chart("spectrogram", use_opengl=use_gl),
            "meters3": create_chart("meters", use_opengl=use_gl),
            "eq3": create_chart("eq", use_opengl=use_gl),
        }
        for key, w in self.charts.items():
            w.setAccessibleName(f"Dashboard {key}")

        self.stack_pages = QStackedWidget()
        self.stack_pages.setAccessibleName("Páginas del Dashboard")
        self.stack_pages.addWidget(self._build_page1())
        self.stack_pages.addWidget(self._build_page2())
        self.stack_pages.addWidget(self._build_page3())
        lay.addWidget(self.stack_pages, 1)

        arrow_style = (
            "font-size: 30px; font-weight: bold; border-radius: 22px;"
            "background-color: rgba(16, 23, 34, 200); color: #E2E8F0;"
        )
        self.btn_prev = QPushButton("<", self)
        self.btn_prev.setAccessibleName("Página anterior del Dashboard")
        self.btn_prev.setFixedSize(44, 72)
        self.btn_prev.setStyleSheet(arrow_style)
        self.btn_prev.clicked.connect(self._prev_page)
        self.btn_next = QPushButton(">", self)
        self.btn_next.setAccessibleName("Página siguiente del Dashboard")
        self.btn_next.setFixedSize(44, 72)
        self.btn_next.setStyleSheet(arrow_style)
        self.btn_next.clicked.connect(self._next_page)

        self.btn_reset_cam.clicked.connect(self._reset_cameras)
        self.btn_full.clicked.connect(self._toggle_fullscreen)
        self._show_page(0)
        self._position_arrows()
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)

    def _build_page1(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(QLabel("Ciudad FFT 3D · altura = dBFS real por bin"))
        top = QHBoxLayout()
        top.addWidget(self.charts["columns3d"], 3)
        top.addWidget(self._build_kpis(), 1)
        lay.addLayout(top, 4)

        bottom = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel("Partículas · forma de onda y picos reales"))
        left.addWidget(self.charts["particles"], 1)
        right = QVBoxLayout()
        right.addWidget(QLabel("Osciloscopio en cinta · PCM de salida"))
        right.addWidget(self.charts["ribbon"], 1)
        bottom.addLayout(left, 1)
        bottom.addLayout(right, 1)
        lay.addLayout(bottom, 2)
        return page

    def _build_page2(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(QLabel("Waterfall 3D · historia tiempo × frecuencia de la salida"))
        lay.addWidget(self.charts["waterfall2"], 3)
        lay.addWidget(QLabel("Historia espectral 3D · bandas de energía que fluyen con el sonido"))
        lay.addWidget(self.charts["history2"], 2)

        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        left = QVBoxLayout()
        left.addWidget(QLabel("Espectro en barras · dBFS real"))
        left.addWidget(self.charts["spectrum2"], 1)
        right = QVBoxLayout()
        right.addWidget(QLabel("Forma de onda · PCM de salida"))
        right.addWidget(self.charts["waveform2"], 1)
        bottom.addLayout(left, 1)
        bottom.addLayout(right, 1)
        lay.addLayout(bottom, 1)
        return page

    def _build_page3(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(QLabel("Espectrograma 2D · historia FFT como mapa de calor"))
        lay.addWidget(self.charts["spectrogram3"], 2)

        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        left = QVBoxLayout()
        left.addWidget(QLabel("Medidores de nivel · RMS en tiempo real"))
        left.addWidget(self.charts["meters3"], 1)
        right = QVBoxLayout()
        right.addWidget(QLabel("EQ interactivo · bandas espectrales reales"))
        right.addWidget(self.charts["eq3"], 1)
        bottom.addLayout(left, 1)
        bottom.addLayout(right, 1)
        lay.addLayout(bottom, 1)
        return page

    def _show_page(self, index: int) -> None:
        count = self.stack_pages.count()
        if count == 0:
            return
        idx = int(index) % count
        self.stack_pages.setCurrentIndex(idx)
        self.lbl_page.setText(f"{idx + 1} / {count}")
        self.btn_prev.raise_()
        self.btn_next.raise_()

    def _prev_page(self) -> None:
        self._show_page(self.stack_pages.currentIndex() - 1)

    def _next_page(self) -> None:
        self._show_page(self.stack_pages.currentIndex() + 1)

    def _position_arrows(self) -> None:
        if not hasattr(self, "btn_prev"):
            return
        y = max(0, (self.height() - self.btn_prev.height()) // 2)
        self.btn_prev.move(8, y)
        self.btn_next.move(max(8, self.width() - self.btn_next.width() - 8), y)
        self.btn_prev.raise_()
        self.btn_next.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._position_arrows()

    def _build_kpis(self) -> QWidget:
        frame = QFrame()
        frame.setObjectName("Card")
        lay = QVBoxLayout(frame)
        lay.addWidget(QLabel("Medido en la salida final"))
        self.kpis: dict[str, QLabel] = {}
        for key, label in KPI_DEFS:
            lay.addWidget(QLabel(label))
            value = QLabel("—")
            value.setObjectName("Title")
            value.setAccessibleName(f"Dato {label}")
            self.kpis[key] = value
            lay.addWidget(value)
        lay.addStretch(1)
        return frame

    # -- API para MainWindow ---------------------------------------------------
    def feed(self, snapshot: SpectrumSnapshot | None, history: np.ndarray) -> None:
        for w in self.charts.values():
            if hasattr(w, "update_data"):
                w.update_data(snapshot, history)
        if snapshot is None:
            self.lbl_signal.setVisible(True)
            return
        self.lbl_signal.setVisible(float(snapshot.rms_linear) <= 1e-6)
        self.badge_source.setText(self.tr.translate(f"Fuente: {snapshot.source_label}"))
        peak_db_lin = 20.0 * np.log10(max(float(snapshot.peak_linear), 1e-12))
        crest_db = peak_db_lin - float(snapshot.rms_dbfs)
        self.kpis["peak_hz"].setText(_fmt_hz(snapshot.peak_freq_hz))
        self.kpis["peak_dbfs"].setText(f"{snapshot.peak_dbfs:.1f} dBFS")
        self.kpis["rms_dbfs"].setText(f"{snapshot.rms_dbfs:.1f} dBFS")
        self.kpis["crest"].setText(f"{crest_db:.1f} dB")
        self.kpis["latency"].setText(f"{snapshot.analysis_latency_ms:.2f} ms")
        self.kpis["source"].setText(self.tr.translate(str(snapshot.source_label)))
        self.kpis["state"].setText(
            self.tr.t("Clipping", "Clipping") if snapshot.clipping else self.tr.t("Correcta", "OK")
        )

    def _reset_cameras(self) -> None:
        for w in self.charts.values():
            if hasattr(w, "reset_camera"):
                w.reset_camera()

    def _toggle_fullscreen(self) -> None:
        win = self.window()
        if win.isFullScreen():
            win.showNormal()
        else:
            win.showFullScreen()
