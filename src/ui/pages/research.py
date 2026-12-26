"""Investigación, fuentes, simulador experimental y seguridad auditiva."""

from __future__ import annotations

import datetime
import math
import pathlib

from PySide6.QtCore import QTimer
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFileDialog,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..components.widgets import Card, PrimaryButton
from ..i18n import tr_text, translator_for
from ...safety_engine.safety import SafetyConfig

ROOT = pathlib.Path(__file__).resolve().parents[3]
DOCS = ROOT / "docs" / "informacion"
BASE = ROOT / "docs" / "scientific-knowledge-base"


def _text(title: str, body: str) -> QTextEdit:
    edit = QTextEdit()
    edit.setReadOnly(True)
    edit.setPlainText(f"{title}\n\n{body}")
    edit.setMinimumHeight(360)
    return edit


class SimCanvas(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.setStyleSheet("background: #0b111b;")
        self._phase = 0.0
        self._intensity = 10.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(33)

    def _tick(self) -> None:
        self._phase += 0.08 + self._intensity / 1000.0
        self.update()

    def set_intensity(self, value: float) -> None:
        self._intensity = max(0.0, min(100.0, float(value)))
        self.update()

    def start(self) -> None:
        self._timer.start(33)

    def stop(self) -> None:
        self._timer.stop()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), 0x0B111B)
        pen = QPen(0x38BDF8)
        pen.setWidth(2)
        painter.setPen(pen)
        path = QPainterPath()
        w = max(1, self.width())
        h = max(1, self.height())
        for x in range(w + 1):
            t = x / max(1, w)
            y = h / 2 + math.sin(self._phase + t * 12.0) * (
                h * 0.30 * (0.2 + self._intensity / 150.0)
            )
            if x == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        painter.drawPath(path)
        painter.end()


class ResearchPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.tr = translator_for(ctx)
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

        title = QLabel("Investigación y límites")
        title.setObjectName("Title")
        lay.addWidget(title)

        card = Card("¿Qué es y qué no es?")
        edit = _text(
            "Documento descriptivo",
            "V2K (voice-to-skull)\n"
            "Afirmación: se describe como un mecanismo que transmitiría voz o mensajes al cerebro "
            "sin altavoz. La recopilación disponible es informativa y no es una fuente científica "
            "primaria. No existe evidencia independiente que demuestre transmisión remota de voz "
            "ni lectura de pensamientos; las afirmaciones de control o daño no están verificadas "
            "aquí. Este software no detecta ni bloquea emisiones.\n\n"
            "RNM (remote neural monitoring)\n"
            "El término se usa para describir monitoreo o control neural remoto. Existe literatura "
            "científica sobre neuroimagenación, neuroseguridad y sensores, pero no se ha establecido "
            "un sistema comercial que lea pensamientos a distancia. Las expresiones de tortura o "
            "control proceden de relatos de personas afectadas, no de un diagnóstico médico.\n\n"
            "Frey / efecto auditivo de microondas\n"
            "Phenómeno documentado en condiciones de laboratorio: energía RF pulsada o modulada "
            "puede producir sonidos transitorios (clic o tono) por expansión termoelástica. No "
            "equivale a voz comprensible ni a control mental; depende de modulación, duty cycle, "
            "frecuencia y potencia. La weaponización práctica y segura no está establecida.\n\n"
            "El proyecto genera enmascaramiento y estímulos acústicos para uso personal. No detecta "
            "ondas subauditivas ni RF, no identifica a una persona y no bloquea emisiones. No existe "
            "evidencia científica de control de la percepción de otra persona con este software. "
            "Los experimentos son simulaciones y análisis de audio propio.",
        )
        card.add(edit) if hasattr(card, "add") else None
        lay.addWidget(card)

        buttons = QHBoxLayout()
        open_btn = QPushButton("Abrir documentación")
        open_btn.clicked.connect(self._open_docs)
        buttons.addWidget(open_btn)
        buttons.addStretch(1)
        lay.addLayout(buttons)

        disclaimer = QLabel(
            "Las páginas de investigación son orientativas. No sustituyen una valoración médica, "
            "acústica o de seguridad. Si hay molestias auditivas, consulta a un profesional."
        )
        disclaimer.setWordWrap(True)
        lay.addWidget(disclaimer)

        hist_card = Card(self.tr.t("Historial y analítica", "History and analytics"))
        hist_row = QHBoxLayout()
        btn_export_json = QPushButton(self.tr.t("Exportar historial JSON", "Export history JSON"))
        btn_export_csv = QPushButton(self.tr.t("Exportar historial CSV", "Export history CSV"))
        hist_row.addWidget(btn_export_json)
        hist_row.addWidget(btn_export_csv)
        hist_row.addStretch(1)
        hist_card.add(self._wrap(hist_row)) if hasattr(hist_card, "add") else None
        lay.addWidget(hist_card)

        self.lbl_hist = QLabel("")
        lay.addWidget(self.lbl_hist)
        lay.addStretch(1)

        btn_export_json.clicked.connect(self._export_history_json)
        btn_export_csv.clicked.connect(self._export_history_csv)

        self.tr.bind_plain_text(edit, edit.toPlainText(), tr_text("en", edit.toPlainText()))
        self.tr.apply_tree(self)

    def _wrap(self, layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        return w

    def _export_history_json(self) -> None:
        history = getattr(self.ctx, "history", None)
        if history is None:
            QMessageBox.warning(
                self,
                self.tr.t("Historial", "History"),
                self.tr.t("No hay gestor de historial disponible.", "No history manager available."),
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("Exportar historial JSON", "Export history JSON"),
            str(pathlib.Path("data") / "historial.json"),
            self.tr.t("JSON (*.json);;Todos (*)", "JSON (*.json);;All (*)"),
        )
        if not path:
            return
        try:
            history.export_json(path)
            self.lbl_hist.setText(self.tr.t("Historial exportado (JSON).", "History exported (JSON)."))
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Exportar historial", "Export history"),
                self.tr.t(f"No se pudo exportar:\n{exc}", f"Could not export:\n{exc}"),
            )

    def _export_history_csv(self) -> None:
        history = getattr(self.ctx, "history", None)
        if history is None:
            QMessageBox.warning(
                self,
                self.tr.t("Historial", "History"),
                self.tr.t("No hay gestor de historial disponible.", "No history manager available."),
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("Exportar historial CSV", "Export history CSV"),
            str(pathlib.Path("data") / "historial.csv"),
            self.tr.t("CSV (*.csv);;Todos (*)", "CSV (*.csv);;All (*)"),
        )
        if not path:
            return
        try:
            history.export_csv(path)
            self.lbl_hist.setText(self.tr.t("Historial exportado (CSV).", "History exported (CSV)."))
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Exportar historial", "Export history"),
                self.tr.t(f"No se pudo exportar:\n{exc}", f"Could not export:\n{exc}"),
            )

    def _open_docs(self) -> None:
        if not DOCS.exists():
            QMessageBox.information(
                self,
                self.tr.t("Documentación", "Documentation"),
                self.tr.t("No existe docs/informacion.", "docs/informacion does not exist."),
            )
            return
        files = sorted(p for p in DOCS.rglob("*.md") + DOCS.rglob("*.txt") + DOCS.rglob("*.py"))
        if not files:
            QMessageBox.information(
                self,
                self.tr.t("Documentación", "Documentation"),
                self.tr.t("No hay archivos disponibles.", "No files available."),
            )
            return
        path, _ = QFileDialog.getOpenFileNames(
            self,
            self.tr.t("Documentación", "Documentation"),
            str(DOCS),
            self.tr.t("Documentos (*.md *.txt *.py)", "Documents (*.md *.txt *.py)"),
        )
        if path:
            import webbrowser

            webbrowser.open(path[0])


