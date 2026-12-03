@echo off
setlocal
cd /d "%~dp0"
set "OUT=%TEMP%\WDP_beta_universal_%RANDOM%_%RANDOM%"
mkdir "%OUT%" || exit /b 1
pushd "codigo\motor_y_escritores\native_source" || exit /b 1
cargo test --locked -p wdp-annual-preflight --features registered-copy-trial > "%OUT%\test.log" 2>&1
set "RC=%ERRORLEVEL%"
type "%OUT%\test.log"
if not "%RC%"=="0" goto failed
findstr /c:"18 passed; 0 failed;" "%OUT%\test.log" >nul
if errorlevel 1 goto failed
cargo build --locked -p wdp-annual-preflight --features registered-copy-trial > "%OUT%\build.log" 2>&1
set "RC=%ERRORLEVEL%"
type "%OUT%\build.log"
if not "%RC%"=="0" goto failed
popd
echo COMPILACION OK. No se ha modificado FM27. Informes: %OUT%
pause
exit /b 0
:failed
popd
echo No continuar. Informes: %OUT%
pause
exit /b 1
