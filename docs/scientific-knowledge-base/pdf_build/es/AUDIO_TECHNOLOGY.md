# Tecnología de audio — Generación de sonido, formatos, enmascaramiento y enriquecimiento

Estado: referencia técnica y de ingeniería.

## 1. Tipos de ruido

- **Ruido blanco**: la misma energía por frecuencia (espectro plano); más brillante y, para algunos oyentes, más fatigante.
- **Ruido rosa**: la energía disminuye con la frecuencia (aproximadamente 1/f); a menudo se percibe como más natural y equilibrado.
- **Ruido marrón**: la energía disminuye con más fuerza (aproximadamente 1/f²); más grave y retumbante.
- **Variantes de rosa y marrón**: generación basada en filtros; los detalles de implementación importan (tipo de filtro, frecuencia de corte, normalización).

Notas de implementación:

- Generar en el dominio del tiempo mediante filtrado o métodos de frecuencia inversa.
- Usar float32, una frecuencia de muestreo coherente y evitar el recorte (clipping).
- Normalizar o aplicar una ganancia segura; ofrecer fundido de entrada y salida.
- Generadores distintos necesitan filtros distintos; documentar el método.

## 2. Sonidos naturales y ambientales

- Lluvia, océano, viento, bosque y cascadas; normalmente grabaciones o sonido sintetizado.
- Licencias: asegurar los derechos de cualquier grabación incluida.
- La reproducción en bucle y los fundidos cruzados continuos reducen los artefactos de repetición.
- Ofrecer controles de mezcla y nivel para varias capas.

## 3. Formatos de audio y reproducción

- Con pérdida (MP3, AAC, Opus) por tamaño; sin pérdida (WAV, FLAC) por calidad.
- La compatibilidad del navegador varía; ofrecer alternativas o transcodificación.
- Gestionar metadatos, errores y formatos no compatibles.
- Usar la Web Audio API o un elemento de audio; gestionar reproducir, pausar, detener y el tiempo.

## 4. Enmascaramiento acústico

El enmascaramiento reduce la prominencia de un sonido objetivo presentando otro sonido competidor. Depende de:

- El solapamiento de frecuencias y la forma espectral.
- El nivel respecto al objetivo.
- Las características temporales y la duración.

El enmascaramiento puede hacer que los sonidos de fondo se noten menos. **No** es un apantallamiento electromagnético ni bloquea señales de RF o electromagnéticas.

## 5. Enriquecimiento sonoro

- Añadir sonido neutro o agradable para reducir el silencio o la distracción.
- Puede mejorar el confort percibido en algunas personas; la preferencia individual varía.
- No es un tratamiento para ninguna afección médica.

## 6. Controles de confort y usuario

- Control de volumen con valor predeterminado seguro y máximo.
- Fundido de entrada y salida suave para evitar sobresaltos y chasquidos.
- Temporizador de reproducción y pausa o detención.
- Historial de sesiones y analítica básica (respetuosa con la privacidad y con consentimiento cuando sea necesario).
- Comentarios de confort (por ejemplo, valoración del volumen) para ajustar los valores predeterminados.

## 7. Declaración clara para la interfaz y la documentación

Estas técnicas pueden ayudar con el confort auditivo o la distracción. **No** son métodos demostrados para bloquear señales electromagnéticas ni presuntas transmisiones V2K.
