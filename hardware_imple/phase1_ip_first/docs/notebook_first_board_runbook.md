# Notebook-first Board Runbook

本專案 Phase 1 目標板為 `Zynq UltraScale+ PYNQ-ZU Development Board (xczu5eg-sfvc784-1-e)`。

## 主要入口

請把以下資料夾內容上傳到 PYNQ Jupyter：

```text
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\export\jupyter_uxin_chen
```

目標 Jupyter 目錄：

```text
http://192.168.3.1:9090/tree/uxin%20chen
```

## 建議執行順序

1. 上傳 `phase1_ip_bd.bit` 與 `phase1_ip_bd.hwh`。
2. 上傳 `phase1_overlay_board_demo.ipynb`。
3. 若 Wi-Fi 需要重建，執行 `wifi_recreate_hplab_service.ipynb`。
4. 在 `phase1_overlay_board_demo.ipynb` 中載入 overlay。
5. 檢查 IP list 是否包含 `v_tpg_0`, `v_proc_ss_0`, `axi_vdma_0`。
6. 配置/驗證 DDR frame buffers：三個 `(640, 640, 3)` / `uint8` buffers。

## `.py` 檔定位

現有 `pynq/*.py` 與 `scripts/*.py` 不直接刪除，因為它們仍可做離線測試、host-side 驗證或 reusable backend。對使用者教學與 demo，優先使用 notebook。

## Wi-Fi 注意

此板 Wi-Fi 連線優先走 `hplab-wifi.service`。重建 config 後只 restart service，不要在一般流程混用 direct `wpa_supplicant + dhclient`。

驗證指令：

```bash
iw dev wlan0 link
ip -4 addr show wlan0
```

成功時應看到 `Connected to ...` 與 `inet 192.168.50.x/...`。
