# Phase 1 IP-first Validate 與 Bitstream 報告

## 目前結果

已修正並重新產生 Vivado IP BD。這一版已通過：

```text
validate_bd_design
```

log 中有明確輸出：

```text
PHASE1_IP_BD_VALIDATE_PASS
```

也已完成 synthesis、implementation、generate bitstream，並輸出 PYNQ/Vitis 需要的 artifacts：

```text
export\phase1_ip_bd.bit
export\phase1_ip_bd.hwh
export\phase1_ip_bd.xsa
```

bitstream build log 中有明確輸出：

```text
Bitgen Completed Successfully.
write_bitstream completed successfully
PHASE1_BITSTREAM_EXPORT_DONE
```

## 已修正的項目

- 將 source clock 改為 PS `pl_clk0`，更接近 PYNQ overlay 使用方式。
- 啟用 PS `M_AXI_HPM0_FPD` 作為 AXI-Lite control master。
- 啟用 PS `S_AXI_HPC0_FPD` 作為 VDMA / VPSS 寫 DDR 的 high-performance slave port。
- TPG/FIFO/VPSS 對齊到 RGB888 方向：3 components、8-bit/component、1 sample/clock。
- VDMA 改成 S2MM-only，避免不需要的 MM2S address path。
- VDMA memory data width 改為 128-bit，對齊 PS HPC port。
- VDMA frame stores 保持 3；PYNQ bring-up script 需設定 `S2MM_SA1/SA2/SA3` 三個 frame buffer address。
- 增加 `smartconnect_ctrl` 連接 TPG/VPSS/VDMA AXI-Lite。
- 增加 `smartconnect_mem` 讓 VDMA S2MM 與 VPSS memory master 都能連到 PS DDR。
- 新增 no-space bitstream flow，避開 Vitis HLS 對含空白路徑的限制。

## Export artifacts

目前 export 資料夾中已有：

| 檔案 | 用途 |
| --- | --- |
| `phase1_ip_bd.bit` | PYNQ overlay 載入 PL bitstream |
| `phase1_ip_bd.hwh` | PYNQ 解析 IP、register map、hierarchy |
| `phase1_ip_bd.xsa` | Vitis platform / application flow |

`.hwh` 已解析出主要 control base address：

| IP | Base address |
| --- | --- |
| `axi_vdma_0` | `0xA0000000` |
| `v_tpg_0` | `0xA0010000` |
| `v_proc_ss_0` | `0xA0100000` |

VDMA S2MM register offsets 已在 `docs/hwh_address_map.md` 中整理，可供 PYNQ Python bring-up 使用。

## 仍需注意的 warning

Vivado implementation log 中沒有阻止 bitstream 的 error 或 critical warning。仍可能看到 SmartConnect user-width、VPSS internal `TUSER` propagation、power reset activity 等 warning。這些目前沒有阻止 BD validate 或 bitstream，但在下一階段做板端 bring-up 時仍要保留觀察。

## 明確尚未完成

- 尚未在 PYNQ board 上用 Python 讀出 DDR frame。
- 尚未證明實際 DDR frame 內容是 `640x640 RGB888`。
- 尚未完成 TPG/VPSS runtime register programming；目前 `.hwh` 未展開它們的完整 register offsets。
- 尚未接真 HDMI input。
- 尚未接真 DPU / VART / YOLO runtime。

## 下一步

1. 跑 `scripts\run_verify_phase1_contract.bat`，確認本機 artifacts 與 HWH address map 一致。
2. 把 `export\pynq_overlay` 內容複製到 PYNQ-ZU。
3. 在 PYNQ Python 載入 overlay。
4. 用 `.hwh` 解析出的 IP 名稱設定 TPG、VPSS、VDMA。
5. 配置 `640x640x3 uint8` buffer。
6. 驗證三個 frame buffers 的 shape、像素值、frame update。
7. 確認 `VDMA hsize = 640*3`、`vsize = 640`、`stride = 640*3` 或對齊後 stride，且 `S2MM_SA1/SA2/SA3` 都已設定。
