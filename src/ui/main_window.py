"""Shell V3 (F6.1/F6.2): nav 5 secciones (Dashboard por defecto) + reproductor persistente + emergencia.

Diseño 100 % nuevo: barra superior compacta, navegación lateral, área central
`QStackedWidget` y barra inferior persistente siempre visible. El estado del
transporte se lee del motor real (nunca un bool local del bridge).
"""

from __future__ import annotations

import dataclasses
import json
import pathlib
import subprocess
import sys
import tempfile
import time

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..acoustic_mixer import AcousticMixer
from ..core.config import AppConfig
from ..i18n import load_translations
from ..lab import HistoryManager, ResearchEngine
from ..persistence import Database
from ..profiles import ProfileManager
from ..sleep import SleepModeEngine
from ..sound_library import SoundItem, SoundLibraryManager
from ..safety_engine.safety import SafetyConfig
from ..visualization import TapBridge, probe
from ..visualization.capabilities import apply_surface_format
from ..visualization.render_scheduler import RenderScheduler
from .components.widgets import Badge, CompactMeter, DangerButton, PrimaryButton
from .dialogs import (
    AboutDialog,
    DevicesDialog,
    ExportDialog,
    GraphicsDialog,
    HelpDialog,
    ProfilesDialog,
    SafetyDialog,
    SettingsDialog,
    SleepDialog,
)
from .i18n import Translator, normalize_lang
from .pages import (
    AmbientPage,
    AnalizadorPage,
    BibliotecaPage,
    BibliotecaVideosPage,
    DashboardPage,
    EstudioPage,
    LaboratorioPage,
    PatentsPage,
    ResearchPage,
    SafetyPage,
    SimulatorPage,
    SourcesPage,
)
from .themes.theme import apply_theme

SECTIONS = [
    "Dashboard",
    "Estudio acústico",
    "Analizador acústico",
    "Biblioteca",
    "Biblioteca Videos",
    "Laboratorio",
    "Mezcla ambiental",
    "Investigación",
    "Patentes",
    "Fuentes",
    "Simulador experimental",
    "Seguridad auditiva",
]
EQ_DEFAULT = [
    (31.0, 0.0),
    (62.0, 0.0),
    (125.0, 0.0),
    (250.0, 0.0),
    (500.0, 0.0),
    (1000.0, 0.0),
    (2000.0, 0.0),
    (4000.0, 0.0),
    (8000.0, 0.0),
    (16000.0, 0.0),
]


