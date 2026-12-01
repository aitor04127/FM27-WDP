@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0preparar_escritor_0971.py"
) else (
 py -3 "%~dp0preparar_escritor_0971.py"
)
if errorlevel 1 echo Compilacion bloqueada. Envia el log igualmente.
pause
