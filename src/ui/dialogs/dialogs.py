"""Diálogos secundarios V3 (F7): uno modal cada vez, tema nuevo, sin atajos de seguridad."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..i18n import translator_for


class BaseDialog(QDialog):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self._lay = QVBoxLayout(self)

    def add(self, widget: QWidget) -> None:
        self._lay.addWidget(widget)

    def add_buttons(self, ok_text: str = "Aceptar") -> QDialogButtonBox:
        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        box.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
        box.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        self._lay.addWidget(box)
        return box


class SettingsDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Ajustes generales", parent)
        self.add(QLabel("Nivel máximo permitido (siempre dentro de las guardas de seguridad):"))
        self.spin_max_level = QDoubleSpinBox()
        self.spin_max_level.setRange(0.05, 0.95)
        self.spin_max_level.setSingleStep(0.05)
        self.spin_max_level.setValue(float(ctx.max_level))
        self.spin_max_level.setAccessibleName("Nivel máximo")
        self.add(self.spin_max_level)
        self.cmb_viz = QComboBox()
        self.cmb_viz.setAccessibleName("Modo de visualización")
        for label, value in [
            ("Básico (30 fps)", "basic"),
            ("Profesional (60 fps)", "professional"),
            ("Inmersivo (60 fps)", "immersive"),
        ]:
            self.cmb_viz.addItem(label, value)
        idx = self.cmb_viz.findData(ctx.viz_mode)
        if idx >= 0:
            self.cmb_viz.setCurrentIndex(idx)
        self.add(QLabel("Modo de visualización:"))
        self.add(self.cmb_viz)
        self.chk_reduce = QComboBox()
        self.chk_reduce.addItems(["Animaciones normales", "Reducir animaciones"])
        self.chk_reduce.setAccessibleName("Animaciones")
        self.add(self.chk_reduce)
        self.add(QLabel("Idioma:"))
        self.cmb_lang = QComboBox()
        self.cmb_lang.setAccessibleName("Idioma")
        self.cmb_lang.addItem("Español", "es")
        self.cmb_lang.addItem("English", "en")
        lang = str(getattr(ctx, "language", "es") or "es").lower()
        lang_idx = self.cmb_lang.findData(lang)
        self.cmb_lang.setCurrentIndex(lang_idx if lang_idx >= 0 else 0)
        self.add(self.cmb_lang)

        self.add(QLabel("Tamaño de fuente:"))
        self.spin_font = QSpinBox()
        self.spin_font.setRange(8, 24)
        self.spin_font.setValue(int(getattr(ctx, "font_size", 12)))
        self.spin_font.setAccessibleName("Tamaño de fuente")
        self.add(self.spin_font)

        self.chk_motion = QComboBox()
        self.chk_motion.addItems(["Animaciones normales", "Reducir animaciones"])
        self.chk_motion.setAccessibleName("Animaciones")
        self.chk_motion.setCurrentIndex(1 if getattr(ctx, "reduce_animations", False) else 0)
        self.add(self.chk_motion)

        self.cmb_theme = QComboBox()
        self.cmb_theme.setAccessibleName("Tema")
        self.cmb_theme.addItem("Oscuro", "dark")
        self.cmb_theme.addItem("Claro", "light")
        self.cmb_theme.addItem("Alto contraste", "high_contrast")
        theme = str(
            getattr(
                ctx,
                "theme_name",
                "high_contrast" if getattr(ctx, "high_contrast", False) else "dark",
            )
            or "dark"
        )
        theme_idx = self.cmb_theme.findData(theme)
        self.cmb_theme.setCurrentIndex(theme_idx if theme_idx >= 0 else 0)
        self.add(QLabel("Tema:"))
        self.add(self.cmb_theme)

        self.add(QLabel("El motor de seguridad auditiva no se puede desactivar desde la interfaz."))
        self.add_buttons("Aplicar")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)


class DevicesDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Dispositivos de audio", parent)
        self.ctx = ctx
        self.lbl = QLabel("Consultando dispositivos…")
        self.lbl.setWordWrap(True)
        self.add(self.lbl)
        btn = QPushButton("Refrescar")
        btn.clicked.connect(self.refresh)
        self.add(btn)
        self.tr = translator_for(ctx)
        self.refresh()
        self.add_buttons("Cerrar")
        self.tr.apply_tree(self)

    def refresh(self) -> None:
        try:
            import sounddevice as sd

            devices = sd.query_devices()
            outs = [d["name"] for d in devices if d.get("max_output_channels", 0) > 0]
            ins = [d["name"] for d in devices if d.get("max_input_channels", 0) > 0]
            if not outs and not ins:
                self.lbl.setText(
                    self.tr.t(
                        "No se encontró ningún dispositivo de audio. "
                        "La aplicación sigue funcionando en modo sin salida.",
                        "No audio device was found. "
                        "The application keeps running in no-output mode.",
                    )
                )
                return
            txt = f"Salida ({len(outs)}):\n" + "\n".join(f"· {n}" for n in outs[:12])
            txt += f"\nEntrada ({len(ins)}):\n" + "\n".join(f"· {n}" for n in ins[:12])
            self.lbl.setText(self.tr.translate(txt))
        except Exception as exc:
            self.lbl.setText(
                self.tr.t(
                    f"No se pudieron consultar los dispositivos: {exc}",
                    f"Could not query devices: {exc}",
                )
            )


class SafetyDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Seguridad auditiva", parent)
        snap = {}
        try:
            snap = ctx.engine.safety_snapshot()
        except Exception:
            snap = {}
        lines = [
            "Estado del motor de seguridad (salida digital, en dBFS — nunca dB SPL):",
            f"· En marcha: {snap.get('running', False)}",
            f"· Emergencia: {snap.get('emergency', False)}",
            f"· Nivel actual: {float(snap.get('level', 0.0)):.2f}",
            f"· RMS reciente: {float(snap.get('rms', 0.0)):.4f}",
            f"· Clipping: {snap.get('clipping', False)}",
            f"· Sesión: {float(snap.get('session_elapsed_s', 0.0)):.0f} s",
            "",
            "Limitador de pico a 0.95, guardas de frecuencia 20 Hz–20 kHz,",
            "arranque/parada suaves y parada de emergencia siempre visible.",
            "",
            "Herramienta experimental de generación/análisis/enmascaramiento.",
            "Sin validación audiológica ni afirmaciones médicas.",
            "La salida digital no equivale al sonido medido en el ambiente.",
        ]
        lbl = QLabel("\n".join(lines))
        lbl.setWordWrap(True)
        self.add(lbl)
        self.add_buttons("Cerrar")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)


class SleepDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Modo descanso / temporizador", parent)
        self.add(QLabel("Duración de la sesión (minutos):"))
        self.spin_min = QSpinBox()
        self.spin_min.setRange(1, 480)
        self.spin_min.setValue(30)
        self.spin_min.setAccessibleName("Duración en minutos")
        self.add(self.spin_min)
        self.add(QLabel("Descanso cada (min, 0 = no):"))
        self.spin_break = QSpinBox()
        self.spin_break.setRange(0, 120)
        self.spin_break.setValue(20)
        self.spin_break.setAccessibleName("Intervalo de descanso en minutos")
        self.add(self.spin_break)
        self.add(QLabel("Al terminar, el nivel bajará progresivamente hasta detenerse."))
        self.add_buttons("Iniciar descanso")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)


class ProfileDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Nuevo perfil", parent)
        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("Nombre del perfil")
        self.txt_name.setAccessibleName("Nombre del perfil")
        self.txt_desc = QLineEdit()
        self.txt_desc.setPlaceholderText("Descripción (opcional)")
        self.txt_desc.setAccessibleName("Descripción del perfil")
        self.add(self.txt_name)
        self.add(self.txt_desc)
        self.add_buttons("Guardar perfil")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)


class ExportDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Exportar", parent)
        self.cmb_fmt = QComboBox()
        for label, value in [
            ("WAV (mezcla actual)", "wav"),
            ("MP3 (mezcla actual, requiere ffmpeg)", "mp3"),
            ("Informe JSON", "json"),
            ("Informe CSV", "csv"),
            ("Informe HTML", "html"),
            ("Informe PDF", "pdf"),
        ]:
            self.cmb_fmt.addItem(label, value)
        self.cmb_fmt.setAccessibleName("Formato de exportación")
        self.add(self.cmb_fmt)
        self.add_buttons("Elegir destino…")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)

    def choose(self) -> str:
        fmt = str(self.cmb_fmt.currentData() or "wav")
        filters = {
            "wav": ("mezcla.wav", "WAV (*.wav)"),
            "mp3": ("mezcla.mp3", "MP3 (*.mp3)"),
            "json": ("informe.json", "JSON (*.json)"),
            "csv": ("informe.csv", "CSV (*.csv)"),
            "html": ("informe.html", "HTML (*.html)"),
            "pdf": ("informe.pdf", "PDF (*.pdf)"),
        }
        default_name, file_filter = filters.get(fmt, ("exportacion", "Todos (*)"))
        path, _ = QFileDialog.getSaveFileName(
            self, self.tr.t("Exportar", "Export"), default_name, file_filter
        )
        return path


class GraphicsDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Configuración de gráficos", parent)
        self.add(
            QLabel(
                "Fuente de análisis por defecto: salida digital final "
                "(tras DSP/EQ/volumen/limitador/seguridad)."
            )
        )
        self.cmb_fft = QComboBox()
        self.cmb_fft.setAccessibleName("Tamaño FFT")
        for n in (512, 1024, 2048, 4096, 8192):
            self.cmb_fft.addItem(f"FFT {n}", n)
        idx = self.cmb_fft.findData(int(ctx.bridge.config.n_fft))
        if idx >= 0:
            self.cmb_fft.setCurrentIndex(idx)
        self.add(QLabel("Tamaño de FFT:"))
        self.add(self.cmb_fft)
        self.sld_smooth = QSlider(Qt.Orientation.Horizontal)
        self.sld_smooth.setRange(0, 90)
        self.sld_smooth.setValue(int(float(ctx.bridge.config.smoothing) * 100))
        self.sld_smooth.setAccessibleName("Suavizado espectral")
        self.add(QLabel("Suavizado espectral:"))
        self.add(self.sld_smooth)
        self.add(QLabel("Paleta: degradado V3 cian→azul→violeta por intensidad."))
        self.add_buttons("Aplicar")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)


class HelpDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Ayuda", parent)
        txt = (
            "· Todo gráfico se alimenta de la salida digital final que va al dispositivo.\n"
            "· Cambia de sección sin interrumpir la reproducción; la barra inferior manda.\n"
            "· En el Analizador hay UNA visualización activa a la vez.\n"
            "· La parada de emergencia (roja) detiene todo al instante.\n"
            "· Sin micrófono ni GPU la app funciona igual (fallback QPainter).\n"
            "· Primera vez: elige Mezcla ambiental, baja el nivel y prueba 25 min con descansos.\n"
            "· La app es 100 % local; la descarga de YouTube necesita internet cuando la uses.\n"
            "· Esto es una herramienta experimental: sin validación audiológica."
        )
        self.add(QLabel(txt))
        self.add_buttons("Cerrar")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)


class AboutDialog(BaseDialog):
    def __init__(self, ctx, parent=None) -> None:
        super().__init__("Acerca de", parent)
        self.add(
            QLabel(
                "Acoustic Shield Professional V3 (alpha)\n"
                "100 % local y sin conexión. Diseño e interfaz nuevos.\n"
                "Motor OpenGL único con fallback QPainter."
            )
        )
        self.add_buttons("Cerrar")
        self.tr = translator_for(ctx)
        self.tr.apply_tree(self)
