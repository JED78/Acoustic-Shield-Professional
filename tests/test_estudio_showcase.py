"""Tests del visualizador inmersivo del Estudio acústico."""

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


def test_visualizer_sits_above_generator_controls(window, qtbot):
    from PySide6.QtCore import QPoint

    window.goto(1)
    qtbot.wait(60)
    page = window.page_estudio
    visualizer = page.visualizer
    assert visualizer.isVisible()
    assert visualizer.height() >= 280
    gen_layout = visualizer.parentWidget().layout()
    assert gen_layout.indexOf(visualizer) == 0
    card = page.cmb_mode.parentWidget()
    gen = visualizer.parentWidget()
    vis_bottom = visualizer.mapTo(gen, QPoint(0, visualizer.height() - 1)).y()
    card_top = card.mapTo(gen, QPoint(0, 0)).y()
    assert vis_bottom <= card_top
    for widget in (
        page.cmb_mode,
        page.spin_freq,
        page.cmb_wave,
        page.btn_play_gen,
        page.btn_stop_gen,
    ):
        assert widget.isVisible()


def test_visualizer_receives_real_tone_and_paints(window, qtbot):
    window.goto(1)
    window.play_tone(440.0)
    window.pump_fake(timeout_s=0.8)
    qtbot.wait(100)
    window._render_tick()
    visualizer = window.page_estudio.visualizer
    snap = visualizer.snapshot
    assert snap is not None
    assert abs(float(snap.peak_freq_hz) - 440.0) < 70.0
    assert 0 <= visualizer._last_peak_bin < len(snap.freqs_hz)
    assert visualizer._last_bar_count > 0
    assert visualizer._last_wave_points > 0
    assert visualizer._is_active() is True

    pix = visualizer.grab()
    assert not pix.isNull()
    image = pix.toImage()
    colors = {
        image.pixelColor(x, image.height() // 2).name()
        for x in range(0, image.width(), max(1, image.width() // 40))
    }
    assert len(colors) >= 4


def test_visualizer_silence_stays_inactive_and_paints_idle(window):
    from src.visualization.analysis_worker import analyze_frame
    from src.visualization.audio_frame import AudioFrame

    window.goto(1)
    visualizer = window.page_estudio.visualizer
    frame = AudioFrame(
        session_id=7,
        seq=1,
        timestamp=0.0,
        playback_pos_s=0.0,
        sample_rate=44100.0,
        samples=np.zeros((2048, 1), dtype=np.float32),
    )
    snap = analyze_frame(frame)
    visualizer.update_data(snap, np.zeros((0, 0), dtype=np.float32))
    assert visualizer._is_active() is False
    assert visualizer._last_peak_bin == -1
    assert visualizer._last_bar_count == 0
    assert visualizer._last_wave_points == 0
    visualizer.update_data(None, None)
    assert visualizer.snapshot is None
    pix = visualizer.grab()
    assert not pix.isNull()


def test_visualizer_feed_with_history_draws_aurora(window, qtbot):
    window.goto(1)
    window.play_tone(440.0)
    window.pump_fake(timeout_s=0.8)
    qtbot.wait(80)
    visualizer = window.page_estudio.visualizer
    snap = window.bridge.latest()
    assert snap is not None
    history = np.tile(np.asarray(snap.dbfs, dtype=np.float32), (6, 1))
    visualizer.update_data(snap, history)
    assert visualizer.history.shape[0] == 6
    assert visualizer.grab().isNull() is False
