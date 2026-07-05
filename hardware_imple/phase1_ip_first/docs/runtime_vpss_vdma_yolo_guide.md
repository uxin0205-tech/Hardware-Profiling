# Phase 1 Runtime / VPSS / VDMA / YOLO 使用指南

本文件回答四個問題：

1. `runtime` 是什麼？
2. `VPSS` 到底在做什麼？它是不是把資料存進 DDR？
3. `VDMA` 怎麼把 VPSS output 寫進 DDR？
4. 之後 YOLO 要怎麼拿這些資料？

## 1. 先用一句話理解整個流程

本設計的目標流程是：

```text
TPG 產生測試影像
-> VPSS 把影像處理成 640x640 RGB888
-> VDMA 把 640x640 RGB888 frame 寫進 DDR
-> PYNQ Python 從 DDR 讀出 NumPy buffer
-> YOLO / DPU / VART 使用這個 buffer
```

更接近實際硬體的寫法是：

```text
AXI4-Stream Video
-> VPSS
-> AXI4-Stream Video
-> VDMA S2MM
-> AXI memory-mapped write
-> PS DDR
```

這裡有一個很重要的觀念：

```text
VPSS 處理影像，不負責把 frame 存進 DDR。
VDMA 才是把 stream 寫進 DDR 的 IP。
DDR 是 Zynq PS 端的記憶體，不是另外加在 PL 裡的記憶體 IP。
```

## 2. Runtime 是什麼

`runtime` 是「bitstream 已經載入 FPGA 之後，由軟體去設定硬體 IP 的階段」。

Vivado 裡做的是 build-time：

```text
建立 IP
設定 IP 最大能力
接線
指定 address map
產生 bitstream / hwh / xsa
```

PYNQ Python 或 Vitis 程式做的是 runtime：

```text
載入 overlay / bitstream
配置 DDR buffer
取得 buffer physical address
寫 IP registers
啟動 TPG / VPSS / VDMA
等待資料寫入 DDR
讀回 DDR buffer
檢查 frame shape / dtype / pixel content
```

所以 `C_MAX_COLS = 1920`、`C_MAX_ROWS = 1080` 這種是 build-time 設定，代表 VPSS 這個 IP 最高支援的影像尺寸。真正現在這次要輸入幾寬幾高、輸出幾寬幾高，通常要在 runtime 設定。

## 3. VPSS 是什麼

`VPSS` 是 `Video Processing Subsystem`。你可以把它想成 Xilinx 做好的影像處理大模組，裡面可以包含 scaler、color space converter、deinterlacer、chroma resampler 等功能。實際包含哪些功能取決於你在 Vivado IP customize 裡怎麼設定。

在 Phase 1 裡，VPSS 的責任是：

```text
輸入：1920x1080 RGB888 AXI4-Stream Video
輸出：640x640 RGB888 AXI4-Stream Video
```

也就是它要把上游影像變成 YOLO 可以吃的固定大小。

VPSS 不是 DDR writer。它的主要輸入輸出是 stream：

```text
v_proc_ss_0/s_axis  接收影像 stream
v_proc_ss_0/m_axis  輸出處理後影像 stream
```

在你的 Block Design 裡，VPSS 後面接的是：

```text
v_proc_ss_0/m_axis
-> axis_data_fifo_out
-> axi_vdma_0/S_AXIS_S2MM
```

所以真正寫 DDR 的是後面的 `axi_vdma_0`。

## 4. 為什麼 VPSS 現在是風險點

因為 VPSS 是 subsystem IP，不是單純幾個簡單 register 就一定能安全設定完成。

你現在的 PYNQ script 可以安全做到：

```text
載入 overlay
找出 VPSS/TPG/VDMA
配置三個 640x640x3 uint8 DDR buffers
設定 TPG
設定 VDMA S2MM
讀回 DDR buffers
```

但它目前不直接亂寫 VPSS 內部 offset。原因是：

```text
如果 VPSS register map 沒確認，亂寫可能讓 IP 卡住，或產生看似有輸出但其實格式不對的假陽性。
```

因此現有 script 設計成：

```bash
python3 phase1_board_overlay_verify.py --mode verify
```

若 VPSS 尚未由其他 driver/notebook 設定，會回報：

```text
VPSS_CONFIG_REQUIRED
```

如果你已經用正確方式把 VPSS 設成 `640x640 RGB888`，才加：

```bash
python3 phase1_board_overlay_verify.py --mode verify --vpss-already-configured
```

這代表你對 script 承諾：

```text
VPSS output 已經是 640x640 RGB888。
```

## 5. VDMA 是什麼

`VDMA` 是 `Video Direct Memory Access`。它專門處理 video stream 和 memory 之間的搬運。

你的設計只開啟：

```text
S2MM = Stream to Memory-Mapped
```

所以它只做這件事：

```text
AXI4-Stream Video input
-> 寫到 DDR address
```

它不做這件事：

```text
DDR -> AXI4-Stream Video output
```

因為 `c_include_mm2s = 0`，`MM2S` 被關掉。

## 6. VDMA runtime 要設定什麼

VDMA 需要知道三件事：

1. 每一張 frame 要寫到 DDR 哪裡。
2. 一行有幾 bytes。
3. 一張 frame 有幾行。

對 `640x640 RGB888`：

