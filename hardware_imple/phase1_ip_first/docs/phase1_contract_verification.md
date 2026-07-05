# Phase 1 Contract Verification

本文件說明本機端如何驗證 Phase 1 IP-first design 是否符合目前可證明的 contract。這不是板端影像驗證；它負責檢查 Vivado / HWH / export / PYNQ package 是否具備進入板端測試的條件。

## 驗證指令

在 Windows 端執行：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_verify_phase1_contract.bat
```

成功時應看到：

```text
PHASE1_CONTRACT_PASS
```

失敗時會看到：

```text
PHASE1_CONTRACT_FAIL
```

## Verifier 會檢查什麼

`scripts/verify_phase1_contract.py` 會檢查：

- `export/phase1_ip_bd.bit` 存在。
- `export/phase1_ip_bd.hwh` 存在。
- `export/phase1_ip_bd.xsa` 存在。
- `export/pynq_overlay` package 已包含 `.bit`、`.hwh`、PYNQ scripts。
- `create_phase1_ip_bd.tcl` 仍然包含 RGB888 stream 相關設定。
- TPG / FIFO / VPSS / VDMA 的資料路徑 token 仍存在。
- PS `M_AXI_HPM0_FPD` AXI-Lite control path 仍存在。
- PS `S_AXI_HPC0_FPD` DDR memory path 仍存在。
- `.hwh` 中的 IP base address 符合目前設計。
- `.hwh` 中的 VDMA S2MM register offsets 符合目前 PYNQ bring-up script 使用的值。

## 640x640 RGB888 contract

本機 verifier 會明確列出 runtime contract：

```text
PYNQ must program VPSS output 640x640 RGB888
VDMA S2MM VSIZE=640 HSIZE=1920 STRIDE=1920
VDMA S2MM frame stores=3, SA1/SA2/SA3 use three 640x640x3 buffers
```

這代表目前 BD 固定保證的是：

- stream data width 對齊 RGB888：3 bytes/pixel。
- VDMA S2MM 可以把 VPSS output stream 寫到 DDR。
- VDMA frame store 數量為 3，PYNQ bring-up 端必須配置三個 frame buffers 並設定 `S2MM_SA1/SA2/SA3`。
- PYNQ 可以從 `.hwh` 找到 VDMA/TPG/VPSS control base address。

真正的 `640x640 RGB888` frame 仍必須在 PYNQ runtime 端設定 VPSS/VDMA 後，以 DDR buffer 讀回結果證明。

## 為什麼不在本機宣稱 frame 已驗證

本機 Vivado build 能證明：

- BD validate 通過。
- synthesis / implementation / bitstream 完成。
- `.bit` / `.hwh` / `.xsa` 已輸出。
- AXI-Lite 與 DDR address path 在 block design 層級可連接。

但本機不能證明：

- PYNQ board 實際能載入 overlay。
- TPG/VPSS/VDMA runtime registers 已被正確設定。
- DDR buffer 實際內容是 `640x640 RGB888`。
- frame update 正常，沒有 cache coherency 或 stride 問題。

因此 Phase 1 最終 gate 仍是 PYNQ-ZU 板端測試。
