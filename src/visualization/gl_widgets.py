"""Widgets OpenGL nativos V3 (QOpenGLWidget, DEC-02) — motor gráfico único.

Spectrum / Waveform / Spectrogram / Waterfall con shaders GLSL en
`visualization/shaders/`, VBO dinámico reutilizado y misma API de datos
(`update_data(snapshot, history)`) que el fallback QPainter.
Los ejes/textos se dibujan con un overlay QPainter mínimo en la UI, no por
frame en CPU salvo el propio dibujo GL acotado.
"""

from __future__ import annotations

import ctypes
import pathlib

import numpy as np
from PySide6.QtGui import QColor, QImage
from PySide6.QtOpenGL import (
    QOpenGLBuffer,
    QOpenGLShader,
    QOpenGLShaderProgram,
    QOpenGLTexture,
    QOpenGLVertexArrayObject,
)
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from . import theme_colors as tc
from .analysis_worker import SpectrumSnapshot

_SHADER_DIR = pathlib.Path(__file__).resolve().parent / "shaders"
_GL_FLOAT = 0x1406  # GL_FLOAT; un tipo de atributo inválido aborta el draw (GL_INVALID_ENUM)
_VS_2D = "#version 330 core\nlayout(location=0) in vec2 a_pos; layout(location=1) in vec3 a_color;\nout vec3 v_color;\nvoid main(){v_color=a_color; gl_Position=vec4(a_pos,0.,1.);}\n"
_FS = "#version 330 core\nin vec3 v_color; out vec4 frag_color; void main(){frag_color=vec4(v_color,1.);}\n"
_VS_UV = "#version 330 core\nlayout(location=0) in vec2 a_pos; layout(location=1) in vec2 a_uv;\nout vec2 v_uv; void main(){v_uv=a_uv; gl_Position=vec4(a_pos,0.,1.);}\n"
_FS_TEX = "#version 330 core\nin vec2 v_uv; uniform sampler2D u_tex; out vec4 frag_color;\nvoid main(){frag_color=texture(u_tex,v_uv);}\n"


def _load(name: str, fallback: str) -> str:
    path = _SHADER_DIR / name
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return fallback


