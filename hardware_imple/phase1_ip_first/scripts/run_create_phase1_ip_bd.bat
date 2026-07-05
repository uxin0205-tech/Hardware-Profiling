@echo off
setlocal
set "ROOT=%~dp0.."
set "VIVADO=C:\Xilinx\2025.1\Vivado\bin\vivado.bat"
if not exist "%ROOT%\reports" mkdir "%ROOT%\reports"

if not exist "%VIVADO%" (
  echo ERROR: Vivado not found at "%VIVADO%"
  exit /b 1
)

pushd "%ROOT%"
call "%VIVADO%" -mode batch -source "%ROOT%\scripts\create_phase1_ip_bd.tcl" -notrace -log "%ROOT%\reports\create_phase1_ip_bd.log" -journal "%ROOT%\reports\create_phase1_ip_bd.jou"
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
