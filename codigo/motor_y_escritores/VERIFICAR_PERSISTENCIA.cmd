@echo off
setlocal
cd /d "%~dp0"
if not exist persistencia_0974.py (
 echo Extrae este parche DENTRO de la carpeta 0971 con los parches anteriores.
 pause
 exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0verificar_persistencia_0975.py" %*
) else (
 py -3 "%~dp0verificar_persistencia_0975.py" %*
)
pause
