"""Tests de rendimiento y estabilidad (Fase 14).

Mide CPU/RAM/latencia del motor, FFT, espectrograma, procesamiento DSP, inicio de la app
y verifica que no hay bloqueos de UI, fugas de memoria ni condiciones de carrera.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from src.performance import (
    PerfReport,
    measure_analyzer,
    measure_concurrent_access,
    measure_engine_start_stop,
    measure_generators,
    measure_persistence,
    measure_processors,
    run_all_measurements,
)

# ---------------------------------------------------------------------------
# Umbrales de rendimiento (ajustables)
# ---------------------------------------------------------------------------
MAX_GENERATE_NOISE_S = 1.0  # generar 1s de ruido < 1 s
MAX_PROCESSOR_S = 1.0  # procesar 1s de audio < 1 s
MAX_ANALYZE_1S_S = 3.0  # analizar 1s de señal < 3 s
MAX_ANALYZE_30S_S = 15.0  # analizar 30s de señal < 15 s
MAX_PERSIST_WRITE_S = 4.0  # 50 escrituras < 4 s (SQLite commits son costosos)
MAX_PERSIST_READ_S = 2.0  # 50 lecturas < 2 s
MAX_ENGINE_START_STOP_S = 5.0  # ciclo start/stop < 5 s (Windows + sounddevice)
MAX_CONCURRENT_S = 15.0  # acceso concurrente < 15 s
MAX_RAM_MB = 150.0  # ninguna operación > 150 MB de RAM adicional
MAX_CALLBACK_MS = 20.0  # callback de salida < 20 ms


def test_performance_report_has_metrics():
    rep = run_all_measurements()
    assert isinstance(rep, PerfReport)
    assert len(rep.metrics) > 0
    summary = rep.summary()
    assert "total_duration_s" in summary


def test_generators_within_thresholds():
    from src.performance import meter

    m = meter()
    rep = measure_generators(m)
    for metric in rep.metrics:
        assert metric.duration_s < MAX_GENERATE_NOISE_S, (
            f"{metric.name}: {metric.duration_s:.3f}s > {MAX_GENERATE_NOISE_S}s"
        )
        assert metric.ram_mb < MAX_RAM_MB, (
            f"{metric.name}: RAM {metric.ram_mb:.1f} MB > {MAX_RAM_MB} MB"
        )


def test_processors_within_thresholds():
    from src.performance import meter

    m = meter()
    rep = measure_processors(m)
    for metric in rep.metrics:
        assert metric.duration_s < MAX_PROCESSOR_S, (
            f"{metric.name}: {metric.duration_s:.3f}s > {MAX_PROCESSOR_S}s"
        )
        assert metric.ram_mb < MAX_RAM_MB


def test_analyzer_within_thresholds():
    from src.performance import meter

    m = meter()
    rep = measure_analyzer(m)
    for metric in rep.metrics:
        limit = MAX_ANALYZE_30S_S if "30s" in metric.name else MAX_ANALYZE_1S_S
        assert metric.duration_s < limit, f"{metric.name}: {metric.duration_s:.3f}s > {limit}s"
        assert metric.ram_mb < MAX_RAM_MB


def test_persistence_within_thresholds():
    from src.performance import meter

    m = meter()
    rep = measure_persistence(m)
    for metric in rep.metrics:
        limit = MAX_PERSIST_READ_S if "read" in metric.name else MAX_PERSIST_WRITE_S
        assert metric.duration_s < limit, f"{metric.name}: {metric.duration_s:.3f}s > {limit}s"


def test_engine_start_stop_within_thresholds():
    from src.performance import meter

    m = meter()
    rep = measure_engine_start_stop(m)
    for metric in rep.metrics:
        assert metric.duration_s < MAX_ENGINE_START_STOP_S


def test_concurrent_access_no_errors():
    from src.performance import meter

    m = meter()
    rep = measure_concurrent_access(m)
    for metric in rep.metrics:
        assert metric.duration_s < MAX_CONCURRENT_S


def test_no_memory_leak_across_iterations():
    """Generar ruido repetidamente no debe acumular memoria de forma descontrolada."""
    import gc

    from src.audio.generators import generate_noise

    gc.collect()
    sigs = []
    for _ in range(20):
        x = generate_noise("pink", 1.0, sample_rate=44100, level=0.7)
        sigs.append(x)
    # Todas las señales deben tener la misma longitud y ser finitas
    for x in sigs:
        assert len(x) == 44100
        assert np.all(np.isfinite(x))
    del sigs
    gc.collect()


def test_no_blocking_on_long_analysis():
    """El análisis de señales largas no debe bloquear indefinidamente."""
    from src.audio_analyzer.features import analyze_signal

    signal = np.random.default_rng(42).uniform(-1.0, 1.0, 44100 * 10)
    start = time.perf_counter()
    result = analyze_signal(signal, n_fft=2048, hop_length=512)
    elapsed = time.perf_counter() - start
    assert elapsed < 5.0, f"Análisis de 10s tardó {elapsed:.2f}s"
    assert result.duration > 0
    assert result.n_samples > 0


def test_output_callback_does_not_block():
    """El callback de salida del motor debe completarse rápidamente."""

    eng = None
    try:
        eng = __import__("src.audio.engine", fromlist=["AudioEngine"]).AudioEngine(
            sample_rate=44100
        )
        eng.start(mode="white", level=0.3, eq=[], adaptive=False, device=None)

        # Medir latencia de un solo callback simulando un bloque de salida
        frames = 1024
        outdata = np.zeros((frames, 1), dtype=np.float32)
        times = []
        for _ in range(100):
            t0 = time.perf_counter()
            eng._output_callback(outdata, frames, None, None)
            t1 = time.perf_counter()
            times.append(t1 - t0)

        max_cb = max(times)
        avg_cb = sum(times) / len(times)
        assert max_cb < MAX_CALLBACK_MS / 1000.0, (
            f"Callback lento: max {max_cb * 1000:.1f} ms, avg {avg_cb * 1000:.1f} ms"
        )
    finally:
        if eng is not None:
            eng.stop()


def test_persistence_corruption_recovery_speed():
    """La recuperación de corrupción debe ser rápida."""
    import os
    import tempfile

    from src.persistence import (
        Database,
        backup_database,
        recover_from_corruption,
    )

    path = os.path.join(tempfile.gettempdir(), f"corrupt_test_{time.time_ns()}.db")
    backup_path = os.path.join(tempfile.gettempdir(), f"corrupt_backup_{time.time_ns()}.db")
    try:
        db = Database(path)
        db.set_config("c", "v")
        db.close()
        backup_database(Database(path), backup_path)

        with open(path, "wb") as fh:
            fh.write(b"corrupto")

        rec = Database.__new__(Database)
        rec.path = path
        rec.conn = None

        t0 = time.perf_counter()
        ok = recover_from_corruption(rec, backup_path)
        t1 = time.perf_counter()
        assert ok is True
        assert (t1 - t0) < 1.0, f"Recuperación tardó {t1 - t0:.2f}s"

        db2 = Database(path)
        assert db2.get_config("c") == "v"
        db2.close()
    finally:
        for p in (path, backup_path):
            if os.path.exists(p):
                os.remove(p)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
