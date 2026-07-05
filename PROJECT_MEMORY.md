# Project Memory

從 2026-07-03 起，此 project 的預設 workspace 是：

```text
C:\Users\uxin0\hardware profiling
```

先前的暫時 workspace 是：

```text
C:\Users\uxin0\Documents\vivado偵測處理
```

PYNQ-ZU edge AI video project 的核心流程是：

```text
GoPro / Camera HDMI 1080p60
  -> PYNQ-ZU HDMI In
  -> PL video preprocessing
  -> YOLO detection
  -> optional pose / feature extraction
  -> Wi-Fi compact result
  -> Host backend
```

重要假設：

- input resolution：1920 x 1080。
- destination frame rate：60 FPS。
- software format：uint8 RGB NumPy array。
- hardware internal format：AXI4-Stream video。
- expected pixel format：RGB888。
- raw 1080p60 RGB888 bandwidth：約 373 MB/s。
- Wi-Fi 假設：約 9 MB/s(實際約 0.5-1 MB/s )。
- raw frames 不可透過 Wi-Fi 傳輸。

目前 prototype repository：

```text
edge_ai_pynq_system/
```

目前專案方向：

- 先建立 system specification 與 dataflow。
- 量化 bandwidth 與 latency。
- 優先使用 PL streaming preprocessing。
- DDR 只放必要的 resized YOLO tensor，並明確定義 buffer ownership。
- 第一階段由 PS 負責 postprocess 與 compact packetization。
- 第一階段由 Host 負責全域 multi-camera reasoning。
- 先完成各部分的profiling
- ViTPose acceleration 先做 profiling/feasibility，視為高風險候選。

## Wi-Fi / UDP profiling artifacts

舊 workspace `C:\Users\uxin0\Documents\vivado偵測處理` 的 Wi-Fi profiling 資料已併入此 workspace：

- `pynq_wifi_experiments/`：UDP-first fake compact-result streaming, iperf parsing, host receiver and PYNQ sender helpers。
- `pynq_debs/`：offline ARM64 deb packages for `iperf3` board-side recovery。
- `install_pynq_iperf3_offline.py`：host-side helper for uploading/installing offline deb packages。
- `fake_stream_loopback.csv`：loopback experiment output sample。
- `tests/`：Wi-Fi experiment helper tests。

未來如果任務提到此 project 的「資料、記憶、profiling、PYNQ-ZU、Wi-Fi、RTSP、YOLO、Vivado、RTL/HLS」，預設都在 `C:\Users\uxin0\hardware profiling` 下操作。


## 2026-07-05 project board / notebook-first update

- 實作以 `Zynq UltraScale+ PYNQ-ZU Development Board (xczu5eg-sfvc784-1-e)` 為目標板。
- 目前 Vivado project 路徑：`C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\vivado\phase1_ip_bd\phase1_ip_bd.xpr`。
- 後續 board-side Python workflow 採用 **Jupyter Notebook first**：overlay 載入、TPG / VPSS / VDMA 設定、DDR buffer 讀回、Wi-Fi 修復、demo 驗證，優先整理成 notebook cell，放到 PYNQ Jupyter 的 `uxin chen` 工作資料夾。
- `.py` 檔保留為可測試 backend / legacy script，不再作為初學操作的第一入口；給使用者的入口應是 `.ipynb` runbook。
- Board Wi-Fi 連線優先使用既有 `hplab-wifi.service`，不要在一般流程中混用 direct `wpa_supplicant + dhclient`。驗證以 `iw dev wlan0 link` 與 `ip -4 addr show wlan0` 為準。
- 憑證屬敏感資訊；文件與 repo 不散寫明文密碼，只記錄此板使用 Xilinx/PYNQ default credential convention。
