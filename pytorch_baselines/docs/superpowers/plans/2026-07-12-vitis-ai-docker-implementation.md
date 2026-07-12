# Vitis AI Docker Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立可重複使用且已驗證的 Vitis AI PyTorch CPU Docker 工作環境，並提供 GPU readiness 檢查與操作文件。

**Architecture:** CPU container 使用官方 `xilinx/vitis-ai-pytorch-cpu:ubuntu2004-3.5.0.306` image，透過 Docker Compose 將專案根目錄 bind mount 到 `/workspace/pytorch_baselines`。PowerShell 腳本負責把 Windows 絕對路徑轉為 Compose 環境變數、啟動 interactive shell，以及以非互動式 container 驗證指定 Vitis AI 工具。

**Tech Stack:** Windows PowerShell 5.1+, Docker Desktop Linux containers, Docker Compose v2, Vitis AI 3.5 PyTorch CPU image.

## Global Constraints

- Image 必須固定為 `xilinx/vitis-ai-pytorch-cpu:ubuntu2004-3.5.0.306`。
- 所有輸出與量化 artifacts 必須留在專案 bind mount，不寫入 container-only 路徑。
- 未取得目標 DPU `arch.json` 前，不得宣稱生成的 `.xmodel` 可在 PYNQ-ZU 執行。
- GPU readiness 只檢查 Docker GPU passthrough，不建立 GPU Vitis AI image。

---

### Task 1: CPU container definition and launcher

**Files:**
- Create: `docker/vitis-ai/docker-compose.cpu.yml`
- Create: `scripts/open_vitis_ai_cpu.ps1`

**Interfaces:**
- Consumes: host Docker Desktop daemon and `VITIS_AI_PROJECT_ROOT` environment variable.
- Produces: interactive shell at `/workspace/pytorch_baselines`.

- [x] **Step 1: Create Compose service**

```yaml
name: vitis-ai-pytorch-cpu
services:
  vitis-ai:
    image: xilinx/vitis-ai-pytorch-cpu:ubuntu2004-3.5.0.306
    working_dir: /workspace/pytorch_baselines
    stdin_open: true
    tty: true
    volumes:
      - type: bind
        source: ${VITIS_AI_PROJECT_ROOT}
        target: /workspace/pytorch_baselines
```

- [x] **Step 2: Create launcher**

```powershell
param([switch]$Pull)
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$env:VITIS_AI_PROJECT_ROOT = $projectRoot -replace "\\", "/"
$composeFile = Join-Path $projectRoot "docker\vitis-ai\docker-compose.cpu.yml"
docker info | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Docker Desktop is not ready." }
if ($Pull) { docker compose -f $composeFile pull vitis-ai }
docker compose -f $composeFile run --rm vitis-ai bash
```

- [x] **Step 3: Validate Compose configuration**

Run: `powershell -ExecutionPolicy Bypass -File .\scripts\open_vitis_ai_cpu.ps1 -Pull`

Expected: Docker pulls the pinned image and opens a bash prompt whose `pwd` is `/workspace/pytorch_baselines`.

### Task 2: Tool and GPU readiness verification

**Files:**
- Create: `scripts/verify_vitis_ai_cpu.ps1`
- Create: `scripts/check_vitis_ai_gpu_readiness.ps1`
- Create: `docker/vitis-ai/verify_cpu_tools.sh`

**Interfaces:**
- Consumes: Task 1 Compose file and host Docker/NVIDIA runtime.
- Produces: exit code 0 only when each required check succeeds; actionable failure text otherwise.

- [x] **Step 1: Implement CPU tool verification**

```powershell
source /opt/vitis_ai/conda/etc/profile.d/conda.sh
conda activate vitis-ai-pytorch
python -c 'from pytorch_nndct.apis import torch_quantizer'
vai_c_xir --help
```

- [x] **Step 2: Implement GPU readiness verification**

```powershell
nvidia-smi
docker run --rm --gpus all nvidia/cuda:12.8.1-base-ubuntu22.04 nvidia-smi
```

- [x] **Step 3: Run CPU verification**

Run: `powershell -ExecutionPolicy Bypass -File .\scripts\verify_vitis_ai_cpu.ps1`

Expected: output confirms the PyTorch quantizer API and `vai_c_xir`; it explicitly reports that `vai_q_onnx` and target-side `xdputil` are outside this image.

- [x] **Step 4: Run GPU readiness verification**

Run: `powershell -ExecutionPolicy Bypass -File .\scripts\check_vitis_ai_gpu_readiness.ps1`

Expected: clearly reports either `PASS` after container-side `nvidia-smi`, or the concrete prerequisite that failed.

### Task 3: Operations documentation

**Files:**
- Create: `docker/vitis-ai/README.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: Task 1 and Task 2 scripts.
- Produces: Traditional Chinese runbook for pull, open, verify, exit, output location, GPU next step, and DPU `arch.json` gate.

- [x] **Step 1: Document daily commands**

```powershell
.\scripts\open_vitis_ai_cpu.ps1 -Pull
.\scripts\open_vitis_ai_cpu.ps1
.\scripts\verify_vitis_ai_cpu.ps1
.\scripts\check_vitis_ai_gpu_readiness.ps1
```

- [x] **Step 2: Document GPU upgrade boundary**

State that passing the GPU readiness script only proves `--gpus all` works. Building the Vitis AI GPU image requires a supported Linux/WSL host and the official Vitis AI GPU recipe; it is a separate, potentially multi-hour operation.

- [x] **Step 3: Verify documentation paths**

Run: `Test-Path .\docker\vitis-ai\README.md; Test-Path .\scripts\open_vitis_ai_cpu.ps1; Test-Path .\scripts\verify_vitis_ai_cpu.ps1; Test-Path .\scripts\check_vitis_ai_gpu_readiness.ps1`

Expected: four `True` values.

### Task 4: End-to-end verification and focused commit

**Files:**
- Modify: plan task checkboxes after verification only.

**Interfaces:**
- Consumes: Task 1 through Task 3 artifacts.
- Produces: verification evidence and a focused commit that excludes pre-existing workspace changes.

- [x] **Step 1: Verify Docker daemon and Compose configuration**

Run: `docker version; docker compose -f .\docker\vitis-ai\docker-compose.cpu.yml config`

Expected: Docker Client and Server are shown, and Compose resolves the `vitis-ai` service.

- [x] **Step 2: Verify CPU tool container**

Run: `powershell -ExecutionPolicy Bypass -File .\scripts\verify_vitis_ai_cpu.ps1`

Expected: all required Vitis AI commands pass.

- [x] **Step 3: Verify GPU readiness state**

Run: `powershell -ExecutionPolicy Bypass -File .\scripts\check_vitis_ai_gpu_readiness.ps1`

Expected: GPU pass/fail state is recorded accurately; failure does not invalidate the CPU environment.

- [x] **Step 4: Commit only new Vitis AI environment files**

```powershell
git add docker/vitis-ai scripts/open_vitis_ai_cpu.ps1 scripts/verify_vitis_ai_cpu.ps1 scripts/check_vitis_ai_gpu_readiness.ps1 README.md docs/superpowers/plans/2026-07-12-vitis-ai-docker-implementation.md
git commit -m "feat: add Vitis AI CPU Docker environment"
```
