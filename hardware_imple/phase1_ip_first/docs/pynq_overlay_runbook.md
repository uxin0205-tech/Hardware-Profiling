# PYNQ Python Overlay 後續流程

本文件說明 Phase 1 IP BD 通過 validate 並產生 bitstream 後，如何走向 PYNQ Python overlay。這條路線目前比 Vitis C application 更適合快速驗證 `TPG -> VPSS -> VDMA -> DDR -> YOLO input buffer`。

## 1. 產生 bitstream 與 overlay 檔案

先建立/更新 BD：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_create_phase1_ip_bd.bat
```

再跑 no-space bitstream build：

```bat
scripts\run_build_phase1_bitstream_nospace.bat
```

使用 no-space script 的原因是 `C:\Users\uxin0\hardware profiling` 含有空白，部分 Vitis HLS 相關 IP 在 synthesis / implementation 階段會拒絕含空白的 project path。script 會在 `C:\tmp\phase1_ip_build` 建置，再輸出到本資料夾：

```text
export\phase1_ip_bd.bit
export\phase1_ip_bd.hwh
export\phase1_ip_bd.xsa
```

PYNQ overlay 主要需要：

```text
phase1_ip_bd.bit
phase1_ip_bd.hwh
```

`.xsa` 主要給 Vitis platform / application flow 使用。

可以用 packaging script 產生板端 deploy 資料夾：

```bat
scripts\package_pynq_overlay.bat
```

成功時會輸出：

```text
PHASE1_PYNQ_OVERLAY_PACKAGE_DONE
```

deploy 資料夾位置：

```text
export\pynq_overlay
```

## 2. 複製到 PYNQ-ZU

把 `.bit` 和 `.hwh` 放到 board 上同一個資料夾，例如：

```text
/home/xilinx/phase1_overlay/
  phase1_ip_bd.bit
  phase1_ip_bd.hwh
```

也可以直接把 `export\pynq_overlay` 整個資料夾內容複製到 PYNQ board 的 `/home/xilinx/phase1_overlay/`。

本專案目前提供兩支板端 helper：

| Script | 用途 |
| --- | --- |
| `pynq/phase1_overlay_smoke.py` | 最安全的 smoke test：載入 overlay、列出 IP、配置 `640x640x3` buffer，不 program IP |
| `pynq/phase1_overlay_bringup.py` | 進階 bring-up：解析 `.hwh` IP、列印 base address，配置 3 個 `640x640x3` buffers，可用 `--program-vdma` 設定 VDMA S2MM |
| `pynq/phase1_board_overlay_verify.py` | 板端驗證入口：載入 overlay、配置三個 buffers、輸出 JSON 證據 |

板端實際操作請優先看：

```text
docs/pynq_board_overlay_verification.md
```

## 3. PYNQ Python 載入 overlay

在 PYNQ board 上：

```python
from pynq import Overlay, allocate

ol = Overlay("/home/xilinx/phase1_overlay/phase1_ip_bd.bit")
ol.download()
print(ol.ip_dict.keys())
```

你應該能看到 TPG、VPSS、VDMA 相關 IP。實際名稱以 `.hwh` 解析結果為準，不要硬背舊名稱。

## 4. 目標 frame buffer 格式

本 project 的 Phase 1 目標輸出是：

```text
640 x 640 RGB888
```

也就是：

```text
640 * 640 * 3 = 1,228,800 bytes
```

Python buffer 可先配置成：

```python
frame = allocate(shape=(640, 640, 3), dtype="u1")
```

目前 BD 的 VDMA `c_num_fstores` 是 3。完整 bring-up 時應配置三個同格式 buffers，並寫入 `S2MM_SA1/SA2/SA3`。`phase1_overlay_bringup.py` 已依這個 contract 配置三個 buffers。

## 5. Runtime 要設定的 IP

PYNQ Python 端至少要設定：

- TPG：pattern、width、height、start。
- VPSS：input 1920x1080，output 640x640，RGB888。
- VDMA S2MM：frame buffer physical address、HSIZE、VSIZE、stride、start。

第一版建議先用 TPG pattern，不接真 HDMI。等 DDR buffer 讀出確認是 `640x640 RGB888` 後，再替換成 HDMI / Video In to AXI4-Stream。

## 6. 640x640 RGB 檢查方式

最小檢查：

```python
import numpy as np

arr = np.asarray(frame)
print(arr.shape, arr.dtype)
print(arr[0, 0, :], arr[320, 320, :])
```

預期：

```text
(640, 640, 3) uint8
```

如果 shape 或顏色不對，優先檢查：

1. VPSS output format 是否為 RGB888。
2. VDMA `hsize` 是否為 `640*3` bytes。
3. VDMA `stride` 是否為 `640*3` 或對齊後 stride。
4. cache flush/invalidate 是否正確。
5. TPG/VPSS/VDMA 是否已 start。
6. `.hwh` 是否與目前 `.bit` 同一版。

## 7. 實際 HWH address map

目前 `.hwh` 解析出的主要 control base address：

| IP | Base address |
| --- | --- |
| `axi_vdma_0` | `0xA0000000` |
| `v_tpg_0` | `0xA0010000` |
| `v_proc_ss_0` | `0xA0100000` |

完整整理在：

```text
docs/hwh_address_map.md
```

VDMA S2MM 的 Phase 1 目標設定：

```text
VSIZE  = 640
HSIZE  = 1920 bytes
STRIDE = 1920 bytes
SA1    = frame.physical_address
```

目前 bitstream 中 VDMA frame stores 為 3，因此實際 bring-up script 會配置三個 frame buffers，並設定：

```text
SA1 = frames[0].physical_address
SA2 = frames[1].physical_address
SA3 = frames[2].physical_address
```

目前 `.hwh` 有展開 VDMA register offsets，但沒有展開 TPG/VPSS 的完整 register offsets。因此 `phase1_overlay_bringup.py` 預設不會硬寫 TPG/VPSS register。這是刻意保守處理，避免錯誤 register map 造成假陽性或硬體卡住。

## 8. 本機 contract verification

複製到板子前，建議先在 Windows 端跑：

```bat
scripts\run_verify_phase1_contract.bat
```

成功時會看到：

```text
PHASE1_CONTRACT_PASS
```

這個檢查會確認 `.bit/.hwh/.xsa`、PYNQ deploy package、RGB888 stream 設定、HWH address map、VDMA S2MM offsets 都存在且一致。它不取代 PYNQ board-side frame 驗證。
