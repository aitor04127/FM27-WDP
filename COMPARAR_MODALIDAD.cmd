@echo off
setlocal
cd /d "%~dp0"
echo WDP - comparacion de modalidades, solo lectura.
echo No carga ni modifica partidas en FM. No avance ninguna fecha.
echo.
set "WDP_SAVES=%USERPROFILE%\Documents\Sports Interactive\Football Manager 27\games"
set "WDP_A=%WDP_SAVES%\WDP_MODO_A.fm"
set "WDP_B=%WDP_SAVES%\WDP_MODO_B.fm"
set "WDP_C=%WDP_SAVES%\WDP_MODO_C.fm"
if not exist "%WDP_A%" (
  set /p "WDP_A=Arrastra WDP_MODO_A.fm y pulsa Enter: "
)
if not exist "%WDP_B%" (
  set /p "WDP_B=Arrastra WDP_MODO_B.fm y pulsa Enter: "
)
if not exist "%WDP_C%" (
  set /p "WDP_C=Arrastra WDP_MODO_C.fm y pulsa Enter: "
)
set "WDP_A=%WDP_A:"=%"
set "WDP_B=%WDP_B:"=%"
set "WDP_C=%WDP_C:"=%"
if not exist "%WDP_A%" goto missing
if not exist "%WDP_B%" goto missing
if not exist "%WDP_C%" goto missing
if exist "modalidad_resultado.json" (
  echo Ya existe modalidad_resultado.json. Conservalo con otro nombre antes de repetir.
  goto end
)
py -3.14 -B "codigo\menu_0982\comparar_modalidad.py" "%WDP_A%" "%WDP_B%" "%WDP_C%" 755 "modalidad_resultado.json"
if errorlevel 1 (
  echo No se completo la comparacion. Conserva el mensaje de error.
) else (
  echo Envia modalidad_resultado.json. No se ha modificado ningun guardado.
)
goto end
:missing
echo Falta uno o mas de los tres guardados de prueba.
:end
pause