class _GLBase(QOpenGLWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.snapshot: SpectrumSnapshot | None = None
        self.history = np.zeros((0, 0), dtype=np.float32)
        self._program: QOpenGLShaderProgram | None = None
        self._vbo: QOpenGLBuffer | None = None
        self._vao: QOpenGLVertexArrayObject | None = None
        self._gl_error: str = ""
        self.setMinimumSize(320, 200)
        self.setStyleSheet(f"background:{tc.BACKGROUND};")

    def update_data(
        self, snapshot: SpectrumSnapshot | None, history: np.ndarray | None = None
    ) -> None:
        if snapshot is not None:
            self.snapshot = snapshot
        if history is not None:
            self.history = np.asarray(history, dtype=np.float32)
        if self.isVisible():
            self.update()

    def _make_program(self, vert_name: str, frag_name: str, vert_fb: str, frag_fb: str) -> bool:
        prog = QOpenGLShaderProgram(self)
        if not prog.addShaderFromSourceCode(
            QOpenGLShader.ShaderTypeBit.Vertex, _load(vert_name, vert_fb)
        ):
            self._gl_error = prog.log()
            return False
        if not prog.addShaderFromSourceCode(
            QOpenGLShader.ShaderTypeBit.Fragment, _load(frag_name, frag_fb)
        ):
            self._gl_error = prog.log()
            return False
        if not prog.link():
            self._gl_error = prog.log()
            return False
        self._program = prog
        return True

    def _make_vbo(self) -> bool:
        vbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        if not vbo.create():
            self._gl_error = "No se pudo crear el VBO"
            return False
        vbo.setUsagePattern(QOpenGLBuffer.UsagePattern.DynamicDraw)
        self._vbo = vbo
        # VAO por widget: en perfil Core (formato de la app) dibujar sin VAO
        # enlazado es GL_INVALID_OPERATION y no se ve nada.
        vao = QOpenGLVertexArrayObject()
        if vao.create():
            self._vao = vao
        return True

    def _bind_vao(self) -> None:
        if self._vao is not None:
            self._vao.bind()

    def _unbind_vao(self) -> None:
        if self._vao is not None:
            self._vao.release()

    def _bind_pos_color(self) -> None:
        assert self._program is not None and self._vbo is not None
        stride = 5 * 4
        self._program.enableAttributeArray(0)
        self._program.enableAttributeArray(1)
        self._program.setAttributeBuffer(0, _GL_FLOAT, 0, 2, stride)  # GL_FLOAT
        self._program.setAttributeBuffer(1, _GL_FLOAT, 2 * 4, 3, stride)

    def _set_uniform_float(self, name: str, value: float) -> None:
        # PySide6 6.12: setUniformValue(loc, float) no fija el uniform
        # (GL_INVALID_OPERATION); la vía cruda glUniform1f sí funciona.
        if self._program is None:
            return
        ctx = self.context()
        if ctx is None:
            return
        loc = self._program.uniformLocation(name)
        if loc >= 0:
            ctx.functions().glUniform1f(loc, float(value))

    def _set_uniform_int(self, name: str, value: int) -> None:
        if self._program is None:
            return
        ctx = self.context()
        if ctx is None:
            return
        loc = self._program.uniformLocation(name)
        if loc >= 0:
            ctx.functions().glUniform1i(loc, int(value))

    def _set_uniform_vec2(self, name: str, x: float, y: float) -> None:
        if self._program is None:
            return
        ctx = self.context()
        if ctx is None:
            return
        loc = self._program.uniformLocation(name)
        if loc >= 0:
            ctx.functions().glUniform2f(loc, float(x), float(y))

    def release(self) -> None:
        """Libera recursos GL (llamar antes de destruir el widget)."""
        try:
            ctx = self.context()
            if ctx is not None and not ctx.isValid():
                ctx = None
        except Exception:
            ctx = None
        made = False
        try:
            if ctx is not None:
                made = self.makeCurrent()
            if self._vbo is not None:
                self._vbo.destroy()
                self._vbo = None
            if self._vao is not None:
                self._vao.destroy()
                self._vao = None
        except Exception:
            pass
        finally:
            if made:
                try:
                    self.doneCurrent()
                except Exception:
                    pass


def _rgb(unit: float) -> tuple[float, float, float]:
    c = tc.intensity_color(unit)
    return c.redF(), c.greenF(), c.blueF()


class SpectrumGLWidget(_GLBase):
    """FFT en barras GL con color por intensidad y marcador de pico."""

    def initializeGL(self) -> None:  # noqa: N802
        # Qt garantiza el contexto GL current dentro de initializeGL/paintGL:
        # no se anidan makeCurrent/doneCurrent (rompen el estado que gestiona Qt).
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        f.glEnable(0x0B50)  # GL_BLEND off por defecto en core; sin estado extra
        ok = self._make_program("spectrum.vert", "spectrum.frag", _VS_2D, _FS)
        if ok:
            self._make_vbo()

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000)  # GL_COLOR_BUFFER_BIT
        snap = self.snapshot
        if snap is None or len(snap.dbfs) == 0:
            return
        n = len(snap.dbfs)
        verts = np.empty((n * 6, 5), dtype=np.float32)
        bw = 2.0 / n
        for i, db in enumerate(snap.dbfs):
            u = tc.db_to_unit(float(db))
            top = -1.0 + u * 2.0
            x0 = -1.0 + i * bw
            x1 = x0 + bw * 0.85
            r, g, b = _rgb(u)
            quad = [(x0, -1.0), (x1, -1.0), (x1, top), (x0, top)]
            idx = [(0, 1, 2), (0, 2, 3)]
            base = i * 6
            k = 0
            for tri in idx:
                for vi in tri:
                    vx, vy = quad[vi]
                    verts[base + k] = (vx, vy, r, g, b)
                    k += 1
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        self._vbo.allocate(verts.tobytes(), verts.nbytes)
        self._bind_pos_color()
        f.glDrawArrays(0x0004, 0, n * 6)  # GL_TRIANGLES
        self._program.release()
        self._unbind_vao()


class WaveformGLWidget(_GLBase):
    """Osciloscopio GL: línea PCM real."""

    def initializeGL(self) -> None:  # noqa: N802
        # Qt garantiza el contexto GL current dentro de initializeGL/paintGL:
        # no se anidan makeCurrent/doneCurrent (rompen el estado que gestiona Qt).
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        if self._make_program("waveform.vert", "waveform.frag", _VS_2D, _FS):
            self._make_vbo()

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000)
        snap = self.snapshot
        if snap is None or snap.waveform.size == 0:
            return
        wave = np.asarray(snap.waveform, dtype=np.float32)
        n = len(wave)
        verts = np.empty((n, 5), dtype=np.float32)
        xs = np.linspace(-1.0, 1.0, n, dtype=np.float32)
        col = QColor(tc.ERROR) if snap.clipping else QColor(tc.CYAN)
        verts[:, 0] = xs
        verts[:, 1] = np.clip(wave, -1.0, 1.0)
        verts[:, 2], verts[:, 3], verts[:, 4] = col.redF(), col.greenF(), col.blueF()
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        self._vbo.allocate(verts.tobytes(), verts.nbytes)
        self._bind_pos_color()
        f.glDrawArrays(0x0003, 0, n)  # GL_LINE_STRIP
        self._program.release()
        self._unbind_vao()


