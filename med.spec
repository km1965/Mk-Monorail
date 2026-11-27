# -*- mode: python ; coding: utf-8 -*-
"""Specification PyInstaller pour MONORAIL ENGINEERING DESIGN - MED.

Build :
    .\\.venv\\Scripts\\python.exe -m PyInstaller --noconfirm --clean med.spec
"""

from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("matplotlib", includes=["mpl-data/**/*"])
datas += [("med/ui/style.qss", "med/ui"), ("docs/GUIDE_UTILISATEUR.md", "docs")]
datas += [("docs/ARCHITECTURE.md", "docs"), ("docs/ROADMAP.md", "docs")]
datas += [("assets/med_icon.png", "assets"), ("assets/med_icon.ico", "assets"), ("assets/med_icon.svg", "assets")]

hiddenimports = [
    "matplotlib.backends.backend_qtagg",
    "scipy.linalg",
    "scipy.optimize",
    "openpyxl.chart",
    "docx",
]

a = Analysis(
    ["run_med.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["PySide6.WebEngine", "PySide6.QtWebEngineCore"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MED",
    icon="assets/med_icon.ico",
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
    name="MED",
)
