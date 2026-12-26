"""Traducción en vivo de toda la interfaz (español ↔ inglés)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

pytestmark = pytest.mark.gui


class FakeDB:
    def __init__(self) -> None:
        self.prefs: dict = {}

    def list_preferences(self) -> dict:
        return dict(self.prefs)

    def get_preference(self, key, default=None):
        return self.prefs.get(key, default)

    def set_preference(self, key, value) -> None:
        self.prefs[key] = value


@pytest.fixture()
def window(qtbot, tmp_path):
    from src.ui.main_window import MainWindow
    from src.ui.themes.theme import apply_theme

    apply_theme(QApplication.instance())
    win = MainWindow(
        fake_audio=True,
        force_fallback=True,
        db_path=str(tmp_path / "i18n.db"),
    )
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    yield win
    win.close()


def _title(page) -> str:
    titles = [label.text() for label in page.findChildren(QLabel) if label.objectName() == "Title"]
    assert titles, f"Sin título en {type(page).__name__}"
    return titles[0]


def _buttons(widget) -> list[str]:
    return [button.text() for button in widget.findChildren(QAbstractButton) if button.text()]


def _labels(widget) -> list[str]:
    return [label.text() for label in widget.findChildren(QLabel) if label.text()]


def test_translator_tree_roundtrip_preserves_data_and_user_text(qapp) -> None:
    from src.ui.i18n import Translator, tr_text

    root = QWidget()
    layout = QVBoxLayout(root)
    title = QLabel("Estudio acústico")
    button = QPushButton("Reproducir")
    user_input = QLineEdit("Texto propio del usuario")
    search = QLineEdit()
    search.setPlaceholderText("Buscar sonido o perfil…")
    combo = __import__("PySide6.QtWidgets", fromlist=["QComboBox"]).QComboBox()
    combo.addItem("Ruido blanco", "white")
    combo.addItem("Tono puro", "tone")
    tabs = QTabWidget()
    tabs.addTab(QWidget(), "Generadores")
    items = QListWidget()
    items.addItem("Nota guardada localmente.")
    for widget in (title, button, user_input, search, combo, tabs, items):
        layout.addWidget(widget)

    translator = Translator("es")
    translator.apply_tree(root)
    assert title.text() == "Estudio acústico"
    assert button.text() == "Reproducir"

    translator.set_language("en")
    qapp.processEvents()
    assert title.text() == "Acoustic studio"
    assert button.text() == "Play"
    assert combo.itemText(0) == "White noise"
    assert combo.itemText(1) == "Pure tone"
    assert combo.itemData(0) == "white"
    assert combo.itemData(1) == "tone"
    assert tabs.tabText(0) == "Generators"
    assert items.item(0).text() == "Note saved locally."
    assert search.placeholderText() == "Search sound or profile…"
    assert user_input.text() == "Texto propio del usuario"
    assert root.property("_i18n_lang") == "en"

    translator.set_language("es")
    qapp.processEvents()
    assert title.text() == "Estudio acústico"
    assert button.text() == "Reproducir"
    assert combo.itemText(0) == "Ruido blanco"
    assert combo.itemData(0) == "white"
    assert tabs.tabText(0) == "Generadores"
    assert items.item(0).text() == "Nota guardada localmente."
    assert root.property("_i18n_lang") == "es"

    # Rótulos pintados a mano (QPainter) y capacidades dinámicas.
    assert tr_text("en", "Espectro inmersivo") == "Immersive spectrum"
    assert tr_text("es", "Immersive spectrum") == "Espectro inmersivo"
    assert tr_text("en", "Pico dominante 440 Hz") == "Dominant peak 440 Hz"
    assert tr_text("es", "Dominant peak 440 Hz") == "Pico dominante 440 Hz"
    assert tr_text("en", "Pico 440 Hz · -12.0 dBFS") == "Peak 440 Hz · -12.0 dBFS"
    assert tr_text("es", "Peak 440 Hz · -12.0 dBFS") == "Pico 440 Hz · -12.0 dBFS"
    assert (
        tr_text("en", "Fallback QPainter (forzado por configuración/entorno)")
        == "QPainter fallback (forced by configuration/environment)"
    )
    assert (
        tr_text("en", "Fallback QPainter (contexto OpenGL 3.0 < 3.3)")
        == "QPainter fallback (OpenGL context 3.0 < 3.3)"
    )
    assert (
        tr_text("es", "QPainter fallback (OpenGL context 3.0 < 3.3)")
        == "Fallback QPainter (contexto OpenGL 3.0 < 3.3)"
    )
    root.deleteLater()


def test_live_language_switch_covers_every_section_and_dialog(window, qapp) -> None:
    from src.ui.dialogs.dialogs import (
        AboutDialog,
        ExportDialog,
        HelpDialog,
        SafetyDialog,
        SettingsDialog,
    )
    from src.ui.main_window import SECTIONS

    # Estado inicial en español (idioma por defecto).
    assert [button.text() for button in window._nav_buttons] == SECTIONS
    assert window.btn_play_pause.text() == "▶ Reproducir"
    assert window.lbl_source.text() == "Fuente: —"
    assert _title(window.page_sources) == "Fuentes y documentos"
    assert _title(window.page_patents) == "Patentes"

    # El usuario elige English en el combo de la barra superior.
    idx = window.cmb_lang.findData("en")
    assert idx >= 0
    window.cmb_lang.setCurrentIndex(idx)
    qapp.processEvents()

    assert window.language == "en"
    assert window._lang == "en"
    assert [button.text() for button in window._nav_buttons] == [
        "Home",
        "Acoustic studio",
        "Acoustic analyzer",
        "Library",
        "Video Library",
        "Lab",
        "Ambient mix",
        "Research",
        "Patents",
        "Sources",
        "Experimental simulator",
        "Auditory safety",
    ]
    assert window.btn_play_pause.text() == "▶ Play"
    assert window.lbl_source.text() == "Source: —"
    assert window.lbl_session.text() == "Session 00:00"
    assert [action.text() for action in window._options_menu.actions()] == [
        "Settings",
        "Devices",
        "Safety",
        "Sleep",
        "Graphics",
        "Help",
        "About",
        "Restart application",
    ]
    assert [window.cmb_viz.itemText(i) for i in range(window.cmb_viz.count())] == [
        "Basic",
        "Professional",
        "Immersive",
    ]
    assert [window.cmb_viz.itemData(i) for i in range(window.cmb_viz.count())] == [
        "basic",
        "professional",
        "immersive",
    ]
    assert [window.cmb_lang.itemText(i) for i in range(window.cmb_lang.count())] == [
        "ES",
        "EN",
    ]
    assert [window.cmb_lang.itemData(i) for i in range(window.cmb_lang.count())] == [
        "es",
        "en",
    ]

    expected_titles = {
        window.page_dashboard: "Dashboard",
        window.page_estudio: "Acoustic studio",
        window.page_analizador: "Acoustic analyzer",
        window.page_biblioteca: "Library",
        window.page_biblioteca_videos: "Video Library",
        window.page_laboratorio: "Laboratory",
        window.page_ambient: "Ambient mix",
        window.page_research: "Research and limits",
        window.page_patents: "Patents",
        window.page_sources: "Sources and documents",
        window.page_simulator: "Experimental simulator",
        window.page_safety: "Hearing safety",
    }
    for page, title in expected_titles.items():
        assert _title(page) == title, type(page).__name__

    # Estudio: pestañas, combos y botones (datos internos intactos).
    estudio = window.page_estudio
    tabs = estudio.findChild(QTabWidget)
    assert [tabs.tabText(i) for i in range(tabs.count())] == [
        "Generators",
        "Mixer",
        "EQ / Filters",
        "TTS",
        "Import / Export",
    ]
    assert "Play audio file…" in _buttons(estudio)
    assert "Export WAV…" in _buttons(estudio)
    assert "Play generator" in _buttons(estudio)
    assert estudio.cmb_mode.itemData(0) == "white"
    assert estudio.cmb_mode.itemText(0) == "White noise"
    assert estudio.visualizer.property("_i18n_lang") == "en"

    # Analizador y Dashboard (incluye gráficos QPainter y etiquetas accesibles).
    assert window.page_analizador.active_chart().property("_i18n_lang") == "en"
    assert window.page_dashboard.property("_i18n_lang") == "en"

    # Biblioteca, biblioteca de vídeos, laboratorio y mezcla ambiental.
    assert "Add file…" in _buttons(window.page_biblioteca)
    assert "Download" in _buttons(window.page_biblioteca_videos)
    assert "Start A/B session" in _buttons(window.page_laboratorio)
    assert "Test and analyze" in _buttons(window.page_laboratorio)
    ambient_labels = _labels(window.page_ambient)
    assert "Layers" in ambient_labels
    assert "Rain" in ambient_labels
    assert "Timer (min)" in ambient_labels
    assert "Ready" in ambient_labels
    assert "Start session" in _buttons(window.page_ambient)
    assert "Always low" in _buttons(window.page_ambient)

    # Fuentes / documentos: título, botones, marcadores y estados dinámicos.
    sources = window.page_sources
    assert _buttons(sources) == [
        "Scan documents",
        "Open selected",
        "Save note",
        "Save transcription",
    ]
    placeholders = [edit.placeholderText() for edit in sources.findChildren(QLineEdit)]
    placeholders += [edit.placeholderText() for edit in sources.findChildren(QTextEdit)]
    assert any(text.startswith("Notes, citations") for text in placeholders), placeholders
    assert any(text.startswith("Verbatim transcription") for text in placeholders), placeholders
    sources.list.setCurrentRow(0)
    sources._save_note()
    assert sources.lbl_note.text() == "Note saved locally."
    sources._save_transcript()
    assert sources.lbl_note.text() == "Transcription saved locally."

    # Simulador experimental y seguridad auditiva.
    assert "Simulate" in _buttons(window.page_simulator)
    assert "Start" in _buttons(window.page_safety)
    safety_docs = " ".join(
        edit.toPlainText() for edit in window.page_safety.findChildren(QTextEdit)
    )
    assert "Safety guide" in safety_docs
    assert "The levels shown are approximations (dBFS)" in safety_docs
    assert "No uses este proyecto" not in safety_docs

    # Textos dinámicos del transporte y del analizador.
    window._source_label = "Tono · 440 Hz (sine)"
    window._sync_transport()
    assert window.lbl_source.text() == "Source: Tone · 440 Hz (sine)"
    window.page_analizador.set_source_label("Archivo (salida final tras DSP)")
    assert window.page_analizador.badge_source.text() == ("Source: File (final output after DSP)")

    # Diálogos: todos heredan el traductor de la ventana.
    settings = SettingsDialog(window, window)
    assert settings.windowTitle() == "General settings"
    assert any(text.startswith("Maximum allowed level") for text in _labels(settings))
    assert "Language:" in _labels(settings)
    assert [settings.cmb_viz.itemText(i) for i in range(settings.cmb_viz.count())] == [
        "Basic (30 fps)",
        "Professional (60 fps)",
        "Immersive (60 fps)",
    ]
    assert [settings.cmb_viz.itemData(i) for i in range(settings.cmb_viz.count())] == [
        "basic",
        "professional",
        "immersive",
    ]
    assert [settings.cmb_lang.itemText(i) for i in range(settings.cmb_lang.count())] == [
        "Spanish",
        "English",
    ]
    assert [settings.cmb_lang.itemData(i) for i in range(settings.cmb_lang.count())] == [
        "es",
        "en",
    ]
    assert [settings.cmb_theme.itemData(i) for i in range(settings.cmb_theme.count())] == [
        "dark",
        "light",
        "high_contrast",
    ]
    assert [settings.cmb_theme.itemText(i) for i in range(settings.cmb_theme.count())] == [
        "Dark",
        "Light",
        "High contrast",
    ]
    assert _buttons(settings) == ["Apply", "Cancel"]

    export = ExportDialog(window, window)
    assert export.windowTitle() == "Export"
    assert [export.cmb_fmt.itemData(i) for i in range(export.cmb_fmt.count())] == [
        "wav",
        "mp3",
        "json",
        "csv",
        "html",
        "pdf",
    ]
    assert [export.cmb_fmt.itemText(i) for i in range(export.cmb_fmt.count())] == [
        "WAV (current mix)",
        "MP3 (current mix, requires ffmpeg)",
        "JSON report",
        "CSV report",
        "HTML report",
        "PDF report",
    ]
    assert "Choose destination…" in _buttons(export)

    safety = SafetyDialog(window, window)
    assert safety.windowTitle() == "Hearing safety"
    assert _labels(safety)[0].startswith(
        "Safety engine status (digital output, in dBFS — never dB SPL):"
    )
    assert "· Running:" in _labels(safety)[0]
    assert "experimental" in _labels(safety)[0].lower()
    assert "Cerrar" not in _buttons(safety)
    assert "Close" in _buttons(safety)

    help_dialog = HelpDialog(window, window)
    assert help_dialog.windowTitle() == "Help"
    help_text = " ".join(_labels(help_dialog))
    assert "Every chart is fed by the final digital output" in help_text
    assert "experimental tool" in help_text

    about = AboutDialog(window, window)
    assert about.windowTitle() == "About"
    about_text = " ".join(_labels(about))
    assert "100% local and offline" in about_text
    assert "Single OpenGL engine with QPainter fallback." in about_text
    for dialog in (settings, export, safety, help_dialog, about):
        dialog.deleteLater()

    # Volver a español restaura todo el árbol y conserva los itemData.
    es_idx = window.cmb_lang.findData("es")
    window.cmb_lang.setCurrentIndex(es_idx)
    qapp.processEvents()
    assert window.language == "es"
    assert [button.text() for button in window._nav_buttons] == SECTIONS
    assert window.btn_play_pause.text() == "▶ Reproducir"
    assert window.lbl_source.text() == "Fuente: Tono · 440 Hz (sine)"
    assert _title(window.page_sources) == "Fuentes y documentos"
    assert _title(window.page_estudio) == "Estudio acústico"
    assert [tabs.tabText(i) for i in range(tabs.count())] == [
        "Generadores",
        "Mezclador",
        "EQ / Filtros",
        "TTS",
        "Importar / Exportar",
    ]
    assert estudio.visualizer.property("_i18n_lang") == "es"
    assert "Layers" not in _labels(window.page_ambient)
    assert "Capas" in _labels(window.page_ambient)
    assert _buttons(sources) == [
        "Escanear documentos",
        "Abrir seleccionado",
        "Guardar nota",
        "Guardar transcripción",
    ]
    from src.ui.dialogs.dialogs import SettingsDialog as SettingsDialogES

    settings_es = SettingsDialogES(window, window)
    assert settings_es.windowTitle() == "Ajustes generales"
    assert [settings_es.cmb_lang.itemData(i) for i in range(settings_es.cmb_lang.count())] == [
        "es",
        "en",
    ]
    assert [settings_es.cmb_theme.itemData(i) for i in range(settings_es.cmb_theme.count())] == [
        "dark",
        "light",
        "high_contrast",
    ]
    settings_es.deleteLater()


def test_sources_page_language_from_context(qapp) -> None:
    from src.ui.pages.research import SourcesPage

    db = FakeDB()
    ctx_en = SimpleNamespace(db=db, language="en")
    page = SourcesPage(ctx_en)
    assert _title(page) == "Sources and documents"
    assert _buttons(page) == [
        "Scan documents",
        "Open selected",
        "Save note",
        "Save transcription",
    ]
    if page.list.count() == 0:
        page.list.addItem("docs/informacion/voice-to-skull-v2k.md")
    page.list.setCurrentRow(0)
    page._save_note()
    assert page.lbl_note.text() == "Note saved locally."
    page._save_transcript()
    assert page.lbl_note.text() == "Transcription saved locally."
    page.deleteLater()

    # Contexto sin idioma: español por defecto, aislado del anterior.
    page_es = SourcesPage(SimpleNamespace(db=FakeDB()))
    assert _title(page_es) == "Fuentes y documentos"
    assert _buttons(page_es) == [
        "Escanear documentos",
        "Abrir seleccionado",
        "Guardar nota",
        "Guardar transcripción",
    ]
    if page_es.list.count() == 0:
        page_es.list.addItem("docs/informacion/voice-to-skull-v2k.md")
    page_es.list.setCurrentRow(0)
    page_es._save_note()
    assert page_es.lbl_note.text() == "Nota guardada localmente."
    page_es.deleteLater()


class _FakeLibrary:
    def __init__(self, item) -> None:
        self.item = item

    def items(self):
        return [self.item]

    def get_item(self, eid):
        return self.item if eid == self.item.id else None


class _FakeBibliotecaCtx:
    def __init__(self, item, language: str) -> None:
        self.library = _FakeLibrary(item)
        self.profiles = None
        self.language = language
        self.played_files: list[str] = []
        self.played_generators: list[str] = []

    def play_file(self, path: str) -> None:
        self.played_files.append(path)
        raise FileNotFoundError(path)

    def play_generator(self, kind: str) -> None:
        self.played_generators.append(kind)


def test_library_fallback_message_follows_language(qapp, tmp_path) -> None:
    from src.ui.pages.biblioteca import BibliotecaPage

    def make_item(name: str):
        return SimpleNamespace(
            id="demo",
            name=name,
            category_id="importados",
            license="Usuario",
            license_url="local",
            favorites=False,
            path=str(tmp_path / name),
            source_id="rain",
        )

    ctx_en = _FakeBibliotecaCtx(make_item("lluvia_en.wav"), language="en")
    page_en = BibliotecaPage(ctx_en)
    page_en.lst.setCurrentRow(0)
    page_en._play_selected()
    assert ctx_en.played_generators == ["rain"]
    assert "backup generator" in page_en.lbl_license.text().lower()
    assert "respaldo" not in page_en.lbl_license.text().lower()
    page_en.deleteLater()

    ctx_es = _FakeBibliotecaCtx(make_item("lluvia_es.wav"), language="es")
    page_es = BibliotecaPage(ctx_es)
    page_es.lst.setCurrentRow(0)
    page_es._play_selected()
    assert ctx_es.played_generators == ["rain"]
    assert "respaldo" in page_es.lbl_license.text().lower()
    page_es.deleteLater()
