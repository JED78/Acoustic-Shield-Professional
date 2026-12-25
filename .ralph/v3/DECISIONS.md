# Decisiones V3

- DEC-01 Una sola UI: PySide6 Widgets nativa (repo nuevo). Fuera WebEngine/QWebChannel/ECharts/Three/QML/PyQtGraph.
- DEC-02 Gráficos: `QOpenGLWidget` (`PySide6.QtOpenGLWidgets`, verificado en 6.12) + `QOpenGLFunctions`, OpenGL 3.3 Core, shaders GLSL propios. Sin PyOpenGL/ModernGL/PyQtGraph-OpenGL.
- DEC-03 Fallback sin GPU: QPainter con la misma API de datos. El audio nunca depende de OpenGL.
- DEC-04 Fuente visual por defecto: salida digital final tras DSP/EQ/volumen/limitador/SafetyEngine (tap). Resto de fuentes etiquetadas.
- DEC-05 Paleta prompt §9 (`#080B12`, `#101722`, `#151D2B`, `#00D9FF`, `#38BDF8`, `#8B5CF6`, `#E2E8F0`, `#94A3B8`), un solo tema QSS nuevo.
- DEC-06 Python 3.11–3.13 objetivo; 3.14 solo si el fallback NumPy de audio_analyzer cubre sin librosa/numba (verificar con tests).
- DEC-07 Alpha hasta validar hardware/OpenGL físico.
- DEC-08 Dashboard (F15, 2026-12-12): sección nueva «Dashboard» nativa estilo
  deck.gl (columnas FFT 3D, partículas y cinta de osciloscopio con shaders
  propios + fallback QPainter, KPIs del tap). deck.gl literal exigiría
  QtWebEngine/Chromium (contra DEC-03 en esta línea y +150–200 MB de exe);
  se replica su lenguaje de capas sin reabrir la puerta web. pydeck descarta:
  genera HTML estático, no tiempo real de escritorio. DEC-03 se mantiene.

## Manifiesto backend copiado desde deadv2kSkull/src (sin UI)
audio/, acoustic_mixer/, audio_analyzer/, safety_engine/, persistence/, profiles/,
sound_library/, lab/, reports/, sleep/, smart_presets/, core/, performance/, logger.py.
Tests copiados: todos menos test_web_channel/test_audio_bridge (dependían de la UI web descartada).
Mejoras aplicadas sobre lo copiado: ver TAREAS.md F1–F3.
