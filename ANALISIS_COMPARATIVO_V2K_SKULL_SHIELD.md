# Análisis comparativo V1, V2 y proyecto actual

**Proyecto:** `C:\ProyectosIA\V2K\shield_v2k` — Acoustic Shield Professional V3 (alpha)  
**Fechas de referencia:** 2026-12-26  
**Alcance:** comparación funcional y técnica de `V2K Skull Shield v1`, `V2K Skull Shield v2` y el proyecto actual.  
**Estado de la entrega:** informe de análisis, sin cambios de código ni implementación.

---

## 1. Conclusiones ejecutivas

1. **El proyecto actual es la base funcional más sólida de los tres.** Es una aplicación Qt/PySide6 nativa, con motor real, pausa real, mezclador conectado al camino de salida, exportación WAV, perfiles CRUD, biblioteca, laboratorio A/B, mezcla ambiental con temporizador y fade, seguridad auditiva y una batería de pruebas amplia. Su principal limitación no es la ausencia de conceptos, sino la falta de integración en varias piezas: descanso no integrado con el audio, sin selección de dispositivo, sin exportación PDF/HTML y con un fallo de idioma inglés en la navegación.

2. **V1 aporta amplitud y profundidad de dominio, pero su estado no es comparable con “producción” en todas las interfaces.** Tiene backend reutilizable, SQLite, perfiles, biblioteca, informes PDF/CSV/JSON/HTML, descanso, micrófono opcional y Safety documentado. Sin embargo, la auditoría documenta interfaces web con gráficos falsos, un monolito GUI de 1236 líneas, QML huérfano, pausa no real, mezclador que alimentaba solo render offline, bug de perfil MP3 y problemas de FFT. Es una fuente valiosa de lógica y requisitos, no un patrón de implementación a copiar.

3. **V2 aporta una arquitectura de prototipo moderna y honesta.** Tauri 2 + React/TypeScript + Rust/CPAL/RustFFT ofrece IPC tipado, stream real, generadores de prueba, fades, EQ, límite de 30 %, contador de 24 h, persistencia local de perfiles y una narrativa clara de alcance. Es el mejor referente de arquitectura, mensajería y honestidad funcional, pero sigue siendo un spike parcial: no tiene enrutado multicanal completo, informes reales, SQLite, selección de dispositivo, captura continua ni validación visual nativa.

4. **No conviene migrar el proyecto actual a Tauri ni reescribirlo desde V2.** El actual ya tiene la ventaja de una base Python madura, un motor con tap real y una suite de tests. La migración a Rust/Tauri obligaría a rehacer UI, persistencia, análisis y empaquetado. Lo razonable es conservar el stack actual e incorporar aprendizajes de V2: comandos tipados, buffers acotados, carga perezosa, detección de capacidades, estados “planificada/no implementada” y pruebas por capa.

5. **Las cinco prioridades recomendadas son:** (a) integrar descanso con la mezcla ambiental y su fade; (b) permitir selección de dispositivo de salida y pasarla al motor; (c) corregir el ruteo del archivo de traducciones inglés/español y sus tests; (d) decidir explícitamente entre informes PDF/HTML o limitar la UI a JSON/CSV; (e) añadir controles explícitos de fade/duración en Studio y pruebas de contrato del motor/Safety.

6. **El estado de validación actual es 354 pruebas pasadas y 2 fallidas de 356.** Los fallos no son de audio ni de seguridad, sino de etiquetas de navegación en inglés: el código busca `Translations.xml` en la raíz del proyecto, pero el archivo está en `docs/i18n/Translations.xml`. Por eso la navegación en inglés conserva etiquetas españolas (`Dashboard` en lugar de `Home`). La documentación menciona 316 pruebas y 78 % de cobertura, cifra anterior y no actualizada.

7. **No se ha implementado nada.** Esta entrega es un análisis y un plan. Toda propuesta debe pasar por revisión y aprobación antes de tocar código, datos, configuración o empaquetado.

---

## 2. Alcance, criterios y metodología

### 2.1 Objetivo

Determinar qué funcionalidades, patrones y riesgos aportan V1 y V2 al proyecto actual; separar hechos verificados de hipótesis; y proponer una evolución coherente sin copiar código ni interfaces sin necesidad.

### 2.2 Criterios de evaluación

- **Reproducción real:** hay sonido real del camino de salida o solo una señal de prueba?
- **Integración:** la función está conectada al motor, a la UI y a los datos, o es una vista/placeholder?
- **Persistencia:** perfiles, biblioteca, sesiones, laboratorio y configuración sobreviven y se validan.
- **Análisis:** el procesamiento es real, con ventanas, normalización y métricas defendibles; no se presenta como dB SPL si es dBFS digital.
- **Seguridad:** límites de nivel, frecuencia, watchdog, emergencia, tiempo de sesión y parada rápida.
- **Calidad:** tests, cobertura, builds, paquetes, rendimiento y documentación.
- **Experiencia:** navegación persistente, accesibilidad, idiomas, estado explícito y ausencia de falsos progresos.
- **Mantenimiento:** separación de responsabilidades, dependencias y coste de cambio.

