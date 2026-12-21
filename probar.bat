@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ejecuta instalar.bat primero.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m unittest discover -s tests -v
if errorlevel 1 goto failed
".venv\Scripts\python.exe" main.py --smoke-test
if errorlevel 1 goto failed
echo Pruebas completadas.
if /i not "%~1"=="--ci" pause
exit /b 0
:failed
echo Una prueba fallo. Revisa el mensaje anterior.
if /i not "%~1"=="--ci" pause
exit /b 1
