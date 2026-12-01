@echo off
setlocal
cd /d "%~dp0"
python -B actualizar_menu_beta.py --observe-save-events %*
pause
