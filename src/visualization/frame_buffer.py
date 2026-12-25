"""Ring buffer acotado de frames: el productor nunca bloquea al callback."""

from __future__ import annotations

import threading
from collections import deque

from .audio_frame import AudioFrame


class FrameRingBuffer:
    """Buffer circular thread-safe preacotado. Al llenarse descarta el más viejo."""

    def __init__(self, max_frames: int = 64) -> None:
        self._max = max(1, int(max_frames))
        self._buf: deque[AudioFrame] = deque(maxlen=self._max)
        self._lock = threading.Lock()
        self.dropped = 0

    def push(self, frame: AudioFrame) -> None:
        with self._lock:
            if len(self._buf) >= self._max:
                self.dropped += 1
            self._buf.append(frame)

    def pop_all(self) -> list[AudioFrame]:
        with self._lock:
            out = list(self._buf)
            self._buf.clear()
            return out

    def clear(self) -> None:
        with self._lock:
            self._buf.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._buf)
