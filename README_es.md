# Acoustic Shield Professional V3 (alpha)

![](C:\\ProyectosIA\\shield_v2k\\capturas\\presentacion.png)

Versión alpha — el desarrollo no está completo; las funciones pueden cambiar o contener errores.

Rediseño integral desde cero sobre el backend verificado de V2. **La interfaz,
el diseño y los gráficos son 100 % nuevos**: PySide6 Widgets + un único motor
OpenGL nativo (con fallback QPainter), sin WebEngine, sin QML, sin PyQtGraph.

## Principio central

Todo gráfico se alimenta de la **salida digital final** (tras generador/archivo
→ mezclador → EQ/filtros → volumen → limitador → SafetyEngine → dispositivo),
publicada por el tap del motor. Nada de datos aleatorios, fijos o simulados en
la interfaz: silencio = suelo de ruido, pausa = reposo.

## Secciones

![](C:\\ProyectosIA\\shield_v2k\\capturas\\dashboard.png)

1. **Inicio** — estado real del motor, fuente, perfil, sesión y accesos rápidos.
2. **Estudio acústico** — visualizador inmersivo en vivo (espectro FFT con
   perspectiva, forma de onda y pico dominante) sobre los generadores; mezclador
   multicanal real, EQ interactivo y filtros, importar/exportar.
3. **Analizador acústico** — una visualización activa: FFT, osciloscopio,
   espectrograma 2D, waterfall 3D o medidores. Fuente siempre etiquetada.
4. **Biblioteca** — sonidos, perfiles y favoritos, sin gráficos permanentes.
5. **Laboratorio** — sesiones A/B, estadísticas reales e informes.
6. **Biblioteca de Videos** — descarga/reproducción de YouTube local con `yt-dlp`,
   conversión opcional WebM/MKV→MP4, pausa/parada y errores visibles.
7. **Mezcla ambiental** — capas (lluvia/oceano/viento/forestal), presets, temporizador,
   historial local y exportación WAV.
8. **Investigación** — documentación descriptiva, límites explícitos y notas de seguridad.
9. **Fuentes** — lista buscable de documentos locales.
10. **Simulador experimental** — simulación conceptual solo; no emite audio.
11. **Seguridad auditiva** — pautas prácticas y advertencias.

La barra inferior es persistente: reproducir/pausar/detener, volumen, fuente,
duración de sesión, medidor compacto, temporizador de descanso, modo de
visualización y **parada de emergencia siempre visible**.

## Uso (Windows/PowerShell)

```powershell
.\install.ps1    # dependencias (pyproject.toml es la única fuente)
.\start.ps1      # arranca la app
.\test.ps1       # ruff + pytest (sin hardware)
.\build.ps1      # PyInstaller → dist\AcousticShield\AcousticShield.exe
```

Opciones: `--fake-audio` (backend simulado, sin altavoces) y
`--force-fallback` (QPainter en vez de OpenGL), útiles en PCs sin GPU.

## Limitaciones conocidas (alpha, DEC-07)

- Sin validación audiológica: herramienta experimental de generación,
  análisis y enmascaramiento. Sin afirmaciones médicas.
- La salida digital (dBFS) **no** es el sonido medido en el ambiente (dB SPL).
- Validación en hardware/OpenGL físico pendiente: en esta máquina el contexto
  OpenGL no se pudo crear en modo offscreen; el fallback QPainter está
  verificado por tests y capturas. En escritorio real se usa OpenGL 3.3 Core.
- Latencia de visualización medida: ~3,6 ms análisis por frame (bench propio);
  la latencia del dispositivo depende del hardware y no se compensa.
- Tamaño del empaquetado onedir: ~559 MB (PySide6 6.12 + scipy/librosa);
  sin ningún componente web/Chromium (verificado en `dist/`).
- Python 3.14 funciona en esta máquina con el fallback NumPy del decodificador;
  el objetivo declarado sigue siendo 3.11–3.13.

## Biblioteca de Videos

Nueva sección para descargar videos de YouTube (yt-dlp) y reproducirlos localmente (QMediaPlayer).

## Documentación

`docs/progress/PROGRESS.md` · `docs/audit/AUDIT_V3.md` · `docs/graphics/GRAPHICS_AUDIT.md` · `docs/architecture/ARCHITECTURE.md` · `docs/design/DESIGN_SYSTEM.md`

