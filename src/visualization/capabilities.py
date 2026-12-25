"""Capacidades gráficas V3: probe OpenGL 3.3 Core + decisión de fallback."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class GLCapabilities:
    use_opengl: bool
    use_fallback: bool
    version: str = ""
    vendor: str = ""
    renderer: str = ""
    reason: str = ""

    def summary(self) -> str:
        if self.use_opengl:
            return f"OpenGL {self.version} · {self.renderer or self.vendor}"
        return f"Fallback QPainter ({self.reason})"


def _probe_real() -> GLCapabilities:
    try:
        from PySide6.QtGui import QOpenGLContext, QSurfaceFormat

        fmt = QSurfaceFormat()
        fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        fmt.setVersion(3, 3)
        fmt.setDepthBufferSize(24)
        ctx = QOpenGLContext()
        ctx.setFormat(fmt)
        if not ctx.create():
            return GLCapabilities(False, True, reason="no se pudo crear el contexto OpenGL")
        f = ctx.format()
        ver = f"{f.majorVersion()}.{f.minorVersion()}"
        gl = ctx.functions()
        vendor = renderer = ""
        try:
            from PySide6.QtOpenGL import QOpenGLVersionFunctionsFactory

            fn = QOpenGLVersionFunctionsFactory.get(ctx)
            if fn is not None:
                vendor = fn.glGetString(0x1F00).decode("utf-8", "replace")  # GL_VENDOR
                renderer = fn.glGetString(0x1F01).decode("utf-8", "replace")  # GL_RENDERER
        except Exception:
            pass
        del gl
        major_ok = f.majorVersion() >= 3 and f.minorVersion() >= 3
        if major_ok:
            return GLCapabilities(True, False, ver, vendor, renderer)
        return GLCapabilities(
            False, True, ver, vendor, renderer, reason=f"contexto OpenGL {ver} < 3.3"
        )
    except Exception as exc:  # noqa: BLE001 - el probe nunca debe romper la app
        return GLCapabilities(False, True, reason=f"error de probe: {exc}")


def probe(force_fallback: bool | None = None) -> GLCapabilities:
    """Decide el renderer. `force_fallback` (o env AS_FORCE_FALLBACK=1) fuerza QPainter."""
    if force_fallback is None:
        force_fallback = os.environ.get("AS_FORCE_FALLBACK", "") == "1"
    if force_fallback:
        return GLCapabilities(False, True, reason="forzado por configuración/entorno")
    return _probe_real()


def apply_surface_format() -> None:
    """Fija el QSurfaceFormat por defecto (3.3 Core) antes de crear widgets GL."""
    from PySide6.QtGui import QSurfaceFormat

    fmt = QSurfaceFormat()
    fmt.setRenderableType(QSurfaceFormat.RenderableType.OpenGL)
    fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    fmt.setVersion(3, 3)
    fmt.setDepthBufferSize(24)
    fmt.setSamples(4)
    QSurfaceFormat.setDefaultFormat(fmt)
