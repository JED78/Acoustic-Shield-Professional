"""Métricas de rendimiento y detección de bloqueos (Fase 14).

Proporciona utilidades para medir CPU, RAM y latencia de los módulos críticos
del motor de audio, FFT, espectrograma, procesamiento DSP e inicio de la app,
además de pruebas de estrés para evitar bloqueos de UI y condiciones de carrera.
"""

from __future__ import annotations

import gc
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from ..logger import logger

try:
    import psutil  # type: ignore

    _PSUTIL = True
except Exception:  # pragma: no cover - depende del entorno
    psutil = None
    _PSUTIL = False


@dataclass
class PerfMetric:
    """Una sola medición de rendimiento."""

    name: str
    duration_s: float
    cpu_percent: float
    ram_mb: float
    samples: int
    iterations: int


@dataclass
class PerfReport:
    """Reporte de rendimiento agregado."""

    metrics: list[PerfMetric] = field(default_factory=list)

    def add(self, metric: PerfMetric) -> None:
        self.metrics.append(metric)

    def summary(self) -> dict[str, Any]:
        if not self.metrics:
            return {"metrics": []}
        return {
            "metrics": [
                {
                    "name": m.name,
                    "duration_s": round(m.duration_s, 6),
                    "cpu_percent": round(m.cpu_percent, 2),
                    "ram_mb": round(m.ram_mb, 2),
                    "samples": m.samples,
                    "iterations": m.iterations,
                }
                for m in self.metrics
            ],
            "total_duration_s": round(sum(m.duration_s for m in self.metrics), 6),
            "avg_cpu_percent": round(
                sum(m.cpu_percent for m in self.metrics) / len(self.metrics), 2
            ),
            "max_ram_mb": round(max(m.ram_mb for m in self.metrics), 2),
        }


class PerformanceMeter:
    """Mide duración, CPU y RAM de una función objetivo."""

    def __init__(self) -> None:
        self._process = psutil.Process() if _PSUTIL else None

    def _sample(self) -> tuple[float, float]:
        """Devuelve (cpu_percent, ram_mb) del proceso actual."""
        if self._process is None:
            return 0.0, 0.0
        try:
            cpu = self._process.cpu_percent(interval=0.0)
            mem = self._process.memory_info().rss / (1024 * 1024)
            return cpu, mem
        except Exception:
            return 0.0, 0.0

    def measure(
        self,
        name: str,
        func: Callable[[], Any],
        iterations: int = 1,
        samples: int = 0,
    ) -> PerfMetric:
        """Ejecuta `func` `iterations` veces y mide tiempo, CPU y RAM."""
        gc.collect()
        cpu_before, ram_before = self._sample()
        start = time.perf_counter()
        for _ in range(max(1, iterations)):
            func()
        elapsed = time.perf_counter() - start
        cpu_after, ram_after = self._sample()
        return PerfMetric(
            name=name,
            duration_s=elapsed,
            cpu_percent=max(cpu_after - cpu_before, 0.0),
            ram_mb=max(ram_after - ram_before, 0.0),
            samples=samples,
            iterations=max(1, iterations),
        )

    def measure_signal(
        self,
        name: str,
        func: Callable[[np.ndarray], Any],
        signal: np.ndarray,
        iterations: int = 1,
    ) -> PerfMetric:
        """Mide el rendimiento de una función que procesa una señal (un solo argumento)."""
        return self.measure(name, lambda: func(signal), iterations=iterations, samples=len(signal))

    def measure_signal_kwargs(
        self,
        name: str,
        func: Callable[..., Any],
        kwargs: dict,
        iterations: int = 1,
        samples: int = 0,
    ) -> PerfMetric:
        """Mide el rendimiento de una función con argumentos nombrados."""
        return self.measure(name, lambda: func(**kwargs), iterations=iterations, samples=samples)


def meter() -> PerformanceMeter:
    """Devuelve una instancia de PerformanceMeter."""
    return PerformanceMeter()


# ---------------------------------------------------------------------------
# Medidores de módulos críticos
# ---------------------------------------------------------------------------


def measure_generators(meter: PerformanceMeter) -> PerfReport:
    """Mide el rendimiento de los generadores de ruido."""
    from src.audio.generators import generate_noise

    report = PerfReport()
    modes = ["white", "pink", "brown", "blue", "grey", "ambient", "band"]
    signal_len = 44100  # 1 segundo
    for mode in modes:
        kwargs = {
            "mode": mode,
            "duration_s": signal_len / 44100.0,
            "sample_rate": 44100,
            "level": 0.7,
        }
        m = meter.measure_signal_kwargs(
            f"generate_noise[{mode}]",
            generate_noise,
            kwargs,
            iterations=10,
            samples=signal_len,
        )
        report.add(m)
    return report


def measure_processors(meter: PerformanceMeter) -> PerfReport:
    """Mide el rendimiento de los procesadores DSP."""
    from src.audio.processors import apply_eq, limit_peak, magnitude_db, rms

    report = PerfReport()
    signal = np.random.default_rng(42).uniform(-1.0, 1.0, 44100)
    eq_bands = [(1000.0, 6.0), (2000.0, -3.0)]

    m = meter.measure_signal_kwargs(
        "processors.apply_eq",
        apply_eq,
        {"x": signal, "bands": eq_bands, "sample_rate": 44100},
        iterations=10,
        samples=len(signal),
    )
    report.add(m)
    m = meter.measure_signal_kwargs(
        "processors.limit_peak",
        limit_peak,
        {"x": signal, "threshold": 0.95, "lookahead_s": 0.005, "sample_rate": 44100},
        iterations=10,
        samples=len(signal),
    )
    report.add(m)
    m = meter.measure_signal("processors.rms", rms, signal, iterations=100)
    report.add(m)
    m = meter.measure_signal_kwargs(
        "processors.magnitude_db",
        magnitude_db,
        {"x": signal, "sample_rate": 44100, "bins": 256},
        iterations=10,
        samples=len(signal),
    )
    report.add(m)
    return report


