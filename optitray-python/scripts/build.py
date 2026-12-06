"""Build OptiTray.exe and its distributables on Windows.

    py -3.13 scripts\\build.py            # full build
    py -3.13 scripts\\build.py --clean    # also recreate .venv-build from scratch

Steps (any failure stops the build):
  1. Dependency gate: scripts/check_deps.py on requirements.txt and requirements-build.txt
     (7-day age, yanked, known vulnerabilities, inactive projects, hashes). Needs internet.
  2. .venv-build: install both files with --require-hashes --no-deps --only-binary=:all:.
  3. Self-tests (tests/test_host.py).
  4. PyInstaller with OptiTray.spec -> dist\\OptiTray\\OptiTray.exe (one-folder, windowed).
  5. Check the bundle holds the WebView2 / pythonnet DLLs and the popup files.
  6. Optional code signing (see "Signing" in README.md).
  7. dist\\OptiTray-<ver>-portable.zip, and dist\\OptiTray-Setup-<ver>.exe if NSIS is installed.
  8. dist\\SHA256SUMS.txt
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / '.venv-build'
VPY = VENV / 'Scripts' / 'python.exe'
BUILD = ROOT / 'build'
DIST = ROOT / 'dist'
APP = 'OptiTray'
PIP = ['--disable-pip-version-check', '--no-input']

# Files that must be inside the bundle for the app to start.
REQUIRED = [
    'OptiTray.exe',
    '_internal/optitray/web/index.html',
    '_internal/optitray/web/bridge.js',
    '_internal/optitray/web/calc.js',
    '_internal/optitray/assets/icon.ico',
    '_internal/webview/lib/Microsoft.Web.WebView2.Core.dll',
    '_internal/webview/lib/Microsoft.Web.WebView2.WinForms.dll',
    '_internal/pythonnet/runtime/Python.Runtime.dll',
]


def step(msg: str) -> None:
    print(f'\n== {msg}', flush=True)


def run(*cmd, **kw) -> None:
    shown = ' '.join(str(c) for c in cmd)
    secret = os.environ.get('SIGN_PFX_PASSWORD')
    if secret:
        shown = shown.replace(secret, '***')
    print('>', shown, flush=True)
    subprocess.run([str(c) for c in cmd], check=True, cwd=ROOT, **kw)


def version() -> str:
    text = (ROOT / 'optitray' / '__init__.py').read_text(encoding='utf-8')
    return re.search(r"__version__ = '([^']+)'", text).group(1)


def write_version_info(ver: str) -> Path:
    nums = (list(map(int, re.findall(r'\d+', ver))) + [0, 0, 0, 0])[:4]
    t = tuple(nums)
    BUILD.mkdir(exist_ok=True)
    path = BUILD / 'version_info.txt'
    path.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{APP}'),
      StringStruct('FileDescription', '{APP} optics calculators'),
      StringStruct('FileVersion', '{ver}'),
      StringStruct('InternalName', '{APP}'),
      StringStruct('LegalCopyright', 'GPL-3.0-only'),
      StringStruct('OriginalFilename', '{APP}.exe'),
      StringStruct('ProductName', '{APP}'),
      StringStruct('ProductVersion', '{ver}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""", encoding='utf-8')
    return path


# ---------------------------------------------------------------------------- signing

def signtool() -> str | None:
    found = shutil.which('signtool')
    if found:
        return found
    kits = Path(os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)')) / 'Windows Kits' / '10' / 'bin'
    candidates = sorted(kits.glob('10.*/x64/signtool.exe'), reverse=True)
    return str(candidates[0]) if candidates else None


def sign_args() -> list[str] | None:
    """signtool arguments from SIGN_CERT_SHA1 (cert store) or SIGN_PFX (+ SIGN_PFX_PASSWORD)."""
    ts = os.environ.get('SIGN_TIMESTAMP_URL', 'http://timestamp.digicert.com')
    base = ['sign', '/fd', 'SHA256'] + ([] if ts == 'none' else ['/tr', ts, '/td', 'SHA256'])
    if os.environ.get('SIGN_CERT_SHA1'):
        return base + ['/sha1', os.environ['SIGN_CERT_SHA1']]
    if os.environ.get('SIGN_PFX'):
        extra = ['/p', os.environ['SIGN_PFX_PASSWORD']] if os.environ.get('SIGN_PFX_PASSWORD') else []
        return base + ['/f', os.environ['SIGN_PFX']] + extra
    return None


def sign(path: Path) -> bool:
    args, tool = sign_args(), signtool()
    if not args:
        if os.environ.get('SIGN_REQUIRED') == '1':
            raise SystemExit('SIGN_REQUIRED=1 but no SIGN_CERT_SHA1 or SIGN_PFX is set')
        print(f'(unsigned) {path.name}')
        return False
    if not tool:
        raise SystemExit('signing requested but signtool.exe was not found (install the Windows SDK)')
    subprocess.run([tool, *args, str(path)], check=True)
    return True


