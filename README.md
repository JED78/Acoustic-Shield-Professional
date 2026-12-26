# Acoustic Shield Professional V3 (alpha)

![Acoustic Shield Professional V3 — presentacion](capturas/presentacion.png)

Alpha version — development is not complete; features may change or contain bugs.

---

## Description

**Acoustic Shield Professional V3** is a native desktop application for Windows, built with Python and PySide6, designed for real-time audio generation, mixing, analysis, equalization, filtering, masking, and acoustic visualization. It is a complete redesign from the ground up on top of the verified V2 backend, with an entirely new interface, design, and graphics engine.

The application is aimed at audio professionals, researchers, and advanced users who need a transparent, real-time view of the final digital audio output as it travels through the entire processing pipeline — from generator or file, through the multichannel mixer, EQ and filters, volume, limiter, and SafetyEngine, all the way to the output device. No random, fixed, or simulated data is used in the user interface: every chart and meter reflects the actual engine tap output.

---

## Core principle

Every visualization is fed by the **final digital output** of the engine:

```
generator / file → mixer → EQ → filters → volume → limiter → SafetyEngine → device
```

This output is published by the engine tap, so the UI always shows real data:

* **Silence** = noise floor  
* **Pause** = rest  
* **No invented peaks** or simulated values

---

## Preview

![Acoustic Shield Professional V3 — dashboard](capturas/dashboard.png)

---

## Application sections

| # | Section | Description |
|---|---------|-------------|
| 1 | **Home** | Real engine status, active source, current profile, session information, and quick-access shortcuts. |
| 2 | **Acoustic Studio** | Signal generators, real multichannel mixer, interactive EQ and filters, plus import/export of configurations. |
| 3 | **Acoustic Analyzer** | Single active visualization at a time: FFT, oscilloscope, 2D spectrogram, 3D waterfall, or level meters. The source is always labelled. |
| 4 | **Library** | Sounds, profiles, and favourites. No permanent charts — focused on content management. |
| 5 | **Lab** | A/B test sessions, real statistics, and report generation. |
| 6 | **Video Library** | Local download and playback of YouTube content using `yt-dlp`, optional WebM/MKV → MP4 conversion, pause/stop controls, and visible error reporting. |
| 7 | **Ambient Mix** | Ambient layers (rain, ocean, wind, forest), presets, session timer, local history, and WAV export. |
| 8 | **Research** | Descriptive documentation, explicit technical limits, and auditory-safety notes. |
| 9 | **Sources** | Searchable list of local documentation files. |
| 10 | **Experimental Simulator** | Conceptual simulation only; produces no audio output. |
| 11 | **Auditory Safety** | Practical guidance and warning thresholds for safe listening. |

---

## Persistent bottom bar

A permanent transport bar remains visible at the bottom of the application, providing:

* Play / pause / stop controls  
* Volume adjustment  
* Active source indicator  
* Session duration  
* Compact level meter  
* Rest timer  
* Visualization mode selector  
* **Emergency stop** (always visible)

---

## Technical stack

* **GUI framework:** PySide6 Widgets (Qt for Python)  
* **Rendering:** Single native OpenGL engine with QPainter fallback for systems without a compatible GPU  
* **No WebEngine, no QML, no PyQtGraph**  
* **Audio backend:** PortAudio / sounddevice  
* **Signal processing:** NumPy, SciPy, librosa  
* **Packaging:** PyInstaller (onedir, ~559 MB, no web/Chromium component)

---

## Usage (Windows / PowerShell)

### Installation

```powershell
.\install.ps1    # Installs dependencies (pyproject.toml is the single source of truth)
```

### Running the application

```powershell
.\start.ps1      # Starts the application
```

### Running tests

```powershell
.\test.ps1       # Runs ruff + pytest (no hardware required)
```

### Building the executable

```powershell
.\build.ps1      # PyInstaller → dist\AcousticShield\AcousticShield.exe
```

### Command-line options

| Option | Description |
|--------|-------------|
| `--fake-audio` | Uses a simulated audio backend (no speakers required). Useful for testing without audio hardware. |
| `--force-fallback` | Forces the QPainter rendering fallback instead of OpenGL. Useful on PCs without a compatible GPU. |

---

## Known limitations (alpha, DEC-07)

* **No audiological validation:** This is an experimental tool for audio generation, analysis, and masking. No medical claims are made.
* **dBFS ≠ dB SPL:** The digital output level (dBFS) is **not** the sound pressure level measured in the physical environment (dB SPL).
* **OpenGL validation pending:** On the development machine the OpenGL context could not be created offscreen; the QPainter fallback is verified by tests and screen captures. On a real desktop, OpenGL 3.3 Core is used.
* **Visualization latency:** Measured at ~3.6 ms analysis per frame (own benchmark). Device latency depends on hardware and is not compensated.
* **Package size:** Onedir package is ~559 MB (PySide6 6.12 + scipy/librosa). No web or Chromium component is included (verified in `dist/`).
* **Python version:** Python 3.14 works on this machine via the NumPy fallback decoder; the declared target remains Python 3.11–3.13.

---

## Documentation

The following documents are available under `docs/`:

* `docs/progress/PROGRESS.md` — Development progress and task tracking
* `docs/audit/AUDIT_V3.md` — Security and code audit report
* `docs/graphics/GRAPHICS_AUDIT.md` — Graphics engine audit
* `docs/architecture/ARCHITECTURE.md` — System architecture and pipeline details
* `docs/design/DESIGN_SYSTEM.md` — UI/UX design system specifications

---

## Acknowledgments

Special thanks to the creator of **OpenV2K** ([https://github.com/OpenV2K/OpenV2K](https://github.com/OpenV2K/OpenV2K)). Without their help, this program could not have been developed to its current level.

---

## License

This project is provided as-is for experimental and educational use. See the repository for license details.
