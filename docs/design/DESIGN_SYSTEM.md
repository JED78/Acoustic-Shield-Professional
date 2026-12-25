# Sistema de diseño V3 (DEC-05, §9)

Tema único en `src/ui/themes/theme.py` (QSS nuevo; nada portado de V2).

## Tokens literales

| Token | Valor | Uso |
|---|---|---|
| Fondo | `#080B12` | ventana, lienzos de gráficos |
| Superficie | `#101722` | barras, diálogos, listas |
| Panel | `#151D2B` | tarjetas, inputs, sliders |
| Cian | `#00D9FF` | acento/foco, curva EQ, osciloscopio |
| Azul | `#38BDF8` | botones primarios, nodos EQ |
| Violeta | `#8B5CF6` | pico FFT, degradado waterfall |
| Texto | `#E2E8F0` | principal |
| Texto dim | `#94A3B8` | secundario, ejes |
| Error | `#F87171` | emergencia, clipping |
| Borde | `#1E2A3D` | separadores |

Degradado de datos (GL y fallback, misma función): `#0B2239 → #0369A1 → #00D9FF
→ #38BDF8 → #8B5CF6` por intensidad normalizada sobre [−120, 0] dBFS.

## Reglas

- Tipografía Inter si está instalada; fallback Segoe UI. Mínimo 11 px útiles.
- Sin headers gigantes, sin tarjetas decorativas, sin emojis de navegación.
- Microinteracciones solo de estado (hover/foco), 120–200 ms; ninguna anima
  una «medición». Opción «Reducir animaciones» en Ajustes.
- Layout mínimo 1280×720; la ventana de capturas es 1280×800 (DPR offscreen ×1.5625 → 2000×800).
- Accesibilidad: `setAccessibleName` en controles clave y foco visible (borde cian 2 px).
