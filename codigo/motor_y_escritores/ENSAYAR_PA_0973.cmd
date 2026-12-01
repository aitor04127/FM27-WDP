@echo off
setlocal
cd /d "%~dp0"
if not exist preflight_0970.py (
 echo Extrae el parche DENTRO de la carpeta de la v0.9.71 ya compilada.
 pause
 exit /b 1
)
if not exist wdp-ensayo-0971.exe (
 echo Falta el escritor compilado de la v0.9.71. No se inicia el ensayo.
 pause
 exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0ensayo_pa_0973.py"
) else (
 py -3 "%~dp0ensayo_pa_0973.py"
)
if errorlevel 1 echo Ensayo bloqueado o no confirmado. NO GUARDAR. Envia el informe.
pause
