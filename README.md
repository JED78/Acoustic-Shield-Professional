

# Acoustic Shield Professional V3 (alpha)

![](C:\\ProyectosIA\\shield_v2k\\capturas\\presentacion.png)

Alpha version — development is not complete; features may change or contain bugs.

Complete redesign from scratch on the verified V2 backend. **The interface,
design and graphics are 100 % new**: PySide6 Widgets + a single native OpenGL
engine (with QPainter fallback), no WebEngine, no QML, no PyQtGraph.

## Core principle

Every chart is fed by the **final digital output** (generator/file → mixer →
EQ/filters → volume → limiter → SafetyEngine → device), published by the
engine tap. No random, fixed or simulated data in the UI: silence = noise
floor, pause = rest.

## Sections

![](C:\\ProyectosIA\\shield_v2k\\capturas\\dashboard.png)

1. **Home** — real engine status, source, profile, session and shortcuts.
2. **Acoustic studio** — generators, real multichannel mixer, interactive EQ
   and filters, import/export.
3. **Acoustic analyzer** — one active visualization: FFT, oscilloscope, 2D
   spectrogram, 3D waterfall or meters. Source always labelled.
4. **Library** — sounds, profiles and favourites, no permanent charts.
5. **Lab** — A/B sessions, real statistics and reports.
6. **Video library** — download/play YouTube content locally with `yt-dlp`,
   optional WebM/MKV→MP4 conversion, pause/stop and error reporting.
7. **Ambient mix** — layers (rain/ocean/wind/forest), presets, session timer,
   local history and WAV export.
8. **Research** — descriptive documentation, explicit limits and safety notes.
9. **Sources** — searchable list of local documentation.
10. **Experimental simulator** — conceptual simulation only; no audio output.
11. **Auditory safety** — practical guidance and warning thresholds.

The bottom bar is persistent: play/pause/stop, volume, source, session
duration, compact meter, rest timer, visualization mode and an **emergency
stop always visible**.

## Usage (Windows/PowerShell)

```powershell
.\install.ps1    # dependencies (pyproject.toml is the only source)
.\start.ps1      # starts the app
.\test.ps1       # ruff + pytest (no hardware)
.\build.ps1      # PyInstaller → dist\AcousticShield\AcousticShield.exe
```

Options: `--fake-audio` (simulated backend, no speakers) and
`--force-fallback` (QPainter instead of OpenGL), useful on PCs without a GPU.

## Known limitations (alpha, DEC-07)

- No audiological validation: experimental tool for generation, analysis and
  masking. No medical claims.
- The digital output (dBFS) is **not** the sound measured in the environment
  (dB SPL).
- Validation on real hardware/OpenGL still pending: on this machine the OpenGL
  context could not be created offscreen; the QPainter fallback is verified by
  tests and captures. On a real desktop, OpenGL 3.3 Core is used.
- Measured visualization latency: ~3.6 ms analysis per frame (own benchmark);
  device latency depends on hardware and is not compensated.
- Onedir package size: ~559 MB (PySide6 6.12 + scipy/librosa); no web/Chromium
  component (verified in `dist/`).
- Python 3.14 works on this machine via the NumPy fallback decoder; the
  declared target remains 3.11–3.13.

## Documentation

`docs/progress/PROGRESS.md` · `docs/audit/AUDIT_V3.md` · `docs/graphics/GRAPHICS_AUDIT.md` · `docs/architecture/ARCHITECTURE.md` · `docs/design/DESIGN_SYSTEM.md`