class SourcesPage(QWidget):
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

        title = QLabel("Fuentes y documentos")
        title.setObjectName("Title")
        lay.addWidget(title)

        card = Card("Biblioteca de documentos")
        self.list = QListWidget()
        self.list.setMinimumHeight(400)
        card.add(self.list) if hasattr(card, "add") else None
        lay.addWidget(card)

        row = QHBoxLayout()
        self.btn_scan = QPushButton("Escanear documentos")
        self.btn_open = QPushButton("Abrir seleccionado")
        row.addWidget(self.btn_scan)
        row.addWidget(self.btn_open)
        row.addStretch(1)
        lay.addLayout(row)

        self.btn_scan.clicked.connect(self._scan)
        self.btn_open.clicked.connect(self._open)
        self.list.currentRowChanged.connect(self._load_note)

        self.lbl_note = QLabel("")
        self.lbl_note.setWordWrap(True)
        lay.addWidget(self.lbl_note)
        self.txt_notes = QTextEdit()
        self.txt_notes.setMinimumHeight(90)
        self.txt_notes.setPlaceholderText("Notas, citas y enlaces de la fuente seleccionada…")
        lay.addWidget(self.txt_notes)
        self.btn_note = QPushButton("Guardar nota")
        self.btn_note.clicked.connect(self._save_note)
        lay.addWidget(self.btn_note)

        lay.addWidget(QLabel("Transcripción de la fuente:"))
        self.txt_transcript = QTextEdit()
        self.txt_transcript.setMinimumHeight(100)
        self.txt_transcript.setPlaceholderText(
            "Transcripción literal o resumen de la fuente seleccionada…"
        )
        lay.addWidget(self.txt_transcript)
        self.btn_transcript = QPushButton("Guardar transcripción")
        self.btn_transcript.clicked.connect(self._save_transcript)
        lay.addWidget(self.btn_transcript)
        self._loading_note = False
        self._scan()
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)

    def _scan(self) -> None:
        self.list.clear()
        for folder in (DOCS, BASE):
            if not folder.exists():
                continue
            for p in sorted(folder.rglob("*")):
                if p.is_file() and p.suffix.lower() in {".md", ".txt", ".py", ".html"}:
                    self.list.addItem(str(p.relative_to(ROOT)))
        self._load_note()

    def _load_note(self, _row: int = -1) -> None:
        if self._loading_note:
            return
        item = self.list.currentItem()
        if item is None:
            return
        source = item.text()
        db = getattr(self.ctx, "db", None)
        prefs = db.list_preferences() if db is not None else {}
        notes = prefs.get("source_notes", {})
        transcripts = prefs.get("source_transcripts", {})
        self._loading_note = True
        self.txt_notes.setPlainText(str(notes.get(source, "")))
        self.txt_transcript.setPlainText(str(transcripts.get(source, "")))
        self._loading_note = False

    def _save_note(self) -> None:
        item = self.list.currentItem()
        if item is None:
            QMessageBox.information(
                self,
                self.tr.t("Nota", "Note"),
                self.tr.t("Selecciona una fuente primero.", "Select a source first."),
            )
            return
        db = getattr(self.ctx, "db", None)
        if db is None:
            QMessageBox.warning(
                self,
                self.tr.t("Nota", "Note"),
                self.tr.t(
                    "No hay acceso a la base de datos local.", "No access to the local database."
                ),
            )
            return
        prefs = db.list_preferences()
        notes = dict(prefs.get("source_notes", {}))
        notes[item.text()] = self.txt_notes.toPlainText()
        db.set_preference("source_notes", notes)
        self.lbl_note.setText(self.tr.t("Nota guardada localmente.", "Note saved locally."))

    def _save_transcript(self) -> None:
        item = self.list.currentItem()
        if item is None:
            QMessageBox.information(
                self,
                self.tr.t("Transcripción", "Transcription"),
                self.tr.t("Selecciona una fuente primero.", "Select a source first."),
            )
            return
        db = getattr(self.ctx, "db", None)
        if db is None:
            QMessageBox.warning(
                self,
                self.tr.t("Transcripción", "Transcription"),
                self.tr.t(
                    "No hay acceso a la base de datos local.",
                    "No access to the local database.",
                ),
            )
            return
        prefs = db.list_preferences()
        transcripts = dict(prefs.get("source_transcripts", {}))
        transcripts[item.text()] = self.txt_transcript.toPlainText()
        db.set_preference("source_transcripts", transcripts)
        self.lbl_note.setText(
            self.tr.t("Transcripción guardada localmente.", "Transcription saved locally.")
        )

    def _open(self) -> None:
        item = self.list.currentItem()
        if not item:
            return
        path = ROOT / item.text()
        if not path.exists():
            QMessageBox.warning(
                self,
                self.tr.t("Abrir", "Open"),
                self.tr.t(f"No existe: {path}", f"Does not exist: {path}"),
            )
            return
        import webbrowser

        if path.suffix.lower() in {".md", ".txt", ".py"}:
            webbrowser.open(path.as_uri())
        else:
            webbrowser.open(path.as_uri())


