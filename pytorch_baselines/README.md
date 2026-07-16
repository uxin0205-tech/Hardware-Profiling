# PyTorch Baselines / Quantization Sandbox

這個資料夾是 Host-side 的 PyTorch baseline 與 quantization 實驗區，對應 PYNQ-ZU edge AI video processing project。

## 放這裡的原因

- `C:\Users\uxin0\hardware profiling` 是目前唯一主要 workspace。
- 這裡只放本地 baseline、profiling、ONNX/quantization 前處理實驗，不直接污染 `edge_ai_pynq_system/`。
- PYNQ-ZU/DPU/Vitis AI 相關板端或 Docker/WSL flow 之後再另開，不假設 Windows venv 能直接完成全部 DPU 量化流程。

## 本機狀態 snapshot

建立時偵測到：

- Python: 3.12.10
- GPU: NVIDIA GeForce RTX 5060 Ti, driver 591.86, VRAM 16311 MiB

PyTorch 官方頁面目前列出 Windows pip 支援 Python 3.10-3.14，且 CUDA compute platform 有 CUDA 12.8 選項。若 CUDA wheel 失敗，先用 CPU baseline 驗證模型流程，再處理 CUDA 相容性。

## 建議第一次執行

在 PowerShell：

```powershell
cd "C:\Users\uxin0\hardware profiling\pytorch_baselines"
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
.\install_torch_cuda.ps1
python .\scripts\smoke_torch_env.py
```

CPU fallback：

```powershell
cd "C:\Users\uxin0\hardware profiling\pytorch_baselines"
.\.venv\Scripts\Activate.ps1
.\install_torch_cpu.ps1
python .\scripts\smoke_torch_env.py
```

## 成功標準

- `import torch` 成功。
- `torch.cuda.is_available()` 在 CUDA 安裝路徑應為 `True`；CPU fallback 可為 `False`。
- smoke test 能完成 tensor matmul。
- `onnxruntime` 可以列出 providers，後續才能做 ONNX export / quantization smoke tests。

## 後續量化方向

- 本機 baseline：PyTorch FP32/FP16 inference timing、模型輸入尺寸與 preprocessing latency。
- 通用部署格式：ONNX export、ONNXRuntime dynamic/static quantization smoke test。
- PYNQ-ZU/DPU：不要在 Windows venv 內硬塞 Vitis AI；之後用官方 Vitis AI Docker/WSL 或板端流程處理。

## Vitis AI Docker

已建立獨立 CPU Docker 環境，用於 Vitis AI quantizer、compiler 與 XIR 工具。請閱讀 [docker/vitis-ai/README.md](docker/vitis-ai/README.md)。
