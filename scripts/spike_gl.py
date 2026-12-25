"""Spike de viabilidad OpenGL en hardware real (F4.6).

Uso: python scripts/spike_gl.py [spectrum|waveform|spectrogram|waterfall]

Con plataforma `windows` (escritorio real) crea contexto 3.3 Core, compila los
4 shaders y ejecuta `paintGL()` de cada widget con datos reales de análisis
(seno 440 Hz) tras `makeCurrent()`. En sesiones sin escritorio interactivo el
compositor no entrega eventos de exposición (verificado incluso con un
triángulo mínimo: 0 paints), por eso la evidencia de pintado se obtiene
invocando `paintGL()` con el contexto current, igual que hace Qt.
"""

from __future__ import annotations

import os
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))


def main() -> int:
    platform = os.environ.get("QT_QPA_PLATFORM", "windows")
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from src.visualization.capabilities import apply_surface_format, probe

    apply_surface_format()
    caps = probe(force_fallback=False)
    lines = [
        f"platform={platform}",
        f"probe_use_opengl={caps.use_opengl} version={caps.version} reason={caps.reason!r}",
    ]
    if not caps.use_opengl:
        lines.append("SPIKE_GL_OK=False (sin contexto OpenGL en este entorno)")
        sys.stdout.write("\n".join(lines) + "\n")
        return 2

    from src.visualization.gl_widgets import (
        SpectrogramGLWidget,
        SpectrumGLWidget,
        WaterfallGLWidget,
        WaveformGLWidget,
    )

    classes = {
        "spectrum": SpectrumGLWidget,
        "waveform": WaveformGLWidget,
        "spectrogram": SpectrogramGLWidget,
        "waterfall": WaterfallGLWidget,
    }
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    if only:
        classes = {only: classes[only]}

    import numpy as np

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
    hist = np.tile(snap.dbfs.astype(np.float32), (16, 1))
    lines.append(f"snapshot peak_hz={snap.peak_freq_hz:.1f} peak_dbfs={snap.peak_dbfs:.1f}")

    results = {}
    for name, cls in classes.items():
        w = cls()
        w.resize(480, 320)
        w.show()
        deadline = time.time() + 5
        while time.time() < deadline and getattr(w, "_program", None) is None:
            app.processEvents()
            time.sleep(0.05)
        w.update_data(snap, hist)
        app.processEvents()
        err = ""
        ok = False
        try:
            w.makeCurrent()  # PySide6: devuelve None (void), no comprobar truthiness
            w.paintGL()
            w.doneCurrent()
            ok = True
        except Exception as exc:  # noqa: BLE001 - el spike reporta, no oculta
            err = f"{type(exc).__name__}: {exc}"
        gl_err = getattr(w, "_gl_error", "")
        results[name] = ok and not gl_err
        lines.append(
            f"{name}: paintGL_ok={ok} program_linked={w._program is not None} "
            f"gl_error={gl_err!r} exc={err!r}"
        )
        try:
            w.release()
        except Exception:
            pass
        w.close()
        app.processEvents()
    all_ok = all(results.values()) and bool(results)
    lines.append(f"SPIKE_GL_OK={all_ok}")
    sys.stdout.write("\n".join(lines) + "\n")
    return 0 if all_ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
