@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0dependencias\fmsave_01410"
echo SOLO COPIA DEPORTIVA. Requiere validacion y compilacion previa.
set /p "OK=Escribe PROBAR COPIA DEPORTIVA para continuar: "
if not "%OK%"=="PROBAR COPIA DEPORTIVA" exit /b 1
python -B beta_anual_nativa.py %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
