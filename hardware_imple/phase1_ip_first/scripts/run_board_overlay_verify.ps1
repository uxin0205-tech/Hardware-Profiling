param(
    [string]$BoardIp = "192.168.50.80",
    [string]$User = "xilinx",
    [string]$RemoteDir = "/home/xilinx/phase1_overlay",
    [string]$LocalRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path,
    [switch]$VpssAlreadyConfigured
)

$ErrorActionPreference = "Stop"

$deploy = Join-Path $LocalRoot "export\pynq_overlay"
$reports = Join-Path $LocalRoot "reports"
$localResult = Join-Path $reports "phase1_board_verify_results.json"
$vpssFlag = ""

if ($VpssAlreadyConfigured) {
    $vpssFlag = "--vpss-already-configured"
}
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

Write-Host "PHASE1_BOARD_VERIFY_UPLOAD_START $User@$BoardIp"
ssh.exe "$User@$BoardIp" "mkdir -p $RemoteDir"
scp.exe (Join-Path $deploy "*") "$User@$BoardIp`:$RemoteDir/"

Write-Host "PHASE1_BOARD_VERIFY_RUN_START"
ssh.exe "$User@$BoardIp" "cd $RemoteDir && python3 phase1_board_overlay_verify.py --mode verify $vpssFlag --out $RemoteDir/phase1_board_verify_results.json"

Write-Host "PHASE1_BOARD_VERIFY_DOWNLOAD_START"
scp.exe "$User@$BoardIp`:$RemoteDir/phase1_board_verify_results.json" $localResult

Write-Host "PHASE1_BOARD_VERIFY_DONE $localResult"
Get-Content -Raw -Encoding UTF8 $localResult
