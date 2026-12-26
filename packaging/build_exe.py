"""Build open-source GurenLagun Windows launcher (.exe) with embedded icon and optional PyInstaller bundle."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CS_SRC = ROOT / 'packaging' / 'GurenLagunLauncher.cs'
OUT_EXE = ROOT / 'GurenLagun.exe'
ICON_ICO = ROOT / 'assets' / 'icon.ico'


def find_csc() -> pathlib.Path | None:
    which = shutil.which('csc.exe')
    if which:
        return pathlib.Path(which)
    fx = pathlib.Path(r'C:\Windows\Microsoft.NET\Framework64')
    if fx.is_dir():
        hits = sorted(fx.glob('v4*/csc.exe'), reverse=True)
        if hits:
            return hits[0]
    return None


def build_thin_launcher() -> int:
    csc = find_csc()
    if csc is None:
        print('ERROR: csc.exe not found (Windows .NET Framework 4.x required).')
        return 1
    cmd = [
        str(csc), '/nologo', '/target:winexe', '/optimize+',
        f'/out:{OUT_EXE}',
        '/r:System.Windows.Forms.dll',
    ]
    if ICON_ICO.is_file():
        cmd.append(f'/win32icon:{ICON_ICO}')
    cmd.append(str(CS_SRC))
    res = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if res.returncode == 0 and OUT_EXE.is_file():
        print(f'LAUNCHER_OK: {OUT_EXE} ({OUT_EXE.stat().st_size} bytes)')
        return 0
    return res.returncode or 1


def build_pyinstaller_onedir() -> int:
    cmd = [
        sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
        str(ROOT / 'packaging' / 'GurenLagun.spec'),
    ]
    res = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if res.returncode != 0:
        return res.returncode
    dist_src = ROOT / 'dist' / 'GurenLagun' / 'source_open'
    if dist_src.exists():
        shutil.rmtree(dist_src)
    dist_src.mkdir(parents=True, exist_ok=True)
    for rel in ('run.py', 'LICENSE', 'README.md', 'requirements.txt', 'core', 'organs', 'profiles', 'plugin', 'assets'):
        src = ROOT / rel
        dst = dist_src / rel
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        elif src.is_file():
            shutil.copy2(src, dst)
    print(f'PYINSTALLER_OK: {ROOT / "dist" / "GurenLagun"} (source_open/ included)')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description='Build GurenLagun open-source executables')
    ap.add_argument('--launcher-only', action='store_true', help='Build thin GurenLagun.exe launcher (open Python source)')
    ap.add_argument('--pyinstaller', action='store_true', help='Also build PyInstaller --onedir bundle with source_open/')
    args = ap.parse_args()
    rc = build_thin_launcher()
    if rc == 0 and args.pyinstaller:
        rc = build_pyinstaller_onedir()
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