class SpectrogramGLWidget(_GLBase):
    """Espectrograma 2D: historia FFT como textura (128×≤256, acotada)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._texture: QOpenGLTexture | None = None
        self._tex_key: tuple[int, int, int] = (0, 0, 0)

    def initializeGL(self) -> None:  # noqa: N802
        # Qt garantiza el contexto GL current dentro de initializeGL/paintGL:
        # no se anidan makeCurrent/doneCurrent (rompen el estado que gestiona Qt).
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        if self._make_program("spectrogram.vert", "spectrogram.frag", _VS_UV, _FS_TEX):
            self._make_vbo()
            tex = QOpenGLTexture(QOpenGLTexture.Target.Target2D)
            tex.setMinificationFilter(QOpenGLTexture.Filter.Linear)
            tex.setMagnificationFilter(QOpenGLTexture.Filter.Linear)
            tex.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
            self._texture = tex

    def _upload(self) -> bool:
        hist = self.history
        if self._texture is None or hist.size == 0:
            return False
        key = (hist.shape[0], hist.shape[1], int(hist[-1, 0] * 1000) if hist.shape[1] else 0)
        if key == self._tex_key and self._texture.isCreated():
            return True
        rows, cols = hist.shape
        units = np.vectorize(tc.db_to_unit)(hist).astype(np.float32)
        # Vectorized color mapping via lookup table built once per call.
        flat = units.ravel()
        colors = np.array([tc.intensity_color(float(v)).getRgb()[:3] for v in flat], dtype=np.uint8)
        rgba = colors.reshape(rows, cols, 3)
        rgba = np.dstack([rgba, np.full((rows, cols, 1), 255, dtype=np.uint8)])
        img = QImage(rgba.tobytes(), cols, rows, cols * 4, QImage.Format.Format_RGBA8888)
        # flipped() (Qt ≥6.12) sustituye al deprecated mirrored(False, True)
        flipped = img.flipped() if hasattr(img, "flipped") else img.mirrored(False, True)
        self._texture.setData(flipped)
        self._tex_key = key
        return self._texture.isCreated()

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000)
        if not self._upload():
            return
        quad = np.array(
            [
                (-1, -1, 0, 0),
                (1, -1, 1, 0),
                (1, 1, 1, 1),
                (-1, -1, 0, 0),
                (1, 1, 1, 1),
                (-1, 1, 0, 1),
            ],
            dtype=np.float32,
        )
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        self._vbo.allocate(quad.tobytes(), quad.nbytes)
        self._program.enableAttributeArray(0)
        self._program.enableAttributeArray(1)
        self._program.setAttributeBuffer(0, _GL_FLOAT, 0, 2, 16)
        self._program.setAttributeBuffer(1, _GL_FLOAT, 2 * 4, 2, 16)
        self._texture.bind(0)
        self._set_uniform_int("u_tex", 0)
        f.glDrawArrays(0x0004, 0, 6)
        self._texture.release()
        self._program.release()
        self._unbind_vao()

    def release(self) -> None:
        made = False
        try:
            made = self.makeCurrent()
            if self._texture is not None:
                self._texture.destroy()
                self._texture = None
        except Exception:
            pass
        finally:
            if made:
                try:
                    self.doneCurrent()
                except Exception:
                    pass
        super().release()


class WaterfallGLWidget(_GLBase):
    """Waterfall 3D: malla tiempo×frecuencia, altura = energía espectral real.

    Cámara orbital con arrastrar (yaw/pitch), rueda = zoom, doble clic = reset.
    Sin ninguna deformación decorativa.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.yaw = -0.6
        self.pitch = 0.9
        self.scale = 0.85
        self._index_vbo: QOpenGLBuffer | None = None
        self._index_count = 0
        self._index_shape: tuple[int, int] = (0, 0)
        self._last_pos = None
        self.frozen = False

    def reset_camera(self) -> None:
        self.yaw, self.pitch, self.scale = -0.6, 0.9, 0.85
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._last_pos = event.position()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._last_pos is None:
            return
        d = event.position() - self._last_pos
        self._last_pos = event.position()
        self.yaw += d.x() * 0.01
        self.pitch = float(np.clip(self.pitch + d.y() * 0.01, -0.2, 1.45))
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._last_pos = None

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.scale = float(
            np.clip(self.scale * (1.1 if event.angleDelta().y() > 0 else 0.9), 0.3, 2.5)
        )
        self.update()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.reset_camera()

    def initializeGL(self) -> None:  # noqa: N802
        # Qt garantiza el contexto GL current dentro de initializeGL/paintGL:
        # no se anidan makeCurrent/doneCurrent (rompen el estado que gestiona Qt).
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        f.glEnable(0x0BD0)  # GL_DEPTH_TEST
        if self._make_program("waterfall.vert", "waterfall.frag", _VS_2D, _FS):
            self._make_vbo()
            idx = QOpenGLBuffer(QOpenGLBuffer.Type.IndexBuffer)
            if idx.create():
                idx.setUsagePattern(QOpenGLBuffer.UsagePattern.DynamicDraw)
                self._index_vbo = idx

    def _build_mesh(self) -> tuple[np.ndarray, np.ndarray]:
        hist = self.history if self.history is not None else np.zeros((0, 0), dtype=np.float32)
        if hist.size == 0:
            return np.zeros((0, 6), dtype=np.float32), np.zeros(0, dtype=np.uint32)
        rows_all = min(len(hist), 64)
        data = hist[-rows_all:]
        rows, cols = data.shape
        verts = np.empty((rows * cols, 6), dtype=np.float32)
        for ri in range(rows):
            tz = -1.0 + 2.0 * ri / max(rows - 1, 1)
            for ci in range(cols):
                u = tc.db_to_unit(float(data[ri, ci]))
                fx = -1.0 + 2.0 * ci / max(cols - 1, 1)
                r, g, b = _rgb(u)
                verts[ri * cols + ci] = (fx, u * 0.85, tz, r, g, b)
        indices: list[int] = []
        for ri in range(rows - 1):
            for ci in range(cols - 1):
                a = ri * cols + ci
                b, c, d = a + 1, a + cols, a + cols + 1
                indices += [a, c, b, b, c, d]
        # Triángulos expandidos en CPU: glDrawElements vía QOpenGLFunctions
        # no dibuja en este entorno (verificado); drawArrays sí.
        expanded = verts[np.asarray(indices, dtype=np.intp)]
        return expanded, np.zeros(0, dtype=np.uint32)

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None or self._index_vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000 | 0x0100)  # COLOR | DEPTH
        if self.frozen:
            return
        verts, indices = self._build_mesh()
        if verts.size == 0:
            return
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        self._vbo.allocate(verts.tobytes(), verts.nbytes)
        stride = 6 * 4
        self._program.enableAttributeArray(0)
        self._program.enableAttributeArray(1)
        self._program.setAttributeBuffer(0, _GL_FLOAT, 0, 3, stride)
        self._program.setAttributeBuffer(1, _GL_FLOAT, 3 * 4, 3, stride)
        if indices.size:
            self._index_vbo.bind()
            self._index_vbo.allocate(indices.tobytes(), indices.nbytes)
        else:
            self._index_vbo.bind()
        self._set_uniform_float("u_yaw", float(self.yaw))
        self._set_uniform_float("u_pitch", float(self.pitch))
        self._set_uniform_float("u_scale", float(self.scale))
        if indices.size:
            f.glDrawElements(0x0004, len(indices), 0x1405, ctypes.c_void_p(0))
        else:
            f.glDrawArrays(0x0004, 0, len(verts))
        self._program.release()
        self._unbind_vao()

    def release(self) -> None:
        made = False
        try:
            made = self.makeCurrent()
            if self._index_vbo is not None:
                self._index_vbo.destroy()
                self._index_vbo = None
        except Exception:
            pass
        finally:
            if made:
                try:
                    self.doneCurrent()
                except Exception:
                    pass
        super().release()


