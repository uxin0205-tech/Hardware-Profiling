# Phase 1 Block Design IP 圖解與設定指南

本文件用「看圖順序」解釋 `phase1_ip_bd.xpr` 裡的 Block Design。你打開 Vivado 後，不需要一開始就看所有細節；先把整張圖分成三條主要路徑：

```text
影像資料流 data path:
TPG -> Register Slice -> FIFO -> VPSS -> FIFO -> VDMA -> DDR

控制路徑 control path:
PS -> SmartConnect -> TPG / VPSS / VDMA registers

記憶體寫入路徑 memory path:
VDMA -> SmartConnect -> PS DDR
```

## 1. 如何重新整理 Block Design 版面

如果你打開 Block Design 後覺得方塊和線很亂，先在 Windows Host 執行：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_apply_phase1_bd_layout.bat
```

成功時會看到：

```text
PHASE1_BD_LAYOUT_PASS
```

這個腳本會：

1. 打開 `vivado/phase1_ip_bd/phase1_ip_bd.xpr`。
2. 打開 `phase1_ip_bd.bd`。
3. 執行 Vivado 的 `regenerate_bd_layout`。
4. 重新 validate block design。
5. 保存整理後的 BD layout。
6. 輸出 `reports/phase1_bd_layout_report.txt`。

注意：這個動作只整理視覺版面，不改 IP 參數、不改 AXI address、不改 data path。

## 2. 在 Vivado 裡怎麼看這張圖

打開：

```text
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\vivado\phase1_ip_bd\phase1_ip_bd.xpr
```

然後進入：

```text
Flow Navigator -> IP Integrator -> Open Block Design
```

請照以下順序看，不要從所有線一起看：

1. 先看 `v_tpg_0` 到 `axi_vdma_0` 的 `AXI4-Stream` 線，這是影像資料流。
2. 再看 `zynq_ultra_ps_e_0` 到 `smartconnect_ctrl`，再分到 TPG / VPSS / VDMA 的 `AXI4-Lite` 線，這是 Python 控制 IP 的路。
3. 最後看 `axi_vdma_0/M_AXI_S2MM` 到 `smartconnect_mem` 再到 PS DDR 的線，這是影像寫進 DDR 的路。
4. `pl_clk0` 和 `proc_sys_reset_0` 的線通常很多，先把它們當成共用 clock/reset，不要和影像資料流混在一起理解。

## 3. 每個 IP 在做什麼

| IP instance | IP 名稱 | 白話功能 | 在本設計的責任 |
| --- | --- | --- | --- |
| `zynq_ultra_ps_e_0` | Zynq UltraScale+ MPSoC PS | ARM CPU、DDR、PYNQ Python 所在的位置 | 產生 `pl_clk0`、提供 DDR、用 AXI-Lite 控制 PL IP |
| `proc_sys_reset_0` | Processor System Reset | reset 整理器 | 把 PS reset 轉成各 IP 可用的同步 reset |
| `v_tpg_0` | Video Test Pattern Generator | 產生測試影像 | Phase 1 先不用 HDMI，用 TPG 當穩定影像來源 |
| `axis_register_slice_src` | AXI4-Stream Register Slice | stream 暫存一拍或多拍 | 讓 TPG 到後級的 timing 比較容易收斂 |
| `axis_data_fifo_src` | AXI4-Stream Data FIFO | 小型 stream FIFO | 吸收短暫 backpressure，保護 TPG 到 VPSS 的 stream |
| `v_proc_ss_0` | Video Processing Subsystem / VPSS | 影像處理 subsystem | 目標是做 resize，輸出 `640x640 RGB888` 給 YOLO input buffer |
| `axis_data_fifo_out` | AXI4-Stream Data FIFO | VPSS 後方小型 FIFO | 吸收 VPSS 到 VDMA 之間的短暫 ready/valid 不匹配 |
| `axi_vdma_0` | AXI VDMA | video stream 到 DDR 的 DMA | 把 VPSS output stream 寫入三個 DDR frame buffers |
| `smartconnect_ctrl` | SmartConnect | AXI interconnect | 讓 PS 的 AXI-Lite master 同時控制 TPG、VPSS、VDMA |
| `smartconnect_mem` | SmartConnect | AXI memory interconnect | 讓 VDMA/VPSS memory master 接到 PS DDR |

## 4. 三種線怎麼分辨

| 線的類型 | 常見 port 名稱 | 意義 | 你要注意什麼 |
| --- | --- | --- | --- |
| `AXI4-Stream Video` | `m_axis_video`, `s_axis`, `S_AXIS_S2MM` | 一個 pixel 接一個 pixel 的影像串流 | `TVALID/TREADY/TDATA/TLAST/TUSER` 要同 cycle 對齊 |
| `AXI4-Lite` | `s_axi_CTRL`, `s_axi_ctrl`, `S_AXI_LITE` | CPU/Python 寫 register 控制 IP | base address 要和 `.hwh` 一致 |
| `AXI4 memory-mapped` | `M_AXI_S2MM`, `S_AXI_HPC0_FPD` | VDMA 把資料寫到 DDR | buffer physical address、stride、cache invalidate 要正確 |
| clock/reset | `ap_clk`, `aclk`, `aresetn`, `ap_rst_n` | 所有 IP 的時脈與重置 | reset polarity 不要接反；目前由 PS `pl_clk0` 統一驅動 |

## 5. 目前 IP 參數怎麼設定

這些設定在 `scripts/create_phase1_ip_bd.tcl` 裡建立。

### TPG

```text
MAX_DATA_WIDTH      = 8
NUM_VIDEO_COMPONENTS = 3
SAMPLES_PER_CLOCK   = 1
```

意思是：每個 pixel 用 RGB 三個 component，每個 component 8-bit，也就是 RGB888。

你在 PYNQ runtime 之後要設定：

```text
width  = 1920
height = 1080
pattern = temporal ramp 或 color bars
start  = 1
```

### AXI4-Stream FIFO

```text
TDATA_NUM_BYTES = 3
HAS_TKEEP       = 1
HAS_TLAST       = 1
TUSER_WIDTH     = 1
FIFO_DEPTH      = 512
```

意思是：stream payload 是 3 bytes per pixel，保留 `TKEEP/TLAST/TUSER`。`TLAST` 通常代表一行結束，`TUSER[0]` 通常代表 frame start。

### VPSS

```text
C_MAX_DATA_WIDTH      = 8
C_NUM_VIDEO_COMPONENTS = 3
C_SAMPLES_PER_CLK     = 1
C_ENABLE_DMA          = false
C_ENABLE_CSC          = false
C_MAX_COLS            = 1920
C_MAX_ROWS            = 1080
```

意思是：VPSS 被建成能接 RGB888 stream 的骨架，最大輸入先設到 1920x1080。真正的 input/output size 還要在 runtime 設定。

Phase 1 目標 runtime contract：

```text
VPSS input  = 1920x1080 RGB888
VPSS output = 640x640 RGB888
```

目前風險也在這裡：PYNQ Python 沒有完整 VPSS driver/register map 時，不應該亂寫 VPSS 內部 offset。這也是為什麼完整 board verify 需要 `--vpss-already-configured`。

### VDMA

```text
c_include_mm2s            = 0
c_include_s2mm            = 1
c_include_sg              = 0
c_m_axi_s2mm_data_width   = 128
c_num_fstores             = 3
c_use_s2mm_fsync          = 2
c_s2mm_linebuffer_depth   = 512
```

意思是：只開啟 S2MM，也就是 stream-to-memory。它不負責從 DDR 讀回 stream，只負責把 VPSS output 寫進 DDR。

PYNQ runtime 必須設定：

```text
S2MM_SA1 = frame0.physical_address
S2MM_SA2 = frame1.physical_address
S2MM_SA3 = frame2.physical_address
VSIZE    = 640
HSIZE    = 640 * 3 = 1920 bytes
STRIDE   = 1920 bytes
START    = 1
```

Python buffer 對應：

```python
frames = [allocate(shape=(640, 640, 3), dtype="u1") for _ in range(3)]
```

## 6. 你目前應該怎麼操作

先不要改 IP。建議流程是：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_apply_phase1_bd_layout.bat
scripts\run_full_phase1_verification.bat
```

