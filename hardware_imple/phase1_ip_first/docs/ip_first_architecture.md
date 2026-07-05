# Phase 1 IP-first 架構說明

本資料夾是 `HDMI In -> YOLO input` 的 Vivado IP-first 實作路線。設計原則是：能用 AMD/Xilinx IP 的地方優先使用 IP，不先自寫 RTL；只有 IP 無法涵蓋的 monitor、metadata adapter、或小型 glue/control 才考慮 RTL。

## 目標資料流

目前已建立的 simulation-first / IP-first 資料流：

```text
Video Test Pattern Generator IP
  -> AXI4-Stream Register Slice IP
  -> AXI4-Stream Data FIFO IP
  -> Video Processing Subsystem IP
  -> AXI4-Stream Data FIFO IP
  -> AXI VDMA S2MM IP
  -> PS DDR buffer
  -> PYNQ Python 讀取 640x640 RGB888 frame
```

未來接真 HDMI source 時，前端替換為：

```text
HDMI RX / Video In
  -> Video In to AXI4-Stream IP
  -> 同一條 TPG 之後的 stream pipeline
```

## 目前使用的 IP

| 角色 | Vivado IP | 本機 Vivado 2025.1 VLNV |
| --- | --- | --- |
| simulation video source | Video Test Pattern Generator | `xilinx.com:ip:v_tpg:8.2` |
| stream timing isolation | AXI4-Stream Register Slice | `xilinx.com:ip:axis_register_slice:1.1` |
| short backpressure buffering | AXI4-Stream Data FIFO | `xilinx.com:ip:axis_data_fifo:2.0` |
| resize / preprocessing | Video Processing Subsystem | `xilinx.com:ip:v_proc_ss:2.3` |
| stream-to-DDR write | AXI VDMA | `xilinx.com:ip:axi_vdma:6.3` |
| PS / DDR / AXI-Lite control | Zynq UltraScale+ MPSoC PS | `xilinx.com:ip:zynq_ultra_ps_e:3.5` |
| reset | Processor System Reset | `xilinx.com:ip:proc_sys_reset:5.0` |
| AXI interconnect | SmartConnect | `xilinx.com:ip:smartconnect:1.0` |

## 重要設定

- TPG/FIFO/VPSS stream 以 RGB888 為目標：3 components、8-bit/component、1 sample/clock。
- VPSS 最大輸入設定為 1920x1080，PYNQ runtime 端要設定輸出為 640x640。
- VDMA 只啟用 S2MM，將 VPSS output stream 寫入 PS DDR。
- PS `M_AXI_HPM0_FPD` 作為 AXI-Lite control master，控制 TPG、VPSS、VDMA register。
- VDMA `M_AXI_S2MM` 與 VPSS `m_axi_mm` 經 `smartconnect_mem` 接到 PS `S_AXI_HPC0_FPD`，通往 DDR。
- clock/reset 目前使用 PS `pl_clk0` 與 `pl_resetn0`，再經 Processor System Reset 同步到 PL IP。

## 目前已驗證

已用 Vivado 2025.1 batch mode 產生並 validate block design：

```text
PHASE1_IP_BD_VALIDATE_PASS
```

已透過 no-space build path 產生 bitstream 與 PYNQ/Vitis 交接檔：

```text
export/phase1_ip_bd.bit
export/phase1_ip_bd.hwh
export/phase1_ip_bd.xsa
```

使用 no-space build path 的原因是 Vitis HLS 相關 IP 在含空白的路徑下會失敗；正式專案路徑 `C:\Users\uxin0\hardware profiling` 含有空白，因此 bitstream script 會在 `C:\tmp\phase1_ip_build` 建置，再把結果複製回本資料夾的 `export`。

## 尚未完成

- 尚未在 PYNQ board 上用 Python configure TPG / VPSS / VDMA。
- 尚未從 DDR 讀回實際 frame 並證明內容是 `640x640 RGB888`。
- 尚未接真 HDMI input；目前 source 仍是 TPG。
- 尚未整合真 DPU / VART / YOLO runtime。

## RTL 的角色

原本 `phase1_mvp/rtl` 仍保留，但它現在是 protocol reference / fallback test harness，不是主要硬體實作方向。真正 Phase 1 硬體實作以本資料夾的 Vivado IP BD 為主。