### 2.3 Fuentes y método

Se revisaron documentación, código fuente, configuración, pruebas e historial Git de los tres repositorios. También se ejecutó la suite actual con `python -m pytest -q`. La comparativa distingue:

- **Hecho verificado:** se observó en código, documentación, ejecución o salida de herramientas.
- **Documentado:** está declarado en docs, pero no se reprodujo aquí.
- **Hipótesis:** inferencia razonable que requiere verificación adicional.

### 2.4 Limitaciones

- No se ejecutó el producto actual con hardware de audio real en esta conversación; las pruebas usan backend simulado y unitarios/integración Qt offscreen.
- No se reprodujo la ejecución de V1/V2; su estado se basa en repos, docs y auditoría.
- V2 tiene validación visual pendiente según su propia documentación; no se hizo una captura manual.
- No se realizó una auditoría de seguridad profunda, carga prolongada ni penetración.
- No se evaluó licencia de cada archivo de audio ni cumplimiento legal de descarga de vídeo.

---

## 3. Inventario de V1: `C:\ProyectosIA\V2K\V2K Skull Shield v1`

### 3.1 Stack y estructura

- Python + PySide6/PyQtGraph, con una SPA web independiente y un piloto QML.
- Backend reutilizable: motor de audio, generadores, procesadores, mezclador, persistencia SQLite, perfiles, biblioteca de sonidos, laboratorio, investigación, informes, descanso, presets inteligentes y rendimiento.
- Tres interfaces en el snapshot auditado: web por defecto, GUI monolítica con `--native` y QML huérfano.
- Web: `src/ui/web/index.html` (1470 líneas) con ECharts; GUI monolítica: `src/gui/main_window.py` (1236 líneas); QML: `src/ui/qml` con 36 archivos sin carga.

### 3.2 Funcionalidades declaradas o presentes

- Generadores de ruido: blanco, rosa, marrón, azul, gris, banda limitada y ambientes; perfil de archivo MP3/M4A/AAC/WAV/FLAC/OGG.
- EQ de 10 bandas, filtros LP/HP/BP, limitador de pico, monitorización RMS y FFT/espectrograma.
- Mezclador acústico y fuentes naturales; laboratorio A/B con escala 0–10 y exportación CSV/JSON.
- Perfiles acústicos con CRUD, favoritos, importación/exportación y validación.
- Biblioteca con categorías, búsqueda, etiquetas y gestión de licencias.
- Descanso con ambientes suaves, temporizador y fade progresivo.
- Informes PDF, CSV, JSON y HTML.
- Persistencia SQLite con migraciones, copias de seguridad, restauración e integridad.
- Captura de micrófono opcional y visible, sin grabaciones por defecto.
- Safety Engine con límite de pico 0.95, RMS, emergencia, guardia de frecuencia, watchdog, guardia de dispositivo, recordatorio de exposición y protección de cierre.

### 3.3 Calidad y arquitectura

- Backend aprovechable y bien delimitado en varios paquetes.
- Documentación extensa: README, ARCHITECTURE, PLAN, CHANGELOG, MIGRACION, mejorasv2, SAFETY, FAQ, TEST_REPORT, manuales y diseño.
- Problemas serios en el snapshot: gráficos fabricados en web y QML, datos falsos en algunos paneles, `QWebChannel` dependiente del orden, canal mono, falta de pausa real, mezclador no conectado al motor, perfil MP3 que generaba ruido marrón en lugar de reproducir el archivo, tono siempre 440 Hz por falta de `freq`, FFT sin ventana Hann/normalización correcta y activos muertos.
- El ejecutable histórico pesaba aproximadamente 410 MB y había divergencia entre `requirements.txt` y `pyproject.toml`.

### 3.4 Reutilizar y evitar

- **Reutilizar:** modelo de dominio, validación de perfiles, motor de Safety, persistencia SQLite, plantillas de informe y requerimientos de profundidad.
- **Evitar:** copia de interfaces web con gráficos falsos, QML huérfano, monolito GUI y dependencias duplicadas.

---

## 4. Inventario de V2: `C:\ProyectosIA\V2K\V2K Skull Shield v2`

### 4.1 Stack y estado

