"""Puente tap→ring→worker→render. Señales en proceso, sin canal web."""

from __future__ import annotations

import queue
import threading
import time
from collections import deque

import numpy as np

from .analysis_worker import AnalysisConfig, SpectrumSnapshot, analyze_frame
from .audio_frame import AudioFrame
from .frame_buffer import FrameRingBuffer

HISTORY_FRAMES = 256


class TapBridge:
    """Recibe frames del tap del engine (hilo de audio) sin bloquearlo.

    - `push` es O(1) (ring + cola acotada); el análisis ocurre en un hilo
      worker o de forma síncrona con `pump_sync()` (tests/headless).
    - Mantiene la historia FFT (espectrograma/waterfall) acotada.
    """

    def __init__(self, config: AnalysisConfig | None = None) -> None:
        self.config = config or AnalysisConfig()
        self.ring = FrameRingBuffer(max_frames=64)
        self._queue: queue.Queue = queue.Queue(maxsize=64)
        self._lock = threading.Lock()
        self._latest: SpectrumSnapshot | None = None
        self._history: deque[np.ndarray] = deque(maxlen=HISTORY_FRAMES)
        self._prev_db: np.ndarray | None = None
        self._prev_session: int | None = None
        self._engine = None
        self._worker: threading.Thread | None = None
        self._stop = threading.Event()
        self.dropped_frames = 0
        self.last_analysis_latency_ms = 0.0

    # -- conexión con el motor -------------------------------------------------
    def attach(self, engine) -> None:
        self._engine = engine
        engine.tap_callback = self.on_tap

    def detach(self) -> None:
        if self._engine is not None:
            self._engine.tap_callback = None
            self._engine = None

    def on_tap(self, frame: AudioFrame) -> None:
        """Llamado desde el callback de audio: solo encolar, nunca analizar."""
        self.ring.push(frame)
        try:
            self._queue.put_nowait(frame)
        except queue.Full:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            self._queue.put_nowait(frame)
            self.dropped_frames += 1

    # -- worker ----------------------------------------------------------------
    def start_worker(self) -> None:
        if self._worker is not None and self._worker.is_alive():
            return
        self._stop.clear()
        self._worker = threading.Thread(
            target=self._worker_loop, daemon=True, name="tap-bridge-worker"
        )
        self._worker.start()

    def stop_worker(self) -> None:
        self._stop.set()
        self._queue.put_nowait(None)
        if self._worker is not None:
            self._worker.join(timeout=2.0)
            self._worker = None

    def _worker_loop(self) -> None:
        while not self._stop.is_set():
            try:
                frame = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            if frame is None:
                break
            self._process(frame)

    def pump_sync(self) -> int:
        """Procesa síncronamente todo lo encolado. Devuelve nº de frames."""
        n = 0
        while True:
            try:
                frame = self._queue.get_nowait()
            except queue.Empty:
                break
            if frame is None:
                continue
            self._process(frame)
            n += 1
        return n

    def _process(self, frame: AudioFrame) -> None:
        t0 = time.perf_counter()
        snap = analyze_frame(frame, self.config, self._prev_db, self._prev_session)
        with self._lock:
            if self._latest is not None and snap.session_id != self._latest.session_id:
                self._history.clear()
            self._prev_db, self._prev_session = snap.dbfs.copy(), snap.session_id
            self._latest = snap
            self._history.append(snap.dbfs.astype(np.float32))
            self.last_analysis_latency_ms = (time.perf_counter() - t0) * 1000.0

    # -- lectura para render -----------------------------------------------------
    def latest(self) -> SpectrumSnapshot | None:
        with self._lock:
            return self._latest

    def history_array(self) -> np.ndarray:
        """Forma (t_frames, n_bins) float32 dBFS, más reciente al final."""
        with self._lock:
            if not self._history:
                return np.zeros((0, self.config.n_bins), dtype=np.float32)
            return np.array(list(self._history), dtype=np.float32)

    def reset(self) -> None:
        with self._lock:
            self._latest = None
            self._history.clear()
            self._prev_db = None
            self._prev_session = None
        self.ring.clear()

    def wait_idle(self, timeout: float = 5.0) -> bool:
        """Espera a que la cola se vacíe (tests)."""
        deadline = time.perf_counter() + timeout
        while time.perf_counter() < deadline:
            if self._queue.empty():
                # pequeña ventana para que el worker publique el último snapshot
                time.sleep(0.02)
                if self._queue.empty():
                    return True
            time.sleep(0.01)
        return self._queue.empty()
