# Phase 1 IP-first Bitstream 產生與上板準備報告

更新日期：2026-07-05

## 1. 本次目標

本次目標是依據使用者已修正的 Vivado project：

```text
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\vivado\phase1_ip_bd\phase1_ip_bd.xpr
```

重新產生可上 PYNQ-ZU board 使用的 overlay 產物：

```text
phase1_ip_bd.bit
phase1_ip_bd.hwh
phase1_ip_bd.xsa
```

並且整理成可以推上 GitHub 的專案結構。

## 2. 實際做了什麼

### 2.1 確認使用者修正後的 Vivado project

我先從原始 `.xpr` 進行 build，但 Vivado 回報 block design 內部有 locked IP 與 AXI address path 問題。
後續檢查發現主要原因包含：

- PYNQ-ZU board file 沒有被 Vivado batch flow 正確加入 `board.repoPaths`。
- PS 端 AXI master/slave interface 曾經被改動，導致 SmartConnect 控制路徑與 DDR memory 路徑不完整。
- VPSS / TPG 這類 Xilinx Video IP 會在 synthesis 階段啟動 HLS 子流程。

### 2.2 修正 block design 的關鍵連線

已修正並保存 block design：

- PS `M_AXI_HPM0_FPD` 接到 control SmartConnect，提供 AXI4-Lite control path。
- control SmartConnect 連到：
  - `v_tpg_0`
  - `v_proc_ss_0`
  - `axi_vdma_0`
- VDMA `M_AXI_S2MM` 接到 memory SmartConnect。
- VPSS `m_axi_mm` 接到 memory SmartConnect。
- memory SmartConnect 接到 PS `S_AXI_HPC0_FPD`，讓 PL master 可以寫 DDR。
- 重新 assign address：
  - `axi_vdma_0 = 0xA0000000`
  - `v_tpg_0 = 0xA0010000`
  - `v_proc_ss_0 = 0xA0100000`

這個設計的核心資料流是：

```text
TPG 產生測試影像
-> AXI4-Stream Register Slice / FIFO
-> VPSS 做 video processing / resize runtime 設定
-> AXI4-Stream FIFO
-> VDMA S2MM
-> PS DDR
-> PYNQ Python 讀三個 640x640x3 uint8 buffer
```

## 3. 為什麼不能直接在原路徑 build

原始專案路徑包含空白：

```text
C:\Users\uxin0\hardware profiling\...
```

Vivado 2025.1 的 HLS-based Video IP 在 synthesis 時會建立 HLS project，例如：

```text
...\phase1_ip_bd.runs\phase1_ip_bd_v_tpg_0_0_synth_1\prj
```

HLS log 顯示它不接受含空白的 path：

```text
Project/solution path contains illegal character ' '
The file path cannot have any space.
```

所以正確流程是：

1. 保留原始 `.xpr` 在 `C:\Users\uxin0\hardware profiling`。
2. build 前複製到無空白路徑：

```text
C:\tmp\phase1_ip_bd_build_current
```

3. 在 `C:\tmp` build。
4. 產生成功後把 `.bit/.hwh/.xsa` 複製回原 project 的 `export`。

這個流程已經固化到：

```text
hardware_imple/phase1_ip_first/scripts/build_phase1_bitstream.tcl
hardware_imple/phase1_ip_first/scripts/run_build_phase1_bitstream.bat
```

