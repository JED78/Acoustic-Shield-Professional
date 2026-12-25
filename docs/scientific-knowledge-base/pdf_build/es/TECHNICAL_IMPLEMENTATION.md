# Implementación técnica — Arquitectura y recomendaciones

Estado: orientación de ingeniería. Sin funciones de detección, bloqueo o interceptación neural relacionadas con V2K.

## 1. Alcance del producto

- Generadores de ruido: blanco, rosa y marrón.
- Biblioteca de sonidos ambientales y naturales.
- Reproductor de audio (archivos y flujos de audio).
- Control de volumen, temporizador de reproducción, fundido de entrada y salida, pausa y detención.
- Avisos de seguridad auditiva, historial de sesiones, comentarios de confort y preferencias.
- Analítica básica (respetuosa con la privacidad; con consentimiento cuando sea necesario).

Excluidos explícitamente: detección de V2K, supuesta identificación de atacantes, bloqueo electromagnético, interceptación neural, «frecuencias contra» no verificadas y audio peligroso de alta intensidad.

## 2. Arquitectura

- Interfaz: aplicación web (HTML/JS o un framework) con una interfaz clara y accesible.
- Audio: Web Audio API para generar ruido y reproducirlo, o audio nativo para archivos.
  - Usar OfflineAudioContext, convolución y nodos de filtro para generar ruido.
  - Usar GainNode para volumen y fundidos; un planificador para los temporizadores.
- Backend (si es necesario): biblioteca de sonidos, almacenamiento de sesiones, analítica y preferencias.
- Datos: guardar primero en local las preferencias y sesiones; minimizar los datos personales; cifrar en reposo si los datos salen del dispositivo.

## 3. Detalles de generación de audio

- Generar ruido blanco, rosa y marrón con una forma espectral adecuada:
  - Blanco: espectro uniforme.
  - Rosa: 1/f (por ejemplo, basado en filtros o Voss-McCartney).
  - Marrón: 1/f² (integrar ruido blanco o filtro paso bajo).
- Normalizar y aplicar una ganancia segura; protección frente al recorte.
- Ofrecer bucles continuos para fondos ambientales (fundido cruzado del búfer).
- Permitir varias capas con niveles y mezcla independientes.

## 4. Reproducción y controles

- Reproducir, pausar y detener; desplazarse por el archivo cuando sea compatible.
- Fundido de entrada y salida suave (por ejemplo, 0,5–2 s) para evitar chasquidos.
- Temporizador con parada opcional al finalizar.
- Volumen con escala logarítmica y un máximo seguro.
- Gestionar formatos no compatibles con mensajes claros.

## 5. Integración de la seguridad auditiva

- Empezar con volumen bajo; mostrar un aviso de seguridad en el primer uso.
- Aplicar un máximo conservador; avisar antes de superarlo.
- Ofrecer recordatorios de descanso y resúmenes de sesión.
- Incluir enlaces a orientación oficial (OMS/NIDCD/NHS).
- No usar nunca tonos de alta intensidad como opción predeterminada.

## 6. Historial de sesiones y comentarios

- Guardar inicio y fin, duración, capas, nivel medio y máximo (si es medible) y valoración de confort.
- Mantener el historial en local por defecto; exportarlo solo cuando la persona usuaria lo solicite.
- Comentarios de confort: valoración sencilla y notas opcionales; usarlos para ajustar los valores predeterminados.
- Analítica: eventos agregados, sin contenido sensible; con consentimiento cuando sea necesario.

## 7. Rendimiento y fiabilidad

- Evitar bucles activos; usar la planificación y los temporizadores de Web Audio.
- Gestionar la memoria de búferes y bucles largos; liberar recursos al detener.
- Gestionar la visibilidad de la pestaña y la suspensión o reanudación del contexto de audio.
- Probar en móvil y navegador las políticas de reproducción automática (requieren un gesto del usuario).

## 8. Accesibilidad

- Controles de teclado, etiquetas y descripciones de los sonidos.
- Respetar la reducción de movimiento; alto contraste; texto escalable.
- Estados de error y carga claros.

## 9. Pruebas

- Niveles de salida de audio (sin recorte ni sobrecarga).
- Fundidos, pausa y detención, temporizador y bucles.
- Gestión de archivos no compatibles.
- Valores predeterminados y avisos de seguridad.
- Comportamiento de privacidad y analítica.

## 10. Mapa de documentación

- `README.md` — índice.
- `V2K_RESEARCH.md`, `RNM_RESEARCH.md`, `FREY_EFFECT.md` — límites del alcance.
- `AUDIO_TECHNOLOGY.md` — comportamiento del audio.
- `TINNITUS_AND_SOUND_THERAPY.md` — avisos sobre confort y tinnitus.
- `HEARING_SAFETY.md` — normas de seguridad.
- `REFERENCES.md` — fuentes.
