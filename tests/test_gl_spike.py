"""Validación OpenGL real (F4.6): shaders + paintGL en contexto 3.3.

Se salta automáticamente si el probe no consigue un contexto OpenGL
(entornos offscreen/CI), y en ese caso el fallback QPainter está cubierto
por `tests/test_gui_v3.py`.
"""

from __future__ import annotations

import numpy as np
import pytest

pytestmark = [pytest.mark.opengl, pytest.mark.gui]


def _tone_snapshot():
    from src.visualization.analysis_worker import analyze_frame
    from src.visualization.audio_frame import AudioFrame

    t = np.arange(44100) / 44100.0
    frame = AudioFrame(
        session_id=1,
        seq=1,
        timestamp=0.0,
        playback_pos_s=0.0,
        sample_rate=44100.0,
        samples=(0.8 * np.sin(2 * np.pi * 440 * t)).astype(np.float32).reshape(-1, 1),
    )
    snap = analyze_frame(frame)
    return snap, np.tile(snap.dbfs.astype(np.float32), (16, 1))


@pytest.mark.parametrize(
    "kind",
    [
        "spectrum",
        "waveform",
        "spectrogram",
        "waterfall",
        "columns3d",
        "particles",
        "ribbon",
        "history3d",
    ],
)
def test_gl_widget_paints_with_real_data(qtbot, kind):
    from src.visualization.capabilities import apply_surface_format, probe

    apply_surface_format()
    caps = probe(force_fallback=False)
    if not caps.use_opengl:
        pytest.skip(f"sin contexto OpenGL disponible ({caps.reason})")

    from src.visualization.gl_widgets import create_chart

    widget = create_chart(kind, use_opengl=True)
    qtbot.addWidget(widget)
    widget.resize(480, 320)
    widget.show()
    qtbot.waitExposed(widget)
    import time

    deadline = time.time() + 5
    while time.time() < deadline and getattr(widget, "_program", None) is None:
        qtbot.wait(50)
    assert widget._program is not None, f"programa no enlazado: {widget._gl_error!r}"

    snap, hist = _tone_snapshot()
    widget.update_data(snap, hist)
    widget.makeCurrent()  # PySide6: devuelve None (void)
    try:
        widget.paintGL()  # no debe lanzar ni crashear con datos reales
    finally:
        widget.doneCurrent()
    widget.release()


@pytest.mark.parametrize(
    "kind",
    [
        "spectrum",
        "waveform",
        "spectrogram",
        "waterfall",
        "columns3d",
        "particles",
        "ribbon",
        "history3d",
    ],
)
def test_gl_widget_actually_draws_pixels(qtbot, kind):
    """Regresión: el widget debe producir píxeles no-fondo reales.

    Se lee con grabFramebuffer() tras paints del bucle de eventos (el FBO
    que Qt presenta). Cubre los defectos históricos: tipo de atributo
    inválido (antes 0x5121), uniforms float que PySide6 6.12 no fijaba,
    ausencia de VAO en perfil Core y rutas GL_POINTS/indexada que no
    rasterizaban en este driver.
    """
    import time

    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QHBoxLayout, QWidget

    from src.visualization.capabilities import probe

    caps = probe(force_fallback=False)
    if not caps.use_opengl:
        pytest.skip(f"sin contexto OpenGL disponible ({caps.reason})")

    from src.visualization.gl_widgets import create_chart

    host = QWidget()
    lay = QHBoxLayout(host)
    widget = create_chart(kind, use_opengl=True)
    lay.addWidget(widget)
    qtbot.addWidget(host)
    host.resize(800, 500)
    host.show()
    qtbot.waitExposed(host)
    deadline = time.time() + 5
    while time.time() < deadline and getattr(widget, "_program", None) is None:
        qtbot.wait(50)
    assert widget._program is not None, f"programa no enlazado: {widget._gl_error!r}"

    snap, hist = _tone_snapshot()
    widget.update_data(snap, hist)
    nobg_pct = 0.0
    deadline = time.time() + 5
    while time.time() < deadline:
        qtbot.wait(100)
        img = widget.grabFramebuffer().convertToFormat(QImage.Format.Format_RGBA8888)
        arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(img.height(), img.width(), 4)
        rgb = arr[:, :, :3].astype(int)
        dist = np.abs(rgb - np.array([8, 11, 18])).sum(axis=2)
        nobg_pct = float((dist > 40).mean() * 100)
        if nobg_pct > 0.5:
            break
    widget.release()
    assert nobg_pct > 0.5, f"{kind}: sin contenido visible ({nobg_pct}%)"