- Tauri 2 + React 19 + TypeScript + Vite; backend Rust con CPAL/WASAPI y RustFFT.
- Paquete `acoustic-studio-spike` v0.1.0; sin commits Git en el snapshot, todo untracked.
- Documentación de requisitos, arquitectura, progreso, plan, interfaz y seguridad.
- El spike compila y tiene pruebas: según `docs/PROGRESS.md`, 6 pruebas Rust, 7 de Vitest, 5 de Playwright, Clippy y builds correctos; un probe de runtime confirma `frontend_ready=true` y `spectrum_bins=512`; MSI/NSIS se generaron.
- Pendientes: validación visual con capturas, captura nativa, rendimiento prolongado, selección de dispositivo y muchas capacidades reales.

### 4.2 Funcionalidades presentes o parciales

- Motor Rust con stream CPAL, estado tipado, snapshots, preview FFT/vector/espectrograma y probe de audio.
- Señal de prueba de 440 Hz con límite de 30 %; después se añadieron generadores blanco/rosa/marrón y tono, fades, EQ de tres bandas y duración opcional hasta 24 h.
- Transport persistente visible al cambiar de sección; volumen maestro limitado a 30 %.
- Mixer: master conectado al motor real; canales independientes y ruteo pendientes.
- Perfiles en `localStorage`: crear, duplicar, eliminar, importar/exportar.
- Biblioteca de catálogo con búsqueda y preescucha de la señal de prueba; no es una biblioteca de archivos importados completos.
- Laboratorio: notas A/B, comodidad/molestia y exportación CSV/JSON; no inventan mediciones acústicas.
- Sleep: temporizador y parada del motor; fades y transiciones dependen del motor.
- Informes: resumen local de registros, no generación de PDF/CSV/JSON completos.
- Ajustes: movimiento reducido, motor local y dispositivo detectado sin selector activo.
- Visualización: FFT real del motor, waterfall, campo acústico con WebGL2/Three.js y carga perezosa; capacidades WebGL2/WebGPU comprobadas.
- Navegación semántica, teclado, `aria-live`, focus visible y estados deshabilitados para pendientes.

### 4.3 Lecciones arquitectónicas

- Contrato de IPC tipado y comandos explícitos en lugar de llamadas arbitrarias.
- Generación y DSP fuera del callback; buffers acotados; estado publicado para la UI.
- Honestidad explícita sobre alcance: “Planificada·no implementada”, avisos de capacidades y distinción entre dBFS digital y dB SPL.
- Carga perezosa de ECharts GL/Three.js y detección de renderizador.
- Tests por capa y builds reproduciblees.

### 4.4 Reutilizar y evitar

- **Reutilizar:** contrato de comandos/estados, buffers acotados, carga perezosa, detección de capacidades, navegación accesible y lenguaje honesto de alcance.
- **Evitar:** reescribir el producto actual en Tauri, duplicar la capa visual y tratar el spike como producto final.

---

## 5. Inventario del proyecto actual: `C:\ProyectosIA\V2K\shield_v2k`

### 5.1 Stack y estructura

- Python + PySide6, Qt nativo, sin QtWebEngine, ECharts, Three.js, QML ni PyQtGraph.
- 11 secciones: Dashboard, Estudio acústico, Analizador acústico, Biblioteca, Biblioteca Videos, Laboratorio, Mezcla ambiental, Investigación, Fuentes, Simulador experimental y Seguridad auditiva.
- Dashboard por defecto; barra lateral de 180 px; transporte persistente con reproducir/pausar, parada emergencia, nivel, meter, selector de visualización e idioma.
- Motor: productor en hilo, cola acotada de 3 segmentos, callback solo para seguridad/tap, pausa real, reproducción en orden y mezclador conectado al camino real.
- Seguridad: límite de pico 0.95, guardia 20–20 kHz, salto de volumen 0.20, watchdog 5 s, recordatorio de exposición 900 s, límite de sesión 3600 s por defecto, protección de crash y emergencia.
- Configuración: EQ de 10 bandas (31–16 kHz), 44.1/48 kHz, buffer de 2 s, fade de 50 ms, límite de limitador 0.95.
- Persistencia: SQLite para preferencias, JSON para biblioteca y otros datos según módulo; perfiles con CRUD/import/export; biblioteca con categorías y licencias.
- Analizador: decodificadores, características, comparación de archivos, derivación de perfil y visualización en vivo desde el tap.
- Ambient: capas (lluvia, océano, viento, bosque), presets, historial, fade, temporizador, descanso y exportación WAV.
- Biblioteca de vídeos y fuentes científicas/documentos; simulador experimental visual con avisos.

### 5.2 Estado verificado

