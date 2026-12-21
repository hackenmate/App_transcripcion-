@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Ejecuta instalar.bat primero.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" main.py
