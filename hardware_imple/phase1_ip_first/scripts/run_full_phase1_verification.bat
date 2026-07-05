@echo off
setlocal
set "ROOT=%~dp0.."
python "%ROOT%\scripts\full_verify_phase1.py"
exit /b %ERRORLEVEL%
