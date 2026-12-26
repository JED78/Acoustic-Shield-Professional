# Acoustic Shield Professional V3 (alpha)

![Acoustic Shield Professional V3 — presentacion](capturas/presentacion.png)

Versión alpha — el desarrollo no está completo; las funciones pueden cambiar o contener errores.

---

## Descripción

**Acoustic Shield Professional V3** es una aplicación de escritorio nativa para Windows, desarrollada con Python y PySide6, diseñada para la generación, mezclado, análisis, ecualización, filtrado, enmascaramiento y visualización acústica en tiempo real. Se trata de un rediseño completo desde cero sobre el backend verificado de V2, con una interfaz, un diseño y un motor gráficos completamente nuevos.

La aplicación está dirigida a profesionales de audio, investigadores y usuarios avanzados que necesitan una vista transparente y en tiempo real de la salida digital final mientras recorre todo el pipeline de procesamiento: desde el generador o archivo, a través del mezclador multicanal, EQ y filtros, volumen, limitador y SafetyEngine, hasta el dispositivo de salida. No se utilizan datos aleatorios, fijos o simulados en la interfaz: cada gráfico y medidor refleja la salida real del tap del motor.

---

## Principio central

Cada visualización se alimenta de la **salida digital final** del motor:

```
generador / archivo → mezclador → EQ → filtros → volumen → limitador → SafetyEngine → dispositivo
```

Esta salida es publicada por el tap del motor, por lo que la interfaz siempre muestra datos reales:

* **Silencio** = suelo de ruido  
* **Pausa** = reposo  
* **Sin picos inventados** ni valores simulados

---

## Vista previa

![Acoustic Shield Professional V3 — panel de inicio](capturas/dashboard.png)

---

## Novedades (alpha, T00–T19)

Las siguientes mejoras están implementadas sobre el backend verificado de V2 (consulta `tareasmejoras.md` para el detalle completo de aceptación):

