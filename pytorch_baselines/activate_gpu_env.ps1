$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:HF_HOME = Join-Path $root "model_cache\huggingface"
$env:TRANSFORMERS_CACHE = Join-Path $root "model_cache\huggingface\transformers"
$env:TORCH_HOME = Join-Path $root "model_cache\torch"
$env:ULTRALYTICS_CONFIG_DIR = Join-Path $root "model_cache\ultralytics"
$env:PYTORCH_CUDA_ALLOC_CONF = "expandable_segments:True"
& (Join-Path $root ".venv\Scripts\Activate.ps1")
Write-Host "GPU AI env activated."
Write-Host "HF_HOME=$env:HF_HOME"
Write-Host "TORCH_HOME=$env:TORCH_HOME"
Write-Host "ULTRALYTICS_CONFIG_DIR=$env:ULTRALYTICS_CONFIG_DIR"