class MainWindow(QMainWindow):
    def __init__(
        self,
        engine=None,
        fake_audio: bool = False,
        force_fallback: bool | None = None,
        db_path: str | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Acoustic Shield Professional V3")
        self.resize(1280, 800)
        apply_surface_format()
        self.fake_audio = bool(fake_audio)
        self._caps = probe(force_fallback)
        self.use_opengl = bool(self._caps.use_opengl and not force_fallback)

        self.safety_config = self._load_safety_config()
        self.max_level = float(self.safety_config.max_level)
        # --- servicios -------------------------------------------------------
        if engine is None:
            from ..audio.engine import AudioEngine

            engine = AudioEngine(safety_config=self.safety_config)
        self.engine = engine
        self.bridge = TapBridge()
        self.bridge.attach(self.engine)
        self.bridge.start_worker()
        self.mixer = AcousticMixer(sample_rate=int(self.engine.sample_rate))
        for sid in ("rain", "ocean", "wind", "forest"):
            self.mixer.add_source(sid, intensity=0.4, enabled=False)
        self.profiles = ProfileManager()
        self._profiles_path = pathlib.Path("data") / "profiles.json"
        if self._profiles_path.exists():
            try:
                self.profiles = ProfileManager.load(str(self._profiles_path))
            except Exception:
                pass
        self.library = SoundLibraryManager()
        self.library.seed_categories()
        if not any(c.id == "importados" for c in self.library.categories()):
            self.library.add_category("Importados", "Archivos añadidos por el usuario")
        try:
            lib_path = pathlib.Path("data") / "sound_library.json"
            if lib_path.exists():
                self.library = SoundLibraryManager.load(str(lib_path))
                if not any(c.id == "importados" for c in self.library.categories()):
                    self.library.add_category("Importados", "Archivos añadidos por el usuario")
        except Exception:
            pass
        self.research = ResearchEngine()
        self.sleep_engine = SleepModeEngine(sample_rate=int(self.engine.sample_rate))
        self._db_path = db_path
        self.db: Database | None = None
        if db_path:
            try:
                self.db = Database(db_path)
            except Exception:
                self.db = None
        self.history = HistoryManager(self.db, self.research)

        self._source_label = "—"
        self._profile_name = "—"
        self._level = 0.3
        self._font_size = 12
        self._reduce_animations = False
        self._high_contrast = False
        self._light_theme = False
        self.theme_name = "dark"
        self.language = "es"
        self._lang = "es"
        self._eq = list(EQ_DEFAULT)
        self._filters: list = []
        self._adaptive = False
        self.mic_consented = False
        self.max_level = 0.95
        self.viz_mode = "professional"
        self.current_lab_session_id = ""
        self._started_at: float | None = None
        self._stop_after_s: float | None = None
        self._duration_s: float | None = None
        self._stop_timer: QTimer | None = None
        self.translator = Translator("es", self)
        self.tr = self.translator

        # --- layout ------------------------------------------------------------
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_topbar())

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        nav_row = QHBoxLayout()
        nav_row.setContentsMargins(0, 0, 0, 0)
        nav_row.setSpacing(0)
        nav_row.addWidget(self._build_nav())
        self.stack = QStackedWidget()
        self.stack.setAccessibleName("Secciones principales")
        self.page_dashboard = DashboardPage(self)
        self.page_estudio = EstudioPage(self)
        self.page_analizador = AnalizadorPage(self)
        self.page_biblioteca = BibliotecaPage(self)
        self.page_biblioteca_videos = BibliotecaVideosPage(self)
        self.page_laboratorio = LaboratorioPage(self)
        self.page_ambient = AmbientPage(self)
        self.page_research = ResearchPage(self)
        self.page_patents = PatentsPage(self)
        self.page_sources = SourcesPage(self)
        self.page_simulator = SimulatorPage(self)
        self.page_safety = SafetyPage(self)
        for page in (
            self.page_dashboard,
            self.page_estudio,
            self.page_analizador,
            self.page_biblioteca,
            self.page_biblioteca_videos,
            self.page_laboratorio,
            self.page_ambient,
            self.page_research,
            self.page_patents,
            self.page_sources,
            self.page_simulator,
            self.page_safety,
        ):
            self.stack.addWidget(page)
        nav_row.addWidget(self.stack, 1)
        bl.addLayout(nav_row, 1)
        root.addWidget(body, 1)

        self._scheduler = RenderScheduler(self._render_tick, self)
        self._scheduler.set_mode(self.viz_mode)
        self._scheduler.set_visible_check(lambda: self.isVisible())
        self._scheduler.start()

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(90)
        self._refresh_timer.timeout.connect(self._on_refresh_timer)
        self._refresh_timer.start()

        self._apply_viz_mode()
        if self.db is not None:
            self._font_size = int(self.db.get_preference("font_size", 12) or 12)
            self._reduce_animations = bool(self.db.get_preference("reduce_animations", False))
            self._high_contrast = bool(self.db.get_preference("high_contrast", False))
            saved_theme = str(self.db.get_preference("theme", "") or "")
            if saved_theme not in ("dark", "light", "high_contrast"):
                saved_theme = "high_contrast" if self._high_contrast else "dark"
            self.theme_name = saved_theme
            self._high_contrast = saved_theme == "high_contrast"
            self._light_theme = saved_theme == "light"
            apply_theme(
                QApplication.instance(),
                self._reduce_animations,
                self._high_contrast,
                self._light_theme,
            )
            QApplication.setFont(QFont(self.font().family(), self._font_size))
            if self._reduce_animations:
                self._scheduler.set_fps(15)
            saved_lang = str(self.db.get_preference("language", "es") or "es").lower()
            self._on_lang_changed(saved_lang if saved_lang in ("es", "en") else "es")
        self._sync_transport()
        self.translator.apply_tree(self)

    # -- construcción ------------------------------------------------------------
    def _build_topbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("TopBar")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(6)

        title = QLabel("Acoustic Shield Pro V3")
        title.setObjectName("Title")
        title.setStyleSheet("font-size: 13px;")
        lay.addWidget(title)

        badge = Badge(self._caps.summary())
        badge.setAccessibleName("Renderer gráfico activo")
        badge.setStyleSheet("font-size: 10px; padding: 2px 6px;")
        lay.addWidget(badge)

        lay.addSpacing(6)

        self.btn_play_pause = PrimaryButton("▶ Reproducir")
        self.btn_play_pause.setAccessibleName("Reproducir o pausar")
        self.btn_play_pause.setStyleSheet(
            "QPushButton#Primary { background-color: #38BDF8; color: #080B12; font-weight: 600;"
            " padding: 4px 8px; font-size: 11px; border-radius: 6px; }"
            "QPushButton#Primary:hover { background-color: #00D9FF; }"
        )
        lay.addWidget(self.btn_play_pause)

        self.btn_stop = QPushButton("■ Detener")
        self.btn_stop.setAccessibleName("Detener")
        self.btn_stop.setStyleSheet(
            "QPushButton { background-color: #151D2B; color: #E2E8F0; border: 1px solid #1E2A3D;"
            " border-radius: 6px; padding: 4px 8px; font-size: 11px; }"
            "QPushButton:hover { border-color: #38BDF8; }"
        )
        lay.addWidget(self.btn_stop)

        self.lbl_source = QLabel("Fuente: —")
        self.lbl_source.setObjectName("Dim")
        self.lbl_source.setStyleSheet("font-size:11px;")
        self.lbl_source.setMinimumWidth(90)
        lay.addWidget(self.lbl_source)

        self.lbl_session = QLabel("Sesión 00:00")
        self.lbl_session.setObjectName("Dim")
        self.lbl_session.setStyleSheet("font-size:11px;")
        lay.addWidget(self.lbl_session)

        self.lbl_sleep = QLabel("")
        self.lbl_sleep.setObjectName("Dim")
        self.lbl_sleep.setStyleSheet("font-size:11px;")
        lay.addWidget(self.lbl_sleep)

        lbl_level = QLabel("Nivel")
        lbl_level.setStyleSheet("font-size:11px; color: #94A3B8;")
        lay.addWidget(lbl_level)

        self.sld_level = QSlider(Qt.Orientation.Horizontal)
        self.sld_level.setRange(0, 100)
        self.sld_level.setValue(30)
        self.sld_level.setFixedWidth(90)
        self.sld_level.setAccessibleName("Volumen")
        lay.addWidget(self.sld_level)

        self.meter = CompactMeter()
        self.meter.setFixedWidth(80)
        self.meter.setFixedHeight(8)
        lay.addWidget(self.meter)

        self.cmb_viz = QComboBox()
        self.cmb_viz.setAccessibleName("Modo de visualización")
        self.cmb_viz.setStyleSheet("padding:3px 6px; font-size:11px;")
        self.cmb_viz.setFixedWidth(110)
        for label, value in [
            ("Básico", "basic"),
            ("Profesional", "professional"),
            ("Inmersivo", "immersive"),
        ]:
            self.cmb_viz.addItem(label, value)
        lay.addWidget(self.cmb_viz)

        self.cmb_lang = QComboBox()
        self.cmb_lang.setAccessibleName("Idioma")
        self.cmb_lang.setFixedWidth(90)
        self.cmb_lang.addItem("ES", "es")
        self.cmb_lang.addItem("EN", "en")
        lay.addWidget(self.cmb_lang)

        self.btn_emergency = DangerButton("⛔ EMERGENCIA")
        self.btn_emergency.setStyleSheet(
            "QPushButton#Danger { background-color: transparent; color: #F87171; border: 1px solid #F87171;"
            " font-weight: 700; padding: 4px 8px; font-size: 11px; border-radius: 6px; }"
            "QPushButton#Danger:hover { background-color: #F87171; color: #080B12; }"
        )
        lay.addWidget(self.btn_emergency)

        lay.addStretch(1)

        self._options_menu = QMenu(self)
        self._options_menu.setAccessibleName("Opciones")
        # Evita que el popup quede detrás cuando la ventana está en pantalla completa.
        self._options_menu.setWindowFlags(
            self._options_menu.windowFlags() | Qt.WindowType.WindowStaysOnTopHint
        )
        for text, name in [
            ("Ajustes", "settings"),
            ("Dispositivos", "devices"),
            ("Seguridad", "safety"),
            ("Descanso", "sleep"),
            ("Gráficos", "graphics"),
            ("Ayuda", "help"),
            ("Acerca de", "about"),
        ]:
            self._options_menu.addAction(text, lambda _c=False, n=name: self.open_dialog(n))
        act = self._options_menu.addAction("Reiniciar programa")
        act.triggered.connect(self._restart_app)
        self.btn_menu = QPushButton("☰")
        self.btn_menu.setAccessibleName("Abrir menú de opciones")
        self.btn_menu.setToolTip(
            "Ajustes, dispositivos, seguridad, descanso, gráficos, ayuda y acerca de"
        )
        self.btn_menu.setFixedSize(36, 30)
        self.btn_menu.setStyleSheet("font-size: 18px; padding: 0px;")
        self.btn_menu.clicked.connect(self._show_options_menu)
        lay.addWidget(self.btn_menu)

        self.btn_play_pause.clicked.connect(self._on_play_pause)
        self.btn_stop.clicked.connect(self.stop_all)
        self.btn_emergency.clicked.connect(self.emergency_stop)
        self.sld_level.valueChanged.connect(self._on_level_changed)
        self.cmb_viz.currentTextChanged.connect(lambda _t: self._apply_viz_mode())
        self.cmb_lang.currentIndexChanged.connect(
            lambda _i: self._on_lang_changed(str(self.cmb_lang.currentData() or "es"))
        )
        return bar

    def _show_options_menu(self) -> None:
        btn = self.btn_menu
        menu = self._options_menu
        # Alinear a la derecha del botón para que no se salga de pantalla.
        x = btn.width() - menu.sizeHint().width()
        pos = btn.mapToGlobal(QPoint(x, btn.height()))
        # En pantalla completa (Windows/Qt) el popup puede quedar detrás de la ventana.
        menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        menu.exec(pos)

    def _build_nav(self) -> QWidget:
        nav = QWidget()
        nav.setObjectName("NavBar")
        nav.setFixedWidth(180)
        lay = QVBoxLayout(nav)
        lay.setContentsMargins(0, 8, 0, 8)
        self._nav_buttons: list[QPushButton] = []
        for i, name in enumerate(SECTIONS):
            btn = QPushButton(name)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setChecked(i == 0)
            btn.setAccessibleName(f"Ir a {name}")
            btn.clicked.connect(lambda _c=False, idx=i: self.goto(idx))
            self._nav_buttons.append(btn)
            lay.addWidget(btn)
        lay.addStretch(1)
        return nav

    # -- navegación ---------------------------------------------------------------
    def goto(self, index: int) -> None:
        idx = max(0, min(len(SECTIONS) - 1, int(index)))
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self._nav_buttons):
            btn.setChecked(i == idx)
        if idx == 5:
            self.page_laboratorio.refresh()
        for name in (
            "page_ambient",
            "page_research",
            "page_patents",
            "page_sources",
            "page_simulator",
            "page_safety",
        ):
            page = getattr(self, name, None)
            refresh = getattr(page, "refresh", None)
            if callable(refresh):
                refresh()
        try:
            self.tr.apply_tree(self)
        except Exception:
            pass

    # -- reproducción (ctx para las páginas) --------------------------------------
    def _start_engine(self, mode: str, freq: float | None = None, waveform: str = "sine") -> bool:
        try:
            self.engine.start(
                mode=mode,
                level=self._level,
                eq=list(self._eq),
                adaptive=self._adaptive,
                device=None,
                freq=freq,
                waveform=waveform,
                filters=list(self._filters),
                fake=self.fake_audio,
            )
        except Exception as exc:  # dispositivo/parámetros: error visible y recuperable
            QMessageBox.warning(
                self,
                self.tr.t("Audio", "Audio"),
                self.tr.t(
                    f"No se pudo iniciar la reproducción:\n{exc}",
                    f"Could not start playback:\n{exc}",
                ),
            )
            self._sync_transport()
            return False
        self._started_at = time.perf_counter()
        self.bridge.reset()
        self._schedule_stop()
        return True

    def _cancel_stop_timer(self) -> None:
        if self._stop_timer is not None:
            try:
                self._stop_timer.stop()
            except Exception:
                pass
            self._stop_timer = None

    def _schedule_stop(self) -> None:
        self._cancel_stop_timer()
        delay = None
        if self._stop_after_s is not None:
            delay = float(self._stop_after_s)
        elif self._duration_s is not None:
            delay = float(self._duration_s)
        if delay is not None and delay > 0:
            self._stop_timer = QTimer(self)
            self._stop_timer.setSingleShot(True)
            self._stop_timer.timeout.connect(self.stop_all)
            self._stop_timer.start(int(delay * 1000))

    def set_stop_after(self, seconds: float | None) -> None:
        """Parada programada tras `seconds` (None desactiva)."""
        self._stop_after_s = None if seconds is None else max(0.0, float(seconds))
        if self.engine.running:
            self._schedule_stop()

    def set_duration(self, seconds: float | None) -> None:
        """Duración de sesión tras la cual se detiene (None desactiva)."""
        self._duration_s = None if seconds is None else max(0.0, float(seconds))
        if self.engine.running:
            self._schedule_stop()

    def play_generator(self, mode: str) -> None:
        self.engine.set_mixer(None)
        self.engine.set_file_path(None)
        self._source_label = f"Generador · {mode}"
        self._start_engine(mode)

    def play_tone(self, freq: float, waveform: str = "sine") -> None:
        self.engine.set_mixer(None)
        self.engine.set_file_path(None)
        self._source_label = f"Tono · {freq:.0f} Hz ({waveform})"
        self._start_engine("tone", freq=freq, waveform=waveform)

    def play_mixer(self) -> None:
        self.engine.set_file_path(None)
        self.engine.set_mixer(self.mixer)
        self._source_label = "Mezclador acústico"
        self._start_engine("white")

    def play_file(self, path: str) -> None:
        self.engine.set_mixer(None)
        self.engine.set_file_path(str(path))
        self._source_label = f"Archivo · {pathlib.Path(str(path)).name}"
        self._start_engine("white")

    def analyze_file(self, path: str) -> None:
        self.play_file(path)
        self.page_analizador.set_source_label("Archivo (salida final tras DSP)")

    def play_selected_for_analysis(self, kind: str, eid: str) -> None:
        if kind == "profile":
            prof = self.profiles.get(eid) if self.profiles else None
            if prof is not None:
                self.apply_profile(prof)
                return
        self.play_generator("white")

    def apply_profile(self, profile) -> None:
        self._profile_name = str(getattr(profile, "name", "—"))
        try:
            eq = getattr(profile, "eq", None)
            bands: list[tuple[float, float]] | None = None
            if isinstance(eq, dict):
                raw_bands = eq.get("bands")
                if isinstance(raw_bands, list):
                    bands = [(float(f), float(g)) for f, g in raw_bands]
                elif eq:
                    try:
                        bands = [(float(f), float(g)) for f, g in eq.items()]
                    except (TypeError, ValueError):
                        bands = None
            if bands:
                self.set_eq(bands)
        except Exception:
            pass
        try:
            props = getattr(profile, "proportions", {}) or {}
            for sid, v in props.items():
                self.set_mixer_source(str(sid), float(v))
        except Exception:
            pass
        self.play_mixer()
        self._profile_name = str(getattr(profile, "name", "—"))

    def save_profiles(self) -> None:
        self.profiles.save(str(self._profiles_path))

    def _on_play_pause(self) -> None:
        if not self.engine.running:
            self.play_generator("white")
        elif self.engine.is_paused:
            self.engine.resume()
        else:
            self.engine.pause()
        self._sync_transport()

    def stop_all(self) -> None:
        self._cancel_stop_timer()
        try:
            self.sleep_engine.stop()
        except Exception:
            pass
        self.engine.stop()
        self.bridge.reset()
        self._started_at = None
        self._sync_transport()

    def emergency_stop(self) -> None:
        self._cancel_stop_timer()
        try:
            self.sleep_engine.stop()
        except Exception:
            pass
        self.engine.emergency_stop()
        self.bridge.reset()
        self._started_at = None
        self._sync_transport()

    def set_level(self, value: float) -> None:
        v = max(0.0, min(float(self.max_level), float(value)))
        self._level = v
        self.engine.set_level(v)
        self.sld_level.blockSignals(True)
        self.sld_level.setValue(int(round(v * 100)))
        self.sld_level.blockSignals(False)

    def _on_level_changed(self, value: int) -> None:
        self.set_level(value / 100.0)

    def _on_lang_changed(self, lang: str) -> None:
        lang = normalize_lang(lang)
        self._lang = lang
        self.language = lang
        if hasattr(self, "cmb_lang"):
            idx = self.cmb_lang.findData(lang)
            if idx >= 0 and self.cmb_lang.currentIndex() != idx:
                self.cmb_lang.blockSignals(True)
                self.cmb_lang.setCurrentIndex(idx)
                self.cmb_lang.blockSignals(False)
        if self.db is not None:
            try:
                self.db.set_preference("language", lang)
            except Exception:
                pass
        if getattr(self, "translator", None) is None:
            self.translator = Translator(lang, self)
            self.tr = self.translator
        self.translator.set_language(lang)
        try:
            self.translator.apply_tree(self)
        except Exception:
            pass
        # Navegación: el idioma inglés conserva los rótulos canónicos (Home…).
        if hasattr(self, "_nav_buttons"):
            if lang == "en":
                import pathlib

                xml = pathlib.Path(__file__).resolve().parent.parent.parent / "docs" / "i18n" / "Translations.xml"
                table = (load_translations(str(xml)).get("en", {}) if xml.exists() else {}) or {}
                keys = [
                    "home",
                    "estudio",
                    "analizador",
                    "biblioteca",
                    "biblioteca_videos",
                    "laboratorio2",
                    "ambient",
                    "research",
                    "patents",
                    "sources",
                    "simulator",
                    "safety",
                ]
                for btn, key, fallback in zip(self._nav_buttons, keys, SECTIONS, strict=False):
                    btn.setText(table.get(key) or self.tr.translate(fallback))
                    btn.setAccessibleName(
                        self.tr.t(
                            f"Ir a {table.get(key) or fallback}",
                            f"Go to {table.get(key) or fallback}",
                        )
                    )
            else:
                for btn, label in zip(self._nav_buttons, SECTIONS, strict=False):
                    btn.setText(label)
                    btn.setAccessibleName(f"Ir a {label}")
        try:
            self._sync_transport()
        except Exception:
            pass
        for name in (
            "page_dashboard",
            "page_estudio",
            "page_analizador",
            "page_biblioteca",
            "page_biblioteca_videos",
            "page_ambient",
            "page_research",
            "page_patents",
            "page_sources",
            "page_simulator",
            "page_safety",
            "page_laboratorio",
        ):
            page = getattr(self, name, None)
            if page is not None:
                try:
                    self.translator.apply_tree(page)
                except Exception:
                    pass

    def _restart_app(self) -> None:
        try:
            subprocess.Popen([sys.executable, "main.py"])
        except Exception:
            return
        self.close()

    def set_eq(self, bands) -> None:
        self._eq = [(float(f), float(g)) for f, g in bands]
        self.engine.set_eq(list(self._eq))
        try:
            self.page_estudio.eq_widget.set_bands(list(self._eq))
        except Exception:
            pass

    def set_filters(self, filters) -> None:
        self._filters = list(filters or [])
        self.engine.set_filters(list(self._filters))

    def set_mixer_source(self, source_id: str, intensity: float) -> None:
        v = max(0.0, min(1.0, float(intensity)))
        try:
            if self.mixer.source(source_id) is None:
                self.mixer.add_source(source_id, intensity=v, enabled=v > 0)
            else:
                self.mixer.set_source_intensity(source_id, v)
                self.mixer.set_source_enabled(source_id, v > 0)
        except Exception:
            pass
        if self.engine.running:
            self.engine.set_mixer(self.mixer)

    def set_adaptive(self, enabled: bool) -> None:
        """Adaptativo con micrófono solo tras consentimiento explícito (F10.3)."""
        if enabled and not self.mic_consented:
            answer = QMessageBox.question(
                self,
                self.tr.t("Consentimiento de micrófono", "Microphone consent"),
                self.tr.t(
                    "El modo adaptativo abre el micrófono para medir el ambiente.\n"
                    "¿Autorizas el acceso al micrófono?",
                    "Adaptive mode opens the microphone to measure the environment.\n"
                    "Do you authorize microphone access?",
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.mic_consented = True
        self._adaptive = bool(enabled)
        self.engine.set_adaptive(bool(enabled))

    def set_max_level(self, value: float) -> None:
        self.max_level = max(0.05, min(0.95, float(value)))
        try:
            cfg = self.engine.safety.config
            cfg.max_level = self.max_level
        except Exception:
            pass

    def set_analysis_fft(self, n_fft: int, smoothing: float | None = None) -> None:
        import dataclasses

        updates = {"n_fft": int(n_fft)}
        if smoothing is not None:
            updates["smoothing"] = float(smoothing)
        self.bridge.config = dataclasses.replace(self.bridge.config, **updates)

    def _safety_path(self) -> pathlib.Path:
        return pathlib.Path("data") / "safety.json"

    def _load_safety_config(self) -> SafetyConfig:
        path = self._safety_path()
        if not path.exists():
            return SafetyConfig()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            fields = {f.name for f in dataclasses.fields(SafetyConfig)}
            return SafetyConfig(**{k: v for k, v in data.items() if k in fields})
        except Exception:
            return SafetyConfig()

    def _save_safety_config(self) -> None:
        path = self._safety_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(dataclasses.asdict(self.safety_config), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    # -- biblioteca / laboratorio ---------------------------------------------------
    def add_library_file(self, path: str) -> bool:
        item = SoundItem(
            id=f"file-{int(time.time() * 1000)}",
            name=pathlib.Path(path).name,
            category_id="importados",
            license="Usuario",
            license_url="Archivo local añadido por el usuario",
            path=str(path),
        )
        self.library.add_item(item)
        try:
            self.library.save(str(pathlib.Path("data") / "sound_library.json"))
        except Exception:
            pass
        return True

    def start_ab_session(self):
        session = self.research.start_session("Perfil A", "Perfil B")
        self.current_lab_session_id = str(getattr(session, "id", "") or "")
        return session

    def export_report(self, path: str) -> str:
        from ..reports import (
            build_report_from_engine,
            export_csv,
            export_html,
            export_json,
            generate_pdf,
        )

        report = build_report_from_engine(self.research, title="Informe AcousticShield V3")
        suffix = pathlib.Path(str(path)).suffix.lower()
        if suffix == ".csv":
            export_csv(report, str(path))
        elif suffix == ".json":
            export_json(report, str(path))
        elif suffix in (".html", ".htm"):
            export_html(report, str(path))
        elif suffix == ".pdf":
            generate_pdf(report, str(path))
        else:
            raise ValueError("Formato de informe no soportado: use .csv, .json, .html o .pdf")
        return str(path)

    def export_wav(self, path: str) -> str:
        mode = self.engine.get_mode() if hasattr(self.engine, "get_mode") else "white"
        return self.engine.export_wav(str(path), mode, self._level, 5.0)

    def export_mix(self, path: str, fmt: str | None = None) -> str:
        """Exporta la mezcla actual a WAV o MP3 (MP3 opcional mediante ffmpeg)."""
        fmt = (fmt or "").lower()
        path = str(path)
        is_mp3 = fmt == "mp3" or (not fmt and path.lower().endswith(".mp3"))
        if is_mp3:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
            try:
                self.export_wav(tmp_path)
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
            self.export_wav(path)
        return path

    def start_sleep(self, minutes: float, break_min: int = 0) -> None:
        try:
            self.sleep_engine.stop()
        except Exception:
            pass
        self.page_ambient.start_sleep(minutes, break_min)

    # -- diálogos ---------------------------------------------------------------------
    def open_dialog(self, name: str):
        dlg = None
        if name == "settings":
            dlg = SettingsDialog(self, self)
            if dlg.exec():
                self.set_max_level(float(dlg.spin_max_level.value()))
                self.viz_mode = str(dlg.cmb_viz.currentData() or "professional")
                self._font_size = int(dlg.spin_font.value())
                self._reduce_animations = dlg.chk_motion.currentIndex() == 1
                theme = str(dlg.cmb_theme.currentData() or "dark")
                if theme not in ("dark", "light", "high_contrast"):
                    theme = "dark"
                self.theme_name = theme
                self._high_contrast = theme == "high_contrast"
                self._light_theme = theme == "light"
                apply_theme(
                    QApplication.instance(),
                    self._reduce_animations,
                    self._high_contrast,
                    self._light_theme,
                )
                QApplication.setFont(QFont(self.font().family(), self._font_size))
                self._scheduler.set_fps(15 if self._reduce_animations else 30)
                if self._scheduler._running:
                    self._scheduler._arm()
                self._apply_viz_mode()
                lang = str(dlg.cmb_lang.currentData() or "es")
                self._on_lang_changed(lang)
                if self.db is not None:
                    self.db.set_preference("font_size", self._font_size)
                    self.db.set_preference("reduce_animations", self._reduce_animations)
                    self.db.set_preference("high_contrast", self._high_contrast)
                    self.db.set_preference("theme", self.theme_name)
                    self.db.set_preference("language", self.language)
        elif name == "devices":
            dlg = DevicesDialog(self, self)
            dlg.exec()
        elif name == "safety":
            SafetyDialog(self, self).exec()
        elif name == "sleep":
            dlg = SleepDialog(self, self)
            if dlg.exec():
                self.start_sleep(float(dlg.spin_min.value()), int(dlg.spin_break.value()))
        elif name == "profile":
            ProfilesDialog(self, self, self.profiles).exec()
        elif name == "graphics":
            dlg = GraphicsDialog(self, self)
            if dlg.exec():
                self.set_analysis_fft(
                    int(dlg.cmb_fft.currentData()), dlg.sld_smooth.value() / 100.0
                )
        elif name == "export":
            dlg = ExportDialog(self, self)
            if dlg.exec():
                fmt = str(dlg.cmb_fmt.currentData() or "wav")
                path = dlg.choose()
                if path:
                    try:
                        if fmt in ("wav", "mp3"):
                            self.export_mix(path, fmt)
                        else:
                            self.export_report(path)
                    except Exception as exc:
                        QMessageBox.warning(
                            self,
                            self.tr.t("Exportar", "Export"),
                            self.tr.t(
                                f"No se pudo exportar ({fmt}):\n{exc}",
                                f"Could not export ({fmt}):\n{exc}",
                            ),
                        )
        elif name == "help":
            HelpDialog(self, self).exec()
        elif name == "about":
            AboutDialog(self, self).exec()
        return dlg

    # -- estado / render ---------------------------------------------------------------
    def state(self) -> dict:
        running = bool(getattr(self.engine, "running", False))
        paused = bool(getattr(self.engine, "is_paused", False))
        session_s = 0.0
        try:
            session_s = float(self.engine.playback_position_s)
        except Exception:
            if self._started_at is not None and running and not paused:
                session_s = time.perf_counter() - self._started_at
        return {
            "running": running,
            "paused": paused,
            "source_label": self._source_label,
            "profile_name": self._profile_name,
            "session_s": session_s,
            "level": float(self._level),
        }

    def _apply_viz_mode(self) -> None:
        mode = str(self.cmb_viz.currentData() or self.viz_mode)
        self.viz_mode = mode
        self._scheduler.set_mode(mode)
        self.cmb_viz.blockSignals(True)
        idx = self.cmb_viz.findData(mode)
        if idx >= 0:
            self.cmb_viz.setCurrentIndex(idx)
        self.cmb_viz.blockSignals(False)
        if mode == "immersive" and self.stack.currentIndex() != 2:
            self.goto(2)
            self.page_analizador.cmb_chart.setCurrentIndex(3)

    def _sync_transport(self) -> None:
        running = bool(getattr(self.engine, "running", False))
        paused = bool(getattr(self.engine, "is_paused", False))
        if not running:
            self.btn_play_pause.setText(self.tr.t("▶ Reproducir", "▶ Play"))
        elif paused:
            self.btn_play_pause.setText(self.tr.t("▶ Reanudar", "▶ Resume"))
        else:
            self.btn_play_pause.setText(self.tr.t("❚❚ Pausar", "❚❚ Pause"))
        self.lbl_source.setText(self.tr.translate(f"Fuente: {self._source_label}"))

    def _on_refresh_timer(self) -> None:
        if self.fake_audio and self.engine.running and not self.engine.is_paused:
            # Backend simulado: el «dispositivo» pide bloques como en real.
            try:
                self.engine.pull_block(1024)
                self.engine.pull_block(1024)
            except Exception:
                pass
        self._scheduler.request()
        self._sync_transport()
        st = self.state()
        secs = st["session_s"]
        remaining = None
        if self._stop_after_s is not None:
            remaining = max(0.0, float(self._stop_after_s) - secs)
        elif self._duration_s is not None:
            remaining = max(0.0, float(self._duration_s) - secs)
        if remaining is not None:
            self.lbl_session.setText(
                self.tr.t(
                    f"Sesión {int(secs // 60):02d}:{int(secs % 60):02d} · restante {int(remaining // 60):02d}:{int(remaining % 60):02d}",
                    f"Session {int(secs // 60):02d}:{int(secs % 60):02d} · remaining {int(remaining // 60):02d}:{int(remaining % 60):02d}",
                )
            )
        else:
            self.lbl_session.setText(
                self.tr.t(
                    f"Sesión {int(secs // 60):02d}:{int(secs % 60):02d}",
                    f"Session {int(secs // 60):02d}:{int(secs % 60):02d}",
                )
            )
        if self.page_ambient.is_sleep_active():
            try:
                rem = float(self.page_ambient.sleep_remaining_s())
                self.lbl_sleep.setText(
                    self.tr.t(
                        f"Descanso: {int(rem // 60):02d}:{int(rem % 60):02d}",
                        f"Break: {int(rem // 60):02d}:{int(rem % 60):02d}",
                    )
                )
            except Exception:
                self.lbl_sleep.setText(self.tr.t("Descanso activo", "Break active"))
        elif self.page_ambient.is_sleep_paused():
            self.lbl_sleep.setText(self.tr.t("Descanso pausado", "Rest paused"))
        else:
            self.lbl_sleep.setText("")

    def _render_tick(self) -> None:
        snap = self.bridge.latest()
        history = self.bridge.history_array()
        # Solo el gráfico visible consume datos (F9.2 suspensión).
        if self.stack.currentIndex() == 2 and self.page_analizador.isVisible():
            self.page_analizador.feed(snap, history)
        if snap is not None:
            self.meter.set_level_dbfs(float(snap.rms_dbfs))
        if self.stack.currentIndex() == 1:
            try:
                self.page_estudio.feed(snap, history)
            except Exception:
                pass
        if self.stack.currentIndex() == 0 and self.page_dashboard.isVisible():
            self.page_dashboard.feed(snap, history)

    def pump_fake(self, frames: int = 2048, timeout_s: float = 2.0) -> int:
        """Tests/demo sin hardware: bloques hasta que el productor entregue audio."""
        if not self.fake_audio:
            return 0
        deadline = time.perf_counter() + max(0.1, float(timeout_s))
        n = 0
        while time.perf_counter() < deadline:
            self.engine.pull_block(int(frames))
            n += 1
            self.bridge.pump_sync()
            snap = self.bridge.latest()
            if snap is not None and snap.rms_linear > 1e-6:
                break
            time.sleep(0.02)
        self._render_tick()
        return n

    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            self._refresh_timer.stop()
            self._scheduler.stop()
            try:
                self.sleep_engine.stop()
            except Exception:
                pass
            self.engine.stop()
            self.bridge.stop_worker()
            self.bridge.detach()
            for _key, w in getattr(self.page_analizador, "charts", {}).items():
                if hasattr(w, "release"):
                    try:
                        w.release()
                    except Exception:
                        pass
            for _key, w in getattr(self.page_dashboard, "charts", {}).items():
                if hasattr(w, "release"):
                    try:
                        w.release()
                    except Exception:
                        pass
            if self.db is not None:
                self.db.close()
                self.db = None
        except Exception:
            pass
        super().closeEvent(event)
