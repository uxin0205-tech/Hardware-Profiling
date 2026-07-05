@echo off
setlocal

set "ROOT=%~dp0.."
set "VIVADO_BIN=C:\Xilinx\2025.1\Vivado\bin"
set "SIM_DIR=%ROOT%\reports\xsim_work"

if not exist "%VIVADO_BIN%\xvlog.bat" (
  echo ERROR: Vivado xvlog.bat not found at "%VIVADO_BIN%\xvlog.bat"
  exit /b 1
)

if not exist "%SIM_DIR%" mkdir "%SIM_DIR%"
pushd "%SIM_DIR%"

call "%VIVADO_BIN%\xvlog.bat" --incr --relax ^
  "%ROOT%\rtl\axis_frame_generator.v" ^
  "%ROOT%\rtl\axis_protocol_checker.v" ^
  "%ROOT%\rtl\preprocess_stub.v" ^
  "%ROOT%\rtl\tensor_formatter_stub.v" ^
  "%ROOT%\rtl\double_buffer_manager.v" ^
  "%ROOT%\rtl\dummy_dpu_consumer.v" ^
  "%ROOT%\rtl\phase1_mvp_top.v" ^
  "%ROOT%\sim\tb_phase1_mvp.v"
if errorlevel 1 exit /b 1

call "%VIVADO_BIN%\xelab.bat" --incr --relax tb_phase1_mvp -snapshot tb_phase1_mvp
if errorlevel 1 exit /b 1

call "%VIVADO_BIN%\xsim.bat" tb_phase1_mvp -runall -log "%ROOT%\reports\phase1_xsim.log"
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
