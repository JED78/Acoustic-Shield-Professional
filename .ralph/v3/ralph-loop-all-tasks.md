# Ralph Loop — Acoustic Shield V3: todas las tareas

Bucle para ejecutar la lista completa de mejora. Una iteración = una tarea o grupo
mínimo validado. No se marca `[x]` sin evidencia en `PROGRESS.md`. No commitear sin
pedirlo. No implementar detección/bloqueo/intercepción de V2K/RNM, identificación de
atacantes ni «frecuencias antídoto» no verificadas.

## Comandos

```powershell
python -m ruff format src tests main.py
python -m ruff check src tests main.py
python -m pytest -q -p no:cacheprovider -m "not hardware and not opengl"
```

O usar el runner:

```powershell
.\ralph-run.ps1
```

## Tareas

### Audio y experiencia
- [x] Capas ambientales combinables: lluvia, océano, viento, bosque con niveles independientes.
- [x] Crossfade sin cortes entre capas y entre presets.
- [x] Modo «siempre bajo» para auriculares/móvil, con límite de 0.35 aplicado.
- [x] Presets: sueño, foco, concentración, ronquera/estrés, volumen por defecto bajo.
- [x] Timer con fin y descansos: avisos y reducción progresiva de volumen al final.
- [x] Fade suave al iniciar, pausar, reanudar, parar y cerrar.
- [x] Límite conservador con aviso y mapeo logarítmico.
- [x] Indicador de nivel/comodidad y alerta de volumen alto.
- [x] Historial local (duración, capas, comodidad) y exportación WAV/CSV/MP3 opcional.
- [x] Preferencias: idioma, tema/claro-oscuro, alto contraste, tamaño de fuente, accesibilidad y reducción de movimiento.
- [x] Biblioteca de sonidos con licencias claras y añadir archivos propios.
- [x] Modo offline/fallback si un archivo no se carga.
- [x] Guía de seguridad auditiva visible y de primer uso.
- [x] Análisis espectral/duración para el usuario, sin detectar señales externas.
- [x] Notificaciones discretas y opción de desactivarlas.
- [x] Tests automáticos de volumen, fades, timers y manejo de errores.

### Investigación, laboratorio y seguridad
- [x] Investigación V2K/RNM/Frey: documentación y lecturas, separando fenómeno documentado y afirmación no verificada.
- [x] Laboratorio de análisis de audio: espectro, FFT, nivel, enmascaramiento y efectos de audio propio, sin detección externa.
- [x] Simulador experimental de modulación con visualización, etiquetado como simulación.
- [x] Seguridad auditiva: límites, descansos, advertencias y registro de sesión funcionales.
- [x] Biblioteca y transcripción de fuentes: guardar enlaces/citas y notas.

## Criterios de aceptación

- Cada funcionalidad usable desde la UI o documentada con pasos.
- Sin promesas de detección/bloqueo/intercepción.
- Tests de volumen, fades, timers y errores pasan.
- `ruff format --check`, `ruff check` y `pytest` sin errores.
- La app arranca en offscreen y renderiza las 11 páginas.

## Reglas del bucle

- Una tarea por iteración; no mezclar refactorizaciones ajenas.
- Si falla una prueba, corregir causa raíz; no borrar pruebas para ocultar fallos.
- Actualizar `PROGRESS.md` con archivos, tests y resultados.
- No commitear ni publicar sin petición explícita.
