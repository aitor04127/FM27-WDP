@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 instalar.py
) else (
  python instalar.py
)
if errorlevel 1 echo Instalacion no completada. Envia el mensaje o instalacion_0949.log si existe.
pause
