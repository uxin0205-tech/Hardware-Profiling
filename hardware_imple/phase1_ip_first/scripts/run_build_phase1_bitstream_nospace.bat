@echo off
setlocal
set "ROOT=%~dp0.."
set "VIVADO=C:\Xilinx\2025.1\Vivado\bin\vivado.bat"
if not exist "%ROOT%\reports" mkdir "%ROOT%\reports"

pushd "%ROOT%"
call "%VIVADO%" -mode batch -source "%ROOT%\scripts\build_phase1_bitstream_nospace.tcl" -notrace -log "%ROOT%\reports\build_phase1_bitstream_nospace.log" -journal "%ROOT%\reports\build_phase1_bitstream_nospace.jou"
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