- El motor publica el tap de la salida final, después de volumen, limitador y seguridad.
- El mezclador se conecta al motor; el tono conserva su frecuencia; la pausa conserva la posición; el archivo se reproduce en orden.
- MP3 y WAV están soportados en el camino actual; exportación WAV y MP3 existen.
- Perfiles, biblioteca, laboratorio y ambient tienen lógica de negocio y pruebas.
- La suite actual da **354 passed, 2 failed, 356 collected** en 74.61 s.
- Los dos fallos son de idioma inglés en navegación:
  - `tests/test_gui_v3.py::test_language_and_theme_persist_between_sessions`: `assert 'Dashboard' == 'Home'`.
  - `tests/test_i18n.py::test_live_language_switch_covers_every_section_and_dialog`: el primer botón queda `Dashboard` en lugar de `Home`.
- Causa raíz probable: `src/ui/main_window.py:594` construye la ruta `<raíz>/Translations.xml`, pero el archivo existe en `docs/i18n/Translations.xml`. Al no encontrarse, se usa el fallback español de las secciones.
- La documentación menciona 316 pruebas y 78 % de cobertura; la suite actual tiene 356 pruebas. La cobertura no se re-ejecutó aquí.
- El ejecutable actual pesa aproximadamente 210.6 MB y eliminó la pila web; la documentación indica GL 3.3 con fallback QPainter y pruebas GL, pero la validación en un compositor real y la estabilidad de FPS quedan pendientes.
- Se detectó que `src/ui/pages/inicio.py` no existe en disco y solo hay `inicio.cpython-314.pyc`; conviene confirmar que no se referencia en runtime.

### 5.3 Brechas y riesgos funcionales

- **Descanso:** `SleepDialog` solo pide minutos y `start_sleep` arranca `SleepModeEngine`, que renderiza audio propio; no se ajusta el nivel/fade de la sesión de audio en curso. La página Ambient sí tiene fade y temporizador integrados. El “modo descanso” no es equivalente a un fade de la sesión activa.
- **Dispositivo:** `DevicesDialog` solo lista salidas/entradas; `main_window.py:451` pasa `device=None` a `engine.start`, aunque el motor acepta `device`. No hay selector ni reconexión segura ante desconexión.
- **Informes:** `main_window.export_report` solo exporta JSON/CSV; no hay PDF/HTML. V1 tenía más formatos.
- **Studio:** los controles de fade/duración explícitos no están confirmados; la ambient tiene fade/temporizador, pero no necesariamente en el flujo de generación.
- **Idioma:** fallo de navegación inglés descrito arriba; el resto de la traducción parece más completo, pero no está validado en todos los diálogos.
- **Documentación:** cifras de tests/cobertura y estado de GL/captura pueden estar desfasadas.
- **Riesgo de falsa completitud:** varias páginas son informativas o de simulación; deben etiquetarse como tales en la UI y en la documentación.

---

## 6. Matriz comparativa consolidada

