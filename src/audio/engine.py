"""Motor de audio V3: reproducción + tap de análisis de la salida final.

Cambios frente a V2 (ver AUDIT_V3.md):
- El callback de audio SOLO consume samples, aplica SafetyEngine y publica
  el tap. La generación (FFT de ruido/EQ/limitador) ocurre en un hilo
  productor con cola de segmentos acotada: nunca dentro del callback.
- Tap: cada bloque entregado al dispositivo se publica como AudioFrame
  (señal digital FINAL, tras volumen+limitador+safety) para el puente
  de visualización. Copia O(frames), sin FFT ni E/S en el callback.
- Pausa real que conserva la posición; archivo reproducible en orden;
  mezclador acústico conectado al camino real; tono con su frecuencia.
- `pull_block()` + `start(fake=True)`: backend simulado para tests sin hardware.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from ..logger import logger
from ..safety_engine import SafetyConfig, SafetyEngine
from ..visualization.audio_frame import AnalysisSource, AudioFrame, PlaybackState
from . import generators, processors

DEFAULT_SAMPLE_RATE = 44100
DEFAULT_BUFFER_S = 2.0
DEFAULT_FADE_S = 0.05
DEFAULT_LIMITER_THRESHOLD = 0.95
DEFAULT_ADAPTIVE_GAIN = 1.0
MAX_ADAPTIVE_GAIN = 1.0
MIN_ADAPTIVE_GAIN = 0.2
MIC_HISTORY_SIZE = 128
EQ_BAND_FREQS = [
    31.0,
    62.0,
    125.0,
    250.0,
    500.0,
    1000.0,
    2000.0,
    4000.0,
    8000.0,
    16000.0,
]
MAX_QUEUED_SEGMENTS = 3


@dataclass
class _Params:
    mode: str = "white"
    level: float = 0.3
    eq: list = field(default_factory=lambda: [(f, 0.0) for f in EQ_BAND_FREQS])
    adaptive: bool = False
    freq: float | None = None
    waveform: str = "sine"
    filters: list = field(default_factory=list)  # [(tipo, hz_o_banda), ...]
    mixer: object | None = None
    file_path: str | None = None
    gen: int = 0


class AudioEngine:
    """Gestiona streams de salida/entrada y publica el tap de análisis."""

    tap_callback = None  # Callable[[AudioFrame], None] | None (lo fija TapBridge)

    def __init__(
        self,
        sample_rate: float = DEFAULT_SAMPLE_RATE,
        buffer_s: float = DEFAULT_BUFFER_S,
        fade_s: float = DEFAULT_FADE_S,
        limiter_threshold: float = DEFAULT_LIMITER_THRESHOLD,
        mp3_path: str | None = None,
        safety_config: SafetyConfig | None = None,
    ) -> None:
        self._sr = float(sample_rate)
        self._buffer_s = float(buffer_s)
        self._fade_s = float(fade_s)
        self._limiter_threshold = float(limiter_threshold)
        self._lock = threading.RLock()
        self._running = False
        self._paused = False
        self._params = _Params()
        self._adaptive_gain = DEFAULT_ADAPTIVE_GAIN
        self._mic_rms = 0.0
        self._mic_history: list[np.ndarray] = []
        self._mic_history_max = MIC_HISTORY_SIZE
        self._input_stream = None
        self._output_stream = None
        self._output_callback = self._make_output_callback()
        self._input_callback = self._make_input_callback()
        self._mp3_path = mp3_path
        # Productor de segmentos (fuera del callback)
        self._segments: deque[np.ndarray] = deque(maxlen=MAX_QUEUED_SEGMENTS)
        self._seg_cond = threading.Condition()
        self._producer_thread: threading.Thread | None = None
        self._producer_stop = threading.Event()
        self._file_data: np.ndarray | None = None
        self._file_cursor = 0
        self._file_loaded_for: str | None = None
        # Consumo en callback
        self._cur: np.ndarray | None = None
        self._cur_pos = 0
        self._old: np.ndarray | None = None
        self._fade_pos = 0
        self._fade_requested = False
        self._consumed_samples = 0
        self._seq = 0
        self._session_id = 0
        self.underrun_count = 0
        self._safety = SafetyEngine(
            config=safety_config or SafetyConfig(),
            on_emergency=self._on_safety_emergency,
            on_reminder=self._on_safety_reminder,
        )
        self._safety.install_crash_protection()

    # ------------------------------------------------------------------ estado
    @property
    def running(self) -> bool:
        with self._lock:
            return self._running

    @property
    def is_paused(self) -> bool:
        with self._lock:
            return self._paused

    @property
    def session_id(self) -> int:
        with self._lock:
            return self._session_id

    @property
    def playback_position_s(self) -> float:
        with self._lock:
            return self._consumed_samples / self._sr if self._sr else 0.0

    @property
    def mic_rms(self) -> float:
        with self._lock:
            return self._mic_rms

    @property
    def mic_history(self) -> list[np.ndarray]:
        with self._lock:
            return list(self._mic_history)

    def get_mode(self) -> str:
        with self._lock:
            return self._params.mode

    def get_level(self) -> float:
        with self._lock:
            return self._params.level

    def get_eq(self) -> list[tuple[float, float]]:
        with self._lock:
            return list(self._params.eq)

    def is_adaptive(self) -> bool:
        with self._lock:
            return self._params.adaptive

    @property
    def safety(self) -> SafetyEngine:
        return self._safety

    @property
    def sample_rate(self) -> float:
        return self._sr

    def safety_snapshot(self) -> dict:
        return self._safety.snapshot()

    def _on_safety_emergency(self, reason: str) -> None:
        logger.critical("Safety emergency: %s", reason)
        self.stop()

    def _on_safety_reminder(self) -> None:
        logger.info("Exposure reminder: consider taking a break")

    # ------------------------------------------------------------------ control
    def start(
        self,
        mode: str,
        level: float,
        eq: list[tuple[float, float]],
        adaptive: bool = False,
        device: int | None = None,
        *,
        freq: float | None = None,
        waveform: str = "sine",
        filters: list | None = None,
        fake: bool = False,
    ) -> None:
        """Inicia la reproducción. `fake=True`: sin dispositivo (tests)."""
        import sounddevice as sd

        if not fake:
            try:
                output_devices = [
                    d for d in sd.query_devices() if d.get("max_output_channels", 0) > 0
                ]
            except Exception as exc:
                self._safety.emergency_stop("start_failure")
                raise RuntimeError(f"No se pudo consultar dispositivos de audio: {exc}") from exc
            if not output_devices:
                self._safety.emergency_stop("start_failure")
                raise RuntimeError("No hay dispositivos de salida de audio disponibles")
        self._safety.configure(level, mode, eq)
        max_level = self._safety.config.max_level
        safe_level = float(np.clip(level, 0.0, max_level))
        with self._lock:
            self._params.mode = str(mode)
            self._params.level = safe_level
            self._params.eq = [(float(f), float(g)) for f, g in eq]
            self._params.adaptive = bool(adaptive)
            self._params.freq = freq
            self._params.waveform = waveform
            self._params.filters = list(filters or [])
            self._params.gen += 1
            self._paused = False
            self._consumed_samples = 0
            self._seq = 0
            self._session_id += 1
        self._safety.reset_state()
        self._safety.start(float(level))
        try:
            self._clear_segments()
            self._start_producer()
            if not fake:
                out_dev = sd.query_devices(device) if device is not None else None
                self._output_stream = sd.OutputStream(
                    samplerate=self._sr,
                    blocksize=0,
                    device=(out_dev["index"] if out_dev is not None else None),
                    channels=1,
                    dtype="float32",
                    callback=self._output_callback,
                )
                if adaptive:
                    self._input_stream = sd.InputStream(
                        samplerate=self._sr,
                        blocksize=0,
                        device=device,
                        channels=1,
                        dtype="float32",
                        callback=self._input_callback,
                    )
                    self._input_stream.start()
                self._output_stream.start()
            with self._lock:
                self._running = True
            self._safety.sync_level(float(level))
            logger.info(
                "Audio engine started: mode=%s level=%.2f adaptive=%s fake=%s",
                self._params.mode,
                self._params.level,
                self._params.adaptive,
                fake,
            )
        except Exception as exc:
            with self._lock:
                self._running = False
            self._safety.emergency_stop("start_failure")
            raise RuntimeError(f"No se pudo iniciar el stream de audio: {exc}") from exc

    def stop(self) -> None:
        logger.info("Audio engine stopping...")
        with self._lock:
            self._running = False
            self._paused = False
            self._session_id += 1  # invalida frames de la sesión anterior
        self._safety.stop("user_stop")
        self._stop_producer()
        with self._lock:
            out_stream, in_stream = self._output_stream, self._input_stream
            self._output_stream = self._input_stream = None
            self._cur = self._old = None
            self._cur_pos = self._fade_pos = 0
            self._mic_history = []
        self._clear_segments()
        for stream in (out_stream, in_stream):
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    logger.exception("Error cerrando stream de audio")
        logger.info("Audio engine stopped")

    def emergency_stop(self) -> None:
        logger.critical("Emergency stop requested")
        self._safety.emergency_stop("user_emergency")
        self.stop()

    def pause(self) -> None:
        with self._lock:
            if self._running:
                self._paused = True

    def resume(self) -> None:
        with self._lock:
            self._paused = False

    # ------------------------------------------------------------- parámetros
    def _bump_generation(self) -> None:
        with self._lock:
            self._params.gen += 1
            self._fade_requested = True
        with self._seg_cond:
            self._segments.clear()
            self._seg_cond.notify_all()

    def set_mode(self, mode: str) -> None:
        with self._lock:
            self._params.mode = str(mode)
        if self.running:
            self._bump_generation()

    def set_level(self, level: float) -> None:
        with self._lock:
            current = self._params.level
        self._safety.sync_level(current)
        accepted = self._safety.set_level(float(level))
        with self._lock:
            self._params.level = float(accepted)
        if self.running:
            self._bump_generation()

    def set_eq(self, eq: list[tuple[float, float]]) -> None:
        with self._lock:
            self._params.eq = [(float(f), float(g)) for f, g in eq]
        if self.running:
            self._bump_generation()

    def set_filters(self, filters: list) -> None:
        with self._lock:
            self._params.filters = list(filters or [])
        if self.running:
            self._bump_generation()

    def set_tone(self, freq: float | None, waveform: str = "sine") -> None:
        with self._lock:
            self._params.freq = freq
            self._params.waveform = waveform
        if self.running:
            self._bump_generation()

    def set_adaptive(self, adaptive: bool) -> None:
        with self._lock:
            self._params.adaptive = bool(adaptive)
            if not adaptive:
                self._adaptive_gain = DEFAULT_ADAPTIVE_GAIN

    def set_mixer(self, mixer: object | None) -> None:
        with self._lock:
            self._params.mixer = mixer
        if self.running:
            self._bump_generation()

    def set_file_path(self, path: str | None) -> None:
        with self._lock:
            self._params.file_path = path
            self._file_loaded_for = None
            self._file_data = None
            self._file_cursor = 0
        if self.running:
            self._bump_generation()

    def set_mp3_path(self, path: str | None) -> None:
        with self._lock:
            self._mp3_path = path

    # ------------------------------------------------------------------ offline
    def generate_buffer(
        self,
        mode: str,
        duration_s: float,
        level: float,
        freq: float | None = None,
    ) -> np.ndarray:
        """Buffer mono offline (exportación), sin abrir streams."""
        with self._lock:
            eff_freq = freq if freq is not None else self._params.freq
            eff_wave = self._params.waveform
        x = generators.generate_noise(
            mode,
            duration_s,
            sample_rate=self._sr,
            level=level,
            mp3_path=self._mp3_path,
            eq_freqs=tuple(EQ_BAND_FREQS),
            freq=eff_freq,
            waveform=eff_wave,
        )
        if str(mode).lower() != "mp3":
            x = processors.apply_eq(x, self.get_eq(), self._sr)
        x, _gain = processors.limit_peak(
            x, threshold=self._limiter_threshold, lookahead_s=0.005, sample_rate=self._sr
        )
        return np.asarray(x, dtype=np.float64)

    def preview(
        self, mode: str, level: float, duration_s: float = 2.0, freq: float | None = None
    ) -> None:
        eq = [(f, 0.0) for f in EQ_BAND_FREQS]
        self.start(mode=mode, level=level, eq=eq, adaptive=False, device=None, freq=freq)

    def export_wav(
        self, path: str, mode: str, level: float, duration_s: float, freq: float | None = None
    ) -> str:
        import soundfile as sf

        x = self.generate_buffer(mode, duration_s, level, freq=freq)
        sf.write(path, np.asarray(x, dtype=np.float32), int(self._sr))
        return str(path)

    def on_rms(self, rms: float) -> None:
        with self._lock:
            if not self._params.adaptive:
                return
            target = min(max(float(rms) * 2.0, 1e-4), 0.9)
            self._adaptive_gain = 0.6 * self._adaptive_gain + 0.4 * target
            self._adaptive_gain = float(
                np.clip(self._adaptive_gain, MIN_ADAPTIVE_GAIN, MAX_ADAPTIVE_GAIN)
            )

    # ------------------------------------------------------------------ productor
    def _start_producer(self) -> None:
        self._stop_producer()
        self._producer_stop.clear()
        self._producer_thread = threading.Thread(
            target=self._producer_loop, daemon=True, name="audio-producer"
        )
        self._producer_thread.start()

    def _stop_producer(self) -> None:
        self._producer_stop.set()
        with self._seg_cond:
            self._seg_cond.notify_all()
        if self._producer_thread is not None:
            self._producer_thread.join(timeout=2.0)
            self._producer_thread = None

    def _clear_segments(self) -> None:
        with self._seg_cond:
            self._segments.clear()
            self._seg_cond.notify_all()

    def _snapshot_params(self) -> _Params:
        with self._lock:
            p = self._params
            return _Params(
                mode=p.mode,
                level=p.level,
                eq=list(p.eq),
                adaptive=p.adaptive,
                freq=p.freq,
                waveform=p.waveform,
                filters=list(p.filters),
                mixer=p.mixer,
                file_path=p.file_path,
                gen=p.gen,
            )

    def _producer_loop(self) -> None:
        while not self._producer_stop.is_set():
            with self._seg_cond:
                if len(self._segments) >= MAX_QUEUED_SEGMENTS:
                    self._seg_cond.wait(timeout=0.1)
                    continue
            params = self._snapshot_params()
            try:
                segment = self._generate_segment(params)
            except Exception:
                logger.exception("Error generando segmento de audio")
                segment = np.zeros(int(self._sr * 0.5), dtype=np.float64)
            with self._seg_cond:
                if self._producer_stop.is_set():
                    break
                if params.gen != self._snapshot_params().gen:
                    continue  # parámetros obsoletos: descartar y regenerar
                self._segments.append(segment)
                self._seg_cond.notify_all()

    def _mixer_active(self, params: _Params) -> bool:
        mixer = params.mixer
        if mixer is None:
            return False
        try:
            return any(
                s.enabled and not s.muted and s.current_gain > 0 for s in mixer.sources().values()
            )
        except Exception:
            return False

    def _load_file(self, path: str) -> np.ndarray:
        from ..audio_analyzer.decoder import load_audio

        audio = load_audio(path, target_sr=int(self._sr), mono=True, peak_norm=False)
        data = np.asarray(audio.to_mono(), dtype=np.float64).ravel()
        if len(data) == 0:
            raise ValueError(f"Archivo sin muestras: {path}")
        return data

    def _generate_segment(self, params: _Params) -> np.ndarray:
        dur = max(0.05, self._buffer_s)
        n = int(round(dur * self._sr))
        adaptive_gain = self._adaptive_gain if params.adaptive else DEFAULT_ADAPTIVE_GAIN
        level = params.level * float(adaptive_gain)
        if params.file_path:
            with self._lock:
                if self._file_loaded_for != params.file_path or self._file_data is None:
                    self._file_data = self._load_file(params.file_path)
                    self._file_loaded_for = params.file_path
                    self._file_cursor = 0
                data = self._file_data
                start = self._file_cursor
            idx = (start + np.arange(n)) % len(data)
            with self._lock:
                self._file_cursor = (start + n) % len(data)
            x = data[idx] * level
        elif self._mixer_active(params):
            x = np.asarray(params.mixer.render(dur), dtype=np.float64) * level
        else:
            x = generators.generate_noise(
                params.mode,
                dur,
                sample_rate=self._sr,
                level=level,
                mp3_path=self._mp3_path,
                eq_freqs=tuple(EQ_BAND_FREQS),
                freq=params.freq,
                waveform=params.waveform,
            )
        if str(params.mode).lower() != "mp3" or params.file_path or self._mixer_active(params):
            if any(g != 0.0 for _f, g in params.eq):
                x = processors.apply_eq(x, params.eq, self._sr)
        # Aquí x es 1D de longitud n salvo que el archivo se corte; normalizar longitud.
        x = np.asarray(x, dtype=np.float64).ravel()
        if len(x) < n:
            x = np.pad(x, (0, n - len(x)))
        elif len(x) > n:
            x = x[:n]
        x = self._apply_filters(x, params.filters)
        x, _gain = processors.limit_peak(
            x, threshold=self._limiter_threshold, lookahead_s=0.005, sample_rate=self._sr
        )
        return np.asarray(x, dtype=np.float64)

    def _apply_filters(self, x: np.ndarray, filters: list) -> np.ndarray:
        for item in filters or []:
            try:
                kind = str(item[0]).lower()
                if kind == "lowpass":
                    x = processors.lowpass(x, float(item[1]), self._sr)
                elif kind == "highpass":
                    x = processors.highpass(x, float(item[1]), self._sr)
                elif kind == "bandpass":
                    x = processors.bandpass(x, float(item[1]), float(item[2]), self._sr)
            except Exception:
                logger.exception("Filtro no aplicado: %r", item)
        return x

    # ------------------------------------------------------------------ consumo (callback)
    def _next_segment(self) -> np.ndarray | None:
        with self._seg_cond:
            if self._segments:
                return self._segments.popleft()
            return None

    def pull_block(self, frames: int) -> np.ndarray:
        """Equivalente al callback, sin dispositivo: devuelve float32 (frames,1).

        Es el camino que usan `sd` (callback) y los tests (backend simulado).
        """
        frames = int(frames)
        if frames <= 0:
            return np.zeros((0, 1), dtype=np.float32)
        with self._lock:
            running, paused = self._running, self._paused
            fade_requested = self._fade_requested
            self._fade_requested = False
        if not running:
            return np.zeros((frames, 1), dtype=np.float32)
        if paused:
            silence = np.zeros((frames, 1), dtype=np.float32)
            self._publish(silence, PlaybackState.PAUSED)
            return silence
        if fade_requested and self._cur is not None:
            fade_n = int(round(self._fade_s * self._sr))
            if 0 < fade_n < len(self._cur):
                self._cur_pos = len(self._cur) - fade_n  # fundido inmediato al nuevo segmento
        out = np.zeros(frames, dtype=np.float64)
        filled = 0
        with self._lock:
            while filled < frames:
                if self._cur is None or self._cur_pos >= len(self._cur):
                    nxt = self._next_segment()
                    if nxt is None:
                        self.underrun_count += 1
                        break
                    self._old = self._cur
                    self._cur = nxt
                    self._cur_pos = 0
                    self._fade_pos = 0
                fade_n = int(round(self._fade_s * self._sr))
                take = min(frames - filled, len(self._cur) - self._cur_pos)
                if take <= 0:
                    break
                chunk = self._cur[self._cur_pos : self._cur_pos + take].astype(np.float64)
                if (
                    self._old is not None
                    and fade_n > 0
                    and self._fade_pos < fade_n
                    and len(self._old) >= fade_n
                ):
                    old_start = len(self._old) - fade_n + self._fade_pos
                    old_seg = self._old[old_start : old_start + take]
                    if len(old_seg) == take:
                        t = (self._fade_pos + np.arange(take)) / max(fade_n, 1)
                        chunk = (1.0 - t) * old_seg + t * chunk
                    self._fade_pos += take
                out[filled : filled + take] = chunk
                filled += take
                self._cur_pos += take
                self._consumed_samples += take
        safe = self._safety.apply(np.asarray(out), self._sr)
        block32 = np.asarray(safe, dtype=np.float32).reshape(-1, 1)
        if len(block32) < frames:
            block32 = np.pad(block32, ((0, frames - len(block32)), (0, 0)))
        self._publish(block32, PlaybackState.PLAYING)
        return block32

    def _publish(self, block32: np.ndarray, state: PlaybackState) -> None:
        cb = self.tap_callback
        if cb is None:
            return
        with self._lock:
            self._seq += 1
            frame = AudioFrame(
                session_id=self._session_id,
                seq=self._seq,
                timestamp=time.perf_counter(),
                playback_pos_s=self._consumed_samples / self._sr if self._sr else 0.0,
                sample_rate=self._sr,
                samples=block32.copy(),
                state=state,
                source=AnalysisSource.FINAL_OUTPUT,
            )
        try:
            cb(frame)
        except Exception:
            logger.exception("Tap de análisis: error en el consumidor")

    def _make_output_callback(self):
        def callback(outdata, frames, time_info=None, status=None):
            if status is not None and getattr(status, "output_underflow", False):
                self.underrun_count += 1
            block = self.pull_block(int(frames))
            outdata[:, 0] = block[:, 0]
            if outdata.shape[1] > 1:
                outdata[:, 1:] = block[:, 0:1]

        return callback

    def _make_input_callback(self):
        def callback(indata, frames, time_info=None, status=None):
            block = np.asarray(indata[:, 0], dtype=np.float32)
            r = processors.rms(block)
            with self._lock:
                self._mic_rms = r
                mag = processors.magnitude_db(block, self._sr, bins=256)
                self._mic_history.append(mag)
                if len(self._mic_history) > self._mic_history_max:
                    self._mic_history.pop(0)
            self.on_rms(r)

        return callback