以後重新產生 bitstream 時執行：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_build_phase1_bitstream.bat
```

## 4. 本次產生的 overlay 產物

主要輸出位置：

```text
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\export\phase1_ip_bd.bit
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\export\phase1_ip_bd.hwh
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\export\phase1_ip_bd.xsa
```

Jupyter notebook-first 部署資料夾：

```text
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\export\jupyter_uxin_chen
```

這個資料夾已包含：

- `phase1_ip_bd.bit`
- `phase1_ip_bd.hwh`
- `phase1_ip_bd.xsa`
- `phase1_overlay_board_demo.ipynb`
- `wifi_recreate_hplab_service.ipynb`
- `README.md`
- `AGENTS.md`

## 5. 驗證結果

### 5.1 Vivado build 驗證

本次成功 marker：

```text
Bitgen Completed Successfully.
write_bitstream completed successfully
PHASE1_CURRENT_XPR_BITSTREAM_DONE export_dir=C:/tmp/phase1_ip_bd_artifacts
```

成功 log 已保存：

```text
hardware_imple/phase1_ip_first/reports/build_phase1_bitstream_current_xpr_nospace_success.log
hardware_imple/phase1_ip_first/reports/build_phase1_bitstream_current_xpr_nospace_success.jou
```

### 5.2 Phase 1 full verification

已執行：

```bat
python "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\scripts\full_verify_phase1.py"
```

結果：

```text
PHASE1_FULL_VERIFICATION_PASS
```

驗證涵蓋：

- `.bit/.hwh/.xsa` 存在且不是空檔。
- PYNQ overlay package copy 與 export copy 一致。
- HWH 內 address map 符合預期。
- VDMA runtime contract 符合：
  - `VSIZE = 640`
  - `HSIZE = 1920`
  - `STRIDE = 1920`
  - 三個 frame buffer。
- Offline board-result analyzer 可以抓出錯誤 shape 與 frame 不更新問題。
- Markdown 文件維持中文。
- Vivado success log 沒有 `ERROR` / `CRITICAL WARNING` marker。

### 5.3 Notebook JSON 驗證

已修正 notebook 為無 BOM UTF-8，並用 `json.tool` 驗證：

```text
NOTEBOOK_JSON_UTF8_NO_BOM_OK
```

## 6. 怎麼上板使用 overlay

在 PYNQ-ZU 的 JupyterLab / Notebook 中，建議把以下資料夾內容放到：

```text
/home/xilinx/jupyter_notebooks/uxin chen/phase1_ip_first
```

來源資料夾：

```text
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\export\jupyter_uxin_chen
```

進入 notebook：

```text
http://192.168.3.1:9090/tree/uxin%20chen
```

打開：

```text
phase1_overlay_board_demo.ipynb
```

最基本載入 overlay 的 Python 是：

```python
from pynq import Overlay
ol = Overlay("phase1_ip_bd.bit")
ol.download()
print(ol.ip_dict.keys())
```

注意：`.bit` 和 `.hwh` 必須同名且放在同一個資料夾：

```text
phase1_ip_bd.bit
phase1_ip_bd.hwh
```

PYNQ 會用 `.hwh` 解析 IP 名稱、address map、register map。沒有 `.hwh` 時，Python 仍可能下載 bitstream，但你會很難用 `ol.ip_dict` 控制 TPG / VPSS / VDMA。

## 7. 目前還沒宣稱完成的事

本次已完成 Windows/Vivado 端產物產生與離線驗證。

尚未在實體 PYNQ-ZU board 上證明：

- TPG runtime register 設定後真的輸出 frame。
- VPSS runtime resize 已正確設定成 640x640 RGB888。
- VDMA 實際把 frame 寫進 DDR。
- Python 實際讀回三個 `640x640x3 uint8` frame。
- 三個 frame 的 pixel content 與 hash 有更新。

這些需要在板子上的 `phase1_overlay_board_demo.ipynb` 執行，因為只有 board runtime 能驗證 DDR 寫入與 frame update。

## 8. GitHub 整理

已補上 root `.gitignore`，避免把 Vivado 大量可再生中間檔推上 GitHub，例如：

- `.Xil/`
- `.runs/`
- `.cache/`
- `.gen/`
- `.sim/`
- `.hw/`
- `.jou/.log/.rpt`

保留應該進 Git 的內容：

- Vivado source project / BD / scripts。
- 中文 docs / reports。
- PYNQ notebooks。
- 可上板使用的 `.bit/.hwh/.xsa` overlay artifacts。

## 9. 下一步建議

1. 把 `export/jupyter_uxin_chen` 複製到 PYNQ board 的 Jupyter 目錄。
2. 在 `phase1_overlay_board_demo.ipynb` 先跑 overlay load cell。
3. 確認 `ol.ip_dict` 內有：
   - `v_tpg_0`
   - `v_proc_ss_0`
   - `axi_vdma_0`
4. 再跑三 buffer allocation 與 VDMA readback cell。
5. 若 VPSS runtime 設定卡住，先用 `--vpss-already-configured` 或 notebook 內的分段 cell 逐步檢查，不要盲寫 unknown offset。
