# AcousticShield.spec — PyInstaller V3
# Un solo motor gráfico: QtOpenGL nativo + fallback QPainter (sin WebEngine/ECharts/Three).
# Incluye shaders GLSL y el tema; rutas relativas al repo.
import pathlib

from PyInstaller.utils.hooks import collect_submodules

root = pathlib.Path(SPEC).parent if "SPEC" in dir() else pathlib.Path.cwd()
viz = root / "src" / "visualization"
datas = [(str(viz / "shaders"), "src/visualization/shaders")]

hiddenimports = (
    collect_submodules("src.visualization")
    + collect_submodules("src.ui")
    + collect_submodules("src.audio")
    + [
        "PySide6.QtOpenGLWidgets",
        "PySide6.QtOpenGL",
    ]
)

excludes = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebChannel",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "pyqtgraph",
    # Recorte V3: el exe no incluye librosa/numba (features/decoder usan
    # fallback NumPy+SciPy/soundfile) ni la cadena pandas/sklearn/pyarrow.
    "librosa",
    "numba",
    "llvmlite",
    "pyarrow",
    "pandas",
    "matplotlib",
    "sklearn",
    "botocore",
    "boto3",
    "PIL",
    "pydub",
]

a = Analysis(
    ["main.py"],
    pathex=[str(root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AcousticShield",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AcousticShield",
)
