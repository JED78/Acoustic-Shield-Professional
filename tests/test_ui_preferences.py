"""Preferencias de interfaz, transcripción de fuentes y fallback de biblioteca."""

from __future__ import annotations

from types import SimpleNamespace

from PySide6.QtWidgets import QApplication


class FakeDB:
    def __init__(self) -> None:
        self.prefs: dict = {}

    def list_preferences(self) -> dict:
        return dict(self.prefs)

    def get_preference(self, key, default=None):
        return self.prefs.get(key, default)

    def set_preference(self, key, value) -> None:
        self.prefs[key] = value


def test_light_and_high_contrast_themes_apply(qapp) -> None:
    from src.ui.themes.theme import QSS_HIGH_CONTRAST, QSS_LIGHT, apply_theme

    apply_theme(QApplication.instance(), high_contrast=False, light=True)
    assert QApplication.instance().styleSheet() == QSS_LIGHT
    assert "#F3F6FA" in QSS_LIGHT
    assert QSS_LIGHT != QSS_HIGH_CONTRAST
    apply_theme(QApplication.instance(), high_contrast=True)
    assert QApplication.instance().styleSheet() == QSS_HIGH_CONTRAST
    apply_theme(QApplication.instance())


def test_settings_dialog_has_language_and_three_themes(qapp) -> None:
    from src.ui.dialogs.dialogs import SettingsDialog

    ctx = SimpleNamespace(
        max_level=0.95,
        viz_mode="professional",
        font_size=14,
        reduce_animations=False,
        high_contrast=False,
        theme_name="light",
        language="en",
    )
    dlg = SettingsDialog(ctx)
    assert [dlg.cmb_lang.itemData(i) for i in range(dlg.cmb_lang.count())] == ["es", "en"]
    assert dlg.cmb_lang.currentData() == "en"
    assert [dlg.cmb_theme.itemData(i) for i in range(dlg.cmb_theme.count())] == [
        "dark",
        "light",
        "high_contrast",
    ]
    assert dlg.cmb_theme.currentData() == "light"
    assert dlg.spin_font.value() == 14


def test_export_dialog_includes_mp3_option(qapp) -> None:
    from src.ui.dialogs.dialogs import ExportDialog

    dlg = ExportDialog(None)
    assert [dlg.cmb_fmt.itemData(i) for i in range(dlg.cmb_fmt.count())] == [
        "wav",
        "mp3",
        "json",
        "csv",
        "html",
        "pdf",
    ]


def test_sources_store_notes_and_transcripts(qapp) -> None:
    from src.ui.pages.research import SourcesPage

    db = FakeDB()
    ctx = SimpleNamespace(db=db)
    page = SourcesPage(ctx)
    if page.list.count() == 0:
        page.list.addItem("docs/informacion/voice-to-skull-v2k.md")
    page.list.setCurrentRow(0)
    source = page.list.currentItem().text()
    page.txt_notes.setPlainText("Enlace: https://example.org — cita de prueba")
    page.txt_transcript.setPlainText("Transcripción literal de la fuente.")
    page._save_note()
    page._save_transcript()
    assert db.prefs["source_notes"][source] == "Enlace: https://example.org — cita de prueba"
    assert db.prefs["source_transcripts"][source] == "Transcripción literal de la fuente."

    page2 = SourcesPage(SimpleNamespace(db=db))
    page2.list.setCurrentRow(0)
    page2._load_note(0)
    assert page2.txt_notes.toPlainText() == "Enlace: https://example.org — cita de prueba"
    assert page2.txt_transcript.toPlainText() == "Transcripción literal de la fuente."


class FakeLibrary:
    def __init__(self, item) -> None:
        self.item = item

    def items(self):
        return [self.item]

    def get_item(self, eid):
        return self.item if eid == self.item.id else None


class FakeBibliotecaCtx:
    def __init__(self, item) -> None:
        self.library = FakeLibrary(item)
        self.profiles = None
        self.played_files: list[str] = []
        self.played_generators: list[str] = []

    def play_file(self, path: str) -> None:
        self.played_files.append(path)
        raise FileNotFoundError(path)

    def play_generator(self, kind: str) -> None:
        self.played_generators.append(kind)


def test_library_falls_back_to_generator_when_file_missing(qapp, tmp_path) -> None:
    from src.ui.pages.biblioteca import BibliotecaPage

    item = SimpleNamespace(
        id="demo",
        name="lluvia.wav",
        category_id="importados",
        license="Usuario",
        license_url="local",
        favorites=False,
        path=str(tmp_path / "no-existe.wav"),
        source_id="rain",
    )
    ctx = FakeBibliotecaCtx(item)
    page = BibliotecaPage(ctx)
    page.lst.setCurrentRow(0)
    page._play_selected()
    assert ctx.played_files == []
    assert ctx.played_generators == ["rain"]
    assert "respaldo" in page.lbl_license.text().lower()


def test_library_fallback_without_source_id_uses_white(qapp, tmp_path) -> None:
    from src.ui.pages.biblioteca import BibliotecaPage

    item = SimpleNamespace(
        id="demo2",
        name="propio.wav",
        category_id="importados",
        license="Usuario",
        license_url="local",
        favorites=False,
        path=str(tmp_path / "propio.wav"),
        source_id="",
    )
    ctx = FakeBibliotecaCtx(item)
    page = BibliotecaPage(ctx)
    page.lst.setCurrentRow(0)
    page._play_selected()
    assert ctx.played_generators == ["white"]
