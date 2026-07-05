# AGENTS.md

此資料夾是 Phase 1 IP-first Vivado / PYNQ-ZU overlay bring-up 工作區。

## Target Board

- Board：Zynq UltraScale+ PYNQ-ZU Development Board
- FPGA part：`xczu5eg-sfvc784-1-e`
- Vivado project：`vivado/phase1_ip_bd/phase1_ip_bd.xpr`
- PYNQ USB/Jupyter entry：`http://192.168.3.1:9090/`
- 使用者 notebook 工作目錄：`/tree/uxin chen`

## Workflow Rules

- Board-side Python 一律 notebook-first：先產出 `.ipynb`，再視需要保留 `.py` backend。
- 不要把明文密碼寫入 repo、Markdown 或 notebook output；需要密碼時用 `getpass()`。
- 操作 overlay demo 時，優先使用 `export/phase1_ip_bd.bit` 與 `export/phase1_ip_bd.hwh`。
- Vivado block design / IP 調整前，先確認 dataflow、AXI4-Stream、AXI4-Lite register map、clock/reset、VDMA buffer ownership。
- Wi-Fi 連線以 `hplab-wifi.service` 為主要路徑；檢查結果以 `iw dev wlan0 link` 和 `ip -4 addr show wlan0` 為準。
- 文件用繁體中文，保留 English handles：`Overlay`, `TPG`, `VPSS`, `VDMA`, `AXI4-Stream`, `DDR`, `YOLO`, `DPU`。

## Python / Notebook Policy

- `notebooks/`：給使用者在 Jupyter 執行的主要入口。
- `pynq/`：可重用 Python backend 或舊 script，不能取代 notebook runbook。
- `scripts/`：Host-side build/verify/deploy helper。
- `docs/`：設計與教學文件。
- `reports/`：驗證紀錄與實作報告。

## Verification

完成任何 board-side 變更後，至少回報：

1. notebook cell 是否能跑到最後。
2. overlay 是否成功載入。
3. TPG / VPSS / VDMA register 或 driver 狀態。
4. DDR buffer shape / dtype / frame update 檢查。
5. 若未上板驗證，必須明確標註未驗證。
