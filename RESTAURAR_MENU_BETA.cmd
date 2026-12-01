@echo off
setlocal
cd /d "%~dp0"
python -B instalar_menu_beta.py --restore %*
pause
