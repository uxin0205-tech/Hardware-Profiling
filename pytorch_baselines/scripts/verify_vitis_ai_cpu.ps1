[CmdletBinding()]
param(
    [switch]$Pull
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$composeFile = Join-Path $projectRoot "docker\vitis-ai\docker-compose.cpu.yml"

if (-not (Test-Path $composeFile)) {
    throw "Compose file not found: $composeFile"
}

$env:VITIS_AI_PROJECT_ROOT = $projectRoot -replace "\\", "/"
& docker info | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Desktop is not ready. Open Docker Desktop and wait until it reports Engine running."
}

if ($Pull) {
    & docker compose -f $composeFile pull vitis-ai
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to pull xilinx/vitis-ai-pytorch-cpu:ubuntu2004-3.5.0.306."
    }
}

$containerCheck = "/workspace/pytorch_baselines/docker/vitis-ai/verify_cpu_tools.sh"

& docker compose -f $composeFile run --rm -T vitis-ai bash $containerCheck
if ($LASTEXITCODE -ne 0) {
    throw "Vitis AI CPU tool verification failed. Review the command output above."
}

Write-Host "PASS: Vitis AI CPU container, bind mount, PyTorch quantizer API, and vai_c_xir are available."
