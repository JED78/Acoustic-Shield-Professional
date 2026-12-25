# Informe final Ralph V3

## Qué se hizo

Rediseño integral en `C:\ProyectosIA\shield_v2k` (repo viejo intacto):
backend reutilizado y corregido, pipeline tap→análisis→render sobre la salida
digital final, motor OpenGL único con fallback QPainter, shell nueva de 5
secciones con transporte persistente y parada de emergencia, tema premium
nuevo, 23 tests de sincronización/GUI, scripts PowerShell, spec PyInstaller
con build verificado y documentación completa. Suite: **316 passed**,
cobertura 78 %, ruff limpio (307/77 % al cierre inicial; +9 tests con el
Dashboard F15 del 2026-12-12: 6 de sección y 3 kinds GL más en el spike).

## Qué se descartó del repo viejo y por qué

- Toda la UI: web (WebEngine/ECharts/fondos Three.js sin cargar), Widgets
  monolítica, páginas huérfanas y QML sin cargar. Motivo: 4 temas, 3
  navegaciones y gráficos alimentados por `Math.random()`, senos o fórmulas
  por modo (ver `GRAPHICS_AUDIT.md`). La orden del usuario prohibía reutilizar
  el diseño.
- `AudioBridge` de datos inventados, `magnitude_db` sin Hann ni dBFS, y el
  motor con generación dentro del callback, sin pausa, mono sin tap y con el
  mezclador desconectado (solo offline) y el archivo reproducido como ruido.

## Bloqueos restantes (honestos)

1. **OpenGL: spike cerrado, validación visual en compositor pendiente**: el
   spike (F4.6) superó la puerta — probe OpenGL 3.3 en plataforma `windows`,
   shaders vert/frag/link correctos y los 4 widgets GL con `paintGL` manual sin
   excepción (`scripts/spike_gl.py`, `tests/test_gl_spike.py`: 4 passed). En
   sesión no interactiva el compositor no entrega eventos de exposición (0
   `paintGL` por bucle de eventos, probado con triángulo mínimo), así que el
   bucle visual/FPS 60 en escritorio real sigue sin validar. DEC-07 mantiene
   la etiqueta **alpha**.
2. **Audio real: salida probada, micrófono pendiente**: `scripts/audio_real.py`
   → altavoz Realtek 44100 Hz, tono 1000 Hz (pico 990,5 Hz, −18,1 dBFS),
   0 underruns/drops. El micrófono físico no abrió en sesión no interactiva
   (errores MME/WASAPI/DirectSound de PortAudio); el consentimiento de
   micrófono está implementado en UI.
3. **Build en venv limpio (12.4)** y **sesión de 10 min (9.3)**: ejecutados.
   Venv limpio → build OK, exe vivo ≥12 s en fallback y en OpenGL. Sesión
   600 s → RSS 114,4→115,1 MB (crecimiento ≤0,7 MB), memoria acotada.
4. **Tamaño del exe**: **210,6 MB** onedir tras la poda (520,6 MB antes; la
   cifra previa a podar era ~559 MB). Sin librosa/numba/pandas/sklearn ni
   ningún componente web/Chromium; verificado que arranca sin librosa.
5. **Latencia de dispositivo** no compensada (PortAudio no la expone de forma
   fiable); sí medida la de análisis (~3,6 ms).

## Criterio §20

4 visualizaciones precisas y espectaculares (FFT, osciloscopio, espectrograma,
waterfall) sobre 20 decorativas; el usuario ve qué oye (fuente etiquetada) y
cómo cada control afecta a la señal (tap FINAL_OUTPUT, verificado por tests).
Sin commit/push: no se ha solicitado.
