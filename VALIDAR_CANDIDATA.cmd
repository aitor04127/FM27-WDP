@echo off
setlocal
cd /d "%~dp0"
set "OUT=%TEMP%\WDP_validacion_%RANDOM%_%RANDOM%"
python -B validar_release.py --rust --output "%OUT%"
echo Informe: %OUT%\release_report.json
pause
