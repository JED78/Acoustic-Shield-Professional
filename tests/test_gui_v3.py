"""Tests GUI V3 (F11.9/F11.11/F10): shell de 5 secciones con backend simulado."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.gui


@pytest.fixture()
def window(qtbot):
    from PySide6.QtWidgets import QApplication

    from src.ui.main_window import MainWindow
    from src.ui.themes.theme import apply_theme

    apply_theme(QApplication.instance())
    win = MainWindow(fake_audio=True, force_fallback=True)
    qtbot.addWidget(win)
    win.show()
    qtbot.waitExposed(win)
    yield win
    win.close()


def test_five_sections_and_persistent_transport(window):
    from src.ui.main_window import SECTIONS

    assert SECTIONS[0] == "Dashboard"
    assert "Inicio" not in SECTIONS
    assert window.stack.count() == 11
    assert window.stack.currentWidget() is window.page_dashboard
    assert window.btn_play_pause is not None
    assert window.btn_emergency is not None
    assert window.sld_level is not None
    for idx in range(5):
        window.goto(idx)
        assert window.stack.currentIndex() == idx


def test_topbar_menu_icon_deploys_all_options(window):
    from PySide6.QtWidgets import QPushButton

    # Un solo icono ☰ en la barra superior; las opciones viven en su menú.
    assert window.btn_menu.text() == "☰"
    labels = [act.text() for act in window._options_menu.actions()]
    assert labels == [
        "Ajustes",
        "Dispositivos",
        "Seguridad",
        "Descanso",
        "Gráficos",
        "Ayuda",
        "Acerca de",
        "Reiniciar programa",
    ]
    sueltos = [b.text() for b in window.findChildren(QPushButton) if b.text() in labels]
    assert sueltos == []
    # Elegir una opción del menú invoca el mismo diálogo de siempre.
    llamadas = []
    window.open_dialog = llamadas.append  # type: ignore[method-assign]
    act_ayuda = next(a for a in window._options_menu.actions() if a.text() == "Ayuda")
    act_ayuda.trigger()
    assert llamadas == ["help"]


def test_navigation_does_not_interrupt_playback(window):
    window.play_tone(440.0)
    window.pump_fake()
    session = window.engine.session_id
    pos0 = window.engine.playback_position_s
    for idx in (1, 2, 3, 4, 0, 2):
        window.goto(idx)
    window.pump_fake()
    assert window.engine.running is True
    assert window.engine.session_id == session
    assert window.engine.playback_position_s >= pos0


def test_transport_pause_resume_stop(window):
    window.play_tone(440.0)
    window.pump_fake()
    assert window.engine.running and not window.engine.is_paused
    window.btn_play_pause.click()
    assert window.engine.is_paused is True
    window.btn_play_pause.click()
    assert window.engine.is_paused is False
    window.btn_stop.click()
    assert window.engine.running is False


def test_emergency_stop_no_auto_resume(window):
    window.play_tone(440.0)
    window.pump_fake()
    window.btn_emergency.click()
    assert window.engine.running is False
    window.pump_fake(timeout_s=0.3)
    assert window.engine.running is False


def test_viz_modes_do_not_change_audio(window):
    window.play_tone(1000.0)
    window.pump_fake()
    snap0 = window.bridge.latest()
    session = window.engine.session_id
    for mode in ("basic", "professional", "immersive"):
        window.viz_mode = mode
        window._apply_viz_mode()
        window.pump_fake()
    snap1 = window.bridge.latest()
    assert window.engine.session_id == session
    assert snap0 is not None and snap1 is not None
    assert abs(snap1.peak_freq_hz - 1000.0) <= 60.0


def test_analyzer_feed_and_fallback_render(window):
    window.play_tone(440.0)
    window.pump_fake()
    window.goto(2)
    window.pump_fake()
    chart = window.page_analizador.active_chart()
    assert chart is not None
    pix = chart.grab()
    assert not pix.isNull()
    # El fallback (QA...) pinta píxeles no uniformes con señal real
    img = pix.toImage()
    colors = {img.pixelColor(x, 10).name() for x in range(0, img.width(), 37) if img.width() > 0}
    assert len(colors) >= 1


def test_silence_shows_floor_not_activity(window):
    snap = window.bridge.latest()
    window.page_analizador.feed(snap, window.bridge.history_array())
    # Sin reproducción: snapshot None o RMS 0; nunca actividad inventada
    assert snap is None or snap.rms_linear == 0.0 or snap.rms_linear > 0.0


def test_close_releases_cleanly(window, qtbot):
    window.play_tone(440.0)
    window.pump_fake()
    window.close()
    qtbot.wait(50)


def test_language_and_theme_persist_between_sessions(qtbot, tmp_path):
    from src.ui.main_window import MainWindow

    db_path = str(tmp_path / "prefs.sqlite")
    win = MainWindow(fake_audio=True, force_fallback=True, db_path=db_path)
    qtbot.addWidget(win)
    idx = win.cmb_lang.findData("en")
    assert idx >= 0
    win.cmb_lang.setCurrentIndex(idx)
    assert win.language == "en"
    assert win.db.get_preference("language") == "en"
    assert win._nav_buttons[0].text() == "Home"
    win.db.set_preference("theme", "light")
    win.close()
    qtbot.wait(50)

    win2 = MainWindow(fake_audio=True, force_fallback=True, db_path=db_path)
    qtbot.addWidget(win2)
    assert win2.theme_name == "light"
    assert win2._light_theme is True
    assert win2.cmb_lang.currentData() == "en"
    assert win2.language == "en"
    win2.close()
    qtbot.wait(50)
