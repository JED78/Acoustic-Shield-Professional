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

## What's new (alpha, T00–T19)

The following improvements are implemented on top of the verified V2 backend (see `tareasmejoras.md` for full acceptance notes):

* **Language fix and navigation (T00):** English/Spanish navigation restored and `docs/i18n/Translations.xml` loading corrected; both languages covered by tests.
* **Unified rest and ambient mix (T01):** Sleep now uses the “Sleep” ambient preset with fade-to-zero safe stop, pause/resume, session timer, break reminder, history and status in the bottom bar.
* **PDF / HTML / CSV / JSON reports (T02):** Reports export in all four formats from real engine data, including an A/B difference bar chart in PDF and real bars in HTML.
* **Full profile management (T03):** New Profiles dialog with search, create, edit, duplicate, delete, import/export, validation, favourites and apply; profiles persist in `data/profiles.json` and update EQ/mix when applied.
* **Profile derivation from audio (T04):** “Derive profile…” in Library analyzes WAV/MP3/FLAC files with `derive_profile_from_file`, previews cut/sources/proportions/EQ/JSON and creates and/or applies the profile from the real spectrum.
* **Enriched library (T05):** Editable metadata, tags/categories, license/attribution, path + file-hash deduplication, JSON import/export, and clear preview/queue; persists in `data/sound_library.json`.
* **Configurable safety with device guard (T06):** Session presets, configurable maximum level, session time limit, volume-jump guard, frequency guard and device-disconnect/reconnection handling; emergency stop stays visible and Safety cannot be disabled from the UI.
* **Format matrix and real MP3 (T07):** WAV, MP3, M4A/AAC, FLAC and OGG supported with preferred decoder and ffmpeg fallback, clear errors for corrupt files; MP3 profiles play the real file (not simulated noise); MP3 export via ffmpeg.
* **Explicit microphone and no recording by default (T08):** Consent is requested before capture; level/spectrum are shown; recording only with opt-in and nothing is stored by default.
* **Cross-session history and analytics (T09):** New SQLite-backed history manager registers, lists and exports sessions to JSON/CSV from the Research page; no medical claims.
* **Global fade, duration and scheduled stop (T11):** Real engine fade-in/out, configurable duration and scheduled stop with remaining-time display and safe stop.
* **Multichannel mixer, routing and meters (T12):** Channels support gain, mute, solo and routing with real RMS/peak/clipping meters while preserving the safety limit.
* **Analyzer capture, zoom and export (T13):** Bounded circular capture (max. 64 frames, no unbounded memory growth), waveform/spectrogram with cursor/zoom, data/image export and offline comparison; digital dBFS is distinguished from dB SPL.
* **Output device selection and reconnection (T14):** Device probe, persisted preference passed to the engine, and safe stop on device error with a clear state.
* **Consolidated Settings, Help and Safety (T15):** Settings page for audio/device, appearance/performance, storage and safety with persistence/reset; Help/About guide and warnings; Safety cannot be disabled.
* **Accessibility, i18n and tests (T16):** Full Spanish/English i18n and pytest-qt coverage for navigation/language; Playwright and CI are not configured in this session.
* **Performance metrics (T17):** CPU/RAM/latency/FPS and engine startup measurement in `src/performance/`; no CI regression thresholds or 30–60 minute soak tests yet.
* **Honest scope labels and lazy loading (T18):** Pending items are labelled planned/not implemented, unavailable controls disabled, no simulated data; QPainter fallback and decoder availability are reported.
* **Privacy, offline and security (T19):** 100% local/offline operation, no telemetry or unjustified network calls, explicit microphone consent, no storage by default, and reviewed dependencies/licenses.

**Pending (T10):** reproducible packaging and installer (pinned dependencies, portable installer, clean install/uninstall, checksums, size/startup metrics) are not implemented yet because they require external build/installer configuration.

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
