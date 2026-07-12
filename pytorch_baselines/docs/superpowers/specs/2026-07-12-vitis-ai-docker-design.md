# Vitis AI Docker 設計

## 目的

在 Windows 主機建立可重複使用的 Vitis AI 開發環境，先支援 CPU 上的模型檢查、INT8 量化與 DPU 編譯流程，再保留 NVIDIA GPU 加速量化的升級路徑。

## 範圍

- 建立官方 Vitis AI PyTorch CPU container，固定使用 `xilinx/vitis-ai-pytorch-cpu:3.5`。
- 將本專案掛載到 container 的 `/workspace/pytorch_baselines`。
- 提供 PowerShell 操作入口與中文使用文件。
- 驗證 container 內的 `vai_q_pytorch`、`vai_q_onnx`、`vai_c_xir`、`xdputil` 是否可找到並可執行說明命令。
- 提供 GPU readiness 檢查與後續使用官方 recipe 建立 GPU image 的步驟。

## 非範圍

- 不在本次建立或修改 PYNQ-ZU 的 DPU overlay。
- 不宣稱任何模型已能在 PYNQ-ZU 執行，因為尚未提供實際 DPU 的 `arch.json`。
- 不直接建立 GPU image；這會在 Docker GPU passthrough 驗證成功後另行執行。

## 架構

```text
Windows PowerShell
  -> Docker Desktop Linux daemon
  -> vitis-ai-pytorch-cpu container
       -> /workspace/pytorch_baselines (host bind mount)
       -> Vitis AI quantizer/compiler tools
  -> generated quantization artifacts (kept in project workspace)
```

CPU container 是可立即使用的主環境。GPU 路徑只先做 host readiness 檢查：Docker daemon、NVIDIA Container Toolkit 與 `docker run --gpus all ... nvidia-smi` 必須成功，才會使用 Vitis AI 官方 GPU recipe 建 image。

## 資料與工具流程

1. Host 端把 FP32 `.pt` 或 `.onnx`、校正資料與輸出目錄放在本專案。
2. Container 端從 `/workspace/pytorch_baselines` 讀取資料，執行 Vitis AI 工具。
3. `vai_q_pytorch` 或 `vai_q_onnx` 產生 INT8 量化結果。
4. `vai_c_xir` 只能在取得目標 DPU `arch.json` 後編譯出可部署的 `.xmodel`。
5. `xdputil` 用來檢查已生成的 `.xmodel` metadata；它不會取代板端 VART 執行驗證。

## 錯誤處理與限制

- 若 Docker Desktop 未啟動，啟動腳本必須明確停止並提示使用者先開啟 Docker Desktop。
- 若映像不存在或下載失敗，保留 Docker 的原始錯誤，不假裝環境已完成。
- 若任一 Vitis 工具不存在，驗證失敗，並記錄實際 image/version 供後續修正。
- Vitis AI 3.5 與最後選擇的 DPU IP/Vivado/PetaLinux 版本必須相容；以 `arch.json` 和實際 board overlay 為唯一編譯目標依據。

## 驗證標準

1. `docker version` 能回應 Client 與 Server。
2. `docker compose` 能建立並進入 CPU container。
3. container 內 `/workspace/pytorch_baselines` 可看到專案檔案。
4. 四個指定工具皆能回應 `--help` 或等效的版本/說明命令。
5. GPU readiness 檢查輸出明確通過或失敗原因；不把主機 CUDA 可用誤當成 Docker GPU 已可用。
