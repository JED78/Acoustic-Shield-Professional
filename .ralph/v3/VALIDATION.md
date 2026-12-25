# Validación V3 (F13) — cifras medidas en esta máquina, 2026-12-11

Entorno: Windows, Python 3.14.5, PySide6 6.12.0, offscreen, backend simulado.
Nada de cifras históricas presentadas como actuales.

## Baseline (repo viejo, medido en auditoría)

- `ruff check` limpio; subconjunto audio/safety/mixer: 111 passed.
- Interfaz por defecto: web con GPU forzada por software; gráficos inventados.

## V3 medido

| Métrica | Valor real | Método |
|---|---|---|
| Tests | **302 passed** (32,25 s) | `pytest -q` |
| Cobertura `src/` | 73 % | `pytest --cov=src` (con 3 flakes de backup bajo instrumentación) |
| Arranque ventana | 3,813 s en frío | `scripts/bench.py` (imports Qt incluidos) |
| Latencia análisis tap→snapshot | 3,637 ms/frame | `bridge.last_analysis_latency_ms` |
| Callback audio (media / máx) | 1,137 ms / 3,475 ms | 30 × `pull_block(1024)` |
| Frames descartados | 0 | `bridge.dropped_frames` |
| Underruns | 1 (relleno inicial del productor) | `engine.underrun_count` |
| Historia FFT | ≤256×128 (acotada) | `HISTORY_FRAMES` |
| Secciones | 5 | shell |
| Gráficos vivos | 6 (FFT, osciloscopio, espectrograma, waterfall, EQ real, medidores) | Analizador + Estudio |
| Renderer en esta máquina | Fallback QPainter (probe sin contexto offscreen) | `capabilities.probe()` |
| FPS objetivo | 60 profesional/inmersivo, 30 básico | `RenderScheduler` (no medido en GPU real) |
| CPU/GPU/RAM en uso | no medibles en offscreen | pendiente en escritorio |
| Exe PyInstaller | arranca y vive ≥12 s offscreen (fallback) y en `windows` (OpenGL); sin WebEngineCore/echarts/librosa en `dist/` | build venv limpio + launch |
| Tamaño `dist/` | 210,6 MB (onedir, tras poda; 520,6 MB antes) | `build.ps1` |

## Capturas (`capturas/`, offscreen con fallback QPainter)

`01_inicio.png` · `02_estudio.png` · `03_analizador.png` · `04_biblioteca.png`
· `05_laboratorio.png` · `06_waterfall_inmersivo.png`
Generadas por `scripts/capturas.py` con tono de 1000 Hz por el backend
simulado. En escritorio con GPU, el waterfall/FFT serán OpenGL (mismos datos).

## Cierre del 2026-12-12 (evidencia final)

- `python -m ruff check src tests main.py scripts` → OK (exit 0).
- `python -m ruff format --check src tests main.py scripts` → OK (100 ficheros).
- `python -m pytest -q` → **307 passed** (56,93 s).
- `python -m pytest -q --cov=src` → **307 passed, cobertura 77 %**
  (6170 stmts, 1434 miss). Antes de esta ronda, bajo `--cov` fallaban 3 tests
  de persistencia (WinError 5/32 en `os.replace`); causa: handle residual de
  una `Database` temporal no cerrada retenida por el tracer de cobertura.
  Arreglo: reintentos con `gc.collect()` en `src/persistence/backup.py` +
  cierre de la conexión origen en `backup_database()`. Sin `--cov` ya pasaban.
- Spike OpenGL (F4.6): `scripts/spike_gl.py` con plataforma `windows` →
  probe 3.3, `SPIKE_GL_OK=True`; `tests/test_gl_spike.py` 4 passed (windows) /
  4 skipped (offscreen). El bucle de eventos en sesión no interactiva no
  entrega exposición (0 `paintGL` con triángulo mínimo): FPS en compositor
  real sin validar; se mantiene alpha (DEC-07).
- Audio real de salida: `scripts/audio_real.py` → `REAL_AUDIO_OK=True`,
  Speaker Realtek 44100 Hz, pico 990,5 Hz / −18,1 dBFS (tono 1000 Hz),
  `underruns=0`, `dropped_frames=0`, latencia de salida 0,1803 s.
  Micrófono físico: sin abrir en sesión no interactiva (PortAudio
  −9999/−9997/−9996 según host API).
- Sesión 10 min: `scripts/session_10min.py` → `SESSION_10MIN_OK=True`,
  RSS 114,4→115,1 MB (≤0,7 MB), historia (256,128), ring 64.
- Guard de librosa: con el import bloqueado, `features.librosa is None` y
  `analyze_signal`/`load_audio` (soundfile) funcionan. El exe excluye
  librosa/numba/llvmlite/pyarrow/pandas/matplotlib/sklearn/botocore/PIL.
