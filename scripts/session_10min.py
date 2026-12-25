"""Sesión larga (F9.3): 10 min de audio simulado, memoria acotada.

Uso: python scripts/session_10min.py
Tira del backend simulado a toda velocidad (600 s de audio), con el worker FFT
activo, y mide RSS del proceso cada 60 s simulados. Falla si la historia FFT,
el ring o la RAM crecen sin cota.
"""

from __future__ import annotations

import ctypes
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

SR = 44100
TOTAL_S = 600.0
BLOCK = 2048


class _PMC(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def rss_mb() -> float:
    pmc = _PMC()
    pmc.cb = ctypes.sizeof(_PMC)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    gcp = ctypes.windll.kernel32.GetCurrentProcess
    gcp.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PMC), ctypes.c_ulong]
    psapi.GetProcessMemoryInfo.restype = ctypes.c_bool
    ok = psapi.GetProcessMemoryInfo(gcp(), ctypes.byref(pmc), pmc.cb)
    return (pmc.WorkingSetSize / (1024 * 1024)) if ok else -1.0


def main() -> int:
    import faulthandler

    faulthandler.enable()
    faulthandler.dump_traceback_later(120, repeat=True)  # diagnóstico si se bloquea

    from src.audio.engine import AudioEngine
    from src.visualization import TapBridge

    eng = AudioEngine(sample_rate=SR)
    eng.safety.config.soft_ramp_s = 0.05
    bridge = TapBridge()
    bridge.attach(eng)
    bridge.start_worker()
    lines = []
    try:
        eng.start(mode="white", level=0.3, eq=[], adaptive=False, fake=True)
        # Calentamiento: 10 s simulados para estabilizar pools del productor
        for _ in range(int(10 * SR / BLOCK)):
            eng.pull_block(BLOCK)
        bridge.wait_idle(timeout=5.0)
        rss0 = rss_mb()
        blocks_total = int(TOTAL_S * SR / BLOCK)
        report_every = int(60 * SR / BLOCK)
        t0 = time.perf_counter()
        for i in range(1, blocks_total + 1):
            eng.pull_block(BLOCK)
            if i % report_every == 0:
                bridge.wait_idle(timeout=10.0)
                lines.append(
                    f"t_sim={i * BLOCK / SR:.0f}s rss={rss_mb():.1f}MB "
                    f"hist={bridge.history_array().shape} ring={len(bridge.ring)} "
                    f"dropped={bridge.dropped_frames} underruns={eng.underrun_count}"
                )
        elapsed = time.perf_counter() - t0
        bridge.wait_idle(timeout=5.0)
        rss1 = rss_mb()
        hist = bridge.history_array()
        growth = rss1 - rss0
        lines.append(f"rss_start={rss0:.1f}MB rss_end={rss1:.1f}MB growth={growth:.1f}MB")
        lines.append(f"wall_s={elapsed:.1f} hist_shape={hist.shape} ring_len={len(bridge.ring)}")
        ok = growth < 60.0 and hist.shape[0] <= 256 and len(bridge.ring) <= 64
        lines.append(f"SESSION_10MIN_OK={ok}")
    finally:
        eng.stop()
        bridge.stop_worker()
        bridge.detach()
    sys.stdout.write("\n".join(lines) + "\n")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
