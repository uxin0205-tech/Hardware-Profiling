param(
    [string]$BoardIp = "192.168.50.80",
    [string]$User = "xilinx",
    [string]$RemoteDir = "/home/xilinx/phase1_overlay",
    [string]$LocalRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
)

$ErrorActionPreference = "Stop"

$deploy = Join-Path $LocalRoot "export\pynq_overlay"
$reports = Join-Path $LocalRoot "reports"
$localResult = Join-Path $reports "phase1_board_smoke_results.json"

if (!(Test-Path $deploy)) {
    throw "Missing deploy folder: $deploy"
}
if (!(Get-Command ssh.exe -ErrorAction SilentlyContinue)) {
    throw "ssh.exe not found"
}
if (!(Get-Command scp.exe -ErrorAction SilentlyContinue)) {
    throw "scp.exe not found"
}
if (!(Test-Path $reports)) {
    New-Item -ItemType Directory -Force -Path $reports | Out-Null
}

Write-Host "PHASE1_BOARD_SMOKE_UPLOAD_START $User@$BoardIp"
ssh.exe "$User@$BoardIp" "mkdir -p $RemoteDir"
scp.exe (Join-Path $deploy "*") "$User@$BoardIp`:$RemoteDir/"

Write-Host "PHASE1_BOARD_SMOKE_RUN_START"
ssh.exe "$User@$BoardIp" "cd $RemoteDir && python3 phase1_board_overlay_verify.py --mode smoke --out $RemoteDir/phase1_board_smoke_results.json"

Write-Host "PHASE1_BOARD_SMOKE_DOWNLOAD_START"
scp.exe "$User@$BoardIp`:$RemoteDir/phase1_board_smoke_results.json" $localResult

Write-Host "PHASE1_BOARD_SMOKE_DONE $localResult"
Get-Content -Raw -Encoding UTF8 $localResult
