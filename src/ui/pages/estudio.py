"""Estudio acústico (F6.4): generadores + mezclador real + EQ/filtros + importar/exportar."""

from __future__ import annotations

import pathlib
import subprocess
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ...visualization.fallback import EQ_FREQS, EqWidget
from ...visualization.studio_showcase import EstudioShowcaseWidget
from ..components.widgets import Card, PrimaryButton
from ..i18n import translator_for

MODES = [
    ("white", "Ruido blanco"),
    ("pink", "Ruido rosa"),
    ("brown", "Ruido marrón"),
    ("blue", "Ruido azul"),
    ("grey", "Ruido gris"),
    ("band", "Banda limitada"),
    ("tone", "Tono puro"),
    ("ambient", "Ambiente relajante"),
]
MIXER_SOURCES = [("rain", "Lluvia"), ("ocean", "Océano"), ("wind", "Viento"), ("forest", "Bosque")]


class EstudioPage(QWidget):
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

        title = QLabel("Estudio acústico")
        title.setObjectName("Title")
        lay.addWidget(title)
        tabs = QTabWidget()
        tabs.setAccessibleName("Pestañas del Estudio")
        lay.addWidget(tabs, 1)

        # --- Generadores ---
        gen = QWidget()
        gl = QVBoxLayout(gen)
        gl.setContentsMargins(10, 10, 10, 10)
        gl.setSpacing(10)
        self.visualizer = EstudioShowcaseWidget()
        gl.addWidget(self.visualizer, 3)
        card = Card("Generador")
        self.cmb_mode = QComboBox()
        self.cmb_mode.setAccessibleName("Modo de ruido")
        for value, label in MODES:
            self.cmb_mode.addItem(label, value)
        card.add(self.cmb_mode)
        tone_row = QHBoxLayout()
        self.spin_freq = QSpinBox()
        self.spin_freq.setRange(20, 20000)
        self.spin_freq.setValue(440)
        self.spin_freq.setSuffix(" Hz")
        self.spin_freq.setAccessibleName("Frecuencia del tono")
        self.cmb_wave = QComboBox()
        self.cmb_wave.setAccessibleName("Forma de onda")
        for wv in ("sine", "square", "sawtooth", "triangle"):
            self.cmb_wave.addItem(wv, wv)
        tone_row.addWidget(QLabel("Tono:"))
        tone_row.addWidget(self.spin_freq)
        tone_row.addWidget(self.cmb_wave)
        tone_wrap = QWidget()
        tone_wrap.setLayout(tone_row)
        card.add(tone_wrap)
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(8)
        self.btn_play_gen = PrimaryButton("Reproducir generador")
        self.btn_play_gen.setProperty("compact", True)
        self.btn_stop_gen = QPushButton("■ Detener sonido")
        self.btn_stop_gen.setAccessibleName("Detener sonido")
        self.btn_stop_gen.setProperty("compact", True)
        btn_row.addWidget(self.btn_play_gen, 2)
        btn_row.addWidget(self.btn_stop_gen, 1)
        btn_wrap = QWidget()
        btn_wrap.setLayout(btn_row)
        card.add(btn_wrap)
        gl.addWidget(card)
        gl.addStretch(0)
        tabs.addTab(gen, "Generadores")

        # --- Mezclador ---
        mix = QWidget()
        ml = QVBoxLayout(mix)
        mcard = Card("Mezclador multicanal (camino real de reproducción)")
        self.faders: dict[str, QSlider] = {}
        for sid, label in MIXER_SOURCES:
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(40)
            slider.setAccessibleName(f"Fader {label}")
            self.faders[sid] = slider
            row.addWidget(slider, 1)
            wrap = QWidget()
            wrap.setLayout(row)
            mcard.add(wrap)
        mix_btn_row = QHBoxLayout()
        mix_btn_row.setContentsMargins(0, 0, 0, 0)
        mix_btn_row.setSpacing(8)
        self.btn_play_mix = PrimaryButton("Reproducir mezcla")
        self.btn_play_mix.setProperty("compact", True)
        self.btn_stop_mix = QPushButton("■ Detener sonido")
        self.btn_stop_mix.setAccessibleName("Detener sonido")
        self.btn_stop_mix.setProperty("compact", True)
        mix_btn_row.addWidget(self.btn_play_mix, 2)
        mix_btn_row.addWidget(self.btn_stop_mix, 1)
        mix_btn_wrap = QWidget()
        mix_btn_wrap.setLayout(mix_btn_row)
        mcard.add(mix_btn_wrap)
        ml.addWidget(mcard)
        ml.addStretch(1)
        tabs.addTab(mix, "Mezclador")

        # --- EQ / Filtros ---
        eqp = QWidget()
        el = QVBoxLayout(eqp)
        self.eq_widget = EqWidget([(f, 0.0) for f in EQ_FREQS])
        self.eq_widget.setAccessibleName("EQ interactivo")
        el.addWidget(self.eq_widget, 1)
        filt = Card("Filtros (cadena DSP real)")
        frow = QHBoxLayout()
        self.cmb_filter = QComboBox()
        self.cmb_filter.setAccessibleName("Tipo de filtro")
        for label, value in [
            ("Ninguno", ""),
            ("Paso bajo", "lowpass"),
            ("Paso alto", "highpass"),
            ("Paso banda", "bandpass"),
        ]:
            self.cmb_filter.addItem(label, value)
        self.spin_filter_hz = QSpinBox()
        self.spin_filter_hz.setRange(20, 20000)
        self.spin_filter_hz.setValue(4000)
        self.spin_filter_hz.setSuffix(" Hz")
        self.spin_filter_hz.setAccessibleName("Frecuencia del filtro")
        frow.addWidget(self.cmb_filter)
        frow.addWidget(self.spin_filter_hz)
        self.btn_filter = QPushButton("Aplicar filtro")
        frow.addWidget(self.btn_filter)
        fwrap = QWidget()
        fwrap.setLayout(frow)
        filt.add(fwrap)
        el.addWidget(filt)
        tabs.addTab(eqp, "EQ / Filtros")

        # --- TTS ---
        tts = QWidget()
        tl = QVBoxLayout(tts)
        tcard = Card("Texto a voz")
        self.txt_tts = QLineEdit()
        self.txt_tts.setPlaceholderText("Texto para sintetizar…")
        tcard.add(self.txt_tts)
        trow = QHBoxLayout()
        self.cmb_tts_lang = QComboBox()
        for code, label in [
            ("en-us", "English"),
            ("es", "Spanish"),
            ("de", "German"),
            ("fr", "French"),
        ]:
            self.cmb_tts_lang.addItem(label, code)
        trow.addWidget(self.cmb_tts_lang)
        self.btn_tts = PrimaryButton("Sintetizar WAV…")
        trow.addWidget(self.btn_tts)
        _trow_wrap = QWidget()
        _trow_wrap.setLayout(trow)
        tcard.add(_trow_wrap)
        tl.addWidget(tcard)
        tl.addStretch(1)
        tabs.addTab(tts, "TTS")

        # --- Importar / Exportar ---
        io = QWidget()
        il = QVBoxLayout(io)
        icard = Card("Archivos")
        self.lbl_file = QLabel("Sin archivo seleccionado")
        self.lbl_file.setObjectName("Dim")
        icard.add(self.lbl_file)
        self.btn_file = QPushButton("Reproducir archivo de audio…")
        self.btn_export = PrimaryButton("Exportar WAV…")
        icard.add(self.btn_file)
        icard.add(self.btn_export)
        il.addWidget(icard)
        il.addStretch(1)
        tabs.addTab(io, "Importar / Exportar")

        self.btn_play_gen.clicked.connect(self._play_generator)
        self.btn_stop_gen.clicked.connect(self.ctx.stop_all)
        self.btn_play_mix.clicked.connect(self._play_mixer)
        self.btn_stop_mix.clicked.connect(self.ctx.stop_all)
        self.btn_filter.clicked.connect(self._apply_filter)
        self.btn_file.clicked.connect(self._play_file)
        self.btn_export.clicked.connect(self._export_wav)
        self.btn_tts.clicked.connect(self._synthesize_tts)
        self.eq_widget.eq_changed.connect(lambda bands: ctx.set_eq(bands))
        for sid, slider in self.faders.items():
            slider.valueChanged.connect(lambda v, s=sid: ctx.set_mixer_source(s, v / 100.0))
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)

    # -- API para MainWindow ---------------------------------------------------
    def feed(self, snapshot, history=None) -> None:
        """Actualiza el visualizador inmersivo y el EQ con el tap real."""
        self.visualizer.update_data(snapshot, history)
        self.eq_widget.update_data(snapshot, history)

    def _play_generator(self) -> None:
        mode = str(self.cmb_mode.currentData())
        if mode == "tone":
            self.ctx.play_tone(float(self.spin_freq.value()), str(self.cmb_wave.currentData()))
        else:
            self.ctx.play_generator(mode)

    def _play_mixer(self) -> None:
        for sid, slider in self.faders.items():
            try:
                self.ctx.set_mixer_source(sid, slider.value() / 100.0)
            except Exception:
                pass
        self.ctx.play_mixer()

    def _apply_filter(self) -> None:
        kind = str(self.cmb_filter.currentData() or "")
        if not kind:
            self.ctx.set_filters([])
        elif kind == "bandpass":
            hz = float(self.spin_filter_hz.value())
            self.ctx.set_filters([(kind, max(20.0, hz * 0.5), min(20000.0, hz * 2.0))])
        else:
            self.ctx.set_filters([(kind, float(self.spin_filter_hz.value()))])

    def _play_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr.t("Reproducir archivo de audio", "Play audio file"),
            "",
            self.tr.t(
                "Audio (*.wav *.mp3 *.flac *.ogg);;Todos (*)",
                "Audio (*.wav *.mp3 *.flac *.ogg);;All (*)",
            ),
        )
        if path:
            self.lbl_file.setText(path)
            self.ctx.play_file(path)

    def _export_wav(self) -> None:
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
                    pathlib.Path(tmp_path).unlink(missing_ok=True)
            else:
                self.ctx.export_wav(path)
            self.lbl_file.setText(
                self.tr.t(
                    f"Exportado: {pathlib.Path(path).name}",
                    f"Exported: {pathlib.Path(path).name}",
                )
            )
        except Exception as exc:
            self.lbl_file.setText(self.tr.t(f"Error al exportar: {exc}", f"Export error: {exc}"))

    def _synthesize_tts(self) -> None:
        from ...audio.tts import synthesize

        text = self.txt_tts.text().strip()
        if not text:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.tr.t("WAV de voz", "Speech WAV"), "voz.wav", "WAV (*.wav)"
        )
        if not path:
            return
        voice = str(self.cmb_tts_lang.currentData() or "en-us")
        if synthesize(text, path, voice=voice):
            self.ctx.play_file(path)
