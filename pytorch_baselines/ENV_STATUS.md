# Environment Status

Last verified: 2026-07-04

## Result

PASS: GPU-accelerated AI model environment is installed and smoke-tested.

## Verified command

```powershell
cd "C:\Users\uxin0\hardware profiling\pytorch_baselines"
.\activate_gpu_env.ps1
python .\scripts\check_gpu_model_stack.py
```

## Key output

- Python: 3.12.10
- GPU: NVIDIA GeForce RTX 5060 Ti, driver 591.86, VRAM 16311 MiB
- torch: 2.11.0+cu128
- torch CUDA build: 12.8
- cuda_available: true
- cuda_device_count: 1
- cuda_device_0: NVIDIA GeForce RTX 5060 Ti
- onnxruntime-gpu: 1.26.0
- ONNXRuntime providers: TensorrtExecutionProvider, CUDAExecutionProvider, CPUExecutionProvider
- ONNXRuntime session providers for smoke model: CUDAExecutionProvider, CPUExecutionProvider
- transformers: 5.13.0
- accelerate: 1.14.0
- timm: 1.0.27
- ultralytics: 8.4.87

## Notes

- `onnxruntime-gpu` is pinned to 1.26.0. Version 1.27.0 requested CUDA 13 DLLs on this host, while this environment uses PyTorch CUDA 12.8.
- Model caches are kept inside `model_cache/` by `activate_gpu_env.ps1` so downloaded models do not scatter across the user profile.
- This is the Host-side GPU baseline/model environment. PYNQ-ZU/DPU/Vitis AI quantization should still be handled with a separate Vitis AI Docker/WSL/board flow.