| Funcionalidad | V1 | V2 | Proyecto actual | Oportunidad |
|---|---|---|---|---|
| Motor/reproducción | Real con defects documentados | CPAL real, señal de prueba y generadores parciales | Real con tap final, pausa, mezclador y MP3/WAV | Conservar motor actual; no migrar a Tauri |
| Pausa | Documentada como no real | Pausa por silencio/disponible | Pausa real que conserva posición | Mantener y añadir pruebas de transición |
| Generadores | Blanco, rosa, marrón, azul, gris, banda, ambientes | Blanco, rosa, marrón y tono | Amplio: ruido, tono, archivo, MP3 path | Unificar catálogo y metadatos |
| Archivos/MP3 | Perfil MP3 declarado con bug de ruido marrón | Catálogo limitado; no completo | Archivo + MP3 path + export WAV/MP3 | Verificar MP3 real y formatos |
| EQ | 10 bandas | 3 bandas | 10 bandas | Añadir respuesta medida y presets |
| Filtros | LP/HP/BP | EQ de 3 bandas | Filtros y EQ | Documentar orden y fase |
| Mezclador | Solo render offline/fallo de conexión | Master real, canales pendientes | Mezclador conectado al camino real | Reutilizar modelo actual; añadir ruteo |
| Análisis | FFT/espectrograma con bugs de ventana/normalización | Preview FFT/vector/espectrograma en Rust | Tap real, características, comparación y derivación | Añadir exportación y captura continua |
| Laboratorio | A/B 0–10, CSV/JSON | Notas A/B, CSV/JSON, sin mediciones | Sesiones A/B, estadísticas y export JSON/CSV | Unificar esquema y exportación |
| Perfiles | CRUD, favoritos, import/export, validación | localStorage, CRUD básico | CRUD/import/export y biblioteca | Pantalla de gestión completa |
| Biblioteca | Categorías, búsqueda, etiquetas, licencias | Catálogo y preescucha de prueba | Sonidos/perfiles, búsqueda, favoritos, análisis, licencias | Profundizar metadatos y licencias |
| Biblioteca de vídeos | No declarada como central | No | Sí, con descarga/gestión | Revisar licencias y caché |
| Mezcla ambiental | Ambientes/descanso | Mixer parcial | Capas, presets, historial, fade, temporizador, WAV | Convertir en flujo principal de descanso |
| Descanso | Temporizador y fade | Temporizador y parada | Diálogo de countdown + ambient con fade | Integración de primer clase |
| Informes | PDF/CSV/JSON/HTML | Resumen local sin generación | JSON/CSV | Añadir PDF/HTML o limitar UI |
| Persistencia | SQLite con migraciones/backup/restore | localStorage | SQLite preferencias + JSON módulos | Unificar y documentar |
| Micrófono | Opcional y visible | No | Motor adaptativo con consentimiento; alcance UI por verificar | Asegurar consentimiento y sandbox |
| Safety | Amplio documentado, con gaps en snapshot | Límite maestro 30 % | 0.95/20–20k/0.20/5 s/900 s/3600 s/emergencia | Mantener y endurecer 1 h configurable |
| Dispositivo | Selección | Detección sin selector | Solo lista, sin selección | Selector + reconexión |
| UI | Web, monolito y QML huérfano | React/Tauri prototipo | Qt nativo 11 secciones | Conservar Qt nativo |
| Visualización | ECharts/PyQtGraph/QML con datos falsos | WebGL2/ECharts GL/Three perezoso | OpenGL 3.3/QPainter fallback, sin web | Mantener realismo y fallback |
| Transporte | Variable | Persistente | Persistente | Unificar estados y accesibilidad |
| Idioma | Español/otros según docs | Inglés | Español/Inglés con fallo de navegación | Corregir rutas y tests |
| Tests | Documentados con gaps | 6 Rust/7 Vitest/5 Playwright según docs | 354/356 ahora | Añadir contratos y sonar |
| Empaquetado | Exe ~410 MB, deps divergentes | MSI/NSIS, visual pendiente | Exe ~210.6 MB, GL/captura pendiente | Reducir peso y validar instalación |
| Documentación | Extensa | Requisitos/progreso honesto | Docs/auditoría/progreso | Actualizar cifras y alcance |
| Investigación/seguridad | FAQ/material | Mínimo | Páginas con advertencias y fuentes | Mantener disclaimer y citas |

---

## 7. Brechas, riesgos y honestidad funcional

### 7.1 Brechas priorizadas

- **P0 — Integridad de la UI/idioma:** fallo de navegación inglés por ruta incorrecta de `Translations.xml`; 2 tests rojos. Es el primer bug porque afecta a todos los usuarios en inglés.
- **P0 — Descanso:** el diálogo no produce un fade de la sesión activa; `SleepModeEngine` es independiente. La ambient sí funciona, pero la experiencia de “descanso” queda fragmentada.
- **P0 — Dispositivo:** no se puede elegir salida; el motor acepta `device`, pero la UI pasa `None`. Esto limita usuarios con múltiples salidas y aumenta el riesgo de tocar la salida equivocada.
- **P1 — Informes:** JSON/CSV son válidos, pero si se comunica “informes” se espera PDF/HTML. Hay que alinear marketing, docs y capacidades.
- **P1 — Controles de sesión:** fade/duración explícitos en Studio no están confirmados; V2 los tiene como aprendizaje. Sin ellos, el usuario no controla inicio/fin suave.
- **P1 — Validación de GL/captura:** la documentación indica GL 3.3 y pruebas, pero la validación en compositor real y la captura visual de V2 quedan pendientes. No presentar el render como validado en hardware real.
- **P2 — Vídeos/simulador/investigación:** son añadidos relevantes, pero su profundidad, licencias y estabilidad no están equivalentes al motor de audio. Deben etiquetarse como secundarios.

### 7.2 Riesgos

- **Riesgo de copiar V2:** migrar a Rust/Tauri perdería la base Python actual y obligaría a rehacer mucho.
- **Riesgo de copiar V1:** arrastraría gráficos falsos, QML huérfano y dependencias duplicadas.
- **Riesgo de seguridad:** cambios de volumen/dispositivo/descanso deben pasar por Safety; nunca por una vía que evite el tap o el limitador.
- **Riesgo de desempeño:** FFT/espectrograma continuo, vídeo y paneles pesados pueden competir con el audio; requieren budget y carga perezosa.
- **Riesgo de licencias:** biblioteca de vídeos y audios pueden introducir derechos no deseados.
- **Riesgo de datos:** migración de JSON/SQLite y perfiles debe ser reversible y validada.
- **Riesgo de documentación:** cifras antiguas generan falsas expectativas; hay que actualizarlas con la ejecución real.

---

## 8. Oportunidades y propuestas priorizadas

