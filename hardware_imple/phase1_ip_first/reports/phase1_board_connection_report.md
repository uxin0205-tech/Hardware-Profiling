# Phase 1 PYNQ-ZU Board Connection Report

## 目的

本文件記錄 Host 端嘗試連接 PYNQ-ZU board 並執行 overlay preflight 的結果。此檢查是 Phase 1 board-side verification 的前置 gate。

## 本次測試命令

在 Windows Host 執行：

```powershell
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_preflight.ps1 -BoardIp 192.168.50.80 -User xilinx
```

## 實際結果

輸出重點：

```text
PHASE1_BOARD_PREFLIGHT_START xilinx@192.168.50.80
OK ssh.exe found
OK scp.exe found
TCP port 22 is not reachable on 192.168.50.80.
```

## 判讀

Host 端工具已具備：

- `ssh.exe` 存在。
- `scp.exe` 存在。

但 PYNQ-ZU board 的 SSH port 目前不可達：

```text
192.168.50.80:22 unreachable
```

因此目前無法執行：

- overlay 上傳。
- `Overlay()` 載入 `.bit/.hwh`。
- TPG / VPSS / VDMA runtime 設定。
- VDMA 寫 DDR。
- 三個 `640x640x3 uint8` frame buffers 讀回驗證。

## 下一步

請先確認板端網路：

1. PYNQ-ZU 是否開機。
2. PYNQ-ZU 是否仍是 `192.168.50.80`。
3. Host 是否在同一個網段或同一個 Wi-Fi / Ethernet。
4. 板上 SSH server 是否啟動。
5. Windows 防火牆或網路是否阻擋 TCP 22。

恢復連線後，重新執行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_preflight.ps1 -BoardIp 192.168.50.80 -User xilinx
```

若看到：

```text
PHASE1_BOARD_PREFLIGHT_PASS
```

再繼續：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_smoke.ps1 -BoardIp 192.168.50.80 -User xilinx
```

## 目前狀態

本機 Vivado/IP/PYNQ overlay package 與 full verification 已通過；完整 goal 目前卡在外部 PYNQ-ZU board SSH 連線不可達。
