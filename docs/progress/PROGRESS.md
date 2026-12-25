# Progreso V3

## Iteración 0 — arranque
- Repo nuevo en `C:\ProyectosIA\shield_v2k`; backend copiado sin UI.
- `AUDIT_V3.md` y `GRAPHICS_AUDIT.md` desde la auditoría verificada.

## Iteraciones 1–3 — backend y pipeline (F1–F3)
- `SafetyConfig` única reexportada desde `core/config.py`.
- `processors`: FFT Hann dBFS logarítmica, `eq_response`, filtros en cadena.
- `engine.py` reescrito: productor en hilo, pausa real, tap FINAL_OUTPUT,
  archivo/mezclador/tono reales, backend simulado `pull_block()`.
- `visualization/`: `AudioFrame`, ring buffer, `TapBridge`, worker FFT.

## Iteración 4 — gráficos (F4–F5)
- `capabilities` (probe 3.3 Core), `RenderScheduler` 60/30 fps con suspensión,
  fallback QPainter completo (FFT, osciloscopio, espectrograma, waterfall 2.5D,
  EQ interactivo, medidores) y widgets OpenGL con shaders en `shaders/`.
- Spike GL: offscreen no ejecuta `paintGL` ni crea contexto en esta máquina →
  fallback verificado por tests/capturas; GL físico pendiente (DEC-07).

## Iteración 5 — UI (F6–F8)
- Shell nueva: nav 5 secciones + transporte persistente + emergencia + diálogos.
- Tema único DEC-05 en `src/ui/themes/theme.py`.

## Iteración 6 — tests, empaquetado y validación (F9–F14)
- 23 tests nuevos de sincronización/GUI; suite completa 302 passed.
- WAL en SQLite corrige el umbral de persistencia (< 3 s).
- Spec PyInstaller: build OK, exe arranca offscreen, sin WebEngine/ECharts.
- Capturas offscreen de las 5 secciones + waterfall en `capturas/`.
- Bench propio (`scripts/bench.py`) → cifras en `VALIDATION.md`.

## Iteración 7 — cierre de pendientes (2026-12-12)
- Spike GL (4.6) cerrado: contexto 3.3 en `windows`, shaders OK, 4 tests GL
  passed; FPS en compositor real pendiente (sesión sin exposición).
- Audio real de salida validado; micrófono físico pendiente (PortAudio).
- Sesión 10 min (9.3) OK: RSS estable (≤0,7 MB de crecimiento).
- Guard librosa + exe sin librosa; build en venv limpio (12.4) OK tras
  corregir `sounddevice>=0.5`. Exe podado a 210,6 MB, arranque verificado.
- Persistencia bajo `--cov` corregida en `backup.py` (causa raíz: handle
  residual de `Database` temporal). Final: 307 passed, cobertura 77 %.
- Alpha se mantiene (14.5): pendiente solo la validación en escritorio real
  (exposición/FPS, micrófono, pantalla completa).

## Iteración 8 — Dashboard (F15, 2026-12-12)
- Análisis deck.gl: WebGL por capas; literal exigiría WebEngine (DEC-03 lo
  cerró). Decisión DEC-08: Dashboard nativo estilo deck.gl, sin web.
- 6ª sección «Dashboard»: ciudad FFT 3D (columnas), partículas de onda/picos
  y osciloscopio en cinta (GL + fallback QPainter), KPIs reales del tap.
- Tests: 6 nuevos de Dashboard + spike GL a 7 kinds. Suite 316 passed,
  cobertura 78 %. Captura `capturas/06_dashboard.png` (5727 colores).
- Exe reconstruido con la sección y arranque verificado; alpha se mantiene.