```text
一個 pixel = 3 bytes
一行 = 640 * 3 = 1920 bytes
一張 = 640 lines
```

所以 VDMA S2MM 設定是：

```text
S2MM_SA1 = frame0.physical_address
S2MM_SA2 = frame1.physical_address
S2MM_SA3 = frame2.physical_address
VSIZE    = 640
HSIZE    = 1920
STRIDE   = 1920
START    = 1
```

這裡的 `SA` 是 Start Address，代表每個 frame buffer 在 DDR 的實體位址。

## 7. Python allocate 是什麼

PYNQ 的 `allocate()` 會幫你在 DDR 裡配置一塊硬體可以 DMA 存取的 buffer。

範例：

```python
from pynq import allocate
import numpy as np

frame0 = allocate(shape=(640, 640, 3), dtype=np.uint8)
```

這個 `frame0` 同時有兩種身份：

```text
Python/NumPy 看到：一個 shape=(640,640,3), dtype=uint8 的 array
VDMA 看到：一段 DDR physical address
```

你可以用：

```python
print(frame0.shape)
print(frame0.dtype)
print(hex(frame0.physical_address))
```

VDMA 不懂 Python object，它只懂 physical address。因此 runtime script 要把：

```python
frame0.physical_address
```

寫進 VDMA 的 `S2MM_SA1` register。

## 8. Cache flush / invalidate 是什麼

PS CPU 有 cache，VDMA 寫的是 DDR。這兩者可能不同步。

配置 buffer 後，通常先清成 0，然後 flush：

```python
frame[:] = 0
frame.flush()
```

VDMA 寫完 DDR 後，Python 要讀之前要 invalidate：

```python
frame.invalidate()
arr = np.asarray(frame)
```

白話：

```text
flush：我 CPU 改過的東西要真的寫回 DDR。
invalidate：不要相信 CPU cache，重新從 DDR 把 VDMA 寫的內容拿回來。
```

如果忘記 invalidate，Python 可能看到舊資料或全 0，導致你誤判 VDMA 沒寫。

## 9. YOLO 要怎麼拿出去用

第一階段最簡單的方式是：

```text
VDMA 寫 DDR buffer
Python 把同一個 buffer 當 NumPy array
YOLO / DPU / VART 使用這個 array 或它的 physical address
```

如果是純 Python YOLO 測試：

```python
frame.invalidate()
arr = np.asarray(frame)
print(arr.shape, arr.dtype)
# arr 就是 YOLO input candidate
```

如果是 DPU / VART，通常會需要把資料放進 DPU input tensor buffer。這裡要看你用的 DPU runtime 是否接受：

```text
1. Python NumPy copy 到 DPU input tensor
2. 或 zero-copy / physical buffer handoff
```

Phase 1 先不要急著做 zero-copy。先證明：

```text
DDR 裡有三張 640x640x3 uint8 frame
內容非 0
內容會更新
shape/dtype 正確
```

等這個過了，再接 YOLO/DPU。

## 10. 現有腳本已經完成什麼

目前板端腳本：

```text
pynq/phase1_board_overlay_verify.py
```

已經完成：

```text
載入 overlay
解析 .hwh 的 ip_dict
找出 TPG / VPSS / VDMA
配置三個 640x640x3 uint8 buffers
設定 TPG registers
設定 VDMA S2MM registers
讀回三個 frame buffer
檢查 shape / dtype / nonzero / sample pixels / sha256 hash
輸出 JSON 給 Host analyzer
```

目前刻意保留的 gate：

```text
VPSS runtime setup
```

也就是不在沒有正確 VPSS driver/register map 的情況下亂寫 VPSS。

## 11. 怎麼驗證是不是對的

不連 board 的 Host 端驗證：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_full_phase1_verification.bat
```

成功 marker：

```text
PHASE1_FULL_VERIFICATION_PASS
```

這能證明：

```text
Vivado artifacts 存在
HWH address map 正確
PYNQ deploy package 完整
VDMA register offset 與 script 一致
離線 JSON analyzer 能抓出錯誤 shape / frame 未更新
```

真正上板後，先跑 smoke：

```bash
cd /home/xilinx/phase1_overlay
python3 phase1_board_overlay_verify.py --mode smoke
```

成功 marker：

```text
PHASE1_BOARD_RESULT SMOKE_PASS
```

VPSS 已正確設定後，跑完整 verify：

```bash
python3 phase1_board_overlay_verify.py --mode verify --vpss-already-configured
```

成功 marker：

```text
PHASE1_BOARD_RESULT VERIFY_PASS
```

Host analyzer 成功 marker：

```text
PHASE1_BOARD_ANALYZE_PASS
```

## 12. 你現在最重要要記住的版本

```text
runtime = bitstream 載入後，用 Python/Vitis 設定 IP register 的階段。
VPSS = 影像處理/resize，不是 DDR writer。
VDMA = 把 VPSS output stream 寫進 DDR 的 DMA。
DDR = Zynq PS 已有的記憶體。
allocate() = 在 DDR 配置 Python 和硬體都能看到的 buffer。
physical_address = 給 VDMA 寫入的 DDR 地址。
invalidate() = VDMA 寫完後，Python 讀之前要從 DDR 更新 cache 視圖。
YOLO = 先吃 Python 讀到的 640x640x3 uint8 buffer；DPU zero-copy 是下一階段。
```
