# Changelog

## V3 (alpha) — rediseño integral

- UI 100 % nueva: PySide6 Widgets, 5 secciones (Inicio, Estudio, Analizador,
  Biblioteca, Laboratorio) y reproductor persistente con emergencia.
- Un único motor gráfico OpenGL 3.3 Core (`QOpenGLWidget` + shaders propios)
  con fallback QPainter de igual API; fuera WebEngine/ECharts/Three/QML/PyQtGraph.
- Tap de análisis sobre la salida digital final: FFT dBFS, osciloscopio,
  espectrograma 2D, waterfall 3D, EQ interactivo real y medidores, todos con
  datos reales del PCM final.
- Motor de audio corregido: productor en hilo (callback ligero), pausa real,
  mezclador y archivo por el camino real, tono con su frecuencia.
- `SafetyConfig` única; persistencia SQLite en WAL (más rápida en Windows).
- Scripts `install/start/test/build.ps1` y spec PyInstaller nuevos.
- Cierre 2026-12-12: exe podado a **210,6 MB** (build en venv limpio, sin
  librosa/numba/pandas/sklearn; `features`/`decoder` usan fallback
  NumPy/SciPy/soundfile); corregida la cota inexistente `sounddevice>=0.12`
  → `>=0.5`; `backup.py` con reintentos de `os.replace` y cierre de la
  conexión origen (arregla fallos intermitentes de persistencia en Windows
  bajo `--cov`). Suite: 307 passed, cobertura 77 %.
- Dashboard (F15): nueva 6ª sección espectacular nativa estilo deck.gl
  (ciudad FFT 3D, partículas, osciloscopio en cinta + KPIs del tap real) con
  shaders propios y fallback QPainter; sin WebEngine (DEC-08). Suite tras
  F15: 316 passed, cobertura 78 %.
- Estudio acústico: visualizador «Espectro inmersivo» (QPainter) encima de los
  controles del generador, alimentado por el tap real: barras FFT con
  perspectiva y reflejo, aurora de la historia espectral, forma de onda y
  marcador del pico dominante; sin señal no dibuja actividad.

## V2.x (anterior, repo `deadv2kSkull`)

- Backend de audio/seguridad/análisis consolidado (base reutilizada en V3).
