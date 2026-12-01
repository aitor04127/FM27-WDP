@echo off
setlocal
cd /d "%~dp0"
if not exist ensayo_pa_0973.py (
 echo Extrae este parche DENTRO de la carpeta 0971 con el parche 0973.
 pause
 exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0persistencia_0974.py"
) else (
 py -3 "%~dp0persistencia_0974.py"
)
if errorlevel 1 echo Prueba no verificada. NO GUARDAR. Envia informe.
pause