* **Corrección de idioma y navegación (T00):** navegación en inglés/español restaurada y carga de `docs/i18n/Translations.xml` corregida; ambos idiomas cubiertos por pruebas.
* **Descanso y mezcla ambiental unificados (T01):** el descanso usa ahora el preset ambiental «Sueño», con parada segura con fade a cero, pausa/reanudación, temporizador de sesión, recordatorio de descanso, historial y estado en la barra inferior.
* **Informes PDF / HTML / CSV / JSON (T02):** los informes se exportan en los cuatro formatos con datos reales del motor, incluido un gráfico de barras de diferencias A-B en PDF y barras reales en HTML.
* **Gestión completa de perfiles (T03):** nuevo diálogo de Perfiles con búsqueda, crear, editar, duplicar, eliminar, importar/exportar, validación, favoritos y aplicar; persisten en `data/profiles.json` y actualizan EQ/mezcla al aplicarse.
* **Derivar perfil desde audio (T04):** «Derivar perfil…» en Biblioteca analiza archivos WAV/MP3/FLAC con `derive_profile_from_file`, muestra corte/fuentes/proporciones/EQ/JSON y crea y/o aplica el perfil a partir del espectro real.
* **Biblioteca enriquecida (T05):** metadatos editables, etiquetas/categorías, licencia/atribución, deduplicación por ruta y hash de archivo, importación/exportación JSON y cola/preescucha clara; persiste en `data/sound_library.json`.
* **Seguridad configurable con guardia de dispositivo (T06):** presets de sesión, nivel máximo configurable, límite de tiempo de sesión, guardia de salto de volumen, guardia de frecuencia y manejo de desconexión/reconexión del dispositivo; la parada de emergencia sigue visible y Seguridad no se puede desactivar desde la UI.
* **Matriz de formatos y MP3 real (T07):** soporte de WAV, MP3, M4A/AAC, FLAC y OGG con decodificador preferido y fallback de ffmpeg, errores claros en archivos corruptos; los perfiles MP3 reproducen el archivo real (no ruido simulado); exportación a MP3 mediante ffmpeg.
* **Micrófono explícito y sin grabación por defecto (T08):** se solicita consentimiento antes de capturar; se muestran nivel/espectro; grabación solo con opt-in y nada se almacena por defecto.
* **Historial y analítica entre sesiones (T09):** nuevo gestor de historial sobre SQLite que registra, lista y exporta sesiones a JSON/CSV desde la página de Investigación; sin afirmaciones médicas.
* **Fade global, duración y parada programada (T11):** fade real de entrada/salida en el motor, duración configurable y parada programada con tiempo restante visible y parada segura.
* **Mezclador multicanal, ruteo y medidores (T12):** canales con ganancia, mute, solo y ruteo, con medidores reales de RMS/pico/clipping y respeto del límite de seguridad.
* **Captura, zoom y exportación del analizador (T13):** captura circular acotada (máx. 64 frames, sin crecimiento indefinido de memoria), waveform/espectrograma con cursor/zoom, exportación de datos/imagen y comparación offline; se distingue dBFS digital de dB SPL.
* **Selección de dispositivo de salida y reconexión (T14):** sondeo de dispositivos, preferencia persistida y pasada al motor, y parada segura ante error de dispositivo con estado claro.
* **Ajustes, Ayuda y Seguridad consolidados (T15):** página de Ajustes para audio/dispositivo, apariencia/rendimiento, almacenamiento y seguridad con persistencia/reseteo; guía y advertencias en Ayuda/Acerca de; Seguridad no se puede desactivar.
* **Accesibilidad, i18n y pruebas (T16):** i18n completo español/inglés y cobertura pytest-qt de navegación/idioma; Playwright y CI no están configurados en esta sesión.
* **Métricas de rendimiento (T17):** medición de CPU/RAM/latencia/FPS y arranque del motor en `src/performance/`; aún sin umbrales de regresión en CI ni pruebas de sostenimiento de 30–60 minutos.
* **Etiquetas honestas de alcance y carga perezosa (T18):** los pendientes se marcan como planificados/no implementados, los controles no disponibles se deshabilitan, sin datos simulados; se reportan el fallback QPainter y la disponibilidad de decodificadores.
* **Privacidad, offline y seguridad (T19):** funcionamiento 100 % local/offline, sin telemetría ni llamadas de red injustificadas, consentimiento explícito de micrófono, sin almacenamiento por defecto y dependencias/licencias revisadas.

**Pendiente (T10):** empaquetado reproducible e instalador (dependencias fijadas, instalador/portable, instalación limpia/desinstalación, checksums y métricas de tamaño/arranque) no implementados todavía porque requieren configuración externa de build/instalador.

---

## Secciones de la aplicación

| # | Sección | Descripción |
|---|---------|-------------|
| 1 | **Inicio** | Estado real del motor, fuente activa, perfil actual, información de la sesión y accesos rápidos. |
| 2 | **Estudio acústico** | Generadores de señal, mezclador multicanal real, EQ interactivo y filtros, además de importación/exportación de configuraciones. |
| 3 | **Analizador acústico** | Una visualización activa a la vez: FFT, osciloscopio, espectrograma 2D, waterfall 3D o medidores de nivel. La fuente siempre está etiquetada. |
| 4 | **Biblioteca** | Sonidos, perfiles y favoritos. Sin gráficos permanentes: centrada en la gestión de contenido. |
| 5 | **Laboratorio** | Sesiones A/B, estadísticas reales y generación de informes. |
| 6 | **Biblioteca de Videos** | Descarga y reproducción local de contenido de YouTube con `yt-dlp`, conversión opcional WebM/MKV → MP4, controles de pausa/parada y reporte visible de errores. |
| 7 | **Mezcla ambiental** | Capas ambientales (lluvia, océano, viento, bosque), presets, temporizador de sesión, historial local y exportación WAV. |
| 8 | **Investigación** | Documentación descriptiva, límites técnicos explícitos y notas de seguridad auditiva. |
| 9 | **Fuentes** | Lista buscable de archivos de documentación local. |
| 10 | **Simulador experimental** | Simulación conceptual únicamente; no produce salida de audio. |
| 11 | **Seguridad auditiva** | Orientación práctica y umbrales de advertencia para una escucha segura. |

