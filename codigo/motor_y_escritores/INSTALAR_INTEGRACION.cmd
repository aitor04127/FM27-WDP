@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python instalar_integracion.py 
) else (
 py -3 instalar_integracion.py 
)
if errorlevel 1 echo ERROR. Copia el mensaje anterior.
pause
