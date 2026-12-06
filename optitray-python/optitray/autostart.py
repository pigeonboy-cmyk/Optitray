"""'Start with Windows' via the per-user Run key (no admin rights needed)."""

from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
VALUE = 'OptiTray'


def command(entry: Path) -> str:
    """The packaged OptiTray.exe, or pythonw.exe (no console) from the same venv + launcher."""
    if getattr(sys, 'frozen', False):
        return f'"{Path(sys.executable)}"'
    exe = Path(sys.executable)
    pythonw = exe.with_name('pythonw.exe')
    if pythonw.exists():
        exe = pythonw
    return f'"{exe}" "{entry}"'


def is_enabled(entry: Path) -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, VALUE)
    except OSError:
        return False
    return str(value).strip().lower() == command(entry).lower()


def set_enabled(entry: Path, enabled: bool) -> None:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, VALUE, 0, winreg.REG_SZ, command(entry))
        else:
            try:
                winreg.DeleteValue(key, VALUE)
            except FileNotFoundError:
                pass
