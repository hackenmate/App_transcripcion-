@echo off
setlocal
cd /d "%~dp0"
if not exist "dist\VozLocal\VozLocal.exe" (
  call compilar.bat --ci
  if errorlevel 1 goto failed
)
set "COMPILER=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%COMPILER%" set "COMPILER=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%COMPILER%" (
  echo Instala Inno Setup 6 desde https://jrsoftware.org/isdl.php y vuelve a ejecutar.
  goto failed
)
"%COMPILER%" VozLocal.iss
if errorlevel 1 goto failed
echo Instalador generado en instalador\VozLocal-Setup-x64.exe
if /i not "%~1"=="--ci" pause
exit /b 0
:failed
echo No se pudo crear el instalador.
if /i not "%~1"=="--ci" pause
exit /b 1
