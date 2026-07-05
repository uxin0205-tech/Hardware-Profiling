# Vitis 使用時機與 Phase 1 交接方式

本文件說明 Phase 1 IP-first design 什麼時候需要 Vitis，以及目前為什麼優先走 PYNQ Python overlay。

## 1. Vivado、PYNQ、Vitis 的分工

| 工具 | 在本 project 的角色 |
| --- | --- |
| Vivado | 建立 IP Block Design、validate BD、synthesis、implementation、generate bitstream |
| PYNQ Python | 載入 `.bit` / `.hwh`，快速控制 TPG / VPSS / VDMA，讀取 640x640 RGB frame buffer |
| Vitis | 從 `.xsa` 建立 platform，寫 C/C++ application 或 driver-level test |

目前 Phase 1 目標是先確認：

```text
TPG -> VPSS -> VDMA -> PS DDR -> 640x640 RGB888 buffer
```

因此第一個 bring-up 建議先用 PYNQ Python。等 overlay 能穩定讀到 `640x640 RGB888` 後，再進 Vitis 做更底層的 C/C++ driver 或 DPU runtime 整合。

## 2. 什麼時候需要 Vitis

需要 Vitis 的情境：

- 要從 `phase1_ip_bd.xsa` 建立 platform。
- 要寫 bare-metal 或 Linux C/C++ application。
- 要用 `xparameters.h`、BSP、driver API 直接控制 AXI-Lite registers。
- 要做比 PYNQ 更接近 firmware / driver 的 bring-up。
- 要整合 Vitis AI / DPU / VART flow。

暫時不一定需要 Vitis 的情境：

- 只是要先確認 bitstream 能載入。
- 只是要確認 PYNQ 能看到 TPG、VPSS、VDMA IP。
- 只是要配置一個 `640x640x3 uint8` buffer 並檢查 frame。

## 3. Vitis 基本流程

前提是 Vivado 已經輸出：

```text
export\phase1_ip_bd.xsa
```

在 Vitis GUI 中：

1. 開啟 Vitis。
2. 建立 workspace。
3. 選擇 `Create Platform Project`。
4. 匯入 `phase1_ip_bd.xsa`。
5. 選擇目標 domain，例如 standalone 或 Linux。
6. 建立 `Application Project`。
7. 在 C/C++ 程式中使用 generated BSP / headers 控制 TPG、VPSS、VDMA。
8. build application。
9. 透過 JTAG 或板端 Linux 執行測試。

## 4. Vitis 與 PYNQ 的 artifact 對應

| Artifact | PYNQ 用途 | Vitis 用途 |
| --- | --- | --- |
| `phase1_ip_bd.bit` | 載入 PL bitstream | 可包含於 XSA 或手動載入 |
| `phase1_ip_bd.hwh` | PYNQ 解析 IP 與 register map | 通常不直接使用 |
| `phase1_ip_bd.xsa` | 通常不直接使用 | 建立 Vitis platform |

## 5. 對本 project 的建議順序

建議順序如下：

```text
1. Vivado BD validate
2. Vivado generate bitstream
3. 匯出 .bit / .hwh / .xsa
4. PYNQ Python overlay smoke test
5. PYNQ Python 讀回 640x640 RGB888 frame
6. 確認資料格式與 frame update 正確
7. 若需要 C/C++ driver 或 DPU runtime，再進 Vitis
```

這樣做的原因是 PYNQ overlay 可以最快確認硬體資料路徑是否真的產生 YOLO input frame；Vitis 則適合在硬體路徑已經合理後，進一步做 driver、platform、runtime、DPU 整合。

## 6. 目前狀態

目前已經有：

```text
export\phase1_ip_bd.bit
export\phase1_ip_bd.hwh
export\phase1_ip_bd.xsa
```

所以 Vitis flow 的入口已經準備好。但下一個最有價值的驗證仍然是 PYNQ board-side overlay test，因為它能直接證明 DDR 裡的 frame 是否真的是 `640x640 RGB888`。