---

## Barra inferior persistente

Una barra de transporte permanente permanece visible en la parte inferior de la aplicación, proporcionando:

* Controles de reproducir / pausar / detener  
* Ajuste de volumen  
* Indicador de fuente activa  
* Duración de la sesión  
* Medidor de nivel compacto  
* Temporizador de descanso  
* Selector de modo de visualización  
* **Parada de emergencia** (siempre visible)

---

## Pila tecnológica

* **Framework de GUI:** PySide6 Widgets (Qt for Python)  
* **Renderizado:** Motor OpenGL nativo único con fallback QPainter para sistemas sin GPU compatible  
* **Sin WebEngine, sin QML, sin PyQtGraph**  
* **Backend de audio:** PortAudio / sounddevice  
* **Procesamiento de señal:** NumPy, SciPy, librosa  
* **Empaquetado:** PyInstaller (onedir, ~559 MB, sin componente web/Chromium)

---

## Uso (Windows / PowerShell)

### Instalación

```powershell
.\install.ps1    # Instala las dependencias (pyproject.toml es la única fuente de verdad)
```

### Ejecutar la aplicación

```powershell
.\start.ps1      # Inicia la aplicación
```

### Ejecutar pruebas

```powershell
.\test.ps1       # Ejecuta ruff + pytest (sin hardware requerido)
```

### Construir el ejecutable

```powershell
.\build.ps1      # PyInstaller → dist\AcousticShield\AcousticShield.exe
```

### Opciones de línea de comandos

| Opción | Descripción |
|--------|-------------|
| `--fake-audio` | Usa un backend de audio simulado (no requiere altavoces). Útil para pruebas sin hardware de audio. |
| `--force-fallback` | Fuerza el renderizado con fallback QPainter en lugar de OpenGL. Útil en PCs sin GPU compatible. |

---

## Limitaciones conocidas (alpha, DEC-07)

* **Sin validación audiológica:** Esta es una herramienta experimental para generación, análisis y enmascaramiento de audio. No se hacen afirmaciones médicas.
* **dBFS ≠ dB SPL:** El nivel de salida digital (dBFS) **no** es el nivel de presión sonora medido en el entorno físico (dB SPL).
* **Validación de OpenGL pendiente:** En la máquina de desarrollo no se pudo crear el contexto OpenGL offscreen; el fallback QPainter está verificado mediante pruebas y capturas de pantalla. En un escritorio real se usa OpenGL 3.3 Core.
* **Latencia de visualización:** Medida en ~3,6 ms de análisis por frame (benchmark propio). La latencia del dispositivo depende del hardware y no se compensa.
* **Tamaño del paquete:** El paquete onedir tiene ~559 MB (PySide6 6.12 + scipy/librosa). No incluye ningún componente web ni Chromium (verificado en `dist/`).
* **Versión de Python:** Python 3.14 funciona en esta máquina mediante el decodificador con fallback de NumPy; el objetivo declarado sigue siendo Python 3.11–3.13.

---

## Documentación

Los siguientes documentos están disponibles en `docs/`:

* `docs/progress/PROGRESS.md` — Progreso de desarrollo y seguimiento de tareas
* `docs/audit/AUDIT_V3.md` — Informe de auditoría de seguridad y código
* `docs/graphics/GRAPHICS_AUDIT.md` — Auditoría del motor gráfico
* `docs/architecture/ARCHITECTURE.md` — Arquitectura del sistema y detalles del pipeline
* `docs/design/DESIGN_SYSTEM.md` — Especificaciones del sistema de diseño UI/UX

---

## Agradecimientos

Un agradecimiento especial al creador de **OpenV2K** ([https://github.com/OpenV2K/OpenV2K](https://github.com/OpenV2K/OpenV2K)). Sin su ayuda, este programa no se habría podido desarrollar hasta el nivel actual.

---

## Licencia

Este proyecto se proporciona tal cual para uso experimental y educativo. Consulta el repositorio para los detalles de la licencia.
