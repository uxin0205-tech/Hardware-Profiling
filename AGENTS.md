# AGENTS.md

本 workspace 預設用於 PYNQ-ZU edge AI video processing system 的分析、prototype、profiling、RTL/HLS 與 Vivado 實驗。


## Canonical workspace

- 此 project 的唯一主要 workspace 是 `C:\Users\uxin0\hardware profiling`。
- 未來任何讀檔、寫檔、測試、benchmark、RTL/HLS/Vivado、PYNQ-ZU board workflow、文件整理與 agent memory 操作，都以此資料夾為起點。
- 舊暫存路徑 `C:\Users\uxin0\Documents\vivado偵測處理` 只保留 redirect，不再作為新工作位置。

## 工作原則

- 先釐清 dataflow、interface、buffer ownership、latency、bandwidth，再動 RTL/HLS 或 software。
- 目前以 profiling 為主
- 只修改和當前請求直接相關的檔案。
- 不傳 raw 1080p60 frame over Wi-Fi；Wi-Fi 只傳 bbox、keypoints、feature、track ID、trajectory 等 compact result。
- 優先使用 PL streaming video preprocessing，避免不必要的 Python full-frame read/copy。
- YOLO/DPU 是第一階段較合理的硬體加速候選。
- ViTPose/ViTPose++ 先做 profiling 和 feasibility analysis，不直接承諾 full custom accelerator。
- 硬體相關修改必須檢查 reset、clock domain、CDC/RDC、valid-ready、AXI4/AXI4-Stream、FIFO full/empty、backpressure、pipeline latency、DFT/test mode 與可驗證性。

## 驗證期待

- Python/prototype code：至少跑相關 unit test 或 smoke test。
- benchmark：回報 command、input、raw output 重點與限制。
- HLS/RTL：有工具時跑 C simulation、synthesis、lint 或 simulation；沒有工具時明確說未驗證。
- 文件：不要把假設寫成已確認結果。

## 可使用工具執行位置&板子控制位置 (本機位置)
- vivado : "C:\Xilinx\2025.1\Vivado\bin\vivado.bat"
- vitis : "C:\Xilinx\2025.1\Vitis\bin\vitis.bat"
- JupterNotebook 位置 : "http://192.168.3.1:9090/tree/uxin%20chen"

## PASSWORD
- JupterNotebook :xilinx
- WiFi : SSID -> hplab
-  WiFi : password -> hplab0000


## 主要專案

- `edge_ai_pynq_system/`：PYNQ-ZU edge AI video processing system analysis and prototype repository。
- `decode_profile/`：RTSP -> decode -> RGB/resize timing profiler for YOLO input readiness。
- `pynq_wifi_experiments/`：Host-vs-PYNQ Wi-Fi/UDP compact-result streaming experiments。
- `pynq_debs/`：PYNQ-ZU offline ARM64 `.deb` packages used for board-side tool recovery.
- `tests/`：project-level Python tests for experiment helpers.

