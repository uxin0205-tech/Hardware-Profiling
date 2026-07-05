@echo off
setlocal
cd /d "%~dp0\.."
python scripts\offline_board_overlay_test.py
exit /b %ERRORLEVEL%
