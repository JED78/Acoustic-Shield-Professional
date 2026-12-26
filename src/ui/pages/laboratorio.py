"""Laboratorio (F6.7): A/B, sesiones y estadísticas reales; vacío honesto."""

from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ...audio import processors
from ..components.widgets import Card, PrimaryButton
from ..i18n import translator_for


class LaboratorioPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(self.scroll)

        content = QWidget()
        self.scroll.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(12, 12, 12, 12)

        title = QLabel("Laboratorio")
        title.setObjectName("Title")
        lay.addWidget(title)

        card = Card("Experimento A/B")
        self.lbl_session = QLabel("Sin sesión activa. Inicia una para registrar ensayos.")
        self.lbl_session.setWordWrap(True)
        card.add(self.lbl_session)
        row = QHBoxLayout()
        self.btn_start = PrimaryButton("Iniciar sesión A/B")
        self.btn_export = QPushButton("Exportar informe…")
        row.addWidget(self.btn_start)
        row.addWidget(self.btn_export)
        row.addStretch(1)
        wrap = QWidget()
        wrap.setLayout(row)
        card.add(wrap)
        lay.addWidget(card)

        card = Card("Análisis y efectos propios")
        row = QHBoxLayout()
        self.cmb_kind = QComboBox()
        for label, code in (
            ("Tono 440", "tone"),
            ("Ruido blanco", "white"),
            ("Ruido rosa", "pink"),
        ):
            self.cmb_kind.addItem(label, code)
        self.spin_freq = QSpinBox()
        self.spin_freq.setRange(100, 4000)
        self.spin_freq.setValue(440)
        self.spin_duration = QDoubleSpinBox()
        self.spin_duration.setRange(0.2, 5.0)
        self.spin_duration.setDecimals(1)
        self.spin_duration.setValue(1.0)
        self.cmb_eq = QComboBox()
        for label, code in (("Ninguno", "none"), ("Alta", "high"), ("Baja", "low")):
            self.cmb_eq.addItem(label, code)
        self.cmb_mask = QComboBox()
        for label, code in (
            ("Ninguna", "none"),
            ("Banda 300–3000", "band"),
            ("Corte > 8 kHz", "cut"),
        ):
            self.cmb_mask.addItem(label, code)
        self.btn_analyze = QPushButton("Probar y analizar")
        for widget in (
            self.cmb_kind,
            self.spin_freq,
            self.spin_duration,
            self.cmb_eq,
            self.cmb_mask,
        ):
            row.addWidget(widget)
        row.addWidget(self.btn_analyze)
        row.addStretch(1)
        wrap = QWidget()
        wrap.setLayout(row)
        card.add(wrap)
        self.txt_analysis = QPlainTextEdit()
        self.txt_analysis.setReadOnly(True)
        self.txt_analysis.setAccessibleName("Resultado del análisis propio")
        card.add(self.txt_analysis)
        lay.addWidget(card)
        self.btn_analyze.clicked.connect(self._analyze)

        stats = Card("Estadísticas (datos reales de tus sesiones)")
        self.txt_stats = QPlainTextEdit()
        self.txt_stats.setReadOnly(True)
        self.txt_stats.setAccessibleName("Estadísticas del laboratorio")
        stats.add(self.txt_stats)
        lay.addWidget(stats, 1)
        lay.addStretch(1)

        self.btn_start.clicked.connect(self._start_ab)
        self.btn_export.clicked.connect(self._export_report)
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)
        self.refresh()

    def _start_ab(self) -> None:
        try:
            session = self.ctx.start_ab_session()
            self.lbl_session.setText(
                self.tr.t(
                    f"Sesión activa: {getattr(session, 'name', '') or session.id} · "
                    f"A={getattr(session, 'profile_a', '?')} · B={getattr(session, 'profile_b', '?')}",
                    f"Active session: {getattr(session, 'name', '') or session.id} · "
                    f"A={getattr(session, 'profile_a', '?')} · B={getattr(session, 'profile_b', '?')}",
                )
            )
        except Exception as exc:
            self.lbl_session.setText(
                self.tr.t(
                    f"No se pudo iniciar la sesión A/B: {exc}",
                    f"Could not start A/B session: {exc}",
                )
            )
        self.refresh()

    def _export_report(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("Exportar informe", "Export report"),
            "informe.json",
            "JSON (*.json);;CSV (*.csv);;HTML (*.html);;PDF (*.pdf)",
        )
        if path:
            try:
                self.ctx.export_report(path)
                self.lbl_session.setText(
                    self.tr.t(f"Informe exportado: {path}", f"Report exported: {path}")
                )
            except Exception as exc:
                self.lbl_session.setText(
                    self.tr.t(f"Error al exportar: {exc}", f"Export error: {exc}")
                )

    def _analyze(self) -> None:
        try:
            sample_rate = 44100
            duration = float(self.spin_duration.value())
            count = max(1, int(duration * sample_rate))
            rng = np.random.default_rng(0)
            if self.cmb_kind.currentData() == "tone":
                x = 0.25 * np.sin(
                    2.0 * np.pi * self.spin_freq.value() * np.arange(count) / sample_rate
                )
            else:
                x = 0.2 * rng.standard_normal(count)
            bands: list[tuple[float, float]] = []
            if self.cmb_eq.currentData() == "high":
                bands = [(float(self.spin_freq.value()), 6.0), (2000.0, 3.0)]
            elif self.cmb_eq.currentData() == "low":
                bands = [(100.0, -6.0), (500.0, -3.0)]
            if bands:
                x = processors.apply_eq(x, bands, sample_rate)
            mask_code = self.cmb_mask.currentData()
            if mask_code == "band":
                x = processors.bandpass(x, 300.0, 3000.0, sample_rate)
            elif mask_code == "cut":
                x = processors.lowpass(x, 8000.0, sample_rate)
            rms = float(np.sqrt(np.mean(np.square(x))))
            peak = float(np.max(np.abs(x)))
            spectrum = np.fft.rfft(x)
            freqs = np.fft.rfftfreq(len(x), d=1.0 / sample_rate)
            magnitude = np.abs(spectrum)
            dominant = float(freqs[int(np.argmax(magnitude))]) if magnitude.size else 0.0
            centroid = (
                float(np.sum(freqs * magnitude) / np.sum(magnitude))
                if np.sum(magnitude) > 0
                else 0.0
            )
            db = 20.0 * np.log10(rms) if rms > 0 else float("-inf")
            eq_text = str(self.cmb_eq.currentText())
            mask_text = str(self.cmb_mask.currentText())
            self.txt_analysis.setPlainText(
                self.tr.t(
                    "Análisis de audio propio (sin detección externa)\n"
                    f"Duración: {duration:.1f} s · Muestras: {count}\n"
                    f"RMS: {rms:.4f} ({db:.1f} dBFS) · Pico: {peak:.4f}\n"
                    f"Frecuencia dominante: {dominant:.1f} Hz · Centroide: {centroid:.1f} Hz\n"
                    f"EQ: {eq_text} · Máscara: {mask_text}",
                    "Own audio analysis (no external detection)\n"
                    f"Duration: {duration:.1f} s · Samples: {count}\n"
                    f"RMS: {rms:.4f} ({db:.1f} dBFS) · Peak: {peak:.4f}\n"
                    f"Dominant frequency: {dominant:.1f} Hz · Centroid: {centroid:.1f} Hz\n"
                    f"EQ: {eq_text} · Masking: {mask_text}",
                )
            )
        except Exception as exc:
            self.txt_analysis.setPlainText(
                self.tr.t(f"Error en el análisis: {exc}", f"Analysis error: {exc}")
            )

    def refresh(self) -> None:
        lines: list[str] = []
        try:
            research = self.ctx.research
            if research is not None:
                sid = getattr(self.ctx, "current_lab_session_id", "") or ""
                if sid:
                    stats = research.get_duration_stats(sid)
                    lines.append(
                        self.tr.t(
                            f"Duración media: {getattr(stats, 'mean_s', 0):.1f} s",
                            f"Mean duration: {getattr(stats, 'mean_s', 0):.1f} s",
                        )
                    )
                    lines.append(
                        self.tr.t(
                            f"Ensayos: {getattr(stats, 'count', 0)}",
                            f"Trials: {getattr(stats, 'count', 0)}",
                        )
                    )
                prefs = research.get_preference_summary()
                lines.append(
                    self.tr.t(
                        f"Preferencias registradas: {prefs}", f"Recorded preferences: {prefs}"
                    )
                )
                adverse = research.get_adverse_effects_summary()
                lines.append(
                    self.tr.t(f"Efectos adversos: {adverse}", f"Adverse effects: {adverse}")
                )
        except Exception as exc:
            lines.append(self.tr.t(f"(sin datos todavía: {exc})", f"(no data yet: {exc})"))
        if not lines:
            lines.append(
                self.tr.t(
                    "Todavía no hay datos del laboratorio.\n"
                    "Inicia una sesión A/B y registra ensayos; aquí aparecerán estadísticas reales.",
                    "There is no laboratory data yet.\n"
                    "Start an A/B session and record trials; real statistics will appear here.",
                )
            )
        self.txt_stats.setPlainText("\n".join(str(x) for x in lines))
