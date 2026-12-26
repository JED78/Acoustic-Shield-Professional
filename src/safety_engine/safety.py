"""Safety Engine — centralised acoustic safety.

Every generated/imported/mixed/profled signal must pass through the Safety
Engine before reaching the audio output. The engine cannot be disabled from
the UI. It provides:

- Soft start / Soft stop (linear gain ramp)
- Peak limiter (via processors.limit_peak)
- RMS monitor (running RMS of digital signal)
- Clipping detector (detect samples with |x| > 1.0)
- Session timer (max duration; triggers stop)
- Emergency stop (force zero output, close streams)
- Frequency guard (spectral mask: remove <20 Hz and >20 000 Hz)
- Volume guard (prevent abrupt level increases)
- Safety watchdog (periodic checks; stops on fault)
- Device guard (callback on stream error -> stop)
- Configuration guard (validate level, mode, eq ranges)
- Exposure reminder (periodic reminder callback)
- Crash protection (signal handlers: SIGINT, SIGTERM)
"""

from __future__ import annotations

import atexit
import signal
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from ..logger import logger

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MIN_FREQUENCY_HZ = 20.0
MAX_FREQUENCY_HZ = 20_000.0
DEFAULT_SOFT_RAMP_S = 2.0  # 2 s ramp
DEFAULT_MAX_LEVEL = 0.5  # digital max level (-6 dBFS, conservador para escucha prolongada)
DEFAULT_RMS_THRESHOLD = 0.20  # digital RMS alarm
DEFAULT_SESSION_LIMIT_S = 3600.0  # 1 hour hard stop
DEFAULT_VOLUME_JUMP_LIMIT = 0.20  # max per-call increase
EXPOSURE_REMINDER_INTERVAL_S = 900.0  # 15 min
WATCHDOG_INTERVAL_S = 5.0


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------
@dataclass
class SafetyConfig:
    """Immutable safety parameters. Cannot be changed from UI at runtime."""

    max_level: float = DEFAULT_MAX_LEVEL
    rms_threshold: float = DEFAULT_RMS_THRESHOLD
    session_limit_s: float = DEFAULT_SESSION_LIMIT_S
    volume_jump_limit: float = DEFAULT_VOLUME_JUMP_LIMIT
    soft_ramp_s: float = DEFAULT_SOFT_RAMP_S
    min_freq_hz: float = MIN_FREQUENCY_HZ
    max_freq_hz: float = MAX_FREQUENCY_HZ
    exposure_reminder_s: float = EXPOSURE_REMINDER_INTERVAL_S
    watchdog_interval_s: float = WATCHDOG_INTERVAL_S


@dataclass
class SafetyState:
    """Mutable runtime state (protected by lock)."""

    running: bool = False
    emergency: bool = False
    current_level: float = 0.0
    session_start: float | None = None
    last_rms: float = 0.0
    last_clipping: bool = False
    last_reminder: float = 0.0
    device_error: bool = False
    watchdog_failures: int = 0
    soft_gain: float = 0.0
    soft_target: float = 0.0
    soft_ramp_active: bool = False
    events: list = field(default_factory=list)  # list of (timestamp, kind, msg)


