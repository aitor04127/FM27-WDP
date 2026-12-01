@echo off
setlocal
cd /d "%~dp0"
set "GAMES=%USERPROFILE%\Documents\Sports Interactive\Football Manager 27\games"
set "OLD=%GAMES%\GIRONA_TEST_MUNDIAL_v086.fm"
set "CUR=%GAMES%\GIRONA_TEST_2028v086.fm"
set /p "MODE=Usar guardados de prueba Girona? (S/N): "
if /i not "%MODE%"=="S" goto manual
if exist "%OLD%" if exist "%CUR%" goto run
:manual
set /p "OLD=Ruta completa del guardado inicial (sin comillas): "
set /p "CUR=Ruta completa del guardado final (sin comillas): "
:run
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0alcance_configurable.py" "%OLD%" "%CUR%"
) else (
 py -3 "%~dp0alcance_configurable.py" "%OLD%" "%CUR%"
)
if errorlevel 1 echo ERROR. Copia el mensaje anterior para diagnostico.
pause
