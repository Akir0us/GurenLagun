"""Build open-source GurenLagun Windows launcher (.exe), PyInstaller bundle, ZIP & 1-click Setup.exe."""
from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import __version__  # noqa: E402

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


def _copy_open_tree(dst: pathlib.Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for rel in (
        'run.py', 'LICENSE', 'README.md', 'RELEASES.md', '.env.example',
        'requirements.txt', 'core', 'organs', 'profiles', 'plugin', 'assets', 'packaging',
    ):
        src = ROOT / rel
        target = dst / rel
        if src.is_dir():
            shutil.copytree(src, target, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        elif src.is_file():
            shutil.copy2(src, target)


def build_pyinstaller_onedir() -> int:
    cmd = [
        sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
        str(ROOT / 'packaging' / 'GurenLagun.spec'),
    ]
    res = subprocess.run(cmd, cwd=str(ROOT), check=False)
    if res.returncode != 0:
        return res.returncode
    bundle_dir = ROOT / 'dist' / 'GurenLagun'
    _copy_open_tree(bundle_dir / 'source_open')
    for rel in ('LICENSE', 'README.md', 'RELEASES.md', '.env.example'):
        if (ROOT / rel).is_file():
            shutil.copy2(ROOT / rel, bundle_dir / rel)
    for rel in ('assets', 'plugin'):
        dst = bundle_dir / rel
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(ROOT / rel, dst)
    for inst in ('Install_GurenLagun.bat', 'Install_GurenLagun.ps1'):
        shutil.copy2(ROOT / 'packaging' / inst, bundle_dir / inst)
    print(f'PYINSTALLER_OK: {bundle_dir} (source_open/ + installer scripts included)')
    return 0


def _zip_directory(src_dir: pathlib.Path, zip_path: pathlib.Path, wrap_root: str = '') -> None:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(src_dir.rglob('*')):
            if p.is_file():
                rel = p.relative_to(src_dir)
                arc = (pathlib.Path(wrap_root) / rel) if wrap_root else rel
                zf.write(p, arc.as_posix())


def build_installer() -> int:
    bundle_dir = ROOT / 'dist' / 'GurenLagun'
    if not (bundle_dir / 'GurenLagun.exe').is_file():
        rc = build_pyinstaller_onedir()
        if rc != 0:
            return rc

    ver = __version__.strip()
    zip_out = ROOT / 'dist' / f'GurenLagun_v{ver}_win64.zip'
    _zip_directory(bundle_dir, zip_out, wrap_root='GurenLagun')
    print(f'PORTABLE_ZIP_OK: {zip_out} ({zip_out.stat().st_size} bytes)')

    iexpress = shutil.which('iexpress.exe') or r'C:\Windows\System32\iexpress.exe'
    if not pathlib.Path(iexpress).is_file():
        print('WARN: iexpress.exe not found; skipping SFX Setup.exe build.')
        return 0

    sfx_dir = ROOT / 'build' / 'sfx'
    if sfx_dir.exists():
        shutil.rmtree(sfx_dir)
    sfx_dir.mkdir(parents=True, exist_ok=True)

    payload_zip = sfx_dir / 'GurenLagun_payload.zip'
    _zip_directory(bundle_dir, payload_zip, wrap_root='')

    cmd_path = sfx_dir / 'Install_SFX.cmd'
    cmd_path.write_text(
        '@echo off\r\n'
        'setlocal\r\n'
        'set "STAGE=%TEMP%\\GurenLagun_setup_%RANDOM%"\r\n'
        'echo Unpacking GurenLagun...\r\n'
        'powershell.exe -NoProfile -ExecutionPolicy Bypass -Command '
        '"Expand-Archive -LiteralPath \'%~dp0GurenLagun_payload.zip\' -DestinationPath \'%STAGE%\' -Force; '
        '& \'%STAGE%\\Install_GurenLagun.ps1\'; exit $LASTEXITCODE"\r\n'
        'set "RC=%errorlevel%"\r\n'
        'if exist "%STAGE%" rmdir /s /q "%STAGE%" >nul 2>&1\r\n'
        'if not "%RC%"=="0" (\r\n'
        '  echo Installation error %RC%.\r\n'
        '  pause\r\n'
        '  exit /b %RC%\r\n'
        ')\r\n'
        'exit /b 0\r\n',
        encoding='ascii',
    )

    setup_exe = ROOT / 'dist' / f'GurenLagun_v{ver}_Setup.exe'
    if setup_exe.exists():
        setup_exe.unlink()

    sed_path = sfx_dir / 'GurenLagun_Setup.sed'
    sed_text = (
        '[Version]\n'
        'Class=IEXPRESS\n'
        'SEDVersion=3\n'
        '[Options]\n'
        'PackagePurpose=InstallApp\n'
        'ShowInstallProgramWindow=1\n'
        'HideExtractAnimation=0\n'
        'UseLongFileName=1\n'
        'InsideCompressed=0\n'
        'CAB_FixedSize=0\n'
        'CAB_ResvCodeSigning=0\n'
        'RebootMode=N\n'
        'InstallPrompt=%InstallPrompt%\n'
        'DisplayLicense=%DisplayLicense%\n'
        'FinishMessage=%FinishMessage%\n'
        'TargetName=%TargetName%\n'
        'FriendlyName=%FriendlyName%\n'
        'AppLaunched=%AppLaunched%\n'
        'PostInstallCmd=%PostInstallCmd%\n'
        'AdminQuietInstCmd=%AdminQuietInstCmd%\n'
        'UserQuietInstCmd=%UserQuietInstCmd%\n'
        'SourceFiles=SourceFiles\n'
        '[Strings]\n'
        'InstallPrompt=\n'
        'DisplayLicense=\n'
        'FinishMessage=\n'
        f'TargetName={setup_exe}\n'
        f'FriendlyName=GurenLagun v{ver} Setup\n'
        'AppLaunched=cmd.exe /c Install_SFX.cmd\n'
        'PostInstallCmd=<None>\n'
        'AdminQuietInstCmd=\n'
        'UserQuietInstCmd=\n'
        'FILE0="Install_SFX.cmd"\n'
        'FILE1="GurenLagun_payload.zip"\n'
        '[SourceFiles]\n'
        f'SourceFiles0={sfx_dir}\n'
        '[SourceFiles0]\n'
        '%FILE0%=\n'
        '%FILE1%=\n'
    )
    sed_path.write_text(sed_text, encoding='cp1251', errors='replace')
    res = subprocess.run([str(iexpress), '/N', '/Q', str(sed_path)], cwd=str(sfx_dir), check=False)
    if res.returncode == 0 and setup_exe.is_file():
        print(f'SETUP_EXE_OK: {setup_exe} ({setup_exe.stat().st_size} bytes)')
        return 0
    print(f'ERROR: iexpress exited with {res.returncode}')
    return res.returncode or 1


def main() -> int:
    ap = argparse.ArgumentParser(description='Build GurenLagun open-source executables & installer')
    ap.add_argument('--launcher-only', action='store_true', help='Build thin GurenLagun.exe launcher (open Python source)')
    ap.add_argument('--pyinstaller', action='store_true', help='Also build PyInstaller --onedir bundle with source_open/')
    ap.add_argument('--installer', action='store_true', help='Build portable ZIP and 1-click Windows Setup.exe')
    args = ap.parse_args()
    rc = build_thin_launcher()
    if rc == 0 and (args.pyinstaller or args.installer):
        rc = build_pyinstaller_onedir()
    if rc == 0 and args.installer:
        rc = build_installer()
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
