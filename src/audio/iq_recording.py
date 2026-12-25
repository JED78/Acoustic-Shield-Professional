"""Grabación IQ (complex64) a disco."""

from __future__ import annotations

from pathlib import Path

import numpy as np


def save_iq(i_samples: np.ndarray, q_samples: np.ndarray, path: str) -> bool:
    try:
        iq = (i_samples.astype(np.float32) + 1j * q_samples.astype(np.float32)).astype(np.complex64)
        Path(path).write_bytes(iq.tobytes())
        return True
    except Exception:
        return False


def load_iq(path: str) -> np.ndarray | None:
    try:
        data = Path(path).read_bytes()
        return np.frombuffer(data, dtype=np.complex64).copy()
    except Exception:
        return None