class _OrbitCamera:
    """Cámara orbital mínima reutilizada por los widgets del Dashboard (F15).

    yaw/pitch por instancia (con valores por clase por defecto), rueda de
    zoom y doble clic para resetear, igual que el waterfall.
    """

    yaw = -0.62
    pitch = 0.62
    scale = 0.95
    _last_pos = None

    def reset_camera(self) -> None:
        self.yaw, self.pitch, self.scale = -0.62, 0.62, 0.95
        self.update()  # type: ignore[attr-defined]

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._last_pos = event.position()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._last_pos is None:
            return
        d = event.position() - self._last_pos
        self._last_pos = event.position()
        self.yaw += d.x() * 0.01
        self.pitch = float(np.clip(self.pitch + d.y() * 0.01, -0.2, 1.45))

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.scale = float(
            np.clip(self.scale * (1.1 if event.angleDelta().y() > 0 else 0.9), 0.3, 2.5)
        )

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._last_pos = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.reset_camera()

    def _set_orbit_uniforms(self) -> None:
        assert self._program is not None  # type: ignore[attr-defined]
        self._set_uniform_float("u_yaw", float(self.yaw))  # type: ignore[attr-defined]
        self._set_uniform_float("u_pitch", float(self.pitch))  # type: ignore[attr-defined]
        self._set_uniform_float("u_scale", float(self.scale))  # type: ignore[attr-defined]
        # u_aspect: corrección de perspectiva según el tamaño del widget.
        aspect = float(self.width()) / float(max(self.height(), 1))  # type: ignore[attr-defined]
        self._set_uniform_float("u_aspect", aspect)  # type: ignore[attr-defined]

    def _set_uniform(self, name: str, value: float) -> None:
        assert self._program is not None  # type: ignore[attr-defined]
        self._set_uniform_float(name, float(value))  # type: ignore[attr-defined]

    def _bind_pos_color_3d(self) -> None:
        prog = self._program  # type: ignore[attr-defined]
        assert prog is not None and self._vbo is not None  # type: ignore[attr-defined]
        stride = 6 * 4
        prog.enableAttributeArray(0)
        prog.enableAttributeArray(1)
        prog.setAttributeBuffer(0, _GL_FLOAT, 0, 3, stride)  # GL_FLOAT
        prog.setAttributeBuffer(1, _GL_FLOAT, 3 * 4, 3, stride)

    def _bind_pos_color_normal_3d(self) -> None:
        prog = self._program  # type: ignore[attr-defined]
        assert prog is not None and self._vbo is not None  # type: ignore[attr-defined]
        stride = 9 * 4
        prog.enableAttributeArray(0)
        prog.enableAttributeArray(1)
        prog.enableAttributeArray(2)
        prog.setAttributeBuffer(0, _GL_FLOAT, 0, 3, stride)
        prog.setAttributeBuffer(1, _GL_FLOAT, 3 * 4, 3, stride)
        prog.setAttributeBuffer(2, _GL_FLOAT, 6 * 4, 3, stride)

    def _bind_pos_color_alpha_3d(self) -> None:
        prog = self._program  # type: ignore[attr-defined]
        assert prog is not None and self._vbo is not None  # type: ignore[attr-defined]
        stride = 7 * 4
        prog.enableAttributeArray(0)
        prog.enableAttributeArray(1)
        prog.enableAttributeArray(2)
        prog.setAttributeBuffer(0, _GL_FLOAT, 0, 3, stride)
        prog.setAttributeBuffer(1, _GL_FLOAT, 3 * 4, 3, stride)
        prog.setAttributeBuffer(2, _GL_FLOAT, 6 * 4, 1, stride)


