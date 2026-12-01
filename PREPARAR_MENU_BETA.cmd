@echo off
setlocal
cd /d "%~dp0"
set "OUT=%TEMP%\WDP_menu_candidato_%RANDOM%_%RANDOM%"
python -B preparar_menu_beta.py --output "%OUT%" %*
echo Informes: %OUT%
pause
