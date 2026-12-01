@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python instalar_0978.py %*
) else (
 py -3 instalar_0978.py %*
)
if errorlevel 1 echo ERROR. Copia el mensaje anterior. Si acceso denegado, ejecuta como administrador.
pause
