@echo off
setlocal
cd /d "%~dp0"
title VozLocal - Instalacion inicial
echo =====================================
echo   VozLocal - Instalacion inicial
echo =====================================
py -3.11 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 (
  echo Instala Python 3.11 de 64 bits desde https://www.python.org/downloads/windows/
  echo Activa la opcion de instalar el lanzador py. Luego repite este paso.
  goto :error
)
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
  if errorlevel 1 goto :error
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error
".venv\Scripts\python.exe" descargar_modelos.py
if errorlevel 1 goto :error
echo.
echo Instalacion completa. Abre iniciar.bat para usar la app sin Internet.
if /i not "%~1"=="--ci" pause
exit /b 0
:error
echo.
echo La instalacion no se completo. Lee el error anterior y vuelve a intentarlo.
if /i not "%~1"=="--ci" pause
exit /b 1
