# Phase 1 Integration Report

## 1. 實際建立 / 修改檔案

新增獨立 MVP 目錄 `phase1_mvp/`，包含：

- `rtl/axis_frame_generator.v`
- `rtl/axis_protocol_checker.v`
- `rtl/preprocess_stub.v`
- `rtl/tensor_formatter_stub.v`
- `rtl/double_buffer_manager.v`
- `rtl/dummy_dpu_consumer.v`
- `rtl/phase1_mvp_top.v`
- `sim/tb_phase1_mvp.v`
- `scripts/run_phase1_sim.bat`
- `scripts/run_phase1_sim.tcl`
- `docs/phase1_architecture.md`
- `docs/phase1_verification_plan.md`
- `reports/phase1_integration_report.md`

## 2. Defender sub session 做了什麼

Defender 建立了 Verilog / Verilog-2001 優先的 simulation-first MVP。設計重點是 AXI4-Stream valid-ready 正確性、frame boundary 可檢查、tensor byte write 可追蹤、double-buffer ownership 明確，以及 dummy DPU 消費延遲可調。

## 3. Attacker sub session 做了什麼

Attacker 在 `tb_phase1_mvp.v` 補了正常路徑、random/long backpressure、reset during frame、slow consumer、buffer reset recovery，以及兩組錯誤注入：

- 惡意 AXIS stream：missing `TUSER`、mid-line `TUSER`、early `TLAST`。
- 惡意 buffer manager access：未 consume 先 done、tensor address overflow。

這些錯誤注入必須被 checker 偵測到，否則 testbench 會 fail。

## 4. 攻防過程中的主要爭點

- Scaler 不做真演算法：目前 `preprocess_stub` 只產生 deterministic output stream，保留未來換成 Xilinx VProcSys/Scaler 的介面位置。
- No-drop policy：consumer 太慢時用 upstream backpressure，不丟 frame。
- NHWC first：第一版只實作 NHWC contiguous byte write，NCHW 留待後續。
- DDR stub：目前只驗證 base address + offset，不接真 DDR/MIG/PS memory。
- Reset during frame：reset 後 checker、formatter、buffer state 都回到已知 idle/free 狀態。

## 5. 最後決策

已經實作：

- Verilog RTL MVP。
- Verilog testbench pass/fail 判斷。
- Vivado XSIM script。
- 架構與驗證文件。

暫時不做：

- 真 HDMI input。
- 真 Vivado block design。
- 真 scaler/color converter。
- 真 DDR/VDMA/AXI DMA。
- 真 DPU。
- profiling。

未來要換成 Xilinx IP：

- `axis_frame_generator` -> TPG / HDMI RX / Video In to AXI4-Stream。
- `preprocess_stub` -> Video Processing Subsystem / Scaler / CSC。
- `double_buffer_manager` -> VDMA/AXI DMA descriptors plus PS-visible status/control。
- `dummy_dpu_consumer` -> DPU or YOLO accelerator handoff。

## 6. 測試結果

已在 Windows Vivado 2025.1 XSIM 執行：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_mvp"
scripts\run_phase1_sim.bat
```

結果：PASS。`reports/phase1_xsim.log` 內最後輸出：

```text
PHASE1_MVP_PASS
```

整合路徑 summary：

```text
src_errors=0 prep_errors=0 fmt_errors=0 buf_errors=0 completed=4 consumed=4
expected_bad_axis_errors=1 expected_bad_dbm_errors=2
```

測試項目包含：

- normal frame flow；
- random backpressure；
- long backpressure；
- reset before frame；
- reset during frame；
- reset between frames；
- slow dummy DPU consumer；
- buffer full / no overwrite；
- no consume before write complete；
- no write before free；
- write address bound；
- frame marker alignment；
- line marker alignment；
- buffer state recovery after reset。

## 7. 我怎麼執行

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_mvp"
scripts\run_phase1_sim.bat
```

如果 `.bat` 無法跑：

```bat
"C:\Xilinx\2025.1\Vivado\bin\vivado.bat" -mode batch -source scripts\run_phase1_sim.tcl
```

## 8. 如果 simulation 沒跑起來，要怎麼 debug

1. 確認 Vivado tools 存在：

```bat
dir "C:\Xilinx\2025.1\Vivado\bin\xvlog.bat"
dir "C:\Xilinx\2025.1\Vivado\bin\xelab.bat"
dir "C:\Xilinx\2025.1\Vivado\bin\xsim.bat"
```

2. 看 compile/elaboration output 是否指出特定 `.v` 檔案與 line。
3. 看 `reports/phase1_xsim.log` 是否有 `AXIS_CHECK_ERROR`、`FORMATTER_ERROR` 或 `DBM_ERROR`。
4. 若需要 waveform，下一步可在 script 加上 `xsim tb_phase1_mvp -gui` 或 dump WDB。

## 9. 下一步

Phase 1 MVP 通過後，下一步順序：

1. 用 Xilinx TPG 取代 `axis_frame_generator`。
2. 用 VProcSys/Scaler/CSC 取代 `preprocess_stub`。
3. 明確定義 DDR tensor buffer descriptor、stride、alignment、cache policy。
4. 接 VDMA/AXI DMA 或 PS-visible control path。
5. 將 `dummy_dpu_consumer` 換成 DPU handoff stub，再接真 DPU。
6. 進入 profiling：量 preprocessing latency、DMA time、DPU latency、postprocess latency。
