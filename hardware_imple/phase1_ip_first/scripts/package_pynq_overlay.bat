@echo off
setlocal
set "ROOT=%~dp0.."
set "EXPORT=%ROOT%\export"
set "PYNQ=%ROOT%\pynq"
set "DEPLOY=%EXPORT%\pynq_overlay"

if not exist "%EXPORT%\phase1_ip_bd.bit" (
  echo Missing %EXPORT%\phase1_ip_bd.bit
  exit /b 1
)
if not exist "%EXPORT%\phase1_ip_bd.hwh" (
  echo Missing %EXPORT%\phase1_ip_bd.hwh
  exit /b 1
)
if not exist "%PYNQ%\phase1_overlay_smoke.py" (
  echo Missing %PYNQ%\phase1_overlay_smoke.py
  exit /b 1
)
if not exist "%PYNQ%\phase1_overlay_bringup.py" (
  echo Missing %PYNQ%\phase1_overlay_bringup.py
  exit /b 1
)
if not exist "%PYNQ%\phase1_board_overlay_verify.py" (
  echo Missing %PYNQ%\phase1_board_overlay_verify.py
  exit /b 1
)

if not exist "%DEPLOY%" mkdir "%DEPLOY%"
copy /Y "%EXPORT%\phase1_ip_bd.bit" "%DEPLOY%\phase1_ip_bd.bit" >nul
copy /Y "%EXPORT%\phase1_ip_bd.hwh" "%DEPLOY%\phase1_ip_bd.hwh" >nul
copy /Y "%PYNQ%\phase1_overlay_smoke.py" "%DEPLOY%\phase1_overlay_smoke.py" >nul
copy /Y "%PYNQ%\phase1_overlay_bringup.py" "%DEPLOY%\phase1_overlay_bringup.py" >nul
copy /Y "%PYNQ%\phase1_board_overlay_verify.py" "%DEPLOY%\phase1_board_overlay_verify.py" >nul

echo PHASE1_PYNQ_OVERLAY_PACKAGE_DONE %DEPLOY%
exit /b 0
