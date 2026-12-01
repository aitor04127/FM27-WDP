@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0preflight_0970.py"
) else (
 py -3 "%~dp0preflight_0970.py"
)
if errorlevel 1 echo Diagnostico bloqueado. Envia el informe igualmente.
pause
