# Vitis AI Docker 使用說明

這個資料夾提供 PYNQ-ZU 模型量化與 DPU 編譯前置作業的 Vitis AI CPU 環境。它使用固定 image `xilinx/vitis-ai-pytorch-cpu:ubuntu2004-3.5.0.306`，與 Windows 的 `.venv` 分開：`.venv` 用於原始 PyTorch/Ultralytics baseline；Docker 用於 Vitis AI 的 quantizer、compiler 與 XIR 工具。

## 第一次使用

1. 開啟 Docker Desktop，等待狀態顯示 Engine running。
2. 在 PowerShell 進入專案根目錄：

```powershell
cd "C:\Users\uxin0\hardware_profiling\pytorch_baselines"
```

3. 下載 image 並進入 container：

```powershell
.\scripts\open_vitis_ai_cpu.ps1 -Pull
```

首次下載可能需要數 GB 與較長時間。container prompt 出現後，你目前所在目錄是 `/workspace/pytorch_baselines`，它就是 Windows 專案資料夾的掛載位置。

離開 container：

```bash
exit
```

container 會自動刪除；你在 `/workspace/pytorch_baselines` 產生的檔案會留在 Windows 專案中。

## 每日使用

進入已下載的 CPU 環境：

```powershell
.\scripts\open_vitis_ai_cpu.ps1
```

驗證 image、bind mount、PyTorch quantizer API 與 compiler：

```powershell
.\scripts\verify_vitis_ai_cpu.ps1
```

成功時輸出會包含：

```text
PASS: pytorch_nndct quantizer API
PASS: vai_c_xir
```

`vai_q_pytorch` 在此 image 中是 Python `pytorch_nndct` API，不是獨立 shell command。驗證腳本會 import `torch_quantizer`，這是它可用的證據。

`vai_q_onnx` 不包含於這個 PyTorch CPU image；若 YOLO ONNX graph 通過後續 operator support 檢查，才需要把 Vitis AI ONNX quantizer source/package 加入獨立 ONNX flow。`xdputil` 是板端 Vitis AI Runtime 的診斷工具，應在實際 PYNQ-ZU image/overlay 上驗證，而不是 host Docker。

## 版本相容性

這個 CPU image 是 Vitis AI 3.5。它能讓你現在開始做 PyTorch quantizer 與 compiler 的 host-side 檢查，但最後 `vai_c_xir -a <arch.json>` 的 `arch.json`、DPU IP、Vivado/Vitis/PetaLinux 必須是同一個相容版本組合。不要把 host container 可以啟動，誤解成目前的 PYNQ-ZU bitstream 已可執行 3.5 `.xmodel`。

## 工作流程

```text
FP32 .pt / .onnx
-> Vitis AI inspector / quantizer
-> INT8 quantization result
-> vai_c_xir + target DPU arch.json
-> .xmodel
-> PYNQ-ZU board VART verification
```

`vai_c_xir` 的 `-a` 必須使用與板子 DPU overlay 完全相同的 `arch.json`。目前尚未取得實際 PYNQ-ZU DPU overlay/`arch.json` 時，可以檢查模型與量化流程，但不能保證生成的 `.xmodel` 能在板子上執行。

## GPU 準備

本專案目前先建立 CPU container，避免 GPU image build 的長時間下載與版本相容風險阻塞模型檢查。先執行：

```powershell
.\scripts\check_vitis_ai_gpu_readiness.ps1
```

這會檢查 Windows `nvidia-smi` 與 Docker container 中的 `nvidia-smi`。通過代表 Docker 的 `--gpus all` 路徑可用，不代表 Vitis AI GPU image 已建立。

建立 Vitis AI GPU image 前，需要：

1. Docker Desktop 使用 Linux containers，並開啟 WSL 2 integration。
2. NVIDIA driver 能在 Windows 與 Docker container 中被辨識。
3. 支援的 Linux/WSL 環境與 NVIDIA Container Toolkit。
4. 依 Vitis AI 官方 `docker_build.sh -t gpu -f pytorch` recipe 建 image；這可能花費數小時。

在 CPU image、模型 operator support 與實際 DPU `arch.json` 都確認之前，不建議直接投入 GPU image build。
