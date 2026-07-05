# IP-first 決策報告

## 決策

Phase 1 的主要實作方向改為 IP-first，而不是 RTL-first。

既有 Verilog MVP 仍有價值，但角色改為：

- protocol reference；
- 最小 checker / test harness；
- IP simulation 不容易配置時的 fallback；
- 用來提醒 AXI4-Stream backpressure、frame marker、buffer ownership 的風險。

它不應被視為最終硬體架構。

## 為什麼採用 IP-first

在 Zynq UltraScale+ / PYNQ-ZU 的 video pipeline 中，test pattern generation、AXI4-Stream video transport、scaling、color conversion、buffering、clock/reset、PS integration、VDMA 等功能都有 AMD/Xilinx IP 支援。優先使用這些 IP 可以降低自寫 RTL 風險，也比較符合一般 Vivado hardware bring-up 流程。

## 已確認可用的本機 IP

Vivado 2025.1 已確認有下列 IP definitions：

```text
xilinx.com:ip:v_tpg:8.2
xilinx.com:ip:v_proc_ss:2.3
xilinx.com:ip:v_vid_in_axi4s:5.0
xilinx.com:ip:axis_data_fifo:2.0
xilinx.com:ip:axis_register_slice:1.1
xilinx.com:ip:axi_vdma:6.3
xilinx.com:ip:proc_sys_reset:5.0
xilinx.com:ip:clk_wiz:6.0
xilinx.com:ip:zynq_ultra_ps_e:3.5
```

## 目前實作結果

已建立並 validate 的 IP BD：

```text
TPG
-> AXI4-Stream Register Slice
-> AXI4-Stream Data FIFO
-> VPSS
-> AXI4-Stream Data FIFO
-> AXI VDMA S2MM
-> PS DDR
```

control path：

```text
PS M_AXI_HPM0_FPD
-> SmartConnect
-> TPG / VPSS / VDMA AXI-Lite registers
```

DDR path：

```text
VDMA M_AXI_S2MM / VPSS m_axi_mm
-> SmartConnect
-> PS S_AXI_HPC0_FPD
-> DDR
```

目前已完成：

```text
PHASE1_IP_BD_VALIDATE_PASS
PHASE1_BITSTREAM_EXPORT_DONE
```

## 目前 artifacts

```text
export\phase1_ip_bd.bit
export\phase1_ip_bd.hwh
export\phase1_ip_bd.xsa
```

`.bit` / `.hwh` 給 PYNQ Python overlay 使用；`.xsa` 給 Vitis platform / application flow 使用。

## 剩餘 RTL-only 缺口

目前不需要為主資料流新增 RTL。只有下列情況才考慮小型 RTL：

- YOLO tensor metadata adapter，如果 IP 無法表達需要的 metadata。
- frame-id / timestamp tagging，如果未來 profiling 需要。
- simulation-only monitor / checker。
- 真 DPU interface 選定前的 temporary sink。

## 下一個 gate

下一個 gate 是 PYNQ board-side bring-up：

1. 載入 `phase1_ip_bd.bit`。
2. 確認 `.hwh` 解析出的 IP 名稱與 register map。
3. 配置 `640x640x3 uint8` DDR buffer。
4. 設定 VDMA S2MM `hsize = 640*3`、`vsize = 640`、`stride = 640*3` 或對齊後 stride。
5. 設定 VPSS output 640x640 RGB888。
6. 讀回 DDR buffer，確認實際內容可作為 YOLO input。
