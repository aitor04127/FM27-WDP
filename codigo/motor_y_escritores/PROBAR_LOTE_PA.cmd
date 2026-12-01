@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0coordinador_0981.py"
) else (
 py -3 "%~dp0coordinador_0981.py"
)
if errorlevel 1 echo Control bloqueado por error. No se ejecuta escritor.
pause
