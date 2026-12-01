@echo off
setlocal
cd /d "%~dp0"
if not exist lote_pa_0976.py (
 echo Extrae este parche DENTRO de la carpeta 0971 con los parches anteriores.
 pause
 exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0verificar_lote_0979.py" %*
) else (
 py -3 "%~dp0verificar_lote_0979.py" %*
)
pause