def measure_analyzer(meter: PerformanceMeter) -> PerfReport:
    """Mide el rendimiento del analizador de audio (FFT, espectrograma, características)."""
    from src.audio_analyzer.features import analyze_signal

    report = PerfReport()
    signal = np.random.default_rng(42).uniform(-1.0, 1.0, 44100)

    m = meter.measure_signal("analyzer.analyze_signal(1s)", analyze_signal, signal, iterations=3)
    report.add(m)

    # Señal larga (30 segundos) para detectar fugas de memoria o lentitud
    long_signal = np.random.default_rng(42).uniform(-1.0, 1.0, 44100 * 30)
    m = meter.measure_signal(
        "analyzer.analyze_signal(30s)", analyze_signal, long_signal, iterations=1
    )
    report.add(m)

    return report


def measure_persistence(meter: PerformanceMeter) -> PerfReport:
    """Mide el rendimiento de las operaciones de persistencia SQLite."""
    import tempfile

    from src.persistence import Database, delete_all_data, validate_database

    report = PerfReport()
    path = os.path.join(tempfile.gettempdir(), f"perf_test_{time.time_ns()}.db")
    try:
        db = Database(path)

        counter = [0]

        def write_ops() -> None:
            counter[0] += 1
            i = counter[0]
            db.set_config(f"perf_key_{i}", {"x": list(range(100))})
            db.save_profile(f"perf_p_{i}", "Perfil", {"sources": ["white"] * 10})
            db.add_favorite(f"perf_f_{i}", "Fav", "profile")
            db.save_session(f"perf_s_{i}", "Sesión", "2026-01-01T00:00:00Z", None)
            db.save_session_result(f"perf_r_{i}", f"perf_s_{i}", "A", "comfort", 8.0)
            db.set_preference(f"perf_pref_{i}", "valor")
            db.set_version(f"perf_comp_{i}", "1.0.0")

        m = meter.measure("persistence.write_ops", write_ops, iterations=50)
        report.add(m)

        def read_ops() -> None:
            db.get_config("perf_key_1")
            db.load_profile("perf_p_1")
            db.list_profiles()
            db.list_favorites()
            db.list_sessions()
            db.get_session_results("perf_s_1")
            db.get_preference("perf_pref_1")
            db.get_versions()
            db.list_preferences()

        m = meter.measure("persistence.read_ops", read_ops, iterations=50)
        report.add(m)

        m = meter.measure("persistence.validate", lambda: validate_database(db), iterations=10)
        report.add(m)

        m = meter.measure("persistence.delete_all", lambda: delete_all_data(db), iterations=1)
        report.add(m)

        db.close()
    finally:
        if os.path.exists(path):
            try:
                os.remove(path)
            except PermissionError:
                pass

    return report


def measure_engine_start_stop(meter: PerformanceMeter) -> PerfReport:
    """Mide el tiempo de inicio y parada del motor de audio."""
    from src.audio.engine import AudioEngine

    report = PerfReport()

    def cycle() -> None:
        eng = AudioEngine(sample_rate=44100)
        try:
            eng.start(mode="white", level=0.3, eq=[], adaptive=False, device=None)
            time.sleep(0.05)
        finally:
            eng.stop()

    m = meter.measure("engine.start_stop_cycle", cycle, iterations=3)
    report.add(m)
    return report


def measure_concurrent_access(meter: PerformanceMeter) -> PerfReport:
    """Prueba de acceso concurrente al motor de audio para detectar condiciones de carrera."""
    from src.audio.engine import AudioEngine

    report = PerfReport()
    errors: list[str] = []

    def worker(eng: AudioEngine, iterations: int) -> None:
        try:
            for i in range(iterations):
                eng.set_mode("white" if i % 2 == 0 else "pink")
                eng.set_level(0.3 + (i % 5) * 0.1)
                eng.set_eq([(1000.0, float(i % 3)), (2000.0, -1.0)])
                eng.get_mode()
                eng.get_level()
                eng.get_eq()
                eng.safety_snapshot()
        except Exception as exc:  # pragma: no cover - registro de errores de carrera
            errors.append(str(exc))

    eng = AudioEngine(sample_rate=44100)
    try:
        eng.start(mode="white", level=0.3, eq=[], adaptive=False, device=None)
        threads = [threading.Thread(target=worker, args=(eng, 100)) for _ in range(4)]
        start = time.perf_counter()
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        elapsed = time.perf_counter() - start
    finally:
        eng.stop()

    if errors:
        raise RuntimeError(f"Errores de concurrencia detectados: {errors[:5]}")

    report.add(
        PerfMetric(
            name="engine.concurrent_access",
            duration_s=elapsed,
            cpu_percent=0.0,
            ram_mb=0.0,
            samples=400,
            iterations=4,
        )
    )
    return report


def run_all_measurements() -> PerfReport:
    """Ejecuta todas las mediciones de rendimiento y devuelve el reporte."""
    m = meter()
    report = PerfReport()

    report.metrics.extend(measure_generators(m).metrics)
    report.metrics.extend(measure_processors(m).metrics)
    report.metrics.extend(measure_analyzer(m).metrics)
    report.metrics.extend(measure_persistence(m).metrics)
    report.metrics.extend(measure_engine_start_stop(m).metrics)
    report.metrics.extend(measure_concurrent_access(m).metrics)

    logger.info("Reporte de rendimiento: %s", report.summary())
    return report


if __name__ == "__main__":
    rep = run_all_measurements()
    import sys

    sys.stdout.write(rep.summary() + "\n")
