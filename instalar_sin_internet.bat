@echo off
setlocal
cd /d "%~dp0"
py -3.11 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 (
  echo Necesitas Python 3.11 x64 previamente instalado.
  goto failed
)
if not exist "wheelhouse" (
  echo Falta wheelhouse. Ejecuta preparar_offline.bat en un equipo conectado primero.
  goto failed
)
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install --no-index --find-links wheelhouse -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "from vozlocal import config; assert config.whisper_ready(config.DEFAULT_MODEL) and config.voice_ready(config.DEFAULT_VOICE), 'Faltan los modelos de IA'"
if errorlevel 1 goto failed
echo Listo. Ejecuta iniciar.bat sin conexion.
pause
exit /b 0
:failed
echo La instalacion offline no se completo. Lee el error anterior.
pause
exit /b 1