第一個指令整理 Vivado Block Design 版面。第二個指令確認 layout 後沒有破壞 artifacts、HWH address、PYNQ package、文件與 analyzer 測試。

打開 Vivado 後，先檢查：

1. `v_tpg_0 -> axis_register_slice_src -> axis_data_fifo_src -> v_proc_ss_0 -> axis_data_fifo_out -> axi_vdma_0` 有接起來。
2. `smartconnect_ctrl` 有接到 `v_tpg_0/s_axi_CTRL`、`v_proc_ss_0/s_axi_ctrl`、`axi_vdma_0/S_AXI_LITE`。
3. `axi_vdma_0/M_AXI_S2MM` 有接到 `smartconnect_mem`，再到 `zynq_ultra_ps_e_0/S_AXI_HPC0_FPD`。
4. `validate_bd_design` 沒有 error。

## 7. 之後如果你要調 IP

目前先只建議調這些，其他不要動：

| 目標 | 優先調哪裡 | 不要先動哪裡 |
| --- | --- | --- |
| 改測試圖樣 | TPG runtime register / PYNQ script | 不需要改 BD |
| 改輸出大小 | VPSS runtime 設定、VDMA `VSIZE/HSIZE/STRIDE` | 不要直接改 VDMA address map |
| 改 buffer 數量 | VDMA `c_num_fstores` 與 PYNQ buffer 數量一起改 | 不要只改 Python 或只改 Vivado |
| 接 HDMI | 把 TPG 前端替換成 HDMI RX / Video In to AXI4-Stream | 不要動 VPSS 後面的 VDMA/DDR contract |
| 接 YOLO/DPU | 在 DDR buffer contract 穩定後再接 DPU/VART | 不要把 raw 1080p frame 丟給 Python 重複 resize |

## 8. 目前真正還沒被證明的事

Host 端已經能驗證 Vivado artifacts、HWH address、PYNQ package 與 analyzer 行為；但這些不是實際上板結果。真正要在 PYNQ-ZU 上補證明的是：

```text
overlay can load
TPG can start
VPSS is configured to 640x640 RGB888
VDMA S2MM writes DDR without error bits
Python reads three buffers with shape [640, 640, 3]
frame content is nonzero and changes over time
```

這些會由 `docs/pynq_board_overlay_verification.md` 的 board-side smoke / verify 流程處理。
