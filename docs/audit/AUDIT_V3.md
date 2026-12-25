# AUDIT_V3 — Acoustic Shield Pro (repo viejo auditado, repo nuevo destino)

Verificación: lectura de código + `ruff check --no-fix` limpio +
`pytest test_audio/test_safety/test_mixer` → 111 passed (Python 3.14.5; el proyecto
declara 3.11–3.13 y librosa/numba falla en 3.14 según `.ralph/BLOCKERS.md` viejo).

## Qué se ejecutaba realmente: 3 interfaces completas en paralelo

1. **Web (defecto)**: `main.py:37-56` → `src/ui/main_window.py` (QWebEngineView) +
   SPA `src/ui/web/index.html` (1470 líneas) + ECharts canvas + QWebChannel.
   Fuerza software rendering (`main.py:23-28`). 10 secciones, sin Laboratorio.
2. **Widgets monolito (fallback `--native`)**: `src/gui/main_window.py` (1236 líneas,
   PyQtGraph). Sus gráficos leen `engine.mic_history` (solo modo adaptativo con micro).
3. **Widgets por páginas + QML: huérfanas.** `src/ui/pages/*.py` (11) no las importa
   nadie; `src/ui/qml/**` (36 ficheros) nunca se carga (sin `QQmlApplicationEngine`).

Hay 4 temas (DESIGN_SYSTEM.md, QSS, CSS `:root`, `Theme.qml`), 2 motores de gráficos
(ECharts, PyQtGraph) y cero `QOpenGLWidget` en todo el repo.

## Pipeline de audio y desincronización (causa raíz)

`generate_noise→apply_eq→limit_peak` en `_refill` → callback `_pull→SafetyEngine.apply→outdata`.
Fallos: (1) no hay tap de la señal final, ningún gráfico lee PCM; (2) `_refill()` (FFT
completa) se ejecuta **dentro del callback** al agotar el buffer (`engine.py:396-399`);
(3) mono `channels=1`; (4) sin pausa real; (5) `AcousticMixer` nunca alimenta al engine
(solo `renderMixer` offline); (6) modo `mp3` no reproduce el archivo, genera ruido marrón
imitando su perfil; (7) bug: `engine._generate` no pasa `freq` → tono siempre 440 Hz;
(8) `processors.magnitude_db` sin ventana Hann, sin normalizar a dBFS, bins por índice;
(9) latencia nunca medida.

## Datos inventados (resumen; detalle en GRAPHICS_AUDIT.md)

- `index.html`: `fftVals` con `Math.random()`, heatmap paseo aleatorio, onda senoidal con
  `Date.now()`, scatter/donut/reports con valores fijos, radar con senos si no hay datos,
  `bg3d` Three.js muerto (three.min.js no está en el `<head>`; echarts-gl tampoco se carga).
- `audio_bridge.py`: `getSpectrum/getBandEnergy/getStereoBalance/getLibraryData/
  getReportData/getLiveNodes` = fórmulas por modo/nivel; `rms` = micrófono vendido como salida.
- QML: todos los Canvas (`SpectrumView`, `WaveformView`, `Sparkline`, `SpectrogramRX`) animan datos fabricados.

## QWebChannel

Bloqueo WEB-001 confirmado en el repo viejo: exposición del backend dependiente del orden
tras `loadFinished` (`src/ui/main_window.py:47-81`, JS con `catch(e){}` en cada señal).
En V3 desaparece: UI Qt nativa, servicios Python en proceso, señales Qt tipadas.

## Dependencias y peso

`requirements.txt` y `pyproject.toml` divergen. Assets muertos ~2,3 MB (echarts-gl 640 KB y
three 670 KB nunca cargados). Exe histórico ≈410 MB (`.ralph/dist-final2`). Scripts con ruta
absoluta vieja hardcodeada. OpenGL verificado aquí: `QOpenGLWidget` está en
`PySide6.QtOpenGLWidgets` (PySide6 6.12), `QOpenGLFunctions` en `QtGui`; sin PyOpenGL/ModernGL.

## Backend rescatado (con tests)

SafetyEngine (401 líneas), generators con validación, processors (EQ caché/limitador),
AcousticMixer + fuentes naturales, audio_analyzer multi-backend con fallback NumPy,
persistence (backup atómico), profiles, sound_library, lab/research/stats, reports,
sleep, smart_presets, performance. Defecto: segunda `SafetyConfig` en `core/config.py`.

## Decisión V3

Repo nuevo desde cero. Se copia solo lógica de backend (§3 de TAREAS.md). UI 100 % nueva:
PySide6 Widgets + `QOpenGLWidget` 3.3 Core + shaders GLSL + fallback QPainter. Sin WebEngine,
sin ECharts, sin Three, sin QML, sin PyQtGraph. Estado: **alpha**.
