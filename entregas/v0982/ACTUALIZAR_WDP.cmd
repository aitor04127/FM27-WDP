@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0instalar_0982.py"
) else (
 py -3 "%~dp0instalar_0982.py"
)
if errorlevel 1 echo ERROR - no continuar si hay un bloqueo.
pause
