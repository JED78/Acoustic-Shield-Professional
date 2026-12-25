"""Validación de audio real (F3/F13): dispositivo por defecto, tap y latencias.

Uso: python scripts/audio_real.py [--seconds 2.5] [--freq 1000] [--level 0.15]
Reproduce un tono corto por la salida por defecto y comprueba que el tap
FINAL_OUTPUT ve el tono esperado. Sin --skip-mic no abre el micrófono.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))


def main() -> int:
    parser = argparse.ArgumentParser(description="Validación de audio real")
    parser.add_argument("--seconds", type=float, default=2.5)
    parser.add_argument("--freq", type=float, default=1000.0)
    parser.add_argument("--level", type=float, default=0.15)
    parser.add_argument(
        "--mic-seconds",
        type=float,
        default=1.0,
        help="segundos midiendo el micrófono por defecto (perspectiva, no aserción)",
    )
    args = parser.parse_args()

    import sounddevice as sd

    devices = sd.query_devices()
    outs = [d for d in devices if d.get("max_output_channels", 0) > 0]
    header = [f"dispositivos_salida={len(outs)} default_output={sd.default.device[1]}"]
    header += [f"  out[{d['index']}] {d['name']} sr={d['default_samplerate']:.0f}" for d in outs]
    sys.stdout.write("\n".join(header) + "\n")

    from src.audio.engine import AudioEngine
    from src.visualization import TapBridge
    from src.visualization.analysis_worker import AnalysisConfig

    eng = AudioEngine()
    eng.safety.config.soft_ramp_s = 0.05
    bridge = TapBridge(AnalysisConfig(smoothing=0.0))
    bridge.attach(eng)
    bridge.start_worker()
    lines = []
    try:
        eng.start(
            mode="tone",
            level=args.level,
            eq=[],
            adaptive=False,
            freq=args.freq,
            waveform="sine",
            fake=False,
        )
        time.sleep(args.seconds)
        bridge.wait_idle(timeout=2.0)
        snap = bridge.latest()
        stream = eng._output_stream
        lat_out = "n/a"
        try:
            lat = stream.latency if stream is not None else None
            # sounddevice expone float (salida) o namedtuple según versión/hostapi
            lat_out = (
                f"{float(lat):.4f}s" if isinstance(lat, (int, float)) else f"{lat.output:.4f}s"
            )
        except Exception as exc:
            lat_out = f"n/a ({exc})"
        lines.append(f"running={eng.running} underruns={eng.underrun_count}")
        lines.append(f"stream_latency_output={lat_out}")
        lines.append(f"dropped_frames={bridge.dropped_frames}")
        if snap is None:
            lines.append("REAL_AUDIO_OK=False (sin snapshots del tap)")
            ok = False
        else:
            lines.append(
                f"tap peak_hz={snap.peak_freq_hz:.1f} peak_dbfs={snap.peak_dbfs:.1f} "
                f"rms_dbfs={snap.rms_dbfs:.1f} clipping={snap.clipping}"
            )
            ok = abs(snap.peak_freq_hz - args.freq) <= 60.0 and snap.rms_linear > 1e-4
            lines.append(f"REAL_AUDIO_OK={ok}")
    finally:
        try:
            eng.stop()
        finally:
            bridge.stop_worker()
            bridge.detach()

    if args.mic_seconds > 0:
        try:
            import numpy as np

            rec = sd.rec(
                int(args.mic_seconds * 44100), samplerate=44100, channels=1, dtype="float32"
            )
            sd.wait()
            rms = float(np.sqrt(np.mean(np.asarray(rec, dtype=np.float64) ** 2)))
            lines.append(f"mic_rms={rms:.5f} (medición ambiental, sin aserción)")
        except Exception as exc:
            lines.append(f"mic_error={exc}")

    sys.stdout.write("\n".join(lines) + "\n")
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
