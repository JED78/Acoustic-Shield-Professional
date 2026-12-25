"""Renderer fallback QPainter (F4.4): misma API que los renderers OpenGL.

FFT, osciloscopio, espectrograma, waterfall (proyección 2.5D), EQ interactivo
y medidores. Si no hay contexto GL válido, estos widgets pintan los mismos
datos reales del tap sin cambiar ni una muestra del audio.
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QFrame

from ..audio import processors
from ..ui.i18n import tr_text
from . import theme_colors as tc
from .analysis_worker import SpectrumSnapshot

EQ_FREQS = [31.0, 62.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0]


def _fmt_freq(hz: float) -> str:
    if hz >= 1000:
        return f"{hz / 1000:.1f} kHz"
    return f"{hz:.0f} Hz"


class _BaseChart(QFrame):
    def __init__(self, title: str = "", parent=None) -> None:
        super().__init__(parent)
        self.title = title
        self.snapshot: SpectrumSnapshot | None = None
        self.history = np.zeros((0, 0), dtype=np.float32)
        self.setStyleSheet(f"background:{tc.BACKGROUND}; border:1px solid {tc.SURFACE};")
        self.setMinimumSize(320, 200)

    def update_data(
        self, snapshot: SpectrumSnapshot | None, history: np.ndarray | None = None
    ) -> None:
        if snapshot is not None:
            self.snapshot = snapshot
        if history is not None:
            self.history = history
        if self.isVisible():
            self.update()

    def _plot_rect(self, p: QPainter, w: float, h: float):
        top = 26 if self.title else 8
        return (10.0, float(top), w - 20.0, h - top - 22.0)

    def _draw_axes(self, p: QPainter, x: float, y: float, w: float, h: float) -> None:
        p.setPen(QPen(QColor(tc.SURFACE), 1))
        p.setBrush(QColor(tc.SURFACE))
        p.setFont(self.font())
        for i in range(5):
            yy = y + h * i / 4
            p.drawLine(QPointF(x, yy), QPointF(x + w, yy))
        p.setPen(QColor(tc.TEXT_DIM))
        if self.title:
            p.drawText(
                int(x),
                int(y - 8),
                tr_text(getattr(self, "_i18n_lang", "es"), self.title),
            )

    def _empty_text(self, p: QPainter, x: float, y: float, w: float, h: float) -> None:
        p.setPen(QColor(tc.TEXT_DIM))
        p.drawText(
            int(x),
            int(y + h / 2),
            int(w),
            20,
            int(Qt.AlignmentFlag.AlignCenter),
            tr_text(
                getattr(self, "_i18n_lang", "es"),
                "Sin señal — reproduce audio para analizar la salida final",
            ),
        )


class SpectrumWidget(_BaseChart):
    """FFT logarítmica dBFS con cursor de medición (F5.1)."""

    def __init__(self, parent=None) -> None:
        super().__init__("Espectro FFT · dBFS (salida digital final)", parent)
        self._cursor_bin: int | None = None

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        snap = self.snapshot
        if snap is None or len(snap.dbfs) == 0:
            return
        r = self.rect()
        x, y, w, h = self._plot_rect(self, r.width(), r.height())
        rel = (event.position().x() - x) / max(w, 1.0)
        if 0.0 <= rel <= 1.0:
            self._cursor_bin = min(len(snap.dbfs) - 1, int(rel * len(snap.dbfs)))
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        snap = self.snapshot
        if snap is None or len(snap.dbfs) == 0:
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        n = len(snap.dbfs)
        bw = w / n
        for i, db in enumerate(snap.dbfs):
            u = tc.db_to_unit(float(db))
            bh = u * h
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tc.intensity_color(u))
            p.drawRect(x + i * bw, y + h - bh, max(1.0, bw - 0.5), bh)
        # Pico dominante
        peak_x = x + (snap.peak_freq_hz and 0)
        if snap.peak_freq_hz > 0 and n:
            # posición logarítmica del pico entre fmin/fmax del snapshot
            fmin = float(snap.freqs_hz[0]) if len(snap.freqs_hz) else 20.0
            fmax = float(snap.freqs_hz[-1]) if len(snap.freqs_hz) else 20000.0
            if fmin > 0 and fmax > fmin:
                frac = (np.log(snap.peak_freq_hz) - np.log(fmin)) / (np.log(fmax) - np.log(fmin))
                peak_x = x + float(np.clip(frac, 0.0, 1.0)) * w
            p.setPen(QColor(tc.VIOLET))
            p.setBrush(QColor(tc.VIOLET))
            p.drawEllipse(QPointF(peak_x, y + h - tc.db_to_unit(snap.peak_dbfs) * h), 4, 4)
            p.setPen(QColor(tc.TEXT))
            p.drawText(
                int(peak_x) + 8,
                int(y + 16),
                tr_text(
                    getattr(self, "_i18n_lang", "es"),
                    f"Pico {_fmt_freq(snap.peak_freq_hz)} · {snap.peak_dbfs:.1f} dBFS",
                ),
            )
        if self._cursor_bin is not None and 0 <= self._cursor_bin < n:
            cx = x + (self._cursor_bin + 0.5) * bw
            p.setPen(QPen(QColor(tc.CYAN), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(cx, y), QPointF(cx, y + h))
            if snap.freqs_hz is not None and len(snap.freqs_hz) > self._cursor_bin:
                p.setPen(QColor(tc.TEXT))
                p.drawText(
                    int(cx) + 6,
                    int(y + h - 6),
                    f"{_fmt_freq(float(snap.freqs_hz[self._cursor_bin]))} · "
                    f"{float(snap.dbfs[self._cursor_bin]):.1f} dBFS",
                )
        p.setPen(QColor(tc.TEXT_DIM))
        p.drawText(int(x), int(y + h + 16), "20 Hz")
        p.drawText(int(x + w - 60), int(y + h + 16), "20 kHz")
        p.drawText(int(x), int(y + 12), "0 dBFS")
        p.drawText(int(x), int(y + h), "-120 dBFS")
        p.end()


class WaveformWidget(_BaseChart):
    """Osciloscopio PCM real del frame (F5.2)."""

    def __init__(self, parent=None) -> None:
        super().__init__("Osciloscopio · PCM salida final", parent)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        snap = self.snapshot
        if snap is None or snap.waveform.size == 0:
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        mid = y + h / 2
        p.setPen(QPen(QColor(tc.TEXT_DIM), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x, mid), QPointF(x + w, mid))
        wave = np.asarray(snap.waveform, dtype=np.float32)
        n = len(wave)
        step = max(1, n // max(1, int(w)))
        pts = QPolygonF()
        for i in range(0, n, step):
            px = x + (i / max(n - 1, 1)) * w
            val = float(np.clip(wave[i], -1.0, 1.0))
            pts.append(QPointF(px, mid - val * (h / 2)))
        color = QColor(tc.ERROR) if snap.clipping else QColor(tc.CYAN)
        p.setPen(QPen(color, 1.5))
        p.drawPolyline(pts)
        p.setPen(QColor(tc.TEXT))
        label = tr_text(
            getattr(self, "_i18n_lang", "es"),
            f"RMS {snap.rms_dbfs:.1f} dBFS · Pico {snap.peak_linear:.2f}",
        )
        if snap.clipping:
            label += " · " + tr_text(getattr(self, "_i18n_lang", "es"), "CLIPPING")
        p.drawText(int(x), int(y + 16), label)
        p.end()


class SpectrogramWidget(_BaseChart):
    """Espectrograma 2D desde la historia FFT (F5.3)."""

    def __init__(self, parent=None) -> None:
        super().__init__("Espectrograma 2D · tiempo × frecuencia", parent)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        hist = self.history
        if hist is None or hist.size == 0:
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        rows, cols = hist.shape
        cw, ch = w / cols, h / rows
        for ri in range(rows):
            for ci in range(cols):
                u = tc.db_to_unit(float(hist[ri, ci]))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(tc.intensity_color(u))
                p.drawRect(x + ci * cw, y + ri * ch, cw + 0.5, ch + 0.5)
        p.setPen(QColor(tc.TEXT_DIM))
        p.drawText(int(x), int(y + h + 16), "20 Hz")
        p.drawText(int(x + w - 60), int(y + h + 16), "20 kHz")
        p.end()


class WaterfallWidget(_BaseChart):
    """Waterfall 3D (proyección 2.5D en fallback; malla real en OpenGL, F5.4)."""

    def __init__(self, parent=None) -> None:
        super().__init__("Waterfall 3D · altura = energía espectral", parent)
        self.yaw = -0.6
        self.pitch = 0.9

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        hist = self.history
        if hist is None or hist.size == 0:
            self._draw_axes(p, x, y, w, h)
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        rows = min(len(hist), 48)
        data = hist[-rows:]
        cols = data.shape[1]
        # Proyección isométrica simple: x'=frecuencia, profundidad=tiempo(t), altura=energía.
        ox, oy = x + 40, y + h - 30
        sx = (w - 90) / max(cols - 1, 1)
        szx, szy = -w * 0.18 / max(rows - 1, 1), -h * 0.28 / max(rows - 1, 1)
        smax = h * 0.45
        for ri in range(rows):
            base_x = ox + ri * szx
            base_y = oy + ri * szy
            pts = QPolygonF()
            for ci in range(cols):
                u = tc.db_to_unit(float(data[ri, ci]))
                pts.append(QPointF(base_x + ci * sx, base_y - u * smax))
            p.setPen(QPen(tc.intensity_color(0.6), 1))
            p.drawPolyline(pts)
        p.setPen(QColor(tc.TEXT_DIM))
        p.drawText(
            int(ox),
            int(oy + 18),
            tr_text(getattr(self, "_i18n_lang", "es"), "frecuencia →"),
        )
        p.drawText(
            int(ox - 30),
            int(oy - rows * szy) if rows else int(oy),
            tr_text(getattr(self, "_i18n_lang", "es"), "tiempo"),
        )
        p.end()


class EqWidget(_BaseChart):
    """EQ interactivo real: nodos arrastrables → señal `eq_changed` (F5.5)."""

    eq_changed = Signal(list)

    def __init__(self, bands: list[tuple[float, float]] | None = None, parent=None) -> None:
        super().__init__("EQ interactivo · respuesta real del DSP", parent)
        self.bands: list[tuple[float, float]] = list(bands or [(f, 0.0) for f in EQ_FREQS])
        self._drag_idx: int | None = None
        self.setMinimumSize(420, 220)

    def set_bands(self, bands: list[tuple[float, float]]) -> None:
        self.bands = [(float(f), float(g)) for f, g in bands]
        self.update()

    def _node_pos(self, x: float, y: float, w: float, h: float, idx: int) -> QPointF:
        freq = self.bands[idx][0]
        gain = self.bands[idx][1]
        frac = (np.log(freq) - np.log(20.0)) / (np.log(20000.0) - np.log(20.0))
        px = x + float(np.clip(frac, 0.0, 1.0)) * w
        py = y + h / 2 - (gain / 24.0) * (h / 2)
        return QPointF(px, py)

    def _nearest(self, pos: QPointF, x: float, y: float, w: float, h: float) -> int | None:
        best, best_d = None, 22.0
        for i in range(len(self.bands)):
            d = (self._node_pos(x, y, w, h, i) - pos).manhattanLength()
            if d < best_d:
                best, best_d = i, d
        return best

    def mousePressEvent(self, event) -> None:  # noqa: N802
        r = self.rect()
        x, y, w, h = self._plot_rect(self, r.width(), r.height())
        self._drag_idx = self._nearest(event.position(), x, y, w, h)
        if self._drag_idx is not None:
            self._apply_drag(event.position(), x, y, w, h)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_idx is None:
            return
        r = self.rect()
        x, y, w, h = self._plot_rect(self, r.width(), r.height())
        self._apply_drag(event.position(), x, y, w, h)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_idx = None

    def _apply_drag(self, pos: QPointF, x: float, y: float, w: float, h: float) -> None:
        frac = float(np.clip((pos.x() - x) / max(w, 1.0), 0.0, 1.0))
        freq = float(np.exp(np.log(20.0) + frac * (np.log(20000.0) - np.log(20.0))))
        gain = float(np.clip((y + h / 2 - pos.y()) / (h / 2) * 24.0, -24.0, 24.0))
        idx = self._drag_idx
        assert idx is not None
        self.bands[idx] = (freq, gain)
        self.update()
        self.eq_changed.emit(list(self.bands))

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        # Línea 0 dB
        p.setPen(QPen(QColor(tc.TEXT_DIM), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(x, y + h / 2), QPointF(x + w, y + h / 2))
        # Curva de respuesta real
        freqs = np.geomspace(20.0, 20000.0, 256)
        resp = processors.eq_response(freqs, self.bands)
        pts = QPolygonF()
        for f, g in zip(freqs, resp, strict=False):
            frac = (np.log(f) - np.log(20.0)) / (np.log(20000.0) - np.log(20.0))
            px = x + float(frac) * w
            py = y + h / 2 - float(np.clip(g, -24, 24)) / 24.0 * (h / 2)
            pts.append(QPointF(px, py))
        p.setPen(QPen(QColor(tc.CYAN), 2))
        p.drawPolyline(pts)
        # Espectro real superpuesto si hay snapshot
        snap = self.snapshot
        if snap is not None and len(snap.dbfs):
            pts2 = QPolygonF()
            n = len(snap.dbfs)
            for i, db in enumerate(snap.dbfs):
                u = tc.db_to_unit(float(db))
                pts2.append(QPointF(x + i * w / n, y + h - u * h))
            p.setPen(QPen(QColor(tc.VIOLET), 1))
            p.drawPolyline(pts2)
        for i in range(len(self.bands)):
            pos = self._node_pos(x, y, w, h, i)
            p.setPen(QPen(QColor(tc.BACKGROUND), 1))
            p.setBrush(QColor(tc.BLUE))
            p.drawEllipse(pos, 7, 7)
        p.setPen(QColor(tc.TEXT_DIM))
        p.drawText(int(x), int(y + h + 16), "20 Hz")
        p.drawText(int(x + w - 60), int(y + h + 16), "20 kHz")
        p.end()


class LevelMeters(_BaseChart):
    """Medidores Peak/RMS por canal + clipping (F5.6). QPainter siempre."""

    def __init__(self, parent=None) -> None:
        super().__init__("Medidores · salida digital final (dBFS)", parent)
        self._peak_hold = 0.0

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        snap = self.snapshot
        if snap is None:
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        self._peak_hold = max(self._peak_hold * 0.98, snap.peak_linear)
        bar_y = y + h * 0.35
        bar_h = 26
        p.setPen(QColor(tc.TEXT))
        p.drawText(
            int(x),
            int(bar_y - 8),
            f"Peak {snap.peak_linear:.3f} ({20 * np.log10(max(snap.peak_linear, 1e-12)):.1f} dBFS) · "
            f"RMS {snap.rms_dbfs:.1f} dBFS",
        )
        u_peak = min(1.0, snap.peak_linear)
        u_rms = min(1.0, snap.rms_linear)
        for label, u, yy in (("PEAK", u_peak, bar_y), ("RMS", u_rms, bar_y + bar_h + 14)):
            p.setPen(QColor(tc.TEXT_DIM))
            p.drawText(int(x), int(yy + bar_h - 4), label)
            bx = x + 60
            bw = w - 70
            p.setBrush(QColor(tc.PANEL))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRect(int(bx), int(yy), int(bw), bar_h)
            p.setBrush(
                QColor(tc.ERROR) if snap.clipping and label == "PEAK" else tc.intensity_color(u)
            )
            p.drawRect(int(bx), int(yy), int(bw * u), bar_h)
        # Peak-hold
        hx = x + 60 + (w - 70) * min(1.0, self._peak_hold)
        p.setPen(QPen(QColor(tc.VIOLET), 2))
        p.drawLine(QPointF(hx, bar_y), QPointF(hx, bar_y + bar_h))
        p.setPen(QColor(tc.TEXT))
        txt = tr_text(
            getattr(self, "_i18n_lang", "es"),
            "CLIPPING" if snap.clipping else "Sin clipping",
        )
        p.drawText(int(x), int(bar_y + 2 * bar_h + 34), txt)
        p.setPen(QColor(tc.TEXT_DIM))
        p.drawText(
            int(x),
            int(bar_y + 2 * bar_h + 56),
            tr_text(
                getattr(self, "_i18n_lang", "es"),
                f"Fuente: {snap.source_label} · Pico dominante {_fmt_freq(snap.peak_freq_hz)}",
            ),
        )
        p.end()


class FftColumnsWidget(_BaseChart):
    """Dashboard F15 (fallback 2.5D): columnas FFT con profundidad simulada.

    Misma idea que `FftColumnsGLWidget`: altura y color = dBFS real por bin;
    aquí la profundidad se dibuja con un desplazamiento fijo (dx, -dy).
    """

    DEPTH = 7.0

    def __init__(self, parent=None) -> None:
        super().__init__("Ciudad FFT 3D · altura = dBFS (salida final)", parent)
        self._last_peak_bin = -1

    def update_data(self, snapshot, history=None) -> None:  # noqa: ANN001
        super().update_data(snapshot, history)
        if snapshot is not None and len(snapshot.dbfs):
            self._last_peak_bin = int(np.argmax(np.asarray(snapshot.dbfs, dtype=np.float64)))

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        snap = self.snapshot
        if snap is None or len(snap.dbfs) == 0:
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        dx = self.DEPTH
        dy = -self.DEPTH
        n = len(snap.dbfs)
        bw = w / n
        peak = int(np.argmax(np.asarray(snap.dbfs, dtype=np.float64)))
        # Suelo en perspectiva: líneas de profundidad que convergen levemente.
        p.setPen(QPen(QColor(tc.CYAN), 1))
        base_y = y + h
        for gi in range(17):
            gx = x + w * gi / 16
            p.drawLine(
                QPointF(gx, base_y),
                QPointF(x + (gx - x) * 0.86 + w * 0.07, base_y - 14),
            )
        for gj in range(1, 4):
            yy = base_y - gj * (14 / 3)
            p.drawLine(QPointF(x - 8, yy), QPointF(x + w + 8, yy))
        for i, db in enumerate(snap.dbfs):
            u = tc.db_to_unit(float(db))
            bh = max(1.0, u * h)
            bx = x + i * bw
            top_y = y + h - bh
            col = tc.intensity_color(u)
            # Resplandor difuso tras las barras con energía alta.
            if u > 0.45:
                glow = QColor(col)
                glow.setAlpha(46)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawRect(int(bx - bw), int(top_y - 3), max(2, int(bw * 3)), int(bh + 3))
            p.setPen(Qt.PenStyle.NoPen)
            # Cara lateral derecha y cima desplazadas en profundidad.
            p.setBrush(col.darker(160))
            p.drawPolygon(
                QPolygonF(
                    [
                        QPointF(bx + bw - 1, top_y),
                        QPointF(bx + bw - 1 + dx, top_y + dy),
                        QPointF(bx + bw - 1 + dx, y + h + dy),
                        QPointF(bx + bw - 1, y + h),
                    ]
                )
            )
            p.setBrush(col.lighter(135))
            p.drawPolygon(
                QPolygonF(
                    [
                        QPointF(bx, top_y),
                        QPointF(bx + dx, top_y + dy),
                        QPointF(bx + bw - 1 + dx, top_y + dy),
                        QPointF(bx + bw - 1, top_y),
                    ]
                )
            )
            p.setBrush(col)
            p.drawRect(int(bx), int(top_y), max(1, int(bw - 1)), int(bh))
            if i == peak and u > 0.02:
                p.setPen(QPen(QColor(tc.VIOLET), 2))
                p.drawLine(QPointF(bx + bw / 2, top_y - 26), QPointF(bx + bw / 2, top_y - 34))
                # Haz vertical sobre el pico (segmentos decrecientes).
                for seg in range(3):
                    beam_col = QColor(tc.VIOLET)
                    beam_col.setAlpha(90 - seg * 28)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(beam_col)
                    bw_beam = max(2.0, bw * (0.9 - seg * 0.25))
                    p.drawRect(
                        int(bx + bw / 2 - bw_beam / 2),
                        int(top_y - 26 - (seg + 1) * h * 0.09),
                        int(bw_beam),
                        int(h * 0.09),
                    )
        p.end()


class ParticlesWidget(_BaseChart):
    """Dashboard F15 (fallback): puntos de la forma de onda y de picos FFT.

    Espejo 2D de `ParticlesGLWidget`: cada punto sale del PCM final (muestra
    y bins con u > 0,6); el radio crece con la amplitud real.
    """

    def __init__(self, parent=None) -> None:
        super().__init__("Partículas · onda + picos (salida final)", parent)
        self._last_point_count = 0

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        snap = self.snapshot
        if snap is None:
            self._last_point_count = 0
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        cy = y + h / 2
        count = 0
        p.setPen(Qt.PenStyle.NoPen)
        wave = np.asarray(snap.waveform, dtype=np.float64) if snap.waveform.size else np.zeros(0)
        if wave.size:
            idx = np.linspace(0, wave.size - 1, min(wave.size, 512)).astype(int)
            for i in idx:
                a = abs(float(wave[i]))
                rad = 1.2 + 6.5 * a
                px = x + w * (i / max(wave.size - 1, 1))
                py = cy - float(np.clip(wave[i], -1.0, 1.0)) * (h / 2) * 0.95
                col = tc.intensity_color(min(1.0, a * 1.6))
                # Halo difuso bajo el punto principal.
                halo = QColor(col)
                halo.setAlpha(42)
                p.setBrush(halo)
                p.drawEllipse(QPointF(px, py), rad * 2.1, rad * 2.1)
                col.setAlpha(195)
                p.setBrush(col)
                p.drawEllipse(QPointF(px, py), rad, rad)
                count += 1
        if len(snap.dbfs):
            n = len(snap.dbfs)
            for i, db in enumerate(snap.dbfs):
                u = tc.db_to_unit(float(db))
                if u > 0.6:
                    col = tc.intensity_color(u)
                    col.setAlpha(230)
                    p.setBrush(col)
                    px = x + w * (i + 0.5) / n
                    py = y + h - u * h
                    p.drawEllipse(QPointF(px, py), 5.0, 5.0)
                    count += 1
        self._last_point_count = count
        p.end()


class RibbonWidget(_BaseChart):
    """Dashboard F15 (fallback 2.5D): osciloscopio como cinta con grosor.

    La cinta sigue la muestra real; el grosor se estrecha en los extremos.
    Degradado cian→violeta a lo largo del tiempo, rojo si hay clipping.
    """

    def __init__(self, parent=None) -> None:
        super().__init__("Osciloscopio en cinta · salida final", parent)
        self._last_point_count = 0

    def paintEvent(self, event) -> None:  # noqa: N802
        from PySide6.QtGui import QLinearGradient

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        snap = self.snapshot
        wave = (
            np.asarray(snap.waveform, dtype=np.float64)
            if snap is not None and snap.waveform.size
            else np.zeros(0)
        )
        if wave.size == 0:
            self._last_point_count = 0
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        idx = np.linspace(0, wave.size - 1, min(wave.size, 256)).astype(int)
        n = len(idx)
        self._last_point_count = n
        cy = y + h / 2
        upper: list[QPointF] = []
        lower: list[QPointF] = []
        centre: list[QPointF] = []
        for k, i in enumerate(idx):
            t = k / max(n - 1, 1)
            taper = max(0.08, float(np.sqrt(max(np.sin(np.pi * (k + 0.5) / n), 0.0))))
            half = (3.0 + 14.0 * taper) * (0.35 + 0.65 * abs(float(wave[i])))
            px = x + w * t
            py = cy - float(np.clip(wave[i], -1.0, 1.0)) * (h / 2) * 0.9
            upper.append(QPointF(px, py - half))
            lower.append(QPointF(px, py + half))
            centre.append(QPointF(px, py))
        top_col = QColor(tc.ERROR) if snap.clipping else QColor(tc.CYAN)
        bot_col = QColor(tc.ERROR) if snap.clipping else QColor(tc.VIOLET)
        # Cortina de energía bajo la cinta, desvanecida hacia la base.
        curtain_top = QColor(top_col)
        curtain_top.setAlpha(105)
        curtain_bottom = QColor(bot_col)
        curtain_bottom.setAlpha(0)
        vgrad = QLinearGradient(QPointF(0, y), QPointF(0, y + h))
        vgrad.setColorAt(0.0, curtain_top)
        vgrad.setColorAt(1.0, curtain_bottom)
        baseline = [QPointF(pt.x(), y + h) for pt in centre]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(vgrad)
        p.drawPolygon(QPolygonF(centre + baseline[::-1]))
        grad = QLinearGradient(QPointF(x, 0), QPointF(x + w, 0))
        grad.setColorAt(0.0, top_col)
        grad.setColorAt(1.0, bot_col)
        poly = QPolygonF(upper + lower[::-1])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawPolygon(poly)
        p.setPen(QPen(QColor(tc.TEXT), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolyline(QPolygonF(centre))
        p.end()


class SpectrumHistoryWidget(_BaseChart):
    """Dashboard pág. 2 (fallback 2.5D): historia espectral en bandas.

    Cada fila de la historia FFT (hasta 24 frames reales del tap) se dibuja
    como una banda con desplazamiento pseudo-3D por edad y alfa decreciente:
    las bandas fluyen hacia atrás al llegar frames nuevos. Color por energía.
    """

    def __init__(self, parent=None) -> None:
        super().__init__("", parent)
        self._last_row_count = 0

    def _rows(self) -> np.ndarray:
        hist = self.history
        if hist is not None and hist.ndim == 2 and hist.shape[0] >= 1 and hist.shape[1] >= 2:
            return np.asarray(hist[-24:], dtype=np.float64)
        snap = self.snapshot
        if snap is not None and len(snap.dbfs) >= 2:
            return np.asarray(snap.dbfs, dtype=np.float64)[None, :]
        return np.zeros((0, 0), dtype=np.float64)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        x, y, w, h = self._plot_rect(p, r.width(), r.height())
        self._draw_axes(p, x, y, w, h)
        data = self._rows()
        self._last_row_count = int(data.shape[0]) if data.ndim == 2 else 0
        if data.size == 0 or data.shape[1] < 2:
            self._last_row_count = 0
            self._empty_text(p, x, y, w, h)
            p.end()
            return
        rows_n, cols = data.shape
        idx = np.linspace(0, cols - 1, min(cols, 96)).astype(int)
        snap = self.snapshot
        cy = y + h / 2
        for age in range(rows_n):
            row = data[rows_n - 1 - age]
            fade = 1.0 - age / max(rows_n, 1)
            alpha = int(255 * (0.15 + 0.85 * fade))
            y_off = age * h * 0.012
            y_scale = 1.0 - age * 0.015
            pts: list[QPointF] = []
            units: list[float] = []
            for k, i in enumerate(idx):
                u = tc.db_to_unit(float(row[i]))
                units.append(u)
                t = k / max(len(idx) - 1, 1)
                py = cy - (u - 0.5) * h * 0.9 * y_scale + y_off
                pts.append(QPointF(x + w * t, float(np.clip(py, y, y + h))))
            for width, alpha_k in ((5.0, alpha // 3), (2.0, alpha)):
                for seg in range(len(pts) - 1):
                    if snap is not None and snap.clipping and age == 0:
                        col = QColor(tc.ERROR)
                    else:
                        col = tc.intensity_color(units[seg])
                    col.setAlpha(int(alpha_k))
                    p.setPen(QPen(col, width))
                    p.drawLine(pts[seg], pts[seg + 1])
        p.end()
