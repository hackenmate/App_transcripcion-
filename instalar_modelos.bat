@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ejecuta instalar.bat primero.
  pause
  exit /b 1
)
echo.
echo 1 - Modelos recomendados (base + voz Mexico)
echo 2 - Mayor precision (small + voces Mexico y Espana)
echo 3 - Todos los modelos y todas las voces
echo 4 - Cancelar
choice /c 1234 /n /m "Selecciona una opcion: "
if errorlevel 4 exit /b 0
if errorlevel 3 goto all
if errorlevel 2 goto precision
".venv\Scripts\python.exe" descargar_modelos.py
goto finish
:precision
".venv\Scripts\python.exe" descargar_modelos.py --whisper small --voices es_MX-ald-medium es_ES-davefx-medium
goto finish
:all
".venv\Scripts\python.exe" descargar_modelos.py --whisper tiny base small --voices es_MX-ald-medium es_ES-davefx-medium en_US-lessac-medium
:finish
if errorlevel 1 (
  echo No se pudo finalizar la descarga. Comprueba la conexion y reintenta.
  pause
  exit /b 1
)
echo Listo. Actualiza el estado de modelos desde Configuracion.
pause
