@echo off
setlocal
set "ROOT=%~dp0.."
python "%ROOT%\scripts\verify_phase1_contract.py"
exit /b %ERRORLEVEL%