| Prioridad | Propuesta | Por qué | Esfuerzo | Riesgo | Criterio de aceptación |
|---|---|---|---|---|---|
| P0 | Corregir ruta de traducciones inglés/español y tests | Arregla 2 fallos reales y la navegación EN | Bajo | Bajo | Suite verde y navegación EN “Home/Acoustic studio/…” |
| P0 | Integrar descanso con Ambient: fade de niveles, temporizador y parada | Una sola experiencia, no un countdown suelto | Medio | Medio | Iniciar/pausar/reanudar/finalizar con fade y registro |
| P0 | Selector de dispositivo de salida + pasarlo a `engine.start` + guardia de desconexión | El motor ya acepta `device`; la UI no lo usa | Medio | Medio | Elegir dispositivo, reproducir, cambiar y detener sin errores |
| P1 | Exportación de informes PDF/HTML o declarar límite JSON/CSV | Evita prometer capacidades ausentes | Medio | Bajo | Exportación real y test; UI/dco actualizada |
| P1 | Controles de fade/duración en Studio y API de sesión | V2 los tiene; mejora experiencia y seguridad | Medio | Medio | Fade/duración aplicados y tests de curva |
| P1 | Endurecer límite de sesión 1 h: configurable o explícito | V2 tiene 24 h; V1/actual 1 h; claridad necesaria | Bajo | Bajo | Configuración/documentación coherente |
| P2 | Pantalla de perfiles completa (CRUD, import/export, validación, aplicar) | La librería ya los usa; falta gestión explícita | Medio | Bajo | CRUD e import/export con validación |
| P2 | Analizador: exportación de comparación, captura continua acotada y zoom/cursor | Aprovecha el tap real y evita falsas impresiones | Medio | Medio | Exportación y captura acotada probadas |
| P2 | Biblioteca de vídeos: metadatos, licencias, caché y consentimiento | Añade valor, pero riesgo legal/operativo | Medio-alto | Medio | Licencias, descarga controlada y fallos gestionados |
| P2 | Investigación/Fuentes: citas, notas y transcripciones persistentes | Refuerza valor educativo sin claims médicos | Medio | Bajo | Datos persistentes y disclaimer |
| P3 | Adoptar aprendizajes de V2: comandos tipados, buffers acotados, carga perezosa, capacidad | Mejora arquitectura sin reescribir | Medio | Medio | Refactor mínimo y tests |
| P3 | Consolidar pruebas de contrato de motor/Safety y sondeo de rendimiento | Evita regresiones en audio y seguridad | Medio | Medio | Tests de pausa, emergencia, dispositivo y carga |

Ninguna propuesta implica copiar código de V1/V2. Se toman requisitos, patrones y lecciones de arquitectura.

---

## 9. Diseño de integración recomendado

### 9.1 Arquitectura objetivo

Conservar **Python + PySide6** como aplicación nativa. Mantener un solo proceso de motor con productor y callback separados. No reemplazar el stack por Tauri/Rust salvo que un profiling muestre una necesidad real de latencia/CPU que la solución Python no pueda cubrir.

Componentes:

- **AudioEngine:** una salida, productor acotado, callback solo para seguridad/tap, estado y sesión.
- **AcousticMixer:** fuentes/ganancias, conectado al camino real; futura ruteo multicanal.
- **SafetyEngine:** invariables de nivel, frecuencia, watchdog, emergencia y sesión.
- **AudioAnalyzer:** decodificación, características, comparación y derivación; opcionalmente captura acotada desde el tap.
- **Biblioteca/Perfiles:** datos con validación, licencias y CRUD.
- **Laboratorio:** sesiones A/B, notas, estadísticas y exportación.
- **Ambiente/Descanso:** capas, presets, fade, temporizador e historial; descanso como vista/flujo de esta capa.
- **Informes:** generación a partir de datos reales; formatos explícitos.
- **UI:** navegación persistente, transporte global, accesibilidad, idiomas y estados de carga/pendiente.

### 9.2 Flujo de audio y seguridad

1. La UI selecciona fuente/perfil/dispositivo y nivel.
2. Se construyen parámetros y se validan contra Safety.
3. El productor genera/archivo/mezcla y encola segmentos acotados.
4. El callback aplica Safety y publica el tap final; no hace FFT/E/S.
5. El tap alimenta analizador/visualización por copia acotada.
6. Sleep/ambient ajusta ganancias y master mediante la misma ruta; no se puede bypassar el limitador.
7. La parada emergente siempre es inmediata y visible.

### 9.3 Contratos de interfaz

- **Audio:** `start/stop/pause/resume/settings`, snapshot, device list/select, master level, fade/duration, error/emergency.
- **Analizador:** snapshot de espectro, waveform, espectrograma acotado, exportación y metadatos.
- **Datos:** perfiles, biblioteca, sesiones, laboratorio e informes con esquemas versionados.
- **UI:** navegación por secciones, transporte persistente, accesibilidad e idioma.

