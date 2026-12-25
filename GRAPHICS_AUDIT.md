# GRAPHICS_AUDIT — inventario de gráficos del repo viejo y decisión V3

Criterio V3: todo gráfico vivo lee el PCM final (tap). Sin fuente real → eliminado.
Precisión/Sincronización: Nula = inventado · Baja = derivado de modo/nivel/micro · Alta = PCM real.

| Gráfico | Sección vieja | Fuente vieja | Precisión | Sync | Coste | Duplicidad | Decisión V3 |
|---|---|---|---|---|---|---|---|
| Fondo `bg3d` Three.js | global | Senos `t` (código muerto: three no cargado) | Nula | Nula | Alto (rAF continuo) | — | **Eliminar** |
| Radar radial `surface3d` | dashboard | `getSpectrum` falso o senos Canvas | Nula | Nula | Medio | Con FFT | **Eliminar** |
| FFT barras `fft` | dashboard | `Math.random()` + bridge falso | Nula | Nula | Medio | Con `curve` | **Fusionar** en FFT OpenGL |
| Radar bandas `bands` | dashboard | Fórmula por modo | Nula | Nula | Medio | Con FFT | **Eliminar** |
| Gauge/Liquid RMS | analyzer | level/micro + ruido | Baja | Nula | Bajo | Entre sí | **Sustituir** por medidor único Peak/RMS/clipping |
| Barras `waterfall` | analyzer | `sin/cos` 2D (no es waterfall) | Nula | Nula | Bajo | Con FFT | **Eliminar**; waterfall 3D nuevo real |
| Heatmap 2D | analyzer | Paseo `Math.random()` | Nula | Nula | Alto | — | **Sustituir**: espectrograma GL texturas incrementales |
| Curva `curve` | analyzer | Misma serie aleatoria que FFT | Nula | Nula | Medio | Con FFT | **Eliminar** |
| Osciloscopio `wave` | studio | `sin(x+Date.now())` | Nula | Nula | Bajo | — | **Sustituir**: osciloscopio PCM tap |
| Armónicos `harm` | studio | Fijo / offline de otro buffer | Baja | Nula | Bajo | Con FFT | **Eliminar** (FFT con cursor cubre picos) |
| Nodos `live` | studio | `Math.random()` / fórmulas bridge | Nula | Nula | Medio | — | **Eliminar** |
| Barras mezcla `mix` | mixer | Fijo / gains del mixer que no suena | Nula | Nula | Bajo | Con faders | **Eliminar como gráfico**; faders reales en Estudio |
| Radar L/R `mix2` | mixer | Fórmulas; imposible en mono | Nula | Nula | Bajo | — | **Eliminar** hasta estéreo medido |
| Scatter/Donut biblioteca | library | Random + fijos (`124/86/58…`) | Nula | Nula | Medio | — | **Eliminar** (prompt §4.4) |
| Series informes `rep1/rep2` | reports | Fijas / listas de ejemplo bridge | Nula | Nula | Medio | — | **Sustituir** por stats reales o estado vacío |
| Progreso sleep `slProgress` | sleep | Timer real disfrazado de gráfico | Alta | Alta | Bajo | Con texto timer | **Eliminar como gráfico**; diálogo con texto |
| FFT/Espectro/Onda/EQ PyQtGraph (`ui/charts`) | widgets huérfanas | `mic_history` o archivo suelto | Baja | Nula (salida) | Medio | Con GUI vieja | **Eliminar** (sustituidos por OpenGL + fallback QPainter); lógica de ejes no se porta |
| Espectrograma PyQtGraph (`gui/main_window.py:202`) | `--native` | `mic_history` | Baja | Nula | Medio | Duplicado exacto | **Eliminar** |
| Canvas QML (Spectrum/Waveform/Spectrogram/Sparkline/Gauge) | QML huérfana | Random/senos | Nula | Nula | Medio | Todos | **Eliminar** árbol QML entero |
| Análisis de archivo (AnalyzerPage widgets) | analyzer | `audio_analyzer` real offline | Alta | Alta (offline) | Medio | — | **Mantener lógica**, UI nueva: botón Analizar en Biblioteca |

Resultado V3: 4 visualizaciones vivas + EQ real + medidores, todas desde el tap:
FFT, osciloscopio, espectrograma 2D, waterfall 3D. Ningún dato inventado.
