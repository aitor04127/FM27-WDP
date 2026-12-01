@echo off
setlocal
cd /d "%~dp0"
set "GAMES=%USERPROFILE%\Documents\Sports Interactive\Football Manager 27\games"
if not exist "%GAMES%\GIRONA_TEST_2028v086.fm" set /p "GAMES=Ruta completa de la carpeta games (sin comillas): "
where py >nul 2>nul
if errorlevel 1 (
 python "%~dp0inteligencia_desarrollo.py" "%GAMES%"
) else (
 py -3 "%~dp0inteligencia_desarrollo.py" "%GAMES%"
)
if errorlevel 1 echo ERROR. Copia el mensaje anterior para diagnostico.
pause
