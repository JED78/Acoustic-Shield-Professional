"""Mezcla ambiental: capas, presets, timer, historial, fades y exportación."""

from __future__ import annotations

import csv
import datetime
import pathlib
import subprocess
import tempfile

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..components.widgets import Card, PrimaryButton
from ..i18n import translator_for

LAYERS = [
    ("rain", "Lluvia"),
    ("ocean", "Océano"),
    ("wind", "Viento"),
    ("forest", "Bosque"),
]

PRESETS = {
    "Sueño": {"rain": 0.25, "ocean": 0.15, "wind": 0.0, "forest": 0.10},
    "Foco": {"rain": 0.35, "ocean": 0.0, "wind": 0.20, "forest": 0.15},
    "Concentración": {"rain": 0.45, "ocean": 0.0, "wind": 0.10, "forest": 0.20},
    "Ronquera/estrés": {"ocean": 0.40, "rain": 0.25, "wind": 0.10, "forest": 0.05},
}


class AmbientPage(QWidget):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._history: list[dict] = []
        self._timer: QTimer | None = None
        self._fade_timer = QTimer(self)
        self._fade_timer.timeout.connect(self._fade_step)
        self._fade_levels: list[float] = []
        self._fade_from: list[float] = []
        self._fade_targets: list[float] = []
        self._fade_index = 0
        self._fade_steps = 0
        self._fade_cb = None
        self._close_event = None
        self._remaining = 0
        self._break_at = 0
        self._break_notified = False
        self._start_levels = {}
        self._paused_levels: dict[str, float] = {}
        self._session_started: datetime.datetime | None = None
        self._sleep_mode = False
        self._stopping = False
        self._paused = False

        self._load_prefs()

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

        title = QLabel("Mezcla ambiental")
        title.setObjectName("Title")
        lay.addWidget(title)

        card = Card("Capas")
        self.sliders: dict[str, QSlider] = {}
        for sid, label in LAYERS:
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            s = QSlider()
            s.setRange(0, 100)
            s.setValue(int(round(self._levels.get(sid, 0.0) * 100)))
            s.setAccessibleName(f"Intensidad de {label}")
            self.sliders[sid] = s
            row.addWidget(s, 1)
            card.addLayout(row) if hasattr(card, "addLayout") else card.add(self._wrap(row))
        lay.addWidget(card)

        presets = QHBoxLayout()
        for name in PRESETS:
            b = QPushButton(name)
            b.clicked.connect(lambda _c=False, n=name: self._apply_preset(n))
            presets.addWidget(b)
        presets.addStretch(1)
        lay.addLayout(presets)

        timer_row = QHBoxLayout()
        timer_row.addWidget(QLabel("Timer (min)"))
        self.spin_min = QLineEdit(str(self._timer_min))
        self.spin_min.setFixedWidth(60)
        timer_row.addWidget(self.spin_min)
        timer_row.addWidget(QLabel("Descanso (min)"))
        self.spin_break = QSpinBox()
        self.spin_break.setRange(0, 120)
        self.spin_break.setValue(int(self._break_min))
        timer_row.addWidget(self.spin_break)
        self.btn_start = PrimaryButton("Iniciar sesión")
        self.btn_stop = QPushButton("Parar")
        self.btn_pause = QPushButton("Pausar")
        timer_row.addWidget(self.btn_start)
        timer_row.addWidget(self.btn_pause)
        timer_row.addWidget(self.btn_stop)
        lay.addLayout(timer_row)

        limit_row = QHBoxLayout()
        limit_row.addWidget(QLabel("Límite de nivel"))
        self.limit_edit = QLineEdit(f"{self._limit:.2f}")
        self.limit_edit.setFixedWidth(60)
        limit_row.addWidget(self.limit_edit)
        limit_row.addWidget(QLabel("(0–1, 0 = sin límite)"))
        self.notif_check = QCheckBox("Notificaciones")
        self.notif_check.setChecked(self._notifications)
        self.always_low_check = QCheckBox("Siempre bajo")
        self.always_low_check.setChecked(self._always_low)
        limit_row.addWidget(self.notif_check)
        limit_row.addWidget(self.always_low_check)
        limit_row.addStretch(1)
        lay.addLayout(limit_row)

        self.lbl_status = QLabel("Listo")
        lay.addWidget(self.lbl_status)
        self.lbl_comfort = QLabel("Comodidad: —")
        lay.addWidget(self.lbl_comfort)

        hist_card = Card("Historial local")
        self.lst_hist = QListWidget()
        hist_card.add(self.lst_hist)
        actions = QHBoxLayout()
        self.btn_clear = QPushButton("Vaciar historial")
        self.btn_export = PrimaryButton("Exportar WAV…")
        self.btn_export_csv = QPushButton("Exportar CSV…")
        actions.addWidget(self.btn_clear)
        actions.addWidget(self.btn_export)
        actions.addWidget(self.btn_export_csv)
        actions.addStretch(1)
        hist_card.addLayout(actions) if hasattr(hist_card, "addLayout") else hist_card.add(
            self._wrap(actions)
        )
        lay.addWidget(hist_card, 1)
        lay.addStretch(1)

        self.btn_start.clicked.connect(self._start_session)
        self.btn_stop.clicked.connect(self._stop_session)
        self.btn_pause.clicked.connect(self._toggle_pause)
        self.btn_clear.clicked.connect(self._clear_history)
        self.btn_export.clicked.connect(self._export_mix)
        self.btn_export_csv.clicked.connect(self._export_history_csv)
        self.spin_min.editingFinished.connect(self._save_prefs)
        self.spin_break.valueChanged.connect(self._save_prefs)
        self.limit_edit.editingFinished.connect(self._save_prefs)
        self.notif_check.toggled.connect(self._save_prefs)
        self.always_low_check.toggled.connect(self._on_always_low)
        for sid, s in self.sliders.items():
            s.valueChanged.connect(lambda _v, k=sid: self._on_layers_changed(k))

        self._refresh_history()
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)

    def _db(self):
        return getattr(self.ctx, "db", None)

    def _load_prefs(self) -> None:
        prefs = self._db().list_preferences() if self._db() is not None else {}
        self._levels = {
            sid: float(prefs.get("ambient_levels", {}).get(sid, 0.0)) for sid, _ in LAYERS
        }
        self._limit = float(prefs.get("ambient_limit", 0.5))
        self._timer_min = int(prefs.get("ambient_timer", 0))
        self._notifications = bool(prefs.get("ambient_notifications", True))
        self._always_low = bool(prefs.get("ambient_always_low", False))
        self._break_min = int(prefs.get("ambient_break", 0))
        self._history = list(prefs.get("ambient_history", []))[-100:]

    def _save_prefs(self) -> None:
        db = self._db()
        if db is None:
            return
        db.set_preference(
            "ambient_levels",
            {sid: s.value() / 100.0 for sid, s in self.sliders.items()},
        )
        db.set_preference("ambient_limit", self._limit_from_edit())
        db.set_preference("ambient_timer", self._timer_min)
        db.set_preference("ambient_break", int(self.spin_break.value()))
        db.set_preference("ambient_notifications", self.notif_check.isChecked())
        db.set_preference("ambient_always_low", self.always_low_check.isChecked())

    def _limit_from_edit(self) -> float:
        try:
            self._limit = max(0.0, min(1.0, float(self.limit_edit.text() or 0.5)))
        except ValueError:
            self._limit = 0.5
        return self._limit

    def _timer_min_from_edit(self) -> int:
        try:
            return max(0, int(self.spin_min.text() or 0))
        except ValueError:
            return 0

    def _wrap(self, layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        return w

    def _update_comfort(self) -> None:
        self._limit = self._limit_from_edit()
        peak = max(self._levels.values(), default=0.0)
        cap = self._cap_value(peak)
        if cap > 0.8 or self._limit > 0.75:
            self.lbl_comfort.setText(
                self.tr.t(
                    "Comodidad: alta — reduce el nivel o activa «Siempre bajo»",
                    "Comfort: high — lower the level or enable “Always low”",
                )
            )
            self.lbl_comfort.setStyleSheet("color: #F87171;")
        elif cap <= 0.5:
            self.lbl_comfort.setText(self.tr.t("Comodidad: baja", "Comfort: low"))
            self.lbl_comfort.setStyleSheet("color: #34D399;")
        else:
            self.lbl_comfort.setText(self.tr.t("Comodidad: normal", "Comfort: normal"))
            self.lbl_comfort.setStyleSheet("")

    def _cap_value(self, value: float) -> float:
        limit = self._limit_from_edit()
        always_low = self.always_low_check.isChecked()
        cap = 0.35 if always_low else (1.0 if limit <= 0 else limit)
        return max(0.0, min(1.0, cap, float(value)))

    def _log_gain(self, level: float) -> float:
        """Mapea 0–1 a ganancia con respuesta logarítmica (-18 dB a 0)."""
        v = max(0.0, min(1.0, float(level)))
        if v <= 0.0:
            return 0.0
        return float(10 ** (-18.0 * (1.0 - v) / 20.0))

    def _on_layers_changed(self, sid: str) -> None:
        self._levels[sid] = self.sliders[sid].value() / 100.0
        self._save_prefs()
        if self.ctx.engine.running and not self._stopping:
            # Crossfade suave entre las ganancias actuales y las nuevas por capa.
            self._fade_to([self._levels[k] for k, _ in LAYERS], steps=10)

    def _apply_preset(self, name: str) -> None:
        vals = PRESETS.get(name, {})
        for sid, s in self.sliders.items():
            s.setValue(int(round(vals.get(sid, 0.0) * 100)))
        self._levels = {sid: vals.get(sid, 0.0) for sid, _ in LAYERS}
        self._cancel_fade()
        self._fade_to([self._levels[sid] for sid, _ in LAYERS], steps=18)
        self._update_comfort()
        self.lbl_status.setText(self.tr.translate(f"Preset: {name}"))

    def _set_sources(self, values: list[float]) -> None:
        for sid, value in zip(self.sliders, values, strict=False):
            level = self._cap_value(value)
            self._levels[sid] = level
            try:
                self.ctx.set_mixer_source(sid, self._log_gain(level))
            except Exception:
                pass

    def _set_source_gain(self, sid: str, gain: float) -> None:
        try:
            self.ctx.set_mixer_source(sid, max(0.0, min(1.0, float(gain))))
        except Exception:
            pass

    def _current_gains(self) -> list[float]:
        mixer = getattr(self.ctx, "mixer", None)
        gains: list[float] = []
        try:
            for sid, _ in LAYERS:
                state = mixer.source(sid) if mixer is not None else None
                gains.append(float(state.current_gain) if state is not None else 0.0)
            return gains
        except Exception:
            return [self._log_gain(self._levels.get(sid, 0.0)) for sid, _ in LAYERS]

    def _on_always_low(self, _checked: bool) -> None:
        if self.always_low_check.isChecked():
            self.limit_edit.setText("0.35")
            self._limit = 0.35
        self._save_prefs()

    def _cancel_fade(self) -> None:
        if self._fade_timer.isActive():
            self._fade_timer.stop()
        self._fade_cb = None
        self._fade_index = 0
        self._fade_steps = 0

    def _fade_to(self, values: list[float], steps: int = 12, cb=None) -> None:
        targets = [max(0.0, min(1.0, float(v))) for v in values]
        self._fade_levels = [self._cap_value(v) for v in targets]
        self._fade_from = self._current_gains()
        self._fade_targets = [self._log_gain(level) for level in self._fade_levels]
        self._fade_steps = max(1, steps)
        self._fade_index = 0
        self._fade_cb = cb
        if self._fade_timer.isActive():
            self._fade_timer.stop()
        self._fade_timer.start(40)

    def _fade_step(self) -> None:
        self._fade_index += 1
        t = min(1.0, self._fade_index / self._fade_steps)
        for sid, start, target in zip(
            (sid for sid, _ in LAYERS), self._fade_from, self._fade_targets, strict=False
        ):
            self._set_source_gain(sid, start + (target - start) * t)
        if self._fade_index >= self._fade_steps:
            self._fade_timer.stop()
            self._levels = dict(zip((sid for sid, _ in LAYERS), self._fade_levels, strict=False))
            cb = self._fade_cb
            self._fade_cb = None
            if cb is not None:
                cb()

    def _start_session(self, sleep_mode: bool = False) -> None:
        self._limit = self._limit_from_edit()
        self._timer_min = self._timer_min_from_edit()
        self._save_prefs()
        for sid, slider in self.sliders.items():
            self._levels[sid] = slider.value() / 100.0
        self._start_levels = self._levels.copy()
        self._sleep_mode = sleep_mode
        self._cancel_fade()
        try:
            self.ctx.play_mixer()
        except Exception:
            pass
        self._stopping = False
        self._paused = False
        self._remaining = self._timer_min * 60
        self._break_at = self.spin_break.value() * 60
        self._break_notified = False
        self._session_started = datetime.datetime.now()
        if self._timer is None:
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._fade_to([self._levels[sid] for sid, _ in LAYERS], steps=16)
        self.lbl_status.setText(self.tr.t("Sesión en curso", "Session in progress"))

    def start_sleep(self, minutes: float, break_min: int = 0) -> None:
        """Inicia una sesión de descanso con el preset Sueño."""
        if self._session_started is not None and not self._stopping:
            self.lbl_status.setText(
                self.tr.t("Ya hay una sesión activa", "A session is already active")
            )
            return
        preset = PRESETS.get("Sueño", {})
        for sid, slider in self.sliders.items():
            slider.setValue(int(round(float(preset.get(sid, 0.0)) * 100)))
        self._levels = {sid: float(preset.get(sid, 0.0)) for sid, _ in LAYERS}
        self.spin_min.setText(str(max(1, int(round(float(minutes))))))
        self.spin_break.setValue(max(0, min(120, int(break_min))))
        self._start_session(sleep_mode=True)
        self.lbl_status.setText(
            self.tr.t("Descanso en curso", "Rest session in progress")
        )

    def pause_sleep(self) -> None:
        if self._session_started is not None and not self._stopping and not self._paused:
            self._toggle_pause()

    def resume_sleep(self) -> None:
        if self._paused:
            self._toggle_pause()

    def stop_sleep(self) -> None:
        if self._session_started is not None and not self._stopping:
            self._stop_session()

    def is_sleep_active(self) -> bool:
        return (
            self._sleep_mode
            and self._session_started is not None
            and not self._stopping
            and not self._paused
        )

    def is_sleep_paused(self) -> bool:
        return self._sleep_mode and self._paused and not self._stopping

    def sleep_remaining_s(self) -> float:
        if self._session_started is None or self._stopping:
            return 0.0
        return max(0.0, float(self._remaining))

    def _tick(self) -> None:
        if self._remaining > 0:
            self._remaining -= 1
            if self._break_at > 0:
                self._break_at -= 1
                if self._break_at == 0 and not self._break_notified:
                    self._break_notified = True
                    self._notify("Descanso recomendado")
                    self.lbl_status.setText("Momento de descanso")
                    self._break_at = self.spin_break.value() * 60
                    self._break_notified = False
            cap = 1.0
            if self._remaining <= 300:
                cap = max(0.2, self._remaining / 300.0)
            if cap < 1.0:
                self._set_sources([cap * level for level in self._levels.values()])
            self._update_comfort()
            m, s = divmod(self._remaining, 60)
            self.lbl_status.setText(
                self.tr.t(f"Restante {m:02d}:{s:02d}", f"Remaining {m:02d}:{s:02d}")
            )
            if self._remaining <= 30 and self._remaining % 10 == 0:
                QTimer.singleShot(0, lambda: self._notify("La sesión termina pronto"))
        if self._remaining <= 0:
            self._stop_session(silent=True)

    def _notify(self, message: str = "") -> None:
        if not self.notif_check.isChecked():
            return
        if message:
            self.lbl_status.setText(self.tr.translate(message))
        try:
            from PySide6.QtWidgets import QApplication

            QApplication.beep()
        except Exception:
            pass

    def _toggle_pause(self) -> None:
        if self._paused:
            self._paused = False
            levels = [self._paused_levels.get(sid, self._levels.get(sid, 0.0)) for sid, _ in LAYERS]
            self._levels = {sid: levels[i] for i, (sid, _) in enumerate(LAYERS)}
            if self._timer is not None:
                self._timer.start(1000)
            self._fade_to(levels, steps=12, cb=lambda: self._resume_audio())
            self.lbl_status.setText(self.tr.t("Reanudando", "Resuming"))
        else:
            self._paused = True
            self._paused_levels = self._levels.copy()
            if self._timer is not None:
                self._timer.stop()
            self._fade_to([0.0, 0.0, 0.0, 0.0], steps=8, cb=lambda: self._pause_audio())
            self.lbl_status.setText(self.tr.t("Pausado", "Paused"))

    def _pause_audio(self) -> None:
        try:
            self.ctx.stop_all()
        except Exception:
            pass

    def _resume_audio(self) -> None:
        try:
            self.ctx.play_mixer()
        except Exception:
            pass

    def _stop_session(self, silent: bool = False) -> None:
        if self._stopping:
            return
        self._stopping = True
        if self._timer is not None:
            self._timer.stop()
        if self._session_started is not None:
            duration = int((datetime.datetime.now() - self._session_started).total_seconds())
        else:
            duration = 0
        self._fade_to(
            [0.0, 0.0, 0.0, 0.0], steps=10, cb=lambda: self._finish_stop(silent, duration)
        )

    def _finish_stop(self, silent: bool, duration: int) -> None:
        try:
            self.ctx.stop_all()
        except Exception:
            pass
        self._record_history(duration, silent)
        for sid, level in self._start_levels.items():
            self._levels[sid] = level
        self._set_sources([self._levels[sid] for sid, _ in LAYERS])
        self._session_started = None
        self._sleep_mode = False
        self._stopping = False
        self._paused = False
        if not silent:
            self.lbl_status.setText(self.tr.t("Sesión finalizada", "Session finished"))
        self._save_prefs()

    def _record_history(self, duration: int, silent: bool) -> None:
        if silent and duration <= 0:
            return
        comfort = "bajo" if self._limit <= 0.5 else "normal"
        entry = {
            "ts": datetime.datetime.now().isoformat(timespec="seconds"),
            "duration_s": duration,
            "layers": {sid: self._levels[sid] for sid, _ in LAYERS},
            "comfort": comfort,
        }
        self._history.append(entry)
        self._history = self._history[-100:]
        self._save_history()

    def _save_history(self) -> None:
        db = self._db()
        if db is not None:
            db.set_preference("ambient_history", self._history)

    def _refresh_history(self) -> None:
        self.lst_hist.clear()
        for e in reversed(self._history[-50:]):
            layers = ", ".join(f"{k}:{v:.2f}" for k, v in e.get("layers", {}).items() if v > 0)
            dur = int(e.get("duration_s", 0))
            m, s = divmod(dur, 60)
            self.lst_hist.addItem(f"{e.get('ts', '—')} · {m:02d}:{s:02d} · {layers}")

    def _clear_history(self) -> None:
        self._history.clear()
        self._refresh_history()
        self._save_history()

    def closeEvent(self, event) -> None:
        if self._close_event is not None:
            event.accept()
            return
        self._close_event = event
        if self._timer is not None and self._timer.isActive():
            self._timer.stop()
            self._fade_to([0.0, 0.0, 0.0, 0.0], steps=10, cb=self._finish_close)
        else:
            try:
                self.ctx.stop_all()
            except Exception:
                pass
            event.accept()

    def _finish_close(self) -> None:
        try:
            self.ctx.stop_all()
        except Exception:
            pass
        event = self._close_event
        self._close_event = None
        if event is not None:
            event.accept()

    def _export_mix(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("Exportar mezcla", "Export mix"),
            "mezcla.wav",
            "WAV (*.wav);;MP3 (*.mp3)",
        )
        if not path:
            return
        try:
            if path.lower().endswith(".mp3"):
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                    tmp_path = tmp.name
                try:
                    self.ctx.export_wav(tmp_path)
                    subprocess.run(
                        [
                            "ffmpeg",
                            "-y",
                            "-i",
                            tmp_path,
                            "-codec:a",
                            "libmp3lame",
                            "-qscale:a",
                            "2",
                            path,
                        ],
                        check=True,
                        capture_output=True,
                    )
                finally:
                    try:
                        pathlib.Path(tmp_path).unlink(missing_ok=True)
                    except Exception:
                        pass
            else:
                self.ctx.export_wav(path)
            self.lbl_status.setText(
                self.tr.t(
                    f"Exportado: {pathlib.Path(path).name}",
                    f"Exported: {pathlib.Path(path).name}",
                )
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Exportar", "Export"),
                self.tr.t(f"No se pudo exportar:\n{exc}", f"Could not export:\n{exc}"),
            )

    def _export_history_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr.t("Exportar historial", "Export history"),
            "historial.csv",
            "CSV (*.csv)",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["ts", "duration_s", "rain", "ocean", "wind", "forest", "comfort"])
                for e in self._history:
                    layers = e.get("layers", {})
                    writer.writerow(
                        [
                            e.get("ts", ""),
                            int(e.get("duration_s", 0)),
                            float(layers.get("rain", 0.0)),
                            float(layers.get("ocean", 0.0)),
                            float(layers.get("wind", 0.0)),
                            float(layers.get("forest", 0.0)),
                            e.get("comfort", ""),
                        ]
                    )
            self.lbl_status.setText(
                self.tr.t(
                    f"Historial exportado: {pathlib.Path(path).name}",
                    f"History exported: {pathlib.Path(path).name}",
                )
            )
        except Exception as exc:
            QMessageBox.warning(
                self,
                self.tr.t("Exportar historial", "Export history"),
                self.tr.t(f"No se pudo exportar:\n{exc}", f"Could not export:\n{exc}"),
            )
