@echo off
REM Launch Cross-Lingual Climatological Advisory Application on Python 3.12
set "orig_dir=%CD%"
cd /d "%~dp0"
python Main_Climate_Advisory.py
pause
cd /d "%orig_dir%"
