"""Bench V3 (F9.5): arranque, latencia tap→análisis, callback y memoria acotada.

Uso: python scripts/bench.py   (salida por stdout; sin hardware, backend simulado)
"""

from __future__ import annotations

import os
import pathlib
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))


def main() -> int:
    import numpy as np

    t0 = time.perf_counter()
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from src.ui.main_window import MainWindow
    from src.ui.themes.theme import apply_theme

    apply_theme(app)
    win = MainWindow(fake_audio=True, force_fallback=True)
    win.show()
    app.processEvents()
    startup_s = time.perf_counter() - t0

    win.play_tone(1000.0)
    win.pump_fake(timeout_s=3.0)
    snap = win.bridge.latest()
    analysis_ms = win.bridge.last_analysis_latency_ms

    # Callback: media de pull_block con segmentos listos
    times = []
    for _ in range(30):
        s = time.perf_counter()
        win.engine.pull_block(1024)
        times.append(time.perf_counter() - s)
    win.bridge.pump_sync()
    cb_mean_ms = float(np.mean(times)) * 1000.0
    cb_max_ms = float(np.max(times)) * 1000.0

    hist = win.bridge.history_array()
    lines = [
        f"startup_s={startup_s:.3f}",
        f"renderer={win._caps.summary()}",
        f"peak_hz={snap.peak_freq_hz if snap else -1:.1f} peak_dbfs={snap.peak_dbfs if snap else 0:.1f}",
        f"analysis_latency_ms={analysis_ms:.3f}",
        f"callback_mean_ms={cb_mean_ms:.3f} callback_max_ms={cb_max_ms:.3f}",
        f"dropped_frames={win.bridge.dropped_frames} underruns={win.engine.underrun_count}",
        f"history_shape={hist.shape} (máx 256x128 acotado)",
    ]
    sys.stdout.write("\n".join(lines) + "\n")
    win.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
