# ViTPose++-Small final NNDCT Inspector gate — 2026-07-15 (reviewed evidence)

## Decision

`BLOCKED_NO_GENUINE_CHECKPOINT`

The bounded Small check did not produce an Inspector report because the genuine
ViTPose++-Small WholeBody PyTorch checkpoint is not locally available and the
official checkpoint link returns HTTP 403. A third-party ONNX conversion was
not substituted for the genuine checkpoint.

This closes the bounded Small gate with a blocked checkpoint result, but does
not block Phase 2. The project proceeds to RTMW-l/m. Existing Large Inspector
evidence remains the authoritative proof for the current ViTPose Transformer
CPU/DPU fragmentation.

## Authoritative provenance and raw HTTP evidence

- Official repository README:
  `https://github.com/ViTAE-Transformer/ViTPose/blob/main/README.md`
- Official WholeBody config:
  `configs/wholebody/2d_kpt_sview_rgb_img/topdown_heatmap/coco-wholebody/ViTPose_small_wholebody_256x192.py`
- Official model row: ViTPose++-S, 256x192, WholeBody AP 54.4.
- Official checkpoint URL:
  `https://1drv.ms/u/s!AimBgYV7JjTlgccrwORr61gT9E4n8g?e=kz9sz5`
- Raw transcript:
  `artifacts/compiler_probe/inspector_small_b1024/checkpoint_access_raw.log`
- Transcript result: `HTTP_STATUS=403` after redirect to `onedrive.live.com`.

## Concrete local inventory

Raw inventory:
`artifacts/compiler_probe/inspector_small_b1024/local_small_inventory_raw.log`

The recursive inventory found:

- Small `.pth` or `.pt`: none.
- Small ONNX artifacts: 16.
  - Four compiler-probe transformed models under
    `artifacts/compiler_probe/small_b1024`.
  - Twelve FP32, fixed-batch, INT8 and validation-proxy variants under
    `artifacts/models/vitpose_official`.
- Associated fixed, PTQ and runtime/proxy JSON reports are listed verbatim in
  the raw inventory.

The directory name `vitpose_official` is historical and is not treated as
checkpoint provenance. These public ONNX conversion candidates are diagnostic
references only and cannot satisfy the genuine PyTorch/NNDCT Inspector gate.

## Attempt accounting

| Attempt | Result | Decision |
|---|---|---|
| Recursive local inventory | No Small `.pth`/`.pt`; 16 Small ONNX files | No genuine checkpoint available |
| Official README fetch | WholeBody model row, config and link captured raw | Authoritative provenance confirmed |
| Official OneDrive HEAD request | HTTP 403 and final redirect captured raw | Checkpoint unavailable |
| Existing Small ONNX candidates | Prior FP32/PTQ diagnostics exist | Not checkpoint-equivalent |

## Claims not made

- No Small NNDCT Inspector pass was completed.
- No Small `.xmodel` was produced.
- No bitstream or board deployment was started.
- No Small precision or performance acceptance is claimed.
