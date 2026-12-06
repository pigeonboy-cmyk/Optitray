@echo off
rem Starts OptiTray without a console window. Add --debug to see logs and enable DevTools.
if "%~1"=="--debug" (
  "%~dp0.venv\Scripts\python.exe" "%~dp0OptiTray.pyw" %*
) else (
  start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0OptiTray.pyw" %*
)
