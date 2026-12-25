# Progreso Ralph V3

## Iteración 0 — arranque
- Repo nuevo en `C:\ProyectosIA\shield_v2k` (antes solo contenía TAREAS.md).
- Backend copiado sin UI (ver DECISIONS.md). Tests backend copiados sin web/bridge.
- `AUDIT_V3.md` y `GRAPHICS_AUDIT.md` escritos desde la auditoría verificada.

## Iteraciones 1–3 — F1/F2/F3
- SafetyConfig única; FFT Hann dBFS + `eq_response`; filtros en cadena.
- `visualization/` completo; `engine.py` reescrito (productor en hilo, pausa
  real, tap FINAL_OUTPUT, fake/pul_block). Suite backend: 279 passed.

## Iteración 4 — F4/F5
- capabilities/scheduler/fallback QPainter + 4 widgets GL con shaders.
- Evidencia: smoke offscreen OK; probe sin contexto en esta máquina → la app
  usa fallback aquí. Spike GL físico (4.6) queda abierto, DEC-07 alpha.

## Iteración 5 — F6/F7/F8
- Shell 5 secciones + transporte persistente + emergencia; 9 diálogos; tema DEC-05.
- Evidencia: smoke MainWindow fake, tono 440/1000 con pico correcto en el tap.

## Iteración 6 — F9–F14
- 23 tests nuevos (sync+GUI) en verde; suite completa **302 passed**;
  cobertura 73 %; WAL corrige persistencia (4,28 s → < 3 s).
- Bench: arranque 3,813 s, análisis 3,637 ms, callback 1,137 ms media, 0 drops.
- PyInstaller build OK (~9 min), exe vivo ≥12 s offscreen, sin WebEngineCore
  ni echarts en `dist/` (~559 MB, recorte pendiente).
- Capturas offscreen en `capturas/` (fallback; GL real pendiente).
- Docs raíz y Ralph actualizadas; alpha se mantiene (14.5 sin marcar).

## Iteración 7 — Cierre de pendientes (2026-12-12)
- Guard librosa opcional verificado con import bloqueado (features + decoder
  por soundfile); el exe se construye sin librosa/numba/pandas/sklearn/pyarrow.
- Build en venv limpio (12.4): hallazgo `sounddevice>=0.12` inexistente →
  corregido a `>=0.5` en `pyproject.toml`/`requirements.txt`. Exe podado:
  520,6 MB → **210,6 MB**, arranca en fallback y en OpenGL (12 s vivo).
- Spike GL (4.6) cerrado: `SPIKE_GL_OK=True`, `test_gl_spike.py` 4 passed en
  `windows`. Compositor sin eventos de exposición en sesión no interactiva:
  FPS real sigue pendiente (alpha).
- Audio real de salida validado (Realtek, 1000 Hz → pico 990,5 Hz); micrófono
  físico sin abrir (errores PortAudio de sesión no interactiva).
- Sesión 10 min (9.3): `SESSION_10MIN_OK=True`, crecimiento RSS ≤0,7 MB.
- Persistencia bajo `--cov`: causa raíz (handle de `Database` temporal) y
  arreglo en `backup.py` (reintentos + cierre en `backup_database`).
- Final: ruff check/format OK, **307 passed**, cobertura **77 %**.

## Iteración 8 — Dashboard F15 (2026-12-12)
- DEC-08: Dashboard nativo estilo deck.gl (sin WebEngine; DEC-03 se mantiene).
- Widgets `columns3d`/`particles`/`ribbon` (GL + fallback) y 6ª sección con
  KPIs del tap; cámara orbital con deriva lenta si hay señal.
- 6 tests Dashboard + spike GL de 7 kinds; captura 06_dashboard.png.
- Final F15: **316 passed**, cobertura **78 %**, ruff limpio; exe reconstruido.

## Iteración 9 — Fix gráficos GL en blanco (2026-12-12)
- Causa raíz triple (ver VALIDATION): constante de atributo, setter de
  uniforms de PySide6 y VAO ausente en Core; más quads para partículas y
  triángulos expandidos para waterfall.
- Todos los widgets GL dibujan píxeles reales (verificado por píxeles).
- Test de regresión de píxeles (7 kinds) + aviso «Sin señal» en Dashboard.
- Final: **323 passed**, ruff limpio, exe reconstruido y lanzado.

## Iteración 10 — Fuera Inicio, Dashboard por defecto (2026-12-12)
- Eliminada la sección Inicio (página y módulo `inicio.py` borrados);
  `SECTIONS` = Dashboard, Estudio, Analizador, Biblioteca, Laboratorio.
- Dashboard es la sección inicial (`stack` en índice 0, botón marcado,
  `_render_tick` lo alimenta desde el arranque). Tests actualizados a 5
  secciones; capturas renumeradas (01_dashboard).
- Final: **323 passed**, ruff limpio, exe reconstruido sin `inicio.py`.

## Iteración 11 — Dashboard paginado con flechas (2026-12-12)
- Flechas `<` `>` superpuestas en los bordes centrales del Dashboard
  (envuelven de última a primera página) e indicador `1 / 2` en cabecera.
- Página 2: waterfall 3D + espectrograma (historia del tap) y espectro en
  barras + forma de onda, todos en movimiento real con el sonido.
