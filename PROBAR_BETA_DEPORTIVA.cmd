@echo off
setlocal
cd /d "%~dp0"
python -B beta_deportiva.py %*
set "rc=%errorlevel%"
pause
exit /b %rc%
