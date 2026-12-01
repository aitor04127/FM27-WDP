@echo off
setlocal
cd /d "%~dp0"
echo Requiere Python 3.12 o posterior. Instala fmsave y su dependencia Zstandard.
echo Se usa el mismo Python que INSTALAR.cmd. pip puede acceder a PyPI.
set /p OK=Escribe DEPENDENCIAS para continuar: 
if /i not "%OK%"=="DEPENDENCIAS" exit /b 0
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m pip install "%~dp0fmsave-0.14.10-py3-none-any.whl"
) else (
  python -m pip install "%~dp0fmsave-0.14.10-py3-none-any.whl"
)
pause
