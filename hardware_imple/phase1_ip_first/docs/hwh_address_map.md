# Phase 1 HWH Address Map

本文件記錄 `export/phase1_ip_bd.hwh` 目前解析出的 PYNQ/Vitis 可見 address map。這是 PYNQ Python overlay 與 Vitis application 的 control-plane 依據。

## Export 來源

```text
export/phase1_ip_bd.hwh
Vivado version: 2025.1
HWH timestamp: Sat Jul 4 22:21:45 2026
```

## AXI-Lite control path

PS `M_AXI_HPM0_FPD` 透過 `smartconnect_ctrl` 控制下列 IP：

| IP instance | VLNV | Base address | High address | Interface |
| --- | --- | --- | --- | --- |
| `axi_vdma_0` | `xilinx.com:ip:axi_vdma:6.3` | `0xA0000000` | `0xA000FFFF` | `S_AXI_LITE` |
| `v_tpg_0` | `xilinx.com:ip:v_tpg:8.2` | `0xA0010000` | `0xA001FFFF` | `s_axi_CTRL` |
| `v_proc_ss_0` | `xilinx.com:ip:v_proc_ss:2.3` | `0xA0100000` | `0xA01FFFFF` | `s_axi_ctrl` |

## DDR memory path

VDMA / VPSS 的 memory master 經 `smartconnect_mem` 連到 PS `S_AXI_HPC0_FPD`：

| Master IP | Master interface | DDR visible range |
| --- | --- | --- |
| `axi_vdma_0` | `M_AXI_S2MM` | `0x00000000` - `0x7FFFFFFF` |
| `v_proc_ss_0` | `m_axi_mm` | `0x00000000` - `0x7FFFFFFF` |

VPSS `m_axi_mm` 也可見 `0xFF000000` - `0xFFFFFFFF` 的 PS register / OCM range；目前 Phase 1 不依賴這段作為 frame buffer。

## VDMA S2MM register offsets

`.hwh` 有展開 `axi_vdma_0` register map。Phase 1 只使用 S2MM write path：

| Register | Offset | 用途 |
| --- | --- | --- |
| `S2MM_VDMACR` | `0x30` | S2MM control，包含 `RS`、`Reset`、IRQ enable |
| `S2MM_VDMASR` | `0x34` | S2MM status，包含 halted / internal error / slave error / decode error |
| `S2MM_VDMA_IRQ_MASK` | `0x3C` | S2MM IRQ mask |
| `S2MM_REG_INDEX` | `0x44` | register index |
| `S2MM_VSIZE` | `0xA0` | frame vertical size，Phase 1 應為 `640` |
| `S2MM_HSIZE` | `0xA4` | line bytes，Phase 1 RGB888 應為 `640*3 = 1920` |
| `S2MM_FRMDLY_STRIDE` | `0xA8` | stride bytes，Phase 1 初版可用 `1920`，若 IP/DDR 要求對齊再調整 |
| `S2MM_SA1` | `0xAC` | frame buffer 1 physical address |
| `S2MM_SA2` | `0xB0` | frame buffer 2 physical address |
| `S2MM_SA3` | `0xB4` | frame buffer 3 physical address |

## 640x640 RGB888 buffer contract

PYNQ Python 端的目標 buffer：

```python
frames = [allocate(shape=(640, 640, 3), dtype="uint8") for _ in range(3)]
```

對應 VDMA S2MM：

```text
VSIZE  = 640
HSIZE  = 640 * 3 = 1920 bytes
STRIDE = 1920 bytes，或依實測需要改成對齊後 stride
SA1    = frames[0].physical_address
SA2    = frames[1].physical_address
SA3    = frames[2].physical_address
```

## 目前限制

`.hwh` 沒有展開 `v_tpg_0` 與 `v_proc_ss_0` 的完整 register offsets。因此 PYNQ bring-up script 目前不硬寫 TPG/VPSS register map，避免錯誤 offset 造成誤判。下一步應在 PYNQ board 上確認：

1. PYNQ 是否替 `v_tpg_0` / `v_proc_ss_0` 綁到可用 driver。
2. `overlay.ip_dict` 與 `register_map` 是否可讀。
3. 若沒有 driver/register map，再依 AMD/Xilinx 官方 IP product guide 補 TPG/VPSS register programming。