class SimulatorPage(QWidget):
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

        title = QLabel("Simulador experimental")
        title.setObjectName("Title")
        lay.addWidget(title)

        card = Card("Modo de simulación")
        self.mode = QLineEdit("V2K")
        card.add(self.mode) if hasattr(card, "add") else None
        self.intensity = QSlider()
        self.intensity.setRange(0, 100)
        self.intensity.setValue(10)
        row = QHBoxLayout()
        row.addWidget(QLabel("Intensidad"))
        row.addWidget(self.intensity, 1)
        card.addLayout(row) if hasattr(card, "addLayout") else card.add(self._wrap(row))
        lay.addWidget(card)

        self.lbl = QLabel("Sin simulación activa.")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)
        self.canvas = SimCanvas(self)
        lay.addWidget(self.canvas)

        actions = QHBoxLayout()
        self.btn_go = PrimaryButton("Simular")
        self.btn_stop = QPushButton("Detener")
        actions.addWidget(self.btn_go)
        actions.addWidget(self.btn_stop)
        actions.addStretch(1)
        lay.addLayout(actions)

        self.btn_go.clicked.connect(self._run)
        self.btn_stop.clicked.connect(self._stop)
        self._running = False

        note = QLabel(
            "Esta simulación no produce audio y no representa una capacidad real. "
            "Solo ilustra variables conceptuales. No se utiliza para complacer a otra persona."
        )
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addStretch(1)
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)

    def _wrap(self, layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        return w

    def _run(self) -> None:
        mode = self.mode.text().strip().upper() or "V2K"
        self._running = True
        self.canvas.start()
        self.canvas.set_intensity(float(self.intensity.value()))
        text = (
            f"Simulación {mode} con intensidad {self.intensity.value()}/100. "
            "No se ha generado sonido ni se ha emitido nada."
        )
        self.lbl.setText(self.tr.translate(text))

    def _stop(self) -> None:
        self._running = False
        self.canvas.stop()
        self.canvas.set_intensity(0.0)
        self.lbl.setText(self.tr.t("Simulación detenida.", "Simulation stopped."))


class SafetyPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.tr = translator_for(ctx)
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

        title = QLabel("Seguridad auditiva")
        title.setObjectName("Title")
        lay.addWidget(title)

        body = (
            "1. Empieza con niveles bajos y aumenta poco a poco.\n"
            "2. Limita la duración y haz descansos regulares.\n"
            "3. No uses auriculares en entornos donde necesites atención a tu entorno.\n"
            "4. Para audición nocturna, usa volumen bajo y evita dormir con estímulos fuerte.\n"
            "5. Si hay dolor, zumbido persistente o cambios en la audición, suspende el uso "
            "y consulta a un profesional sanitario.\n"
            "6. Los niveles mostrados son aproximaciones (dBFS), no niveles de presión "
            "sonora medidos en tu espacio.\n"
            "7. No uses este proyecto para intimidar, vigilancia o interrupción de terceros."
        )
        edit = _text("Guía de seguridad", body)
        card = Card("Pautas")
        card.add(edit) if hasattr(card, "add") else None
        lay.addWidget(card)

        timer_card = Card("Temporizador de seguridad")
        row = QHBoxLayout()
        row.addWidget(QLabel("Sesión (min)"))
        self.spin_session = QSpinBox()
        self.spin_session.setRange(1, 10080)
        self.spin_session.setValue(25)
        row.addWidget(self.spin_session)
        row.addWidget(QLabel("Descanso (min)"))
        self.spin_break = QSpinBox()
        self.spin_break.setRange(1, 120)
        self.spin_break.setValue(5)
        row.addWidget(self.spin_break)
        self.btn_safe_start = PrimaryButton("Iniciar")
        self.btn_safe_stop = QPushButton("Parar")
        row.addWidget(self.btn_safe_start)
        row.addWidget(self.btn_safe_stop)
        row.addStretch(1)
        timer_card.add(self._wrap(row)) if hasattr(timer_card, "add") else None
        lay.addWidget(timer_card)

        base_cfg = getattr(self.ctx, "safety_config", None) or SafetyConfig()
        self.spin_session.setValue(int(base_cfg.session_limit_s // 60))

        safety_card = Card(self.tr.t("Configuración de seguridad", "Safety settings"))
        cfg_row = QHBoxLayout()
        cfg_row.addWidget(QLabel(self.tr.t("Nivel máximo seguro", "Max safe level")))
        self.spin_max_level = QDoubleSpinBox()
        self.spin_max_level.setRange(0.05, 1.0)
        self.spin_max_level.setSingleStep(0.01)
        self.spin_max_level.setDecimals(2)
        self.spin_max_level.setValue(float(base_cfg.max_level))
        cfg_row.addWidget(self.spin_max_level)
        cfg_row.addWidget(QLabel(self.tr.t("Límite de sesión (min)", "Session limit (min)")))
        self.spin_cfg_session = QSpinBox()
        self.spin_cfg_session.setRange(1, 10080)
        self.spin_cfg_session.setValue(int(base_cfg.session_limit_s // 60))
        cfg_row.addWidget(self.spin_cfg_session)
        cfg_row.addWidget(QLabel(self.tr.t("Salto de volumen", "Volume jump")))
        self.spin_volume_jump = QDoubleSpinBox()
        self.spin_volume_jump.setRange(0.0, 1.0)
        self.spin_volume_jump.setSingleStep(0.01)
        self.spin_volume_jump.setDecimals(2)
        self.spin_volume_jump.setValue(float(base_cfg.volume_jump_limit))
        cfg_row.addWidget(self.spin_volume_jump)
        self.btn_apply_safety = QPushButton(self.tr.t("Aplicar configuración", "Apply settings"))
        cfg_row.addWidget(self.btn_apply_safety)
        cfg_row.addStretch(1)
        safety_card.add(self._wrap(cfg_row)) if hasattr(safety_card, "add") else None
        lay.addWidget(safety_card)

        self.lbl_safe = QLabel("Listo")
        self.lbl_safety_status = QLabel("")
        lay.addWidget(self.lbl_safe)
        lay.addWidget(self.lbl_safety_status)
        self.lst_safe = QListWidget()
        self.lst_safe.setMaximumHeight(140)
        lay.addWidget(self.lst_safe)

        self._safe_timer = QTimer(self)
        self._safe_timer.timeout.connect(self._safe_tick)
        self._safe_remaining = 0
        self._safe_break = 0
        self._safe_log: list[str] = []
        self.btn_safe_start.clicked.connect(self._safe_start)
        self.btn_safe_stop.clicked.connect(self._safe_stop)
        self.btn_apply_safety.clicked.connect(self._apply_safety)
        lay.addStretch(1)
        self.tr = translator_for(ctx)
        self.tr.bind_plain_text(edit, edit.toPlainText(), tr_text("en", edit.toPlainText()))
        self.tr.apply_tree(self)

    def _wrap(self, layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        return w

    def _safe_start(self) -> None:
        self._safe_remaining = int(self.spin_session.value()) * 60
        self._safe_break = int(self.spin_break.value()) * 60
        self._safe_timer.start(1000)
        self.lbl_safe.setText(
            self.tr.t("Sesión de seguridad en curso", "Safety session in progress")
        )
        self._append_safe_log("Sesión iniciada")

    def _safe_stop(self) -> None:
        self._safe_timer.stop()
        self.lbl_safe.setText(self.tr.t("Sesión de seguridad detenida", "Safety session stopped"))
        self._append_safe_log("Sesión detenida")

    def _apply_safety(self) -> None:
        base_cfg = getattr(self.ctx, "safety_config", None) or SafetyConfig()
        cfg = SafetyConfig(
            max_level=float(self.spin_max_level.value()),
            rms_threshold=float(base_cfg.rms_threshold),
            session_limit_s=float(self.spin_cfg_session.value() * 60),
            volume_jump_limit=float(self.spin_volume_jump.value()),
            soft_ramp_s=float(base_cfg.soft_ramp_s),
            min_freq_hz=float(base_cfg.min_freq_hz),
            max_freq_hz=float(base_cfg.max_freq_hz),
            exposure_reminder_s=float(base_cfg.exposure_reminder_s),
            watchdog_interval_s=float(base_cfg.watchdog_interval_s),
        )
        engine = getattr(self.ctx, "engine", None)
        if engine is None:
            QMessageBox.warning(
                self,
                self.tr.t("Configuración de seguridad", "Safety settings"),
                self.tr.t("No hay motor de audio disponible.", "No audio engine available."),
            )
            return
        try:
            engine.safety.reconfigure(cfg)
        except RuntimeError as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Configuración de seguridad", "Safety settings"),
                self.tr.t(str(exc), str(exc)),
            )
            return
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Configuración de seguridad", "Safety settings"),
                self.tr.t(f"No se pudo aplicar:\n{exc}", f"Could not apply:\n{exc}"),
            )
            return
        self.ctx.safety_config = cfg
        self.ctx.max_level = float(cfg.max_level)
        save = getattr(self.ctx, "_save_safety_config", None)
        if callable(save):
            try:
                save()
            except Exception:
                pass
        self.lbl_safety_status.setText(self.tr.t("Seguridad aplicada", "Safety applied"))

    def _safe_tick(self) -> None:
        if self._safe_remaining <= 0:
            self._safe_timer.stop()
            self.lbl_safe.setText(self.tr.t("Sesión finalizada", "Session finished"))
            self._append_safe_log("Sesión finalizada")
            return
        self._safe_remaining -= 1
        if self._safe_break > 0 and self._safe_remaining % self._safe_break == 0:
            mins = self._safe_remaining // 60
            self.lbl_safe.setText(
                self.tr.t(f"Descanso: quedan {mins} min", f"Break: {mins} min left")
            )
            self._append_safe_log("Recordatorio de descanso")
        else:
            m, s = divmod(self._safe_remaining, 60)
            self.lbl_safe.setText(
                self.tr.t(f"Restante {m:02d}:{s:02d}", f"Remaining {m:02d}:{s:02d}")
            )

    def _append_safe_log(self, text: str) -> None:
        stamp = datetime.datetime.now().isoformat(timespec="seconds")
        self._safe_log.append(f"{stamp} · {text}")
        self.lst_safe.addItem(self.tr.translate(self._safe_log[-1]))
        db = getattr(self.ctx, "db", None)
        if db is not None:
            db.set_preference("safety_log", self._safe_log[-100:])

def build_pages():
    return [
        ("Investigación", ResearchPage),
        ("Fuentes", SourcesPage),
        ("Simulador", SimulatorPage),
        ("Seguridad", SafetyPage),
    ]