### 9.4 Migración

Usar un enfoque de “strangler”: conservar el motor actual, añadir seams y pruebas, migrar función por función. No reescribir las 11 secciones a la vez. Cada cambio debe poder revertirse y validarse con la suite actual.

### 9.5 Qué no hacer

- No copiar el QML huérfano ni los gráficos fabricados de V1.
- No reemplazar la UI Qt por React/Tauri sin necesidad.
- No presentar dBFS digital como dB SPL.
- No desactivar Safety para “probar” más rápido.
- No usar datos simulados en paneles que prometen mediciones reales.

---

## 10. Roadmap por fases

### Fase 0 — Congelar y verificar

- Ejecutar suite completo, documentar 354/356 y causas de los 2 fallos.
- Verificar GL/render en hardware real, dispositivos de audio y empaquetado.
- Revisar `inicio.py`/importaciones y actualizar documentación.
- **Salida:** baseline reproducible y lista de bloqueadores reales.

### Fase 1 — Quick wins y experiencia

1. Corregir ruta de traducciones y tests de navegación EN/ES.
2. Integrar descanso con Ambient (fade/temporizador/parada).
3. Añadir selector de dispositivo y pasarlo al motor; manejar desconexión.
4. Decidir y hacer exportación de informes PDF/HTML o limitar UI a JSON/CSV.
5. Añadir pruebas de contrato para pausa, emergencia y cambio de dispositivo.

**Salida:** suite verde, descanso integrado, dispositivo seleccionable, informes coherentes.

### Fase 2 — Profundidad funcional

1. Studio con fade/duración y API de sesión; aplicar al motor.
2. Analizador con exportación de comparación, captura acotada y zoom/cursor.
3. Pantalla de perfiles completa y validación.
4. Biblioteca de vídeos con licencias/consentimiento/caché.
5. Investigación/Fuentes con citas/notas/transcripciones.

**Salida:** funciones anunciadas funcionan y están probadas; la UI no promete lo que no existe.

### Fase 3 — Calidad, rendimiento y empaquetado

1. Perfilado CPU/RAM/latencia, sostenimiento y bajo load.
2. A11y, HiDPI, escalado y contraste; snapshot i18n.
3. Reducción de peso, build reproducible e instalación limpia.
4. Migración de datos y backups.
5. Documentación con cifras reales y limitaciones.

**Salida:** métricas documentadas, empaquetado validado y sin datos sesgados.

### Fase 4 — Release candidato y piloto

1. Pruebas manuales con hardware real y usuarios piloto.
2. Revisión de seguridad y licencias.
3. Ajustes de Safety y mensajes.
4. Plan de rollback y criterios de corte.
5. Decidir si algún módulo pasa a Rust/Tauri o se mantiene Python.

**Salida:** alpha/beta con alcance explícito, no “completo” sin evidencia.

---

## 11. Plan de validación

- **Unitarios/integración:** pytest + Qt offscreen; motor, mixer, Safety, analizador, perfiles, biblioteca, laboratorio, ambient, i18n.
- **Audio real:** dispositivos de salida/entrada, pausa/reanudar, cambio de dispositivo, fader, fade, MP3/WAV, archivos largos y formatos.
- **Seguridad:** emergencia, salto de volumen, guardia de frecuencia, watchdog, límite de sesión, parada durante fade.
- **Rendimiento:** CPU/RAM/latencia, FPS, sostenimiento, bajo carga y descenso tras parada.
- **UI:** navegación, teclado, focus, lectores de pantalla, idiomas, temas, animaciones reducidas.
- **Empaquetado:** instalación limpia, ejecutable, actualización/rollback, tamaño y dependencias.
- **Datos:** migración, backup/restore, corruptos y permisos.

**Criterios de salida:** suite verde, pruebas manuales documentadas, métricas objetivo, cero fallos P0/P1 abiertos y documentación actualizada. No se debe afirmar “listo” solo con tests unitarios.

---

## 12. Riesgos, costes y dependencias

| Riesgo | Impacto | Probabilidad | Mitigación |
|---|---|---|---|
| Reescritura en Tauri/Rust | Alto/medio | Media | Conservar Python; evaluar solo con profiling |
| Arrastrar código V1 con bugs | Medio/alto | Media | Revisar y testear antes de reutilizar |
| Falta de dispositivo/selector | Medio | Alta | Implementar selector y guardia |
| Descanso no integrado | Medio | Alta | Unificar flujo con Ambient |
| Fallo i18n | Medio | Alta | Corregir ruta y tests |
| Rendimiento de FFT/vídeo | Medio | Media | Budget, carga perezosa, cobertura |
| Licencias/vídeos | Alto | Media | Revisión legal y descarga consentida |
| Datos corruptos/migración | Alto | Baja/media | Backup, validación y rollback |
| Documentación obsoleta | Medio | Alta | Actualizar con ejecución real |

