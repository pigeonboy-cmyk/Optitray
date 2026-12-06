@echo off
rem Builds dist\OptiTray\OptiTray.exe, dist\OptiTray-<ver>-portable.zip and (with NSIS)
rem dist\OptiTray-Setup-<ver>.exe. Extra arguments go to scripts\build.py (--clean, --no-installer).
setlocal
cd /d "%~dp0"
set "PY=python"
where py >nul 2>&1 && set "PY=py -3"
py -3.13 -c "" >nul 2>&1 && set "PY=py -3.13"
%PY% scripts\build.py %*
exit /b %errorlevel%
