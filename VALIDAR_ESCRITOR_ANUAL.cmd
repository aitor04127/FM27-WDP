@echo off
setlocal
cd /d "%~dp0"
set "OUT=%TEMP%\WDP_escritor_anual_%RANDOM%_%RANDOM%"
mkdir "%OUT%" || exit /b 1
pushd "codigo\motor_y_escritores\native_source" || exit /b 1
cargo test --locked -p wdp-annual-preflight annual_write::tests > "%OUT%\rust_escritor_test.log" 2>&1
set "RC=%ERRORLEVEL%"
type "%OUT%\rust_escritor_test.log"
if not "%RC%"=="0" goto failed
findstr /c:"7 passed; 0 failed;" "%OUT%\rust_escritor_test.log" >nul
if errorlevel 1 goto failed
cargo build --locked -p wdp-annual-preflight > "%OUT%\rust_escritor_build.log" 2>&1
set "RC=%ERRORLEVEL%"
type "%OUT%\rust_escritor_build.log"
if not "%RC%"=="0" goto failed
echo PASS: siete pruebas nuevas y compilacion. Sin acceso a FM27.
set "RC=0"
goto done
:failed
echo FAIL: revisar logs. No ejecutar el juego para esta prueba.
set "RC=1"
:done
popd
echo Informes: %OUT%
pause
exit /b %RC%
