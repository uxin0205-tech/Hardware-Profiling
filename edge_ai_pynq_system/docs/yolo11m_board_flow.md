# YOLO11m Board Deployment Notes

YOLO11m is the first-stage model assumed for board acceleration. This document records what to inspect before committing to a DPU or custom PL path.

## Architecture Source

Use the official Ultralytics sources:

- Docs: https://docs.ultralytics.com/models/yolo11/
- Model YAML: https://raw.githubusercontent.com/ultralytics/ultralytics/main/ultralytics/cfg/models/11/yolo11.yaml

For `yolo11m`, the shared `yolo11.yaml` is used with the `m` compound scale.

## Model Summary

| Item | Value |
| --- | --- |
| Model | YOLO11m detection |
| Nominal input | 640x640 image |
| Parameters | about 20.1M |
| FLOPs | about 68.0B |
| Major blocks | Conv, C3k2, SPPF, C2PSA, Upsample, Concat, Detect |
| Detection outputs | P3/8, P4/16, P5/32 heads |

## Software Inspection Command

If Ultralytics is installed locally:

```bash
python -c "from ultralytics import YOLO; m=YOLO('yolo11m.pt'); m.info(verbose=True)"
```

This is for architecture inspection only. It does not prove PYNQ-ZU latency or DPU support.

## Board Flow To Evaluate

```text
PyTorch / Ultralytics model
  -> export ONNX
  -> inspect operator support
  -> quantization / calibration
  -> compile for DPU or selected accelerator path
  -> prepare 640x640 input tensor layout
  -> run board-side inference
  -> collect latency and output-buffer timing
```

## Hardware Interface Contract To Define

| Boundary | Data | Owner |
| --- | --- | --- |
| PL preprocessing -> DDR | 640x640 RGB or quantized tensor | PL writes, accelerator reads |
| DDR -> YOLO accelerator | aligned input tensor | descriptor/control path |
| YOLO accelerator -> DDR | raw detection head output | accelerator writes, PS reads |
| PS postprocess -> Wi-Fi | bbox/person ROI/compact packet | PS owns policy and packetization |

Open decisions:

- exact tensor layout: RGB/BGR, NCHW/NHWC, quantized type, stride;
- calibration dataset and INT8 accuracy target;
- whether postprocess/NMS stays on PS for the first prototype;
- DPU operator compatibility and compile path for YOLO11m.