- Tests: cambio de página con flechas y recepción del tono en la página 2.
  Final: **325 passed**, ruff limpio, exe reconstruido y lanzado.

## Iteración 12 — Historia espectral 3D en pág. 2 (2026-12-12)
- Sustituido el espectrograma de la página 2 por `history3d`: bandas de las
  últimas 24 filas reales de la historia FFT que fluyen en profundidad con
  alfa por edad (GL con shaders de ribbon + fallback 2.5D).
- Verificado por píxeles en el spike GL (nuevo kind). Final: **327 passed**,
  ruff limpio, exe reconstruido y lanzado.

## Iteración 13 — Menú superior con icono (2026-12-12)
- Los 7 botones de texto (Ajustes, Dispositivos, Seguridad, Descanso,
  Gráficos, Ayuda, Acerca de) pasan a un único botón ☰ en la barra superior
  que despliega un QMenu con las mismas opciones y acciones.
- Test del menú (icono, opciones en orden, sin botones sueltos, acción
  Ayuda → diálogo). Final: **328 passed**, ruff limpio, exe reconstruido.

## Iteración 14 — Mezcla ambiental, navegación ampliada y ajustes (2026-12-25)
- Nueva página `AmbientPage`: capas con sliders, presets, temporizador, descansos,
  fades entrada/pausa/reanudar/parada, límite, modo «Siempre bajo», comodidad,
  historial SQLite con duración/capas/comodidad y export WAV/CSV/MP3.
- Persistencia en `preferences`: capas, límite, temporizador, descanso, notificaciones,
  modo siempre bajo, tamaño de fuente, animaciones y alto contraste.
- Páginas Research/Sources/Simulator/Safety; simulador con canvas animado y sin audio;
  temporizador funcional de seguridad con log.
- Biblioteca: licencia y metadatos/duración visibles; importación persistente en
  `data/sound_library.json`; categoría Importados.
- Tema: `apply_theme` soporta oscuro/alto contraste; ajustes aplican fuente/animaciones/tema.
- Guía de primer uso en HelpDialog; MP3 mediante ffmpeg.
- Tests nuevos `test_ambient.py`; `ralph-run.ps1` y `.ralph/v3/ralph-loop-all-tasks.md`.
- Final: **315 passed, 17 deselected**, ruff format/check OK; smoke de 11 páginas OK.
- Pendiente real: crossfade entre capas independientes (solo fade global), MP3 en
  otras páginas y tema/alto contraste en diálogos ya creados.

## Iteración 15 — Cierre de pendientes reales (2026-12-25)
- Crossfade entre capas independientes: al mover un slider de capa con la mezcla
  activa se interpola desde las ganancias actuales del mixer hasta los nuevos
  niveles (10 pasos), sin saltos; presets y capas comparten el mismo motor de fade.
- Fade de pausa corregido: guarda `_paused_levels` para que el fade a cero no
  borre los niveles y reanudar recupere exactamente el volumen anterior.
- Preferencias: `SettingsDialog` añade selector de idioma (Español/English) y tema
  Oscuro/Claro/Alto contraste; `MainWindow` persiste y carga `language` y `theme`
  en `preferences`, aplica `QSS_LIGHT` (`theme.apply_theme(..., light=True)`) y
  traduce la navegación; el combo de idioma de la barra superior usa `currentData`.
- Exportación: `ExportDialog` incluye MP3 (mezcla actual) además de WAV/JSON/CSV;
  `MainWindow.export_mix()` convierte con ffmpeg y muestra aviso si falla.
- Fuentes: `SourcesPage` guarda notas/citas y transcripciones por fuente en
  `source_transcripts` (además de `source_notes`).
- Biblioteca/offline: si un archivo local falta o falla al cargar, `BibliotecaPage`
  usa el generador de respaldo (`source_id` o `white`), informa en la UI y solo
  muestra advertencia si también falla el respaldo.
- Notificaciones: aviso pasivo en la etiqueta de estado (`Descanso recomendado`,
  `La sesión termina pronto`) además del beep, desactivable con la casilla.
- Guía de seguridad y primer uso visible en Ayuda y en la página Seguridad auditiva
  (límites/descansos ya funcionales); sin detección ni bloqueo externo.
- Tests nuevos: `test_ambient.py` (crossfade de capas, fades inicio/pausa/reanudar/
  parada/cierre, notificaciones, errores de exportación) y `test_ui_preferences.py`
  (temas claro/alto contraste, ajustes idioma/tema, transcripciones, fallback
  biblioteca, exportación MP3) + test GUI de persistencia de idioma/tema.
- Validación final: ruff format/check OK; `pytest -q -p no:cacheprovider -m "not
  hardware and not opengl"` con `QT_QPA_PLATFORM=offscreen`: **331 passed, 17
  deselected**; smoke offscreen de las 11 páginas OK (`pages 11 ok`).
- Archivos tocados: `src/ui/pages/ambient.py`, `src/ui/pages/biblioteca.py`,
  `src/ui/pages/research.py`, `src/ui/dialogs/dialogs.py`, `src/ui/themes/theme.py`,
  `src/ui/main_window.py`, `tests/test_ambient.py`, `tests/test_ui_preferences.py`,
  `tests/test_gui_v3.py`, `.ralph/v3/PROGRESS.md`, `.ralph/v3/ralph-loop-all-tasks.md`.
- Sin commit ni push (no solicitado).
