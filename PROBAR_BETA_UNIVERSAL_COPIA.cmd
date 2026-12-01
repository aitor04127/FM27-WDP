@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0dependencias\fmsave_01410"
echo SOLO COPIA: requiere carrera registrada, alcance confirmado y compilacion validada.
echo No ejecuta la actualizacion hasta que confirmes la copia dentro de FM.
set /p "OK=Escribe PROBAR COPIA para continuar: "
if not "%OK%"=="PROBAR COPIA" exit /b 1
python -B preflight_carrera.py --copy-trial %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
