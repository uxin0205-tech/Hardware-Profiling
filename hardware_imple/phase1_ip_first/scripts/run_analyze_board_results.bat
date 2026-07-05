@echo off
setlocal
set "ROOT=%~dp0.."
if "%~1"=="" (
  echo Usage: scripts\run_analyze_board_results.bat smoke reports\phase1_board_smoke_results.json
  echo Usage: scripts\run_analyze_board_results.bat verify reports\phase1_board_verify_results.json
  exit /b 1
)
if "%~2"=="" (
  echo Missing JSON path
  exit /b 1
)
python "%ROOT%\scripts\analyze_board_overlay_results.py" "%~2" --expect "%~1"
exit /b %ERRORLEVEL%
