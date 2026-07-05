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
call "%VIVADO%" -mode batch -source "%ROOT%\scripts\apply_phase1_bd_layout.tcl" -notrace -log "%ROOT%\reports\apply_phase1_bd_layout.log" -journal "%ROOT%\reports\apply_phase1_bd_layout.jou"
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