# ---------------------------------------------------------------------------- packaging

def makensis() -> str | None:
    found = shutil.which('makensis')
    if found:
        return found
    for env in ('ProgramFiles(x86)', 'ProgramFiles'):
        p = Path(os.environ.get(env, '')) / 'NSIS' / 'makensis.exe'
        if p.is_file():
            return str(p)
    return None


def zip_dir(src: Path, out: Path) -> None:
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(src.rglob('*')):
            if f.is_file():
                z.write(f, Path(APP) / f.relative_to(src))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description='Build OptiTray.exe, portable zip and installer')
    ap.add_argument('--clean', action='store_true', help='recreate .venv-build')
    ap.add_argument('--skip-dep-check', action='store_true',
                    help='skip the online dependency gate (not for release builds)')
    ap.add_argument('--no-installer', action='store_true', help='skip the NSIS installer')
    args = ap.parse_args()

    if sys.platform != 'win32':
        raise SystemExit('Build on Windows: PyInstaller cannot cross-compile a Windows exe.')
    if not (3, 11) <= sys.version_info[:2] <= (3, 14):
        raise SystemExit('Use Python 3.11 to 3.14 (3.13 recommended).')
    ver = version()
    print(f'Building {APP} {ver} with Python {sys.version.split()[0]}')

    step('1/8 dependency gate')
    reqs = [ROOT / 'requirements.txt', ROOT / 'requirements-build.txt']
    if args.skip_dep_check:
        print('skipped (--skip-dep-check)')
    else:
        run(sys.executable, '-I', ROOT / 'scripts' / 'check_deps.py', *reqs)

    step('2/8 build environment')
    if args.clean and VENV.exists():
        shutil.rmtree(VENV)
    if not VPY.exists():
        run(sys.executable, '-m', 'venv', VENV)
    req_args = [x for r in reqs for x in ('-r', r)]
    run(VPY, '-m', 'pip', 'install', *PIP, '--require-hashes', '--no-deps', '--only-binary=:all:', *req_args)

    step('3/8 self-tests')
    run(VPY, '-m', 'unittest', 'discover', '-s', 'tests', '-q')

    step('4/8 PyInstaller')
    write_version_info(ver)
    out = DIST / APP
    if out.exists():
        shutil.rmtree(out)
    run(VPY, '-m', 'PyInstaller', ROOT / 'OptiTray.spec', '--noconfirm', '--clean',
        '--distpath', DIST, '--workpath', BUILD / 'pyinstaller', '--log-level', 'WARN')

    step('5/8 verify bundle')
    missing = [p for p in REQUIRED if not (out / p).is_file()]
    if missing:
        raise SystemExit('bundle is missing: ' + ', '.join(missing))
    size = sum(f.stat().st_size for f in out.rglob('*') if f.is_file())
    print(f'ok, {size / 1e6:.1f} MB in {out}')

    step('6/8 code signing')
    signed = sign(out / f'{APP}.exe')

    step('7/8 portable zip and installer')
    for old in DIST.glob(f'{APP}-*'):
        old.unlink()
    portable = DIST / f'{APP}-{ver}-portable.zip'
    zip_dir(out, portable)
    print('wrote', portable.name)
    artifacts = [portable]
    nsis = None if args.no_installer else makensis()
    if nsis:
        setup = DIST / f'{APP}-Setup-{ver}.exe'
        defines = [f'/DAPP_NAME={APP}', f'/DAPP_VERSION={ver}', f'/DSRC_DIR={out}',
                   f'/DOUT_FILE={setup}', f'/DICON={ROOT / "optitray" / "assets" / "icon.ico"}']
        if signed:
            cmd = subprocess.list2cmdline([signtool(), *sign_args(), '%1'])
            defines.append(f'/DSIGN_CMD={cmd}')
        run(nsis, '/V2', *defines, ROOT / 'scripts' / 'installer.nsi')
        artifacts.append(setup)
    elif not args.no_installer:
        print('NSIS not found: installer skipped (install NSIS 3.08+ to build OptiTray-Setup.exe)')

    step('8/8 checksums')
    sums = DIST / 'SHA256SUMS.txt'
    sums.write_text(''.join(f'{sha256(a)}  {a.name}\n' for a in artifacts), encoding='utf-8')
    print(sums.read_text(encoding='utf-8'))
    print('Done:', ', '.join(str(a.relative_to(ROOT)) for a in artifacts),
          '(signed)' if signed else '(unsigned)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
