# YOLO11m DPU Deployment Gates

This repo now treats YOLO11m DPU deployment as a gated flow. The host can prepare and verify artifacts, but board execution stays blocked until the deployed DPU overlay, `arch.json`, VART/XIR runtime, and `.xmodel` evidence are present.

## Create a Manifest

```powershell
python .\scripts\yolo11m_dpu_deploy.py create-manifest `
  --artifact fp32_onnx=outputs\exports\yolo11m_fp32.onnx `
  --artifact arch_json=path\to\arch.json `
  --artifact xmodel=path\to\yolo11m.xmodel `
  --model input_shape=[1,3,640,640] `
  --model input_dtype=INT8 `
  --model input_layout=NCHW `
  --host fp32_baseline_verified=true `
  --host vitis_ai_onnx_verified=true `
  --host quantizer_passed=true `
  --host compiler_passed=true `
  --runtime xdputil_version=3.5 `
  --runtime vart_import=true `
  --runtime xir_import=true `
  --output outputs\dpu_deploy\yolo11m_dpu_manifest.json
```

`yolo11m_int8.onnx` remains a smoke artifact. The final DPU model must be a `.xmodel` compiled with the exact `arch.json` from the deployed DPU overlay.

## Check Gates

```powershell
python .\scripts\yolo11m_dpu_deploy.py check-manifest `
  outputs\dpu_deploy\yolo11m_dpu_manifest.json `
  --report outputs\dpu_deploy\yolo11m_dpu_gate_report.json
```

The command exits with code `0` only when every gate passes. Missing board evidence, missing model zoo smoke, or missing YOLO11m VART latency evidence keeps the deployment blocked by design.

## Gate Meaning

- Gate 1: host FP32 baseline and FP32 ONNX artifact exist.
- Gate 2: Vitis AI ONNX toolchain verified and xmodel input contract recorded.
- Gate 3: exact `arch.json`, `.xmodel`, quantizer pass, and compiler pass recorded.
- Gate 4: board runtime can import VART/XIR and report `xdputil`.
- Gate 5: model zoo smoke, YOLO11m VART smoke, and latency report exist.
- Gate 6: fallback policy is documented for YOLO11s, `imgsz512`, QAT, or structured pruning.
