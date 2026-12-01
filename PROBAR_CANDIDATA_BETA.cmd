@echo off
setlocal
cd /d "%~dp0"
set "OUT=%TEMP%\WDP_beta_compilar_%RANDOM%_%RANDOM%"
mkdir "%OUT%" || exit /b 1
pushd "codigo\motor_y_escritores\native_source" || exit /b 1
cargo test --locked -p wdp-annual-preflight --features disposable-trial > "%OUT%\test.log" 2>&1
set "RC=%ERRORLEVEL%"
type "%OUT%\test.log"
if not "%RC%"=="0" goto failed
findstr /c:"15 passed; 0 failed;" "%OUT%\test.log" >nul
if errorlevel 1 goto failed
cargo build --locked -p wdp-annual-preflight --features disposable-trial > "%OUT%\build.log" 2>&1
set "RC=%ERRORLEVEL%"
type "%OUT%\build.log"
if not "%RC%"=="0" goto failed
popd
echo COMPILACION OK. No se ha modificado FM27.
echo Abre FM27, carga GIRONA_TEST_2028v086.fm y WDP - Temporada.
echo Desactiva autoguardado. No avances ni guardes. Solo se ensayara una copia desechable.
set /p "OK=Escribe PREPARAR COPIA para continuar: "
if not "%OK%"=="PREPARAR COPIA" exit /b 1
python -B beta_copia_girona.py
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
:failed
popd
echo No continuar. Informes: %OUT%
pause
exit /b 1
