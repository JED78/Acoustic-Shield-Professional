# Arquitectura V3 — pipeline real (§7)

```
productor (hilo, cola ≤3 segmentos, crossfade 50 ms)
  generador / mezcla / archivo → EQ → filtros → limitador
        ↓  (callback de audio: SOLO consume, SafetyEngine.apply, publica tap)
  PCM final float32 → AudioFrame(session_id, seq, pos, FINAL_OUTPUT)
        ↓
  TapBridge: ring (64) + cola (64) → worker FFT/RMS/peak (Hann, dBFS, log 20 Hz–20 kHz)
        ↓  SpectrumSnapshot + historia FFT acotada (256×128)
  RenderScheduler 60/30 fps (solo widget visible) → OpenGL 3.3 o fallback QPainter
```

## Garantías verificadas por tests (`tests/test_sync.py`, `tests/test_gui_v3.py`)

- Seno 440/1000 Hz → pico FFT a ±1 bin por el tap (regresión del bug «siempre 440»).
- Atenuar a la mitad → −6,02 ± 1 dB en RMS del tap (en régimen permanente; la
  rampa suave 0→nivel se suma durante su duración, semántica heredada y documentada).
- EQ ±12 dB en una banda → el pico del tap sube/baja en consecuencia.
- Silencio → FFT en suelo (−120 dBFS), sin picos inventados.
- Pausa congela `playback_position_s`; stop/nueva sesión invalidan frames viejos.
- Mezclador (`AcousticMixer`) y archivo suenan por el camino real (antes offline).
- Callback medio ≈ 1,1 ms (presupuesto < 20 ms); análisis ≈ 3,6 ms/frame.

## Módulos clave

| Ruta | Rol |
|---|---|
| `src/audio/engine.py` | Motor: productor en hilo, pausa real, tap FINAL_OUTPUT, `fake=True`/`pull_block()` sin hardware |
| `src/audio/processors.py` | `spectrum_dbfs`, `linear_spectrum_dbfs`, `eq_response`, EQ, limitador, filtros |
| `src/visualization/` | `AudioFrame`, ring, `TapBridge`, worker FFT, `capabilities` (probe GL), `RenderScheduler`, GL widgets + shaders, fallback QPainter |
| `src/ui/main_window.py` | Shell 5 secciones + transporte persistente + emergencia |
| `src/ui/themes/theme.py` | Tema único DEC-05 |

## Políticas explícitas

- **Canales**: salida mono (hardware real estéreo recibe el mismo canal en ambos
  lados). Los medidores por canal solo muestran canales reales del tap.
- **Latencia**: se mide y publica la latencia tap→snapshot
  (`last_analysis_latency_ms`). La latencia del dispositivo (PortAudio) no se
  expone de forma fiable y no se compensa: nunca se afirma «sincronización
  perfecta» sin medirla.
- **Micrófono**: el modo adaptativo exige consentimiento explícito en diálogo;
  sin consentimiento o sin micro, la app funciona igual sobre FINAL_OUTPUT.
- **Seguridad**: una sola `SafetyConfig` (`src/safety_engine/safety.py`);
  `src/core/config.py` la reexporta. La UI no puede desactivar el SafetyEngine.
