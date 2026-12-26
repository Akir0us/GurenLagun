# -*- mode: python ; coding: utf-8 -*-
# Open-source PyInstaller --onedir spec for GurenLagun (keeps sources inspectable beside bundle).
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ICON_PATH = ROOT / 'assets' / 'icon.ico'

a = Analysis(
    [str(ROOT / 'run.py')],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / 'profiles'), 'profiles'),
        (str(ROOT / 'plugin'), 'plugin'),
        (str(ROOT / 'assets'), 'assets'),
    ],
    hiddenimports=[
        'organs.console.quick_bar',
        'organs.console.app_menu',
        'organs.console.settings_dialog',
        'organs.console.logs_dialog',
        'organs.console.routing_dialog',
        'organs.console.update_dialog',
        'organs.desktop_app',
        'organs.avatar.skin_antigravity',
        'organs.ide_bridge.agy_window_bridge',
        'pystray',
        'comtypes',
        'comtypes.client',
        'numpy',
    ],
    excludes=['PyQt5', 'PyQt6', 'torch', 'scipy', 'matplotlib'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='GurenLagun',
    icon=str(ICON_PATH) if ICON_PATH.is_file() else None,
    console=False,
    strip=False,
    upx=False,
)
coll = COLLECT(
    exe, a.binaries, a.zipfiles, a.datas,
    strip=False, upx=False,
    name='GurenLagun',
)