class FftColumnsGLWidget(_OrbitCamera, _GLBase):
    """Dashboard F15: «ciudad 3D» de columnas FFT (análogo a ColumnLayer).

    Los bins logarítmicos se disponen en una rejilla urbana de 32×4 sobre un
    suelo con rejilla (shader `u_grid`); altura, color y normales salen del
    dBFS real del snapshot, con perspectiva real y un haz aditivo sobre el
    bin pico. La cámara deriva muy despacio mientras suena.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._last_peak_bin = -1

    def update_data(self, snapshot, history=None) -> None:  # noqa: ANN001
        super().update_data(snapshot, history)
        if snapshot is not None and len(snapshot.dbfs):
            self._last_peak_bin = int(np.argmax(np.asarray(snapshot.dbfs, dtype=np.float64)))

    def initializeGL(self) -> None:  # noqa: N802
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        f.glEnable(0x0BD0)  # GL_DEPTH_TEST
        if self._make_program("columns.vert", "columns.frag", _VS_2D, _FS):
            self._make_vbo()

    @staticmethod
    def _box(
        rows: list[tuple[float, ...]],
        x0: float,
        x1: float,
        z0: float,
        z1: float,
        base: float,
        top: float,
        rgb: tuple[float, float, float],
    ) -> None:
        r, g, b = rgb
        # (v0, v1, v2, v3, normal)
        quads = [
            ((x0, top, z0), (x1, top, z0), (x1, top, z1), (x0, top, z1), (0.0, 1.0, 0.0)),
            ((x0, base, z1), (x1, base, z1), (x1, top, z1), (x0, top, z1), (0.0, 0.0, 1.0)),
            ((x1, base, z0), (x1, base, z1), (x1, top, z1), (x1, top, z0), (1.0, 0.0, 0.0)),
            ((x0, base, z1), (x0, base, z0), (x0, top, z0), (x0, top, z1), (-1.0, 0.0, 0.0)),
            ((x1, base, z0), (x0, base, z0), (x0, top, z0), (x1, top, z0), (0.0, 0.0, -1.0)),
        ]
        for q0, q1, q2, q3, normal in quads:
            for q in (q0, q1, q2, q0, q2, q3):
                rows.append((*q, r, g, b, *normal))

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000 | 0x0100)  # COLOR | DEPTH
        snap = self.snapshot
        if snap is None or len(snap.dbfs) == 0:
            return
        if snap.rms_linear > 1e-6:
            self.yaw += 0.0022  # rotación ambiental lentísima, solo si hay señal
        base = -0.85
        gx_count = 32
        pitch_x = 3.4 / gx_count
        pitch_z = 0.42
        bw = pitch_x * 0.74
        bd = pitch_z * 0.68
        rows: list[tuple[float, ...]] = []
        peak_i = int(np.argmax(np.asarray(snap.dbfs, dtype=np.float64)))
        peak_box: tuple[float, float, float, float, float] | None = None
        for i, db in enumerate(snap.dbfs):
            u = tc.db_to_unit(float(db))
            top = base + max(u, 0.004) * 1.7
            gx, gz = i % gx_count, i // gx_count
            cx = -1.7 + (gx + 0.5) * pitch_x
            cz = -0.63 + (gz + 0.5) * pitch_z
            box = (cx - bw / 2, cx + bw / 2, cz - bd / 2, cz + bd / 2, top)
            self._box(rows, *box[:4], base, top, _rgb(u))
            if i == peak_i:
                peak_box = box
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        self._set_orbit_uniforms()
        # Suelo con rejilla (mismo programa, u_grid=1).
        self._set_uniform("u_grid", 1.0)
        floor = np.asarray(
            [
                (-3.4, base - 0.002, -2.2, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0),
                (3.4, base - 0.002, -2.2, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0),
                (3.4, base - 0.002, 2.2, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0),
                (-3.4, base - 0.002, -2.2, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0),
                (3.4, base - 0.002, 2.2, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0),
                (-3.4, base - 0.002, 2.2, 1.0, 1.0, 1.0, 0.0, 1.0, 0.0),
            ],
            dtype=np.float32,
        )
        self._vbo.allocate(floor.tobytes(), floor.nbytes)
        self._bind_pos_color_normal_3d()
        f.glDrawArrays(0x0004, 0, len(floor))  # GL_TRIANGLES
        # Ciudad de columnas.
        self._set_uniform("u_grid", 0.0)
        verts = np.asarray(rows, dtype=np.float32)
        self._vbo.allocate(verts.tobytes(), verts.nbytes)
        self._bind_pos_color_normal_3d()
        f.glDrawArrays(0x0004, 0, len(verts))  # GL_TRIANGLES
        # Haz aditivo sobre el bin pico (energía real dominante).
        if peak_box is not None and tc.db_to_unit(float(snap.dbfs[peak_i])) > 0.05:
            x0, x1, z0, z1, top = peak_box
            beam_rows: list[tuple[float, ...]] = []
            grow = 0.35
            self._box(
                beam_rows,
                x0 + grow * (x1 - x0),
                x1 - grow * (x1 - x0),
                z0 + grow * (z1 - z0),
                z1 - grow * (z1 - z0),
                top,
                top + 0.85,
                (0.55, 0.35, 1.1),
            )
            beam = np.asarray(beam_rows, dtype=np.float32)
            f.glEnable(0x0BE2)  # GL_BLEND
            f.glBlendFunc(0x0302, 0x0001)  # SRC_ALPHA, ONE
            self._vbo.allocate(beam.tobytes(), beam.nbytes)
            self._bind_pos_color_normal_3d()
            f.glDrawArrays(0x0004, 0, len(beam))
            f.glDisable(0x0BE2)
        self._program.release()
        self._unbind_vao()


class ParticlesGLWidget(_OrbitCamera, _GLBase):
    """Dashboard F15: partículas (análogo a ScatterplotLayer) con mezcla aditiva.

    Tres capas salidas del PCM final: la forma de onda actual, dos estelas
    con las formas de onda de los dos frames anteriores realmente recibidos
    (atenuadas y desplazadas en profundidad) y un anillo espectral trasero
    con un punto por bin (radio = dBFS). Nada decorativo ni inventado.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._last_point_count = 0
        self._wave_history: list[np.ndarray] = []

    def update_data(self, snapshot, history=None) -> None:  # noqa: ANN001
        super().update_data(snapshot, history)
        if snapshot is not None and snapshot.waveform.size:
            self._wave_history.append(np.asarray(snapshot.waveform, dtype=np.float64).copy())
            self._wave_history = self._wave_history[-3:]

    def initializeGL(self) -> None:  # noqa: N802
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        f.glEnable(0x0BE2)  # GL_BLEND
        f.glBlendFunc(0x0302, 0x0001)  # SRC_ALPHA, ONE (aditivo)
        if self._make_program("particles.vert", "particles.frag", _VS_2D, _FS):
            self._make_vbo()

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000)
        snap = self.snapshot
        if snap is None:
            return
        if snap.rms_linear > 1e-6:
            self.yaw += 0.0025
        rows: list[tuple[float, float, float, float, float, float, float]] = []
        # Estelas: frames anteriores primero (más tenues), actual al final.
        for age, wave in enumerate(reversed(self._wave_history)):
            if wave.size == 0:
                continue
            fade = 1.0 / (age + 1)
            idx = np.linspace(0, wave.size - 1, min(wave.size, 512)).astype(int)
            grad = np.gradient(np.clip(wave, -1.0, 1.0))
            xs = -1.0 + 2.0 * idx / max(wave.size - 1, 1)
            for k, i in enumerate(idx):
                a = abs(float(wave[i]))
                r, g, b = _rgb(min(1.0, a * 1.6))
                rows.append(
                    (
                        float(xs[k]),
                        float(np.clip(wave[i], -1.0, 1.0)) * 1.05,
                        float(np.clip(grad[i], -1.0, 1.0)) * 0.7 - 0.22 * age,
                        r * fade,
                        g * fade,
                        b * fade,
                        (0.35 + a) * fade,
                    )
                )
        if len(snap.dbfs):
            n = len(snap.dbfs)
            for i, db in enumerate(snap.dbfs):
                u = tc.db_to_unit(float(db))
                if u > 0.02:
                    # Anillo espectral trasero: ángulo = bin, radio = energía.
                    ang = (i / n) * 2.0 * np.pi - np.pi / 2
                    rad = 0.5 + u * 0.55
                    r, g, b = _rgb(u)
                    rows.append(
                        (
                            float(np.cos(ang) * rad * 1.25),
                            float(np.sin(ang) * rad * 0.6),
                            -0.55,
                            r,
                            g,
                            b,
                            0.45 + u * 1.4,
                        )
                    )
                if u > 0.6:
                    r, g, b = _rgb(u)
                    rows.append((-1.0 + 2.0 * (i + 0.5) / n, -0.85 + u * 1.7, 0.3, r, g, b, 1.8))
        self._last_point_count = len(rows)
        if not rows:
            return
        corners = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))
        quad_rows: list[tuple[float, ...]] = []
        for row in rows:
            for cx, cy in corners:
                quad_rows.append((*row, cx, cy))
        verts = np.asarray(quad_rows, dtype=np.float32)
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        self._vbo.allocate(verts.tobytes(), verts.nbytes)
        stride = 9 * 4
        self._program.enableAttributeArray(0)
        self._program.enableAttributeArray(1)
        self._program.enableAttributeArray(2)
        self._program.enableAttributeArray(3)
        self._program.setAttributeBuffer(0, _GL_FLOAT, 0, 3, stride)
        self._program.setAttributeBuffer(1, _GL_FLOAT, 3 * 4, 3, stride)
        self._program.setAttributeBuffer(2, _GL_FLOAT, 6 * 4, 1, stride)
        self._program.setAttributeBuffer(3, _GL_FLOAT, 7 * 4, 2, stride)
        self._set_orbit_uniforms()
        self._set_uniform_float("u_point_size", float(max(3.0, self.height() * 0.045)))
        dpr = float(self.devicePixelRatio())
        self._set_uniform_vec2("u_viewport", self.width() * dpr, self.height() * dpr)
        f.glDrawArrays(0x0004, 0, len(verts))
        self._program.release()
        self._unbind_vao()


