# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec para empacotar zwmap Desktop como executável único (Windows)."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
APP_DIR = ROOT / "zwmap_desktop"
UI_DIR = APP_DIR / "ui"
ICON_PATH = UI_DIR / "assets" / "zwmap.ico"

datas = [
    (str(UI_DIR), "ui"),
]
binaries = []
hiddenimports = [
    "zwmap_ctx",
    "zwmap_ctx.cli",
    "zwmap_ctx.dxf_writer",
    "zwmap_ctx.layers",
    "zwmap_ctx.normalize",
    "zwmap_ctx.osm_fetch",
    "zwmap_ctx.preview",
    "zwmap_ctx.projection",
    "zwmap_ctx.report",
    "backend",
    "backend.api",
    "backend.coords",
    "backend.exporter",
    "backend.geocoder",
    "backend.importers",
    "shapefile",
    "matplotlib.backends.backend_agg",
]

for pkg in ("pyproj", "webview", "clr_loader", "pythonnet", "certifi"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# Coleta apenas dados essenciais de ezdxf e matplotlib (evita bloat desnecessário)
datas += collect_data_files("ezdxf")
hiddenimports += collect_submodules("zwmap_ctx")

a = Analysis(
    [str(APP_DIR / "app.py")],
    pathex=[str(APP_DIR), str(ROOT / "osm_context_dxf" / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={
        "matplotlib": {"backends": ["Agg"]},
    },
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide2", "PySide6", "IPython", "pytest"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="zwmap",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ICON_PATH) if ICON_PATH.exists() else None,
)
