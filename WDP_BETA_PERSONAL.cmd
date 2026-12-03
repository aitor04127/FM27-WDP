@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0;%~dp0codigo\menu_0982;%~dp0codigo\motor_y_escritores;%~dp0dependencias\fmsave_01410"
python -B control_beta.py --personal %*
set "RC=%ERRORLEVEL%"
pause
exit /b %RC%