class RibbonGLWidget(_OrbitCamera, _GLBase):
    """Dashboard F15: osciloscopio como cinta 3D (análogo a PathLayer).

    La altura de la cinta es la muestra PCM real (comprimida a ±0,55 para
    dejar sitio a la cortina de energía hacia la base y su reflejo especular
    atenuado). El ancho se estrecha en los extremos por geometría.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._last_point_count = 0

    def initializeGL(self) -> None:  # noqa: N802
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        f.glEnable(0x0BD0)  # GL_DEPTH_TEST
        f.glEnable(0x0BE2)  # GL_BLEND
        f.glBlendFunc(0x0302, 0x0303)  # SRC_ALPHA, ONE_MINUS_SRC_ALPHA
        if self._make_program("ribbon.vert", "ribbon.frag", _VS_2D, _FS):
            self._make_vbo()

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000 | 0x0100)  # COLOR | DEPTH
        snap = self.snapshot
        if snap is None or snap.waveform.size == 0:
            self._last_point_count = 0
            return
        if snap.rms_linear > 1e-6:
            self.yaw += 0.002
        wave = np.asarray(snap.waveform, dtype=np.float64)
        idx = np.linspace(0, wave.size - 1, min(wave.size, 256)).astype(int)
        n = len(idx)
        self._last_point_count = n
        err = QColor(tc.ERROR) if snap.clipping else None
        base_y = -0.62
        body: list[tuple[float, float, float, float, float, float, float]] = []
        curtain: list[tuple[float, float, float, float, float, float, float]] = []
        pairs: list[tuple[tuple[float, ...], tuple[float, ...]]] = []
        refl_pairs: list[tuple[tuple[float, ...], tuple[float, ...]]] = []
        for k, i in enumerate(idx):
            t = k / max(n - 1, 1)
            x = -1.45 + 2.9 * t
            sample = float(np.clip(wave[i], -1.0, 1.0))
            y = sample * 0.55
            taper = max(0.05, float(np.sqrt(max(np.sin(np.pi * (k + 0.5) / n), 0.0))))
            hw = 0.22 * taper
            if err is not None:
                r, g, b = err.redF(), err.greenF(), err.blueF()
            else:
                r, g, b = _rgb(0.25 + 0.75 * t)
                amp = 0.4 + 0.6 * abs(sample)
                r, g, b = r * amp, g * amp, b * amp
            pairs.append(((x, y, -hw, r, g, b, 0.95), (x, y, hw, r, g, b, 0.95)))
            # Reflejo bajo la base (misma muestra, atenuada).
            ry = base_y - (sample + 1.0) * 0.16
            refl_pairs.append(
                (
                    (x, ry, -hw, r * 0.3, g * 0.3, b * 0.3, 0.3),
                    (x, ry, hw, r * 0.3, g * 0.3, b * 0.3, 0.3),
                )
            )
        for (a0, a1), (b0, b1) in zip(pairs[:-1], pairs[1:], strict=False):
            body += [a0, a1, b1, a0, b1, b0]
            # Cortina: del borde inferior de la cinta a la base, alfa decreciente.
            a_bot = (a0[0], base_y, a0[2], a0[3] * 0.5, a0[4] * 0.5, a0[5] * 0.5, 0.02)
            b_bot = (b0[0], base_y, b0[2], b0[3] * 0.5, b0[4] * 0.5, b0[5] * 0.5, 0.02)
            a_top = (a0[0], a0[1], a0[2], a0[3], a0[4], a0[5], 0.3)
            b_top = (b0[0], b0[1], b0[2], b0[3], b0[4], b0[5], 0.3)
            curtain += [a_bot, b_bot, b_top, a_bot, b_top, a_top]
        for (a0, a1), (b0, b1) in zip(refl_pairs[:-1], refl_pairs[1:], strict=False):
            body += [a0, a1, b1, a0, b1, b0]
        if not body:
            return
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        for rows in (curtain, body):
            if not rows:
                continue
            verts = np.asarray(rows, dtype=np.float32)
            self._vbo.allocate(verts.tobytes(), verts.nbytes)
            self._bind_pos_color_alpha_3d()
            self._set_orbit_uniforms()
            f.glDrawArrays(0x0004, 0, len(verts))  # GL_TRIANGLES
        self._program.release()
        self._unbind_vao()


class History3DGLWidget(_OrbitCamera, _GLBase):
    """Dashboard pág. 2: historia espectral 3D en bandas que fluyen.

    Cada una de las últimas 24 filas reales de la historia FFT es una cinta
    (misma geometría que la cinta del osciloscopio, reutilizando sus shaders)
    desplazada en profundidad por edad y con alfa decreciente: al llegar
    frames nuevos, las bandas se desplazan hacia atrás en continuo.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._last_row_count = 0

    def initializeGL(self) -> None:  # noqa: N802
        f = self.context().functions()
        f.glClearColor(*QColor(tc.BACKGROUND).getRgbF())
        f.glEnable(0x0BD0)  # GL_DEPTH_TEST
        f.glEnable(0x0BE2)  # GL_BLEND
        f.glBlendFunc(0x0302, 0x0303)  # SRC_ALPHA, ONE_MINUS_SRC_ALPHA
        if self._make_program("ribbon.vert", "ribbon.frag", _VS_2D, _FS):
            self._make_vbo()

    def paintGL(self) -> None:  # noqa: N802
        if self._program is None or self._vbo is None:
            return
        f = self.context().functions()
        f.glClear(0x4000 | 0x0100)
        snap = self.snapshot
        hist = self.history
        if hist is not None and hist.ndim == 2 and hist.shape[0] >= 1 and hist.shape[1] >= 2:
            data = np.asarray(hist[-24:], dtype=np.float64)
        elif snap is not None and len(snap.dbfs) >= 2:
            data = np.asarray(snap.dbfs, dtype=np.float64)[None, :]
        else:
            self._last_row_count = 0
            return
        self._last_row_count = int(data.shape[0])
        if snap is not None and snap.rms_linear > 1e-6:
            self.yaw += 0.002
        rows_n, cols = data.shape
        idx = np.linspace(0, cols - 1, min(cols, 96)).astype(int)
        err = QColor(tc.ERROR) if snap is not None and snap.clipping else None
        rows: list[tuple[float, ...]] = []
        for age in range(rows_n):
            row = data[rows_n - 1 - age]
            fade = 1.0 - age / max(rows_n, 1)
            alpha = 0.15 + 0.8 * fade
            zc = 0.55 - age * 0.075
            hw = 0.03
            pairs: list[tuple[tuple[float, ...], tuple[float, ...]]] = []
            for k, i in enumerate(idx):
                u = tc.db_to_unit(float(row[i]))
                t = k / max(len(idx) - 1, 1)
                x = -1.45 + 2.9 * t
                y = (u - 0.5) * 1.15
                if err is not None and age == 0:
                    r, g, b = err.redF(), err.greenF(), err.blueF()
                else:
                    r, g, b = _rgb(u)
                    amp = 0.35 + 0.65 * u
                    r, g, b = r * amp, g * amp, b * amp
                pairs.append(((x, y, zc - hw, r, g, b, alpha), (x, y, zc + hw, r, g, b, alpha)))
            for (a0, a1), (b0, b1) in zip(pairs[:-1], pairs[1:], strict=False):
                rows += [a0, a1, b1, a0, b1, b0]
        if not rows:
            return
        verts = np.asarray(rows, dtype=np.float32)
        self._bind_vao()
        self._program.bind()
        self._vbo.bind()
        self._vbo.allocate(verts.tobytes(), verts.nbytes)
        self._bind_pos_color_alpha_3d()
        self._set_orbit_uniforms()
        f.glDrawArrays(0x0004, 0, len(verts))
        self._program.release()
        self._unbind_vao()


def create_chart(kind: str, use_opengl: bool, parent=None):
    """Factory única: GL si hay contexto válido; QPainter en caso contrario."""
    from . import fallback

    if use_opengl:
        mapping = {
            "spectrum": SpectrumGLWidget,
            "waveform": WaveformGLWidget,
            "spectrogram": SpectrogramGLWidget,
            "waterfall": WaterfallGLWidget,
            "columns3d": FftColumnsGLWidget,
            "particles": ParticlesGLWidget,
            "ribbon": RibbonGLWidget,
            "history3d": History3DGLWidget,
        }
        cls = mapping.get(kind)
        if cls is not None:
            return cls(parent)
    fb = {
        "spectrum": fallback.SpectrumWidget,
        "waveform": fallback.WaveformWidget,
        "spectrogram": fallback.SpectrogramWidget,
        "waterfall": fallback.WaterfallWidget,
        "eq": fallback.EqWidget,
        "meters": fallback.LevelMeters,
        "columns3d": fallback.FftColumnsWidget,
        "particles": fallback.ParticlesWidget,
        "ribbon": fallback.RibbonWidget,
        "history3d": fallback.SpectrumHistoryWidget,
    }
    cls = fb.get(kind, fallback.SpectrumWidget)
    return cls(parent)
