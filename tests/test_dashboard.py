"""Tests del Dashboard (F15): 6ª sección espectacular sobre el tap real.

Sin datos inventados: las señales de prueba son tonos conocidos analizados
por el pipeline real (tono 440 Hz del motor simulado y frames sintéticos
directos a `analyze_frame`).
"""

from __future__ import annotations

import numpy as np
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


def _goto_dashboard_tone(window, qtbot, freq: float = 440.0) -> None:
    window.play_tone(freq)
    window.pump_fake()
    window.goto(0)
    window.pump_fake(timeout_s=0.5)
    qtbot.wait(100)
    for w in window.page_dashboard.charts.values():
        w.repaint()


def test_dashboard_is_default_first_section(window):
    from src.ui.main_window import SECTIONS

    assert SECTIONS[0] == "Dashboard"
    assert "Inicio" not in SECTIONS
    assert window.stack.count() == 12
    assert window.stack.currentWidget() is window.page_dashboard
    window.goto(0)
    assert window.stack.currentWidget() is window.page_dashboard
    assert set(window.page_dashboard.charts) == {
        "columns3d",
        "particles",
        "ribbon",
        "waterfall2",
        "history2",
        "spectrum2",
        "waveform2",
    }


def test_dashboard_kpi_peak_matches_known_tone(window, qtbot):
    _goto_dashboard_tone(window, qtbot, 440.0)
    text = window.page_dashboard.kpis["peak_hz"].text().replace("Hz", "").replace("kHz", "")
    peak_hz = float(text.strip()) * (
        1000.0 if "kHz" in window.page_dashboard.kpis["peak_hz"].text() else 1.0
    )
    assert abs(peak_hz - 440.0) < 30.0
    assert "dBFS" in window.page_dashboard.kpis["rms_dbfs"].text()
    assert window.page_dashboard.kpis["state"].text() == "Correcta"
    assert not window.page_dashboard.lbl_signal.isVisible()


def test_dashboard_columns_peak_bin_matches_tone(window, qtbot):
    _goto_dashboard_tone(window, qtbot, 440.0)
    snap = window.bridge.latest()
    assert snap is not None
    peak_bin = window.page_dashboard.charts["columns3d"]._last_peak_bin
    assert 0 <= peak_bin < len(snap.freqs_hz)
    assert 350.0 < float(snap.freqs_hz[peak_bin]) < 550.0


def test_dashboard_particles_and_ribbon_receive_waveform(window, qtbot):
    _goto_dashboard_tone(window, qtbot, 440.0)
    assert window.page_dashboard.charts["particles"]._last_point_count > 0
    assert window.page_dashboard.charts["ribbon"]._last_point_count > 0


def test_dashboard_silence_snapshot(window, qtbot):
    from src.visualization.analysis_worker import analyze_frame
    from src.visualization.audio_frame import AudioFrame

    frame = AudioFrame(
        session_id=99,
        seq=1,
        timestamp=0.0,
        playback_pos_s=0.0,
        sample_rate=44100.0,
        samples=np.zeros((0, 1), dtype=np.float32),
    )
    snap = analyze_frame(frame)
    window.goto(0)
    window.page_dashboard.feed(snap, np.zeros((0, 0), dtype=np.float32))
    qtbot.wait(100)
    for w in window.page_dashboard.charts.values():
        w.repaint()
    # Silencio: sin picos y RMS en el suelo (el pico espectral cae en el
    # primer bin válido porque todo el espectro está en el suelo de dB).
    peak_text = window.page_dashboard.kpis["peak_hz"].text().replace("Hz", "").strip()
    assert float(peak_text) < 100.0
    assert float(window.page_dashboard.kpis["rms_dbfs"].text().replace(" dBFS", "")) < -200.0
    assert window.page_dashboard.kpis["state"].text() == "Correcta"
    assert window.page_dashboard.charts["particles"]._last_point_count == 0
    assert window.page_dashboard.charts["ribbon"]._last_point_count == 0
    assert window.page_dashboard.lbl_signal.isVisible()


def test_dashboard_navigation_does_not_interrupt_playback(window, qtbot):
    window.play_tone(440.0)
    window.pump_fake()
    session = window.engine.session_id
    window.goto(0)
    window.pump_fake(timeout_s=0.5)
    qtbot.wait(100)
    window.goto(1)
    window.pump_fake()
    assert window.engine.running is True
    assert window.engine.session_id == session


def test_dashboard_arrows_switch_pages(window):
    page = window.page_dashboard
    window.goto(0)
    assert page.stack_pages.currentIndex() == 0
    assert page.lbl_page.text() == "1 / 2"
    page.btn_next.click()
    assert page.stack_pages.currentIndex() == 1
    assert page.lbl_page.text() == "2 / 2"
    page.btn_next.click()  # envuelve a la primera
    assert page.stack_pages.currentIndex() == 0
    assert page.lbl_page.text() == "1 / 2"
    page.btn_prev.click()  # envuelve a la última
    assert page.stack_pages.currentIndex() == 1
    assert page.lbl_page.text() == "2 / 2"
    assert page.btn_prev.text() == "<"
    assert page.btn_next.text() == ">"


def test_dashboard_second_page_charts_receive_tone(window, qtbot):
    _goto_dashboard_tone(window, qtbot, 440.0)
    page = window.page_dashboard
    page.btn_next.click()
    assert page.stack_pages.currentIndex() == 1
    window.pump_fake(timeout_s=0.5)
    snap = window.bridge.latest()
    assert snap is not None
    assert 350.0 < float(snap.peak_freq_hz) < 550.0
    for key in ("waterfall2", "history2", "spectrum2", "waveform2"):
        chart = page.charts[key]
        assert getattr(chart, "snapshot", None) is not None, key
        assert float(chart.snapshot.peak_freq_hz) == float(snap.peak_freq_hz), key
    page.charts["history2"].repaint()
    assert page.charts["history2"]._last_row_count > 0
