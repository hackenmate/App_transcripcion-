@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  call instalar.bat --ci
  if errorlevel 1 goto failed
)
echo Descargando paquetes para una instalacion posterior sin Internet...
".venv\Scripts\python.exe" -m pip download --only-binary=:all: -r requirements.txt -d wheelhouse
if errorlevel 1 goto failed
".venv\Scripts\python.exe" descargar_modelos.py
if errorlevel 1 goto failed
echo Preparacion terminada. Copia el proyecto COMPLETO con wheelhouse y models.
echo En el otro equipo Windows x64 con Python 3.11, abre instalar_sin_internet.bat.
pause
exit /b 0
:failed
echo No se pudo preparar el paquete. Comprueba la conexion y el espacio disponible.
pause
exit /b 1