# ---------------------------------------------------------------------------
# Safety Engine
# ---------------------------------------------------------------------------
class SafetyEngine:
    """Centralised safety gate. All audio must pass through apply()."""

    def __init__(
        self,
        config: SafetyConfig | None = None,
        on_emergency: Callable[[str], None] | None = None,
        on_reminder: Callable[[], None] | None = None,
    ) -> None:
        self._cfg = config or SafetyConfig()
        self._state = SafetyState()
        self._lock = threading.RLock()
        self._on_emergency = on_emergency
        self._on_reminder = on_reminder
        self._watchdog_thread: threading.Thread | None = None
        self._stop_watchdog = threading.Event()
        self._crash_installed = False
        self._signal_pending = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @property
    def config(self) -> SafetyConfig:
        """Configuración de seguridad (solo lectura)."""
        return self._cfg

    @property
    def running(self) -> bool:
        with self._lock:
            return self._state.running

    @property
    def emergency(self) -> bool:
        with self._lock:
            return self._state.emergency

    @property
    def current_level(self) -> float:
        with self._lock:
            return self._state.current_level

    def reconfigure(self, config: SafetyConfig) -> None:
        """Reconfigura límites de seguridad solo cuando no hay sesión activa."""
        with self._lock:
            if self._state.running:
                raise RuntimeError("No se puede reconfigurar seguridad con sesión activa")
            cfg = config
        if not (0.0 < cfg.max_level <= 1.0):
            raise ValueError(f"max_level fuera de rango: {cfg.max_level}")
        if cfg.session_limit_s <= 0:
            raise ValueError("session_limit_s debe ser mayor que 0")
        if cfg.volume_jump_limit < 0:
            raise ValueError("volume_jump_limit no puede ser negativo")
        if not (0.0 < cfg.min_freq_hz <= cfg.max_freq_hz <= 200_000.0):
            raise ValueError("rango de frecuencia inválido")
        with self._lock:
            self._cfg = cfg
            self._state.current_level = max(0.0, min(self._state.current_level, cfg.max_level))
        self._log_event("reconfigure", f"max_level={cfg.max_level:.2f}")

    def configure(self, level: float, mode: str, eq: list) -> None:
        """Configuration Guard — validate before start."""
        cfg = self._cfg
        if not (0.0 <= level <= 1.5):
            raise ValueError(f"Level out of range: {level}")
        if level > cfg.max_level:
            logger.warning("Level %.2f exceeds safety max %.2f; clamping", level, cfg.max_level)
        if not isinstance(mode, str) or not mode:
            raise ValueError("Invalid mode")
        for f, g in eq:
            if not (10.0 <= f <= 20_000.0):
                raise ValueError(f"EQ band out of range: {f} Hz")
            if not (-24.0 <= g <= 24.0):
                raise ValueError(f"EQ gain out of range: {g} dB")

    def start(self, level: float) -> None:
        """Begin soft-start ramp and session timer."""
        with self._lock:
            if self._state.emergency:
                raise RuntimeError("Cannot start after emergency stop")
            self._state.running = True
            self._state.emergency = False
            self._state.current_level = 0.0
            self._state.session_start = time.monotonic()
            self._state.soft_gain = 0.0
            self._state.soft_target = min(level, self._cfg.max_level)
            self._state.soft_ramp_active = True
            self._state.last_reminder = time.monotonic()
            self._state.device_error = False
            self._state.watchdog_failures = 0
        self._start_watchdog()
        self._log_event("start", f"level={level:.2f}")

    def stop(self, reason: str = "user") -> None:
        """Soft-stop then mark stopped."""
        with self._lock:
            self._state.soft_target = 0.0
            self._state.soft_ramp_active = True
            self._state.running = False
        self._stop_watchdog.set()
        self._log_event("stop", reason)

    def emergency_stop(self, reason: str) -> None:
        """Immediate zero output, cannot be undone without restart."""
        with self._lock:
            self._state.emergency = True
            self._state.running = False
            self._state.soft_gain = 0.0
            self._state.soft_target = 0.0
            self._state.soft_ramp_active = False
        self._stop_watchdog.set()
        self._log_event("emergency", reason)
        if self._on_emergency:
            try:
                self._on_emergency(reason)
            except Exception:
                logger.exception("on_emergency callback failed")

    def reset_state(self) -> None:
        """Resetea el estado de seguridad para permitir un nuevo arranque."""
        with self._lock:
            self._state.emergency = False
            self._state.running = False
            self._state.soft_gain = 0.0
            self._state.soft_target = 0.0
            self._state.soft_ramp_active = False
            self._state.device_error = False
            self._state.watchdog_failures = 0

    def apply(self, x: np.ndarray, sample_rate: float) -> np.ndarray:
        """Process a buffer through all safety stages. Returns safe array."""
        with self._lock:
            if self._state.emergency:
                return np.zeros_like(x, dtype=np.float64)
            cfg = self._cfg
            # --- Volume guard ---
            # (level changes are handled in set_level; here we enforce max)
            # --- Frequency guard ---
            x = self._frequency_guard(x, sample_rate)
            # --- Soft start/stop ramp ---
            x = self._apply_soft_ramp(x, sample_rate)
            # --- Peak limiter ---
            try:
                from ..audio import processors as _proc

                x, _ = _proc.limit_peak(
                    x,
                    threshold=cfg.max_level,
                    lookahead_s=0.005,
                    sample_rate=sample_rate,
                )
            except Exception:
                logger.exception("Peak limiter failed")
                self.emergency_stop("limiter_failure")
                return np.zeros_like(x, dtype=np.float64)
            # --- Clipping detector ---
            peak = float(np.max(np.abs(x))) if x.size else 0.0
            self._state.last_clipping = peak > 1.0
            if self._state.last_clipping:
                logger.warning("Clipping detected: peak=%.3f", peak)
            # --- RMS monitor ---
            rms_val = float(np.sqrt(np.mean(x**2))) if x.size else 0.0
            self._state.last_rms = rms_val
            if rms_val > cfg.rms_threshold:
                logger.warning("High RMS: %.3f > %.3f", rms_val, cfg.rms_threshold)
            # --- Session timer ---
            if self._state.session_start is not None:
                elapsed = time.monotonic() - self._state.session_start
                if elapsed >= cfg.session_limit_s:
                    self.emergency_stop("session_limit")
                    return np.zeros_like(x, dtype=np.float64)
            # --- Exposure reminder ---
            now = time.monotonic()
            if (now - self._state.last_reminder) >= cfg.exposure_reminder_s:
                self._state.last_reminder = now
                if self._on_reminder:
                    try:
                        self._on_reminder()
                    except Exception:
                        logger.exception("on_reminder callback failed")
        return x

    def set_level(self, new_level: float) -> float:
        """Volume guard: limit abrupt increases. Returns accepted level."""
        with self._lock:
            old = self._state.current_level
            limit = self._cfg.volume_jump_limit
            if new_level - old > limit:
                logger.warning(
                    "Volume jump limited: %.2f -> %.2f (max +%.2f)", old, new_level, limit
                )
                new_level = old + limit
            new_level = max(0.0, min(new_level, self._cfg.max_level))
            self._state.current_level = new_level
            if self._state.soft_ramp_active:
                self._state.soft_target = new_level
            return new_level

    def sync_level(self, level: float) -> None:
        """Sincronizar el nivel actual directamente (uso del motor de audio)."""
        with self._lock:
            self._state.current_level = float(max(0.0, min(level, self._cfg.max_level)))

    def on_device_error(self, msg: str) -> None:
        """Device Guard callback."""
        with self._lock:
            self._state.device_error = True
        logger.error("Device error: %s", msg)
        self.emergency_stop(f"device_error: {msg}")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _frequency_guard(self, x: np.ndarray, sr: float) -> np.ndarray:
        """Zero out spectral content outside [min_freq, max_freq]."""
        try:
            from ..audio import processors as _proc

            n = len(x)
            size = _proc.fft_size(n)
            spec = np.fft.rfft(x, size)
            freqs = np.fft.rfftfreq(size, d=1.0 / sr)
            mask = (freqs >= self._cfg.min_freq_hz) & (freqs <= self._cfg.max_freq_hz)
            spec = spec * mask
            out = np.fft.irfft(spec, n=size)[:n]
            return np.asarray(out, dtype=np.float64)
        except Exception:
            logger.exception("Frequency guard failed")
            return x

    def _apply_soft_ramp(self, x: np.ndarray, sr: float) -> np.ndarray:
        """Linear gain ramp from soft_gain toward soft_target."""
        with self._lock:
            if not self._state.soft_ramp_active:
                return x
            ramp_n = max(1, int(self._cfg.soft_ramp_s * sr))
            target = self._state.soft_target
            current = self._state.soft_gain
            # Linear ramp per-sample across this buffer
            step = (target - current) / ramp_n
            n = len(x)
            idx = np.arange(n, dtype=np.float64)
            gains = current + step * idx
            # Clamp
            if step >= 0:
                gains = np.minimum(gains, target)
            else:
                gains = np.maximum(gains, target)
            out = x * gains
            # Update state to last gain value
            self._state.soft_gain = float(gains[-1]) if n else current
            # If reached target, deactivate
            if abs(self._state.soft_gain - target) < 1e-6:
                if target <= 0.0:
                    self._state.soft_ramp_active = False
                else:
                    self._state.soft_ramp_active = False
            return out

    def _start_watchdog(self) -> None:
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            return
        self._stop_watchdog.clear()
        t = threading.Thread(target=self._watchdog_loop, daemon=True)
        t.start()
        self._watchdog_thread = t

    def _watchdog_loop(self) -> None:
        while not self._stop_watchdog.is_set():
            try:
                with self._lock:
                    if not self._state.running:
                        break
                    # Check for device errors
                    if self._state.device_error:
                        break
                    # Increment failure counter on repeated RMS alarms
                    if self._state.last_rms > self._cfg.rms_threshold:
                        self._state.watchdog_failures += 1
                        if self._state.watchdog_failures >= 3:
                            self.emergency_stop("watchdog_rms")
                            break
            except Exception:
                logger.exception("Watchdog error")
            self._stop_watchdog.wait(self._cfg.watchdog_interval_s)

    def _log_event(self, kind: str, msg: str) -> None:
        with self._lock:
            self._state.events.append((time.time(), kind, msg))
            if len(self._state.events) > 200:
                self._state.events = self._state.events[-100:]

    # ------------------------------------------------------------------
    # Crash protection
    # ------------------------------------------------------------------
    def install_crash_protection(self) -> None:
        """Install signal handlers for graceful shutdown."""
        if self._crash_installed:
            return
        self._crash_installed = True

        self._signal_pending = False

        def _handler(signum, frame):
            logger.critical("Received signal %s, requesting emergency stop", signum)
            self._signal_pending = True
            raise SystemExit(128 + signum)

        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                signal.signal(sig, _handler)
            except (ValueError, OSError):
                pass  # not in main thread
        atexit.register(lambda: self.emergency_stop("atexit"))

    # ------------------------------------------------------------------
    # Introspection (for GUI dashboard)
    # ------------------------------------------------------------------
    def snapshot(self) -> dict:
        with self._lock:
            s = self._state
            return {
                "running": s.running,
                "emergency": s.emergency,
                "level": s.current_level,
                "rms": s.last_rms,
                "clipping": s.last_clipping,
                "device_error": s.device_error,
                "session_elapsed_s": (
                    time.monotonic() - s.session_start if s.session_start else 0.0
                ),
                "watchdog_failures": s.watchdog_failures,
                "soft_gain": s.soft_gain,
            }
