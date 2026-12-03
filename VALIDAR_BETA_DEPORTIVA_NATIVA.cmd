@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0dependencias\fmsave_01410"
python -B -m unittest -v test_beta_deportiva test_beta_anual_nativa test_beta_copia_girona test_diagnosticar_poblacion_historica test_recuperar_persistencia_deportiva
if errorlevel 1 goto failed
pushd "codigo\motor_y_escritores\native_source" || goto failed
cargo test --locked -p wdp-annual-preflight --features sports-copy-trial --target-dir target/deportiva
if errorlevel 1 goto rust_failed
cargo build --locked -p wdp-annual-preflight --features sports-copy-trial --target-dir target/deportiva
if errorlevel 1 goto rust_failed
popd
echo PASS: pruebas y compilacion deportiva. Sin acceso a FM.
pause
exit /b 0
:rust_failed
popd
:failed
echo FAIL: no ejecutar el ensayo.
pause
exit /b 1