- Build en venv limpio (12.4): `.venv-clean` + `requirements.txt`
  (corregido `sounddevice>=0.5`; `>=0.12` no existe) → `build.ps1` OK,
  `dist/` 210,6 MB, exe vivo 12 s en fallback y en OpenGL. Venv borrado tras
  el build; procedimiento reproducible con `install.ps1`/`build.ps1`.
- Hallazgo menor: `AcousticShield.spec` incluye shaders como `datas`;
  la poda posterior (`build.ps1`) elimina Qt6Quick/Qt6Qml/Qt6Pdf y
  traducciones qtbase no es/en, verificando el arranque tras podar.

## Dashboard F15 (2026-12-12)

- Decisión DEC-08: nativo estilo deck.gl (sin WebEngine). Sección 6,
  widgets `columns3d`/`particles`/`ribbon` (GL) y fallback QPainter.
- Datos reales del tap: tono 440 Hz → KPI pico 430,7 Hz, bin pico de
  columnas en 350–550 Hz, partículas 512 y cinta 256 puntos en smoke
  offscreen; silencio → 0 partículas/cinta y RMS en el suelo de dB.
- Tests: `tests/test_dashboard.py` 6 passed; spike GL 7 passed en
  plataforma `windows` (shaders `columns.*`/`particles.*` compilan).
- Captura `capturas/06_dashboard.png` (64 089 B tras la mejora visual):
  análisis de píxeles 7300 colores únicos, 26,8 % no-fondo, 8,12 %
  píxeles brillantes (vs 284 colores en `01_inicio.png`). El modelo no
  lee imágenes: la verificación visual directa queda como pendiente del
  usuario. Mejora visual F15.1 (a petición del usuario: «no se ven los
  gráficos espectaculares»): perspectiva real en los tres widgets,
  ciudad 32×4 con suelo en rejilla, normales+haz en el pico, partículas
  con estelas de frames reales y anillo espectral, cinta con cortina y
  reflejo; fallback con resplandor/halo/haz y cortina degradada. El spike
  GL (7 kinds, `windows`) sigue verde con los shaders nuevos.
- Suite tras F15: **316 passed**, cobertura **78 %** (6594 stmts,
  1455 miss), `ruff check`/`format --check` OK (102 ficheros).
  Nota: una corrida con `--cov` vía tubería se colgó en la herramienta
  (1500 s sin salida); repetida con monitor salió verde en 72 s y sin
  cobertura en 60 s. Colgadura transitoria de entorno, no reproducida.

## Fix gráficos en blanco (2026-12-12, reporte: «voy al dashboard y no veo nada»)

Causa raíz (cadena de tres defectos, todos los widgets GL afectados):
1. Tipo de atributo `0x5121` en vez de `GL_FLOAT` (`0x1406`): `GL_INVALID_ENUM`,
   el draw nunca ocurría. Corregido a constante `_GL_FLOAT` en `gl_widgets.py`.
2. `QOpenGLShaderProgram.setUniformValue(loc, float)` de PySide6 6.12 no fija
   el uniform (`GL_INVALID_OPERATION`, p. ej. `u_scale=0` aplasta todo al
   origen). Sustituido por `glUniform1f/1i/2f` crudos vía helpers.
3. Sin VAO enlazado: válido en el formato por defecto (compatibilidad) pero
   `GL_INVALID_OPERATION` en el formato Core 3.3 de la app. VAO por widget
   enlazado en cada `paintGL`. Además, partículas pasan de `GL_POINTS`
   (limitado a 1 px + `gl_PointCoord` descartaba en este driver) a quads
   expandidos en el vertex shader, y waterfall de `glDrawElements` (no
   rasteriza vía `QOpenGLFunctions`) a triángulos expandidos en CPU.

Evidencia (diagnósticos temporales, píxeles no-fondo dentro del paint o
grabFramebuffer con `apply_surface_format()`): columnas 60,1 %, partículas
18,8 %, ribbon 16,5 %; espectro 16,7 %, onda 5,0 %, espectrograma 100 %,
waterfall 48,1 %. FBO explícito en Core: sin VAO 0 % + `1282`, con VAO dibuja.

- Extra: aviso «Sin señal: pulsa Reproducir» en Dashboard si no hay snapshot
  o RMS ≈ 0 (la app arranca parada y los gráficos quedan vacíos sin aviso).
- Tests: nuevo `test_gl_widget_actually_draws_pixels` (7 kinds, píxeles
  reales vía `grabFramebuffer`); aserciones de `lbl_signal` en Dashboard.
  Suite: **323 passed**; `ruff check`/`format --check` OK. Exe reconstruido
  (213,8 MB), arranque `--fake-audio --force-fallback` vivo 10 s, shaders
  nuevos verificados en `dist`.
