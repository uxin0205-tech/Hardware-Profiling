# End-to-End Workflow

本文件是日常操作順序。命令都以 PowerShell、Host Python、Docker container、或 board SSH 明確分開。

工具彼此的責任、`.xsa`/`arch.json`/`.xmodel` 的交接，以及 ViTPose 到板端的完整判斷規則，先閱讀 [`TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md`](TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md)。本文件只保留可直接執行的日常命令。

## 0. 固定工作路徑

```powershell
$Repo = "C:\Users\uxin0\hardware_profiling\pytorch_baselines"
Set-Location $Repo
```

不要使用舊文件中的 `hardware profiling`（中間是空格）路徑；目前實際路徑是 `hardware_profiling`（底線）。

## 1. Host Python 環境

### GPU baseline

```powershell
Set-Location $Repo
& .\.venv\Scripts\Activate.ps1
python .\scripts\check_gpu_model_stack.py
```

成功條件：`torch.cuda.is_available: True`、列出 NVIDIA GPU、ONNX Runtime 顯示 CUDA provider。這只驗證 Host，不驗證 Docker 或板端。

### CPU fallback

```powershell
Set-Location $Repo
& .\.venv\Scripts\Activate.ps1
& .\install_torch_cpu.ps1
python .\scripts\smoke_torch_env.py
```

### GPU 安裝/更新

```powershell
Set-Location $Repo
& .\install_torch_cuda.ps1
python .\scripts\smoke_torch_env.py
```

`requirements-common.txt` 是一般工具，`requirements-models.txt` 是模型/ONNX Runtime，`requirements-lock.txt` 是目前已記錄的實驗環境 snapshot。不要把 Vitis AI package 塞進 Windows `.venv`。

## 2. 執行真正的 single-view pipeline

```powershell
Set-Location "$Repo\single_view_pipeline"
& ..\.venv\Scripts\python.exe .\main.py .\data\20230908000001.MP4
```

輸出：

```text
single_view_pipeline/data/20230908000001_results.json
```

執行內容：每個 frame 先跑 `yolo11m.pt` 找 person/ball；對每個 person 以 `PERSON_CROP_PADDING=1.25` 擴張 bbox 後切 crop；ViTPose+ 輸出 wholebody 133 keypoints 並加回 crop origin；再跑 `yolo11m_bat.pt`；最後寫 per-frame JSON。

## 3. Host profiling

### YOLO latency split

```powershell
Set-Location $Repo
& .\.venv\Scripts\python.exe .\scripts\profile_yolo11_latency.py `
  --models yolo11m.pt yolo11s.pt `
  --iterations 50 `
  --warmup 10 `
  --device cuda:0 `
  --half `
  --output-prefix yolo11_latency_fp16_cuda_synth1080p
```

產生 `outputs/yolo11_latency_fp16_cuda_synth1080p.json` 與 `.csv`，分開記錄 preprocess、model inference、NMS、total。synthetic frame 是 latency isolation，不是 accuracy test。

### Single-view stage profiling

目前已存在的 stage report 在 `single_view_pipeline/single_view_pipeline_profile/`；閱讀方式與 stage breakdown 見 [`single_view_pipeline/ARCHITECTURE.md`](../single_view_pipeline/ARCHITECTURE.md)。

## 4. Accuracy、輸入尺寸與 compression

### Dataset smoke validation

```powershell
Set-Location $Repo
& .\.venv\Scripts\python.exe .\scripts\validate_yolo11_dataset.py `
  --models yolo11m.pt yolo11s.pt `
  --data coco8.yaml `
  --imgsz 640 `
  --batch 1 `
  --device cuda:0 `
  --workers 0 `
  --output yolo11_coco8_val_imgsz640_batch1.json
```

COCO8 只有少量圖片，只能驗證流程；正式 mAP 要用完整 COCO val2017 或目標場景資料集。

### Architecture comparison

```powershell
Set-Location $Repo
& .\.venv\Scripts\python.exe .\scripts\analyze_yolo11_architecture.py
```

### Export/INT8 smoke

```powershell
Set-Location $Repo
& .\.venv\Scripts\python.exe .\scripts\export_yolo11m_int8_smoke.py
```

此階段的 `INT8` 可能是 ONNX/Host export smoke；它不等於 DPU 可執行。DPU 必須再經過 Vitis AI quantizer 與 target compiler。

## 5. Vitis AI CPU Docker

先確認 Docker Desktop 的 Linux engine running，然後：

```powershell
Set-Location $Repo
& .\scripts\verify_vitis_ai_cpu.ps1
& .\scripts\open_vitis_ai_cpu.ps1 -Pull
```

container 內：

```bash
conda activate vitis-ai-pytorch
python -c "import torch, pytorch_nndct; print(torch.__version__)"
which vai_c_xir
exit
```

CPU image 的價值是檢查 PyTorch Vitis AI quantizer API、NNDCT 與 XIR compiler；它不包含這張 PYNQ-ZU 的 DPU configuration。

## 6. ONNX Vitis AI Docker

```powershell
Set-Location $Repo
& .\scripts\verify_vitis_ai_onnx.ps1 -Build
```

這會建立 `local/vitis-ai-onnx:3.5`，把 project mount 到 `/workspace/pytorch_baselines`，並驗證：

- `onnx==1.14.1`
- `onnxruntime==1.14.1`
- `vai_q_onnx` import
- `vai_c_xir` executable

只有在拿到 target DPU 產生的 exact `arch.json` 後，才可使用：

```bash
vai_c_xir -x <quantized_model.xmodel> -a <matching_arch.json> -o <output_dir> -n <model_name>
```

上面是 command shape；實際 model input 與 compiler options 仍應依 Vitis AI 3.5 對應 flow 檢查，不能拿任意 `arch.json` 代替。

## 7. 板端 audit

```powershell
Set-Location $Repo
& .\scripts\audit_pynq_vitis_ai.ps1 -BoardHost 192.168.3.1 -User xilinx
```

它是 read-only audit，檢查 `xdputil`、`arch.json`、VART/XIR package、XRT、PYNQ venv、overlay 檔案與 DPU device evidence。SSH password 不寫入 script，也不應寫入 repo。

目前 audit 結果的意義：板子能 SSH、PYNQ/Phase 1 overlay 能載入，不代表 DPU runtime 存在。若 output 沒有 `xdputil`、exact `arch.json`、VART 與 DPU instance，就停止在 preflight，不要編譯/部署 `.xmodel`。

## 8. DPU Phase 2 的執行入口

```text
先閱讀 [`TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md`](TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md) 的工具關係與 artifact contract，再依 [`DPU_PHASE2_RUNBOOK.md`](DPU_PHASE2_RUNBOOK.md) 的命令逐階段完成 DPU overlay、PetaLinux image、board runtime 與 model deployment。
```

完整 host/board gate 見 [`DPU_PHASE2_RUNBOOK.md`](DPU_PHASE2_RUNBOOK.md)。

## 9. 結果檔案如何判讀

- `outputs/*.json`、`*.csv`：實驗結果，不是程式入口。
- `single_view_pipeline/data/*_results.json`：single-view per-frame output。
- `single_view_pipeline/single_view_pipeline_profile/`：single-view profiling artifacts。
- `model_cache/`：下載的 model/config cache。
- `datasets/`：COCO/target dataset，體積大且不應直接混進 source review。
- `docker/vitis-ai/`：環境定義與驗證腳本，不是 DPU design。