**Dependencias actuales:** Python/PySide6, NumPy, SciPy/librosa/soundfile/pydub según formato, sounddevice, ffmpeg/opencv según ruta, y herramientas de empaquetado. No añadir dependencias sin justificación; V2 usa Rust/CPAL/RustFFT, pero no es obligatorio para este producto.

---

## 13. Recomendaciones y límites de esta revisión

1. **Recomendación principal:** evolucionar el proyecto actual, no reemplazarlo. Usar V1 para dominio/persistencia/informes y V2 para arquitectura/IPC/honestidad de alcance.
2. **Orden de trabajo:** corregir P0 (idioma, descanso, dispositivo) antes de ampliar funcionalidad. Un base estable vale más que páginas nuevas sobre una base rota.
3. **Criterio de aceptación:** toda función debe tener camino real, test y documentación. Si no se puede demostrar, etiquetarla como “planificada”.
4. **Seguridad:** cualquier cambio de volumen, dispositivo o descanso debe pasar por Safety y no puede silenciar la emergencia.
5. **Documentación:** actualizar tests/cobertura, GL, captura y estado de cada página. La documentación actual está desfasada en algunos puntos.
6. **Límite:** este informe no sustituye una prueba con hardware real, una auditoría de seguridad, una revisión legal de vídeos ni una medición de rendimiento prolongado.
7. **Aprobación:** no se debe implementar hasta que el usuario revise y apruebe este plan y las prioridades.

---

## 14. Anexos: evidencia, comandos y siguientes pasos

### 14.1 Evidencia clave

- `C:\ProyectosIA\V2K\shield_v2k\docs\audit\AUDIT_V3.md`: diagnóstico de V1, gráficos falsos, QML huérfano y decisiones de V3.
- `C:\ProyectosIA\V2K\shield_v2k\docs\progress\PROGRESS.md`: iteraciones V3, GL, capture y validación.
- `C:\ProyectosIA\V2K\shield_v2k\src\ui\main_window.py`: 11 secciones, transporte, `start_sleep`, `export_report`, ruta de traducciones y `device=None`.
- `C:\ProyectosIA\V2K\shield_v2k\src\audio\engine.py`: productor/tap/pausa/mezclador y parámetro `device`.
- `C:\ProyectosIA\V2K\shield_v2k\src\ui\dialogs\dialogs.py`: `DevicesDialog` solo lista; `SleepDialog` pide minutos.
- `C:\ProyectosIA\V2K\shield_v2k\src\ui\pages\ambient.py`: sesión con fade/temporizador y parada.
- `C:\ProyectosIA\V2K\shield_v2k\docs\i18n\Translations.xml`: claves `home`, `estudio`, etc. en ES/EN.
- `C:\ProyectosIA\V2K\V2K Skull Shield v1\docs\...` y `AUDIT_V3`: estado y defectos V1.
- `C:\ProyectosIA\V2K\V2K Skull Shield v2\docs\PROGRESS.md`: avances y pendientes de V2.
- `C:\ProyectosIA\V2K\V2K Skull Shield v2\src-tauri\src\lib.rs`: motor Rust, CPAL/RustFFT, previews y comandos.

### 14.2 Comando de validación ejecutado

```powershell
python -m pytest -q
```

Salida resumen: **354 passed, 2 failed, 356 collected** en 74.61 s. Fallos de idioma en inglés:

- `tests/test_gui_v3.py::test_language_and_theme_persist_between_sessions`
- `tests/test_i18n.py::test_live_language_switch_covers_every_section_and_dialog`

### 14.3 Preguntas abiertas

- ¿El usuario quiere mantener Qt/Python o evalúa un piloto en Tauri/Rust?
- ¿Se acepta limitar informes a JSON/CSV o es obligatorio PDF/HTML?
- ¿Qué dispositivos/salidas deben soportarse y qué política de cambio de dispositivo?
- ¿La biblioteca de vídeos debe descargar automáticamente o solo importar archivos locales?
- ¿Qué nivel de cobertura/rendimiento se exige antes de beta?

### 14.4 Siguientes pasos sugeridos

1. Corregir ruta de traducciones y verificar suite verde.
2. Integrar descanso con Ambient y añadir pruebas de fade/parada.
3. Añadir selector de dispositivo y pasarlo al motor.
4. Decidir formato de informes y hacerlo real.
5. Añadir controles de fade/duración en Studio.
6. Actualizar documentación y ejecutar validación con hardware real.

---

**Fin del informe.** No se han realizado cambios de código ni implementaciones.
