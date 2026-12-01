@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python instalar_integracion.py --restore
) else (
 py -3 instalar_integracion.py --restore
)
if errorlevel 1 echo ERROR. Copia el mensaje anterior.
pause
