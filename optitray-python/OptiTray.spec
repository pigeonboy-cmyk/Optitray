# PyInstaller spec for OptiTray (one-folder build: dist\OptiTray\OptiTray.exe + _internal\).
# Run through scripts\build.py, which installs the pinned tools and writes build\version_info.txt.
# One-folder rather than one-file: starts faster, never unpacks to %TEMP%, and is flagged by
# antivirus tools far less often.
import os

ROOT = os.path.abspath(SPECPATH)
PKG = os.path.join(ROOT, 'optitray')

a = Analysis(
    [os.path.join(ROOT, 'OptiTray.pyw')],
    pathex=[ROOT, os.path.join(PKG, '_shims')],  # _shims provides proxy_tools for pywebview
    datas=[
        (os.path.join(PKG, 'web'), 'optitray/web'),
        (os.path.join(PKG, 'assets'), 'optitray/assets'),
    ],
    hiddenimports=[
        'proxy_tools',
        'webview.platforms.winforms',
        'webview.platforms.edgechromium',
        'webview.platforms.win32',
    ],
    excludes=[
        'tkinter', 'unittest', 'test',
        'webview.platforms.cef', 'webview.platforms.qt', 'webview.platforms.gtk',
        'webview.platforms.cocoa', 'webview.platforms.android',
        'cefpython3', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'qtpy', 'gi',
    ],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='OptiTray',
    icon=os.path.join(PKG, 'assets', 'icon.ico'),
    version=os.path.join(ROOT, 'build', 'version_info.txt'),
    console=False,
    disable_windowed_traceback=True,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name='OptiTray', upx=False)
