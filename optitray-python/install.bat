@echo off
rem OptiTray setup: creates .venv next to this file, installs the pinned, hash-checked
rem dependencies, runs the self-tests and adds a Start menu shortcut. Safe to run again.
rem Uses the newest Python 3 the py launcher finds (3.11 or newer).
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -3 -m venv .venv 2>nul || python -m venv .venv || goto :nopython
)
".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 11) else 1)" || goto :badver

echo Installing dependencies (exact versions, hashes required, wheels only)...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-input --require-hashes --no-deps --only-binary=:all: -r requirements.txt || goto :fail

echo Running self-tests...
".venv\Scripts\python.exe" -m unittest discover -s tests -q || goto :fail

powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\make-shortcut.ps1" -Root "%CD%" || echo Shortcut not created (OptiTray.bat still works).

echo.
echo Done. Start OptiTray from the Start menu, or run OptiTray.bat.
exit /b 0

:nopython
echo Python 3 (3.11 or newer) was not found. Install it from python.org (tick "Add python.exe to PATH"), then run this again.
exit /b 1
:badver
echo .venv uses an unsupported Python version. Delete the .venv folder and run this again with Python 3.11 or newer.
exit /b 1
:fail
echo Setup failed, see the messages above.
echo If pip found no matching wheel, this Python is newer than the pinned packages support yet: install the previous Python 3 release as well, delete .venv and run: py -3.X -m venv .venv  (then run this again).
exit /b 1
