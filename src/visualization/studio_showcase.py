"""Visualizador inmersivo del Estudio acústico.

Pinta un «espectro estelar» 100 % QPainter con datos reales del tap final:
barras FFT con perspectiva y reflejo, aurora de la historia espectral, cinta
de forma de onda y marcador del pico dominante. Sin señal no inventa actividad.
"""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..ui.i18n import tr_text
from . import theme_colors as tc
from .analysis_worker import SpectrumSnapshot

N_BARS = 64
_N_STARS = 92
_RNG = np.random.default_rng(20260725)
_STAR_X = _RNG.random(_N_STARS)
_STAR_Y = _RNG.random(_N_STARS) * 0.62 + 0.06
_STAR_R = 0.55 + _RNG.random(_N_STARS) * 1.35
_STAR_PHASE = _RNG.random(_N_STARS) * math.tau
_STAR_SPEED = 0.25 + _RNG.random(_N_STARS) * 0.8


def _fmt_freq(hz: float) -> str:
    if hz >= 1000:
        return f"{hz / 1000:.2f} kHz"
    return f"{hz:.1f} Hz"


class EstudioShowcaseWidget(QWidget):
    """Gráfico protagonista del Estudio: cielo, horizonte, barras 2.5D y onda."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.snapshot: SpectrumSnapshot | None = None
        self.history = np.zeros((0, 0), dtype=np.float32)
        self._bars = np.zeros(N_BARS, dtype=np.float32)
        self._peak_hold = np.zeros(N_BARS, dtype=np.float32)
        self._phase = 0.0
        self._last_peak_bin = -1
        self._last_bar_count = 0
        self._last_wave_points = 0
        self.setObjectName("EstudioShowcase")
        self.setMinimumSize(360, 200)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Espectro inmersivo del Estudio acústico")
        self.setAccessibleDescription(
            "Gráfico en vivo con espectro FFT, forma de onda y pico dominante"
        )

    # -- API para MainWindow ---------------------------------------------------
    def update_data(self, snapshot: SpectrumSnapshot | None, history=None) -> None:
        self.snapshot = snapshot
        if history is not None:
            arr = np.asarray(history, dtype=np.float32)
            self.history = arr if arr.ndim == 2 else np.zeros((0, 0), dtype=np.float32)
        active = self._is_active()
        if not active or snapshot is None:
            self._bars.fill(0.0)
            self._peak_hold.fill(0.0)
            self._last_peak_bin = -1
            self._last_bar_count = 0
            self._last_wave_points = 0
            self._phase = 0.0
        else:
            db = np.asarray(snapshot.dbfs, dtype=np.float64)
            self._bars = self._pool(db).astype(np.float32)
            self._peak_hold = np.maximum(self._peak_hold * 0.965, self._bars)
            self._last_peak_bin = int(np.argmax(db))
            self._last_bar_count = int(np.count_nonzero(self._bars > 0.01))
            wave = (
                np.asarray(snapshot.waveform, dtype=np.float32)
                if snapshot.waveform.size
                else np.zeros(0, dtype=np.float32)
            )
            self._last_wave_points = int(min(wave.size, 320)) if wave.size else 0
            self._phase = float(snapshot.timestamp)
        self.update()

    # -- utilidades ------------------------------------------------------------
    @staticmethod
    def _pool(db: np.ndarray) -> np.ndarray:
        n = db.size
        if n == 0:
            return np.zeros(N_BARS, dtype=np.float32)
        edges = np.linspace(0, n, N_BARS + 1)
        out = np.empty(N_BARS, dtype=np.float32)
        for i in range(N_BARS):
            a = min(n - 1, int(np.floor(edges[i])))
            b = max(a + 1, min(n, int(np.floor(edges[i + 1]))))
            out[i] = tc.db_to_unit(float(np.max(db[a:b])))
        return out

    def _is_active(self) -> bool:
        snap = self.snapshot
        return bool(snap is not None and snap.rms_linear > 1e-6 and len(snap.dbfs) > 0)

    def _active_snapshot(self) -> SpectrumSnapshot | None:
        return self.snapshot if self._is_active() else None

    # -- pintura ---------------------------------------------------------------
    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        w, h = float(self.width()), float(self.height())
        if w <= 20.0 or h <= 20.0:
            p.end()
            return
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0.0, 0.0, w, h), 16.0, 16.0)
        p.setClipPath(clip)
        active = self._is_active()
        snap = self.snapshot
        horizon = h * 0.72
        max_bar_h = max(24.0, horizon - 68.0)
        level = tc.db_to_unit(float(snap.rms_dbfs)) if active and snap is not None else 0.0
        self._paint_background(p, w, h, horizon, level, active)
        self._paint_stars(p, w, h, active)
        self._paint_halo(p, w, h, horizon, level, active)
        self._paint_grid(p, w, h, horizon, level, active)
        if active:
            self._paint_aurora(p, w, horizon, max_bar_h)
            self._paint_bars(p, w, h, horizon, max_bar_h)
            self._paint_waveform(p, w, horizon, max_bar_h)
            self._paint_peak(p, w, horizon, max_bar_h)
        self._paint_header(p, w, active, snap)
        self._paint_floor_labels(p, w, h)
        if not active:
            self._paint_idle(p, w, horizon)
        p.setClipping(False)
        p.setPen(QPen(QColor(0, 217, 255, 48), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 16.0, 16.0)
        p.end()

    def _paint_background(self, p, w, h, horizon, level, active) -> None:
        bg = QLinearGradient(0.0, 0.0, 0.0, h)
        bg.setColorAt(0.0, QColor("#040812"))
        bg.setColorAt(0.55, QColor("#08152B"))
        bg.setColorAt(1.0, QColor("#050A16"))
        p.fillRect(QRectF(0.0, 0.0, w, h), bg)

        strength = 0.55 + 0.45 * level if active else 0.35
        radius = max(w * 0.42, h * 0.95)
        glow = QRadialGradient(QPointF(w * 0.5, horizon), radius)
        glow.setColorAt(0.0, QColor(0, 217, 255, int((58 + 92 * level) * strength)))
        glow.setColorAt(0.32, QColor(56, 189, 248, int(42 * strength)))
        glow.setColorAt(0.62, QColor(139, 92, 246, int(46 * strength)))
        glow.setColorAt(1.0, QColor(139, 92, 246, 0))
        p.fillRect(QRectF(0.0, 0.0, w, h), glow)

        glow2 = QRadialGradient(QPointF(w * 0.88, h * 0.08), max(w * 0.36, h * 0.75))
        glow2.setColorAt(0.0, QColor(139, 92, 246, 60 if active else 38))
        glow2.setColorAt(1.0, QColor(139, 92, 246, 0))
        p.fillRect(QRectF(0.0, 0.0, w, h), glow2)

        vig = QRadialGradient(QPointF(w * 0.5, h * 0.48), max(w * 0.72, h * 1.15))
        vig.setColorAt(0.55, QColor(0, 0, 0, 0))
        vig.setColorAt(1.0, QColor(0, 0, 0, 130))
        p.fillRect(QRectF(0.0, 0.0, w, h), vig)

    def _paint_stars(self, p, w, h, active) -> None:
        t = self._phase if active else 0.0
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(_N_STARS):
            x = float(_STAR_X[i]) * w
            y = float(_STAR_Y[i]) * h
            r = float(_STAR_R[i])
            twinkle = 0.55 + 0.45 * math.sin(
                t * 1.8 * float(_STAR_SPEED[i]) + float(_STAR_PHASE[i])
            )
            alpha = int((62 if not active else 102) * max(0.16, twinkle))
            p.setBrush(QColor(210, 235, 255, alpha))
            p.drawEllipse(QPointF(x, y), r, r)
            if _STAR_R[i] > 1.45:
                p.setPen(QPen(QColor(0, 217, 255, int(alpha * 0.45)), 0.8))
                p.drawLine(QPointF(x - r * 2.6, y), QPointF(x + r * 2.6, y))
                p.drawLine(QPointF(x, y - r * 2.6), QPointF(x, y + r * 2.6))
                p.setPen(Qt.PenStyle.NoPen)

    def _paint_halo(self, p, w, h, horizon, level, active) -> None:
        cx = w * 0.5
        rx = min(w * 0.34, h * 1.05)
        ry = max(28.0, h * 0.16)
        strength = (0.45 + 0.55 * level) if active else 0.4
        p.setBrush(Qt.BrushStyle.NoBrush)
        for scale, color, alpha, width in (
            (1.0, QColor(tc.CYAN), 74, 2.0),
            (1.14, QColor(tc.BLUE), 44, 1.2),
            (1.29, QColor(tc.VIOLET), 40, 1.2),
        ):
            pen = QPen(QColor(color.red(), color.green(), color.blue(), int(alpha * strength)))
            pen.setWidthF(width)
            p.setPen(pen)
            p.drawEllipse(QPointF(cx, horizon - ry * 0.15), rx * scale, ry * scale)
        disc_r = ry * 0.6
        disc = QRadialGradient(QPointF(cx, horizon - ry * 0.25), disc_r * 3.6)
        disc.setColorAt(0.0, QColor(0, 217, 255, int(28 * strength)))
        disc.setColorAt(0.5, QColor(139, 92, 246, int(22 * strength)))
        disc.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(disc)
        p.drawEllipse(QPointF(cx, horizon - ry * 0.25), rx, disc_r * 2.1)

    def _paint_grid(self, p, w, h, horizon, level, active) -> None:
        strength = (0.5 + 0.5 * level) if active else 0.35
        hline = QLinearGradient(0.0, 0.0, w, 0.0)
        hline.setColorAt(0.0, QColor(0, 217, 255, 0))
        hline.setColorAt(0.5, QColor(0, 217, 255, int(155 * strength)))
        hline.setColorAt(1.0, QColor(0, 217, 255, 0))
        p.setPen(QPen(hline, 2.2))
        p.drawLine(QPointF(0.0, horizon), QPointF(w, horizon))
        p.setPen(QPen(QColor(0, 217, 255, int(30 * strength)), 7.0))
        p.drawLine(QPointF(w * 0.08, horizon), QPointF(w * 0.92, horizon))

        floor_h = h - horizon
        if floor_h <= 0.0:
            return
        p.save()
        p.setClipRect(QRectF(0.0, horizon, w, floor_h))
        vp = QPointF(w * 0.5, horizon)
        n_vert = 19
        for i in range(n_vert):
            u = i / (n_vert - 1)
            bx = -w * 0.25 + u * w * 1.5
            alpha = int((36 + 20 * strength) * (0.55 + 0.45 * (1.0 - abs(u - 0.5) * 2.0)))
            p.setPen(QPen(QColor(56, 189, 248, alpha), 1.0))
            p.drawLine(vp, QPointF(bx, h))
        for i in range(1, 9):
            t = (i / 8.0) ** 2.25
            y = horizon + floor_h * t
            alpha = int((15 + 55 * (1.0 - t * 0.7)) * strength)
            p.setPen(QPen(QColor(0, 217, 255, alpha), 1.0))
            p.drawLine(QPointF(0.0, y), QPointF(w, y))

        lane = QLinearGradient(0.0, horizon, 0.0, h)
        lane.setColorAt(0.0, QColor(139, 92, 246, int(52 * strength)))
        lane.setColorAt(1.0, QColor(139, 92, 246, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(lane)
        path = QPainterPath()
        path.moveTo(w * 0.5 - 8.0, horizon)
        path.lineTo(w * 0.5 + 8.0, horizon)
        path.lineTo(w * 0.5 + w * 0.16, h)
        path.lineTo(w * 0.5 - w * 0.16, h)
        path.closeSubpath()
        p.drawPath(path)
        p.restore()

    def _paint_aurora(self, p, w, horizon, max_bar_h) -> None:
        hist = self.history
        if hist is None or hist.ndim != 2 or hist.shape[0] < 1 or hist.shape[1] < 2:
            return
        margin_x = 34.0
        area_w = w - margin_x * 2.0
        for age, row in enumerate(hist[-6:][::-1]):
            units = self._pool(np.asarray(row, dtype=np.float64))
            pts = QPolygonF(
                [
                    QPointF(
                        margin_x + area_w * (i + 0.5) / N_BARS,
                        horizon - float(units[i]) * max_bar_h * 0.92 - age * 2.0,
                    )
                    for i in range(N_BARS)
                ]
            )
            alpha = max(12, 68 - age * 10)
            color = QColor(tc.VIOLET) if age % 2 else QColor(tc.CYAN)
            p.setPen(QPen(QColor(color.red(), color.green(), color.blue(), alpha), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(pts)

    def _paint_bars(self, p, w, h, horizon, max_bar_h) -> None:
        margin_x = 34.0
        area_w = w - margin_x * 2.0
        slot = area_w / N_BARS
        bw = max(2.0, slot * 0.62)
        depth = min(4.5, max(2.0, slot * 0.28))
        floor_h = h - horizon
        for i in range(N_BARS):
            u = float(self._bars[i])
            if u <= 0.002:
                continue
            bx = margin_x + i * slot + (slot - bw) * 0.5
            bh = max(1.5, u * max_bar_h)
            top = horizon - bh
            col = tc.intensity_color(min(1.0, u * 1.03))

            refl_h = min(bh * 0.42, max(0.0, floor_h - 10.0))
            if refl_h > 1.0:
                p.setPen(Qt.PenStyle.NoPen)
                rcol = QColor(col)
                rcol.setAlpha(72)
                p.setBrush(rcol)
                p.drawRect(QRectF(bx, horizon + 3.0, bw, refl_h))
                rcol2 = QColor(col)
                rcol2.setAlpha(120)
                p.setBrush(rcol2)
                p.drawRect(QRectF(bx, horizon + 3.0, bw, min(4.0, refl_h)))

            glow_col = QColor(col)
            glow_col.setAlpha(42)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow_col)
            p.drawRoundedRect(QRectF(bx - 2.2, top - 2.5, bw + depth + 4.4, bh + 4.0), 3.0, 3.0)

            side = QColor(col).darker(165)
            side.setAlpha(230)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(side)
            p.drawPolygon(
                QPolygonF(
                    [
                        QPointF(bx + bw - 0.5, top),
                        QPointF(bx + bw + depth - 0.5, top - depth),
                        QPointF(bx + bw + depth - 0.5, horizon - depth),
                        QPointF(bx + bw - 0.5, horizon),
                    ]
                )
            )
            top_col = QColor(col).lighter(160)
            top_col.setAlpha(235)
            p.setBrush(top_col)
            p.drawPolygon(
                QPolygonF(
                    [
                        QPointF(bx, top),
                        QPointF(bx + depth, top - depth),
                        QPointF(bx + bw + depth, top - depth),
                        QPointF(bx + bw, top),
                    ]
                )
            )
            p.setBrush(col)
            p.drawRect(QRectF(bx, top, bw, bh))
            p.setBrush(QColor(255, 255, 255, 72))
            p.drawRect(QRectF(bx + 0.8, top + 1.0, max(1.0, bw * 0.18), max(0.0, bh - 2.0)))

            if u > 0.72:
                beam = QLinearGradient(0.0, top - 28.0, 0.0, top)
                beam.setColorAt(0.0, QColor(col.red(), col.green(), col.blue(), 0))
                beam.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 88))
                p.setBrush(beam)
                p.drawRect(QRectF(bx + bw * 0.12, top - 28.0, bw * 0.76 + depth, 28.0))

            ph = float(self._peak_hold[i])
            if ph > u + 0.012:
                py = horizon - ph * max_bar_h
                cap = QColor(col).lighter(170)
                cap.setAlpha(235)
                p.setPen(QPen(cap, 2.2))
                p.drawLine(QPointF(bx - 1.0, py), QPointF(bx + bw + depth, py))
                p.setPen(Qt.PenStyle.NoPen)

    def _paint_waveform(self, p, w, horizon, max_bar_h) -> None:
        snap = self._active_snapshot()
        if snap is None or snap.waveform.size == 0:
            return
        wave = np.asarray(snap.waveform, dtype=np.float32)
        if wave.size == 0:
            return
        margin_x = 34.0
        area_w = w - margin_x * 2.0
        n_pts = min(320, wave.size)
        idx = np.linspace(0, wave.size - 1, n_pts).astype(int)
        amp = min(46.0, max(22.0, max_bar_h * 0.24))
        cy = horizon - 16.0
        pts: list[QPointF] = []
        for k, i in enumerate(idx):
            t = k / max(n_pts - 1, 1)
            taper = 0.35 + 0.65 * math.sin(math.pi * t) ** 0.6
            val = float(np.clip(wave[i], -1.0, 1.0))
            pts.append(QPointF(margin_x + area_w * t, cy - val * amp * taper))
        poly = QPolygonF(pts)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(0, 217, 255, 55), 7.0))
        p.drawPolyline(poly)
        grad = QLinearGradient(margin_x, 0.0, margin_x + area_w, 0.0)
        if snap.clipping:
            grad.setColorAt(0.0, QColor("#FCA5A5"))
            grad.setColorAt(0.5, QColor("#F87171"))
            grad.setColorAt(1.0, QColor("#FCA5A5"))
        else:
            grad.setColorAt(0.0, QColor("#67E8F9"))
            grad.setColorAt(0.45, QColor("#E2E8F0"))
            grad.setColorAt(0.55, QColor("#E2E8F0"))
            grad.setColorAt(1.0, QColor("#C4B5FD"))
        p.setPen(QPen(grad, 2.0))
        p.drawPolyline(poly)
        if pts:
            last = pts[-1]
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 217, 255, 72))
            p.drawEllipse(last, 6.0, 6.0)
            p.setBrush(QColor(tc.TEXT))
            p.drawEllipse(last, 2.3, 2.3)

    def _paint_peak(self, p, w, horizon, max_bar_h) -> None:
        snap = self._active_snapshot()
        if snap is None:
            return
        freq = float(snap.peak_freq_hz)
        if freq <= 0.0:
            return
        margin_x = 34.0
        area_w = w - margin_x * 2.0
        frac = (math.log(max(freq, 20.0)) - math.log(20.0)) / math.log(1000.0)
        px = margin_x + min(1.0, max(0.0, frac)) * area_w
        top = horizon - max(6.0, tc.db_to_unit(float(snap.peak_dbfs)) * max_bar_h)
        p.setPen(QPen(QColor(139, 92, 246, 65), 7.0))
        p.drawLine(QPointF(px, top - 28.0), QPointF(px, horizon))
        p.setPen(QPen(QColor(226, 232, 240, 210), 1.4, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(px, top - 30.0), QPointF(px, horizon))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(139, 92, 246, 90))
        p.drawEllipse(QPointF(px, top - 6.0), 9.0, 9.0)
        p.setBrush(QColor(tc.TEXT))
        p.drawEllipse(QPointF(px, top - 6.0), 3.0, 3.0)
        p.setPen(QPen(QColor(0, 217, 255, 140), 1.0))
        p.drawLine(QPointF(px - 8.0, top - 6.0), QPointF(px + 8.0, top - 6.0))
        p.drawLine(QPointF(px, top - 14.0), QPointF(px, top + 2.0))

        text = tr_text(
            getattr(self, "_i18n_lang", "es"),
            f"Pico {_fmt_freq(freq)} · {float(snap.peak_dbfs):.1f} dBFS",
        )
        font = QFont(self.font())
        font.setPixelSize(11)
        font.setBold(True)
        p.setFont(font)
        fm = QFontMetricsF(font)
        bw = fm.horizontalAdvance(text) + 22.0
        bx = min(max(px - bw * 0.5, 14.0), max(14.0, w - bw - 14.0))
        by = max(56.0, top - 48.0)
        p.setPen(QPen(QColor(139, 92, 246, 190), 1.0))
        p.setBrush(QColor(8, 11, 18, 218))
        p.drawRoundedRect(QRectF(bx, by, bw, 24.0), 12.0, 12.0)
        p.setPen(QColor("#F5F3FF"))
        p.drawText(int(bx), int(by), int(bw), 24, int(Qt.AlignmentFlag.AlignCenter), text)

    def _paint_header(self, p, w, active, snap) -> None:
        title_font = QFont(self.font())
        title_font.setPixelSize(16)
        title_font.setBold(True)
        p.setFont(title_font)
        p.setPen(QColor("#F8FAFC"))
        p.drawText(22, 29, tr_text(getattr(self, "_i18n_lang", "es"), "Espectro inmersivo"))
        sub_font = QFont(self.font())
        sub_font.setPixelSize(10)
        p.setFont(sub_font)
        p.setPen(QColor("#93C5FD"))
        p.drawText(
            22,
            46,
            tr_text(
                getattr(self, "_i18n_lang", "es"),
                "FFT de 128 bandas · datos reales de la salida digital",
            ),
        )
        if w < 760.0:
            return

        if active and snap is not None:
            status = tr_text(
                getattr(self, "_i18n_lang", "es"),
                "CLIPPING" if snap.clipping else "EN VIVO",
            )
            if snap.clipping:
                status_col = QColor(tc.ERROR)
                status_bg = QColor(248, 113, 113, 30)
                status_border = QColor(248, 113, 113, 150)
            else:
                status_col = QColor(tc.SUCCESS)
                status_bg = QColor(52, 211, 153, 24)
                status_border = QColor(52, 211, 153, 130)
            metrics_txt = tr_text(
                getattr(self, "_i18n_lang", "es"),
                f"Pico {_fmt_freq(float(snap.peak_freq_hz))}   ·   "
                f"RMS {float(snap.rms_dbfs):.1f} dBFS",
            )
        else:
            status = tr_text(getattr(self, "_i18n_lang", "es"), "SIN SEÑAL")
            status_col = QColor(tc.TEXT_DIM)
            status_bg = QColor(148, 163, 184, 22)
            status_border = QColor(148, 163, 184, 85)
            metrics_txt = tr_text(getattr(self, "_i18n_lang", "es"), "Pico —   ·   RMS —")

        metric_font = QFont(self.font())
        metric_font.setPixelSize(10)
        metric_font.setBold(True)
        fm = QFontMetricsF(metric_font)
        sw = fm.horizontalAdvance(status) + 30.0
        sx = w - 20.0 - sw
        p.setPen(QPen(status_border, 1.0))
        p.setBrush(status_bg)
        p.drawRoundedRect(QRectF(sx, 13.0, sw, 22.0), 11.0, 11.0)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(status_col)
        p.drawEllipse(QPointF(sx + 13.0, 24.0), 3.0, 3.0)
        p.setFont(metric_font)
        p.setPen(status_col)
        p.drawText(
            int(sx + 20.0),
            24,
            int(sw - 26.0),
            16,
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            status,
        )
        mw = fm.horizontalAdvance(metrics_txt)
        p.setPen(QColor("#CBD5E1"))
        p.drawText(
            int(w - 22.0 - mw),
            43,
            int(mw),
            18,
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            metrics_txt,
        )

    def _paint_floor_labels(self, p, w, h) -> None:
        font = QFont(self.font())
        font.setPixelSize(9)
        p.setFont(font)
        p.setPen(QColor(226, 232, 240, 120))
        p.drawText(24, int(h - 10.0), "20 Hz")
        text = "20 kHz"
        fm = QFontMetricsF(font)
        p.drawText(int(w - 24.0 - fm.horizontalAdvance(text)), int(h - 10.0), text)

    def _paint_idle(self, p, w, horizon) -> None:
        cx = w * 0.5
        sky_h = max(20.0, horizon - 56.0)
        cy = 56.0 + sky_h * 0.40
        r_out = max(24.0, min(46.0, sky_h * 0.27))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for scale, alpha in ((1.0, 110), (1.45, 48), (1.9, 22)):
            p.setPen(QPen(QColor(0, 217, 255, alpha), 1.4))
            p.drawEllipse(QPointF(cx, cy), r_out * scale, r_out * scale)
        tri = QPolygonF(
            [
                QPointF(cx - 7.0, cy - 11.0),
                QPointF(cx + 12.0, cy),
                QPointF(cx - 7.0, cy + 11.0),
            ]
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 217, 255, 190))
        p.drawPolygon(tri)

        f1 = QFont(self.font())
        f1.setPixelSize(16)
        f1.setBold(True)
        p.setFont(f1)
        p.setPen(QColor(tc.TEXT))
        p.drawText(
            int(cx - 150.0),
            int(horizon - 46.0),
            300,
            22,
            int(Qt.AlignmentFlag.AlignCenter),
            tr_text(getattr(self, "_i18n_lang", "es"), "Sin señal"),
        )
        f2 = QFont(self.font())
        f2.setPixelSize(11)
        p.setFont(f2)
        p.setPen(QColor("#93C5FD"))
        p.drawText(
            int(cx - 190.0),
            int(horizon - 24.0),
            380,
            18,
            int(Qt.AlignmentFlag.AlignCenter),
            tr_text(
                getattr(self, "_i18n_lang", "es"),
                "Inicia el generador para ver el espectro en vivo",
            ),
        )
