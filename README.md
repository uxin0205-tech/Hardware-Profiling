# Hardware Profiling

本 repository 目前主軸是 PYNQ-ZU Development Board 上的 FPGA / Vivado / PYNQ overlay 實驗。

目前主要 workspace：

```text
hardware_imple/phase1_ip_first
```

Phase 1 目標：用 Vivado IP-first block design 建立測試影像路徑：

```text
TPG -> AXI4-Stream -> VPSS -> AXI4-Stream -> VDMA S2MM -> DDR
```

主要產物：

```text
hardware_imple/phase1_ip_first/export/phase1_ip_bd.bit
hardware_imple/phase1_ip_first/export/phase1_ip_bd.hwh
hardware_imple/phase1_ip_first/export/phase1_ip_bd.xsa
hardware_imple/phase1_ip_first/export/jupyter_uxin_chen/
```

Jupyter notebook-first 使用方式請看：

```text
hardware_imple/phase1_ip_first/docs/notebook_first_board_runbook.md
hardware_imple/phase1_ip_first/reports/phase1_bitstream_generation_report.md
```
