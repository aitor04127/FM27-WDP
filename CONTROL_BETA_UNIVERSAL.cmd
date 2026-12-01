@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0dependencias\fmsave_01410"
python -B control_beta.py %*
pause
