@echo off
REM Launch Cozy Cross-Lingual Climatological Advisory Web Application
set "orig_dir=%CD%"
cd /d "%~dp0"
start "" http://127.0.0.1:5000
python web_app.py
pause
cd /d "%orig_dir%"
