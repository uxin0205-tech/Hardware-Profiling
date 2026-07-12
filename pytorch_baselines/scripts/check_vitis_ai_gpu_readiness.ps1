[CmdletBinding()]
param(
    [string]$CudaImage = "nvidia/cuda:12.8.1-base-ubuntu22.04"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {
    throw "nvidia-smi is not available on the Windows host. Install or repair the NVIDIA driver first."
}

& nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
if ($LASTEXITCODE -ne 0) {
    throw "The Windows NVIDIA driver did not respond to nvidia-smi."
}

& docker info | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "Docker Desktop is not ready. Open Docker Desktop and wait until it reports Engine running."
}

Write-Host "Checking Docker GPU passthrough with $CudaImage ..."
& docker run --rm --gpus all $CudaImage nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
if ($LASTEXITCODE -ne 0) {
    throw "Docker cannot access the NVIDIA GPU. Enable WSL 2 integration in Docker Desktop and install/update NVIDIA Container Toolkit support before building a Vitis AI GPU image."
}

Write-Host "PASS: Docker GPU passthrough is ready. This does not yet build the Vitis AI GPU image."
