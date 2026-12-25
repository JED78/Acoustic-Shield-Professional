"""TTS mínimo usando espeak-ng (si está disponible)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def espeak_available() -> bool:
    return shutil.which("espeak-ng") is not None or shutil.which("espeak") is not None


def _cmd() -> str:
    return "espeak-ng" if shutil.which("espeak-ng") else "espeak"


def synthesize(text: str, out_path: str, voice: str = "en-us", speed: int = 175) -> bool:
    if not espeak_available():
        return False
    cmd = [_cmd(), "-v", voice, "-s", str(speed), "-w", out_path, text]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=60)
        return Path(out_path).exists()
    except Exception:
        return False
