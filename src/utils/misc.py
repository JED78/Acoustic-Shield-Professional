"""Utilidades varias: limpieza de procesos huérfanos y event log."""

from __future__ import annotations

import datetime
from pathlib import Path


def cleanup_temp_wavs(paths=("/tmp/openv2k_espeak.wav", "/tmp/openv2k_espeak_raw.wav")):
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except Exception:
            pass


class EventLog:
    def __init__(self, path: str = "events.log"):
        self.path = path

    def log(self, msg: str) -> None:
        ts = datetime.datetime.now().isoformat(timespec="seconds")
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {msg}\n")
