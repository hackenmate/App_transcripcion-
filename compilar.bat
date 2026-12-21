@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  call instalar.bat --ci
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" descargar_modelos.py
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean VozLocal.spec
if errorlevel 1 goto failed
robocopy "models" "dist\VozLocal\models" /e /xd ".cache" /xf "*.part" "*.incomplete" >nul
if errorlevel 8 goto failed
copy /y README.md "dist\VozLocal\LEEME.md" >nul
copy /y TERCEROS.md "dist\VozLocal\TERCEROS.md" >nul
if not exist "dist\VozLocal\VozLocal.exe" goto failed
echo.
echo Ejecutable creado: dist\VozLocal\VozLocal.exe
echo Conserva TODA la carpeta VozLocal, no solo el EXE.
echo Para un instalador grafico, ejecuta crear_instalador.bat.
if /i not "%~1"=="--ci" pause
exit /b 0
:failed
echo La compilacion fallo. Revisa los mensajes anteriores.
if /i not "%~1"=="--ci" pause
exit /b 1
