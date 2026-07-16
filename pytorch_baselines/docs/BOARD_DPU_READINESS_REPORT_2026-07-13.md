# PYNQ-ZU DPU Readiness 實測報告

日期：2026-07-13

## 結論

目前板子可透過 PYNQ/XRT 使用既有 Phase 1 overlay，但**沒有 DPU hardware，也沒有 Vitis AI target runtime**。因此不能把已建立的 `vai_q_onnx` host image 直接接到板子執行 `.xmodel`。

## 已實測的板端狀態

| 項目 | 結果 |
| --- | --- |
| Board OS | PynqLinux 3.0 / Linux 6.6.10-xilinx-v2024.1 / aarch64 |
| FPGA manager | `operating` |
| XRT / zocl | XRT 2.17.0、`zocl` module、`/dev/dri/renderD128` 存在 |
| PYNQ | 3.1.1，位於 `/usr/local/share/pynq-venv` |
| DPU runtime | `xdputil`、`xir`、`vart-runner`、`vart` Python module 都不存在 |
| `arch.json` | 未找到 |
| 現有 overlay | `phase1_ip_bd_180mhz.bit/.hwh` |
| 現有 overlay IP | `v_tpg_0`、`v_proc_ss_0`、`axi_vdma_0`、PS；沒有 DPU |

已用 root + `/etc/profile.d/xrt_setup.sh` + PYNQ 3.1 做過 `Overlay(bit, download=False)` metadata parse。結果顯示 PYNQ device 為 `embedded_xrt0`，且 `DPU instances: []`。這個檢查沒有重新下載 bitstream、沒有改寫 PL。

## PYNQ 使用注意事項

- `python3` 在 `/home/xilinx` 會被本地 `pynq/` 目錄遮蔽，因其缺少 `pynqutils` 而 import 失敗。
- Jupyter service 使用 `/usr/local/share/pynq-venv/bin/python3` 並以 root 執行；這才是應執行 overlay notebook 的環境。
- SSH 的一般 `xilinx` 使用者沒有開啟 XRT device 的權限。不要用系統 `python3` 直接驗證 overlay；改從 Jupyter notebook 執行。

## 現有資料流與 DPU 接入點

```text
TPG/HDMI -> VPSS -> AXI4-Stream RGB888 -> VDMA S2MM -> PS DDR
                                                     |
                                                     v
                                    input adapter -> DPUCZDX8G/VART
                                                     |
                                                     v
                                           raw tensors -> PS decode/NMS
```

目前 VDMA 的輸出是 `640x640x3 RGB888 uint8`。DPU input 不能直接假設為同一 layout 或 scale；必須由 compiled `.xmodel` 的 input tensor metadata 決定 NCHW/NHWC、`int8`/`uint8`、fix-point 與 buffer size。

## 正確的 DPU 建置路徑

建議採用版本鎖定的 DPUCZDX8G stack：

1. 使用 Vivado/Vitis/PetaLinux 2023.1 建置 `xczu5eg-sfvc784-1-e` 的 DPUCZDX8G v4.1 overlay 與 Linux image。
2. 將 DPU 的 AXI master DDR ports 接到 PS HPC/DDR SmartConnect；AXI4-Lite control 接 PS HPM；定義 interrupt、clock/reset、CMA memory。
3. DPU 與 VDMA 若不同 clock domain，使用 AXI clock converter，不可直接跨接 reset/control signals。
4. 將 bitstream、HWH、exact `arch.json`、VART/XIR package versions 視為單一 deployment manifest。
5. 先以 Model Zoo `.xmodel` 驗證 `xdputil` 與 VART runner，再編譯 YOLO11 ONNX。

## 目前不可做的事情

- 不可用現有 Phase 1 bitstream 跑 VART，因為 PL 內沒有 DPU。
- 不可用任意 `arch.json` 執行 `vai_c_xir`，因為 architecture 必須對應實際 DPU IP config。
- 不可把 Vitis AI 3.5 runtime 直接塞進 PYNQ 2024.1；DPUCZDX8G 的 3.5 官方驗證組合是 Vivado/Vitis/PetaLinux 2023.1。
- 本機雖有 Vivado 2025.1，但它不應與 Vitis AI 3.5 的 2023.1 DPUCZDX8G flow 混用。
