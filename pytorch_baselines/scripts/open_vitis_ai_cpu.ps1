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

$containerCommand = "source /opt/vitis_ai/conda/etc/profile.d/conda.sh; conda activate vitis-ai-pytorch; exec bash"
& docker compose -f $composeFile run --rm vitis-ai bash -c $containerCommand
exit $LASTEXITCODE
