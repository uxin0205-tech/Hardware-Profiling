# ViTPose Phase 2 synchronized addendum — 2026-07-15

## Decision

The existing DPU repository is present and valid for Vivado 2023.1, but the
current ViTPose-Large Transformer graph is **not accepted for the DPU route**.
The failure is at Stage 2 model mapping, before bitstream work. No `.xmodel`,
bitstream, board inference, or performance result is being treated as a
success.

Phase 1 was not modified.

## New toolchain evidence

### DPU IP repository

- Repository: `tools/vitis_ai_dpu_v3.0/DPUCZDX8G_ip_repo_VAI_v3.0`
- IP discovered after correcting the Vivado query to use `get_ipdefs -all *dpu*`:
  `xilinx.com:ip:dpuczdx8g:4.1`
- Target part: `xczu5eg-sfvc784-1-e`
- Temporary probe configuration: one core, B1024, URAM configuration
  `URAM_N_USER=14`
- Vivado `validate_ip` passed for the temporary probe.

This proves the local DPU IP repository does not need to be downloaded again.
It does not prove that the model can be compiled or that a board overlay is
valid.

Evidence:

- `artifacts/toolchain/vivado_dpu_ip_repo_corrected.log`
- `vivado_dpu_b1024_uram_probe2.log`
- `reports/dpu_repository_probe.md`

### ONNX Runtime / Vitis AI EP probe

The Vitis AI 3.5 image reports:

```text
onnxruntime 1.14.1
available providers: ['CPUExecutionProvider']
```

No Vitis AI Execution Provider or VOE package was present in this image. A
CPU ONNX Runtime fallback would not satisfy the DPU/VART acceptance criteria,
so it was not counted as deployment.

### Direct ONNX compiler probe

`vai_c_xir.py` was first tested with ONNX input. The wrapper accepts an XIR
`.xmodel`, not raw ONNX, so it returned exit status 0 while reporting:

```text
Graph name: , with op num: 0
Total device subgraph number 0, DPU subgraph number 0
```

The resulting tiny/empty `.xmodel` was rejected by XIR readback and is not a
deployment artifact.

### Vitis AI ONNX quantizer probe

The official `vai_q_onnx` package in the image was used on the fixed-batch
Small FP32 candidate with 16 existing calibration inputs. The first attempt
failed because shape inference needed a writable directory; copying the
input into the writable probe directory fixed that tool-environment issue.

The retry produced:

```text
vitpose_plus_small_wholebody_256x192_vaiq_minmse_16.onnx
```

However, this is still ONNX. Passing it to `vai_c_xir.py` again produced an
empty graph because the input format was wrong for that wrapper. It is not a
valid `.xmodel`.

Evidence directory:

- `artifacts/compiler_probe/small_b1024/`

### Official PyTorch/NNDCT Large probe

The real local Large checkpoint was loaded:

```text
single_view_pipeline/weights/splitted_vitpose+_large_coco_wholebody_half.pth
size: 617275608 bytes
```

The Vitis AI 3.5 image uses Python 3.8/PyTorch 1.13.1. Two non-source
compatibility shims were used only inside the Docker probe:

1. provide `scaled_dot_product_attention` for an unused flash-attention
   import;
2. provide a non-executed `ultralytics.YOLO` stub for the unrelated top-level
   import;
3. load `main.py` in memory with `list[np.ndarray]` changed to a Python 3.8
   compatible annotation.

The original source and Phase 1 files were not edited.

NNDCT calibration and one forward pass succeeded:

```text
input:  (1, 3, 256, 192)
output: (1, 133, 64, 48)
```

But the hardware-aware partition evidence failed the project gate:

- 324 compiler partition records were emitted.
- 149 records reported `DPU subgraph number 0`.
- 102 operators were explicitly assigned to CPU:
  - `transpose`: 52
  - `eltwise-fix`: 49
  - `conv2d-fix`: 1
- The repeated Transformer blocks repeatedly alternate around unsupported
  attention/layout operations.

The official Model Inspector reported, among others:

- `nndct_layer_norm can't be converted to XIR`
- `nndct_GELU can't be assigned to DPU`
- `nndct_softmax can't be assigned to DPU`
- `nndct_matmul ... failed`
- `nndct_select can't be converted to XIR`
- attention `transpose` assigned to CPU
- following `reshape` inputs not on DPU

The attempt to switch the same quantizer to mode 2 and export an xmodel then
failed in the deploy optimizer:

```text
TypeError: 'NoneType' object is not iterable
... deploy_optimizer.py ... _mem_layout_changed(node)
```

No valid xmodel was produced. A separate test-mode reload of the generated
`quant_info.json` also failed with the Vitis AI 3.5 message:

```text
Unsupported keyword in quantization config: 'param'
```

This is recorded as a tool/version-flow compatibility issue, not silently
converted into a success.

Evidence directory:

- `artifacts/compiler_probe/nndct_large_b1024/nndct_calib.log`
- `artifacts/compiler_probe/nndct_large_b1024/nndct_export_mode2_correct.log`
- `artifacts/compiler_probe/nndct_large_b1024/quant_info.json`
- `artifacts/compiler_probe/inspector_large_b1024/inspect_DPUCZDX8G_ISA1_B1024.txt`
- `artifacts/compiler_probe/inspector_large_b1024/inspector.log`

## Attempt/result statistics

| Attempt | Method | Result | Decision |
|---|---|---|---|
| 1 | Initial DPU IP query | False negative caused by missing repo path/case-sensitive query | Corrected and rerun |
| 2 | Vivado IP catalog with existing repo | Found `dpuczdx8g:4.1`; B1024/URAM probe validated | DPU IP preflight passed |
| 3 | ONNX Runtime provider probe | CPU provider only; no Vitis AI EP/VOE | Not a DPU route |
| 4 | Raw ONNX to `vai_c_xir.py` | Empty graph / zero subgraphs | Rejected |
| 5 | `vai_q_onnx` Small PTQ, writable retry | Produced FixNeuron ONNX | Still not XIR/DPU |
| 6 | Official PyTorch/NNDCT Large calibration | Forward shape correct; repeated CPU/DPU partitioning | Route rejected by Stage 2 gate |
| 7 | Official Large Model Inspector | LayerNorm/GELU/Softmax/MatMul/Select/Transpose failures | Route rejected by Stage 2 gate |
| 8 | NNDCT mode-2 xmodel export | Deploy optimizer `NoneType` failure; no xmodel | Route rejected |

## Synchronized stage status

| Stage | Status | Reason |
|---|---|---|
| Stage 1 baseline | PASS | 1000 crops, fixed contract, FP32 outputs and latency artifacts saved |
| Stage 2 ONNX parity | PASS/partial | CPU parity passed; CUDA strict comparison is provider-dependent |
| Stage 2 DPU preflight | PASS | Existing IP found and temporary B1024/URAM IP validated |
| Stage 2 Inspector / DPU mapping | **FAIL** | Repeated CPU/DPU switching and unsupported Transformer operators |
| Stage 3 Large INT8 acceptance | NOT ACCEPTED | No continuous DPU subgraph |
| Stage 3 Base/Small/RTMW alternatives | PARTIAL/NOT ACCEPTED | Existing proxy/smoke results are not board-validated and no accepted `.xmodel` exists |
| Stage 4 Vivado overlay | NOT STARTED | Plan forbids bitstream work before model gate passes |
| Stage 5 PetaLinux/board | NOT STARTED | No accepted xmodel/overlay |
| Stage 6 performance acceptance | NOT STARTED | No board inference evidence |
| Custom Transformer IP | NOT AUTHORIZED | Required fallback prerequisites are not all satisfied |

## Next viable options

1. Obtain a Vitis AI 3.5-compatible model graph/export flow that produces a
   continuous DPU subgraph, then rerun Inspector and compiler with the exact
   B1024/URAM architecture.
2. Test a genuine RTMW-l/m checkpoint through the same accuracy and compiler
   gates. The existing RTMW candidate evidence is not enough to claim success.
3. If both Transformer and RTMW routes fail the AP/throughput gates, preserve
   this evidence and begin the separately authorized custom Transformer engine
   plan; do not start it merely because ONNX export or an empty xmodel exists.
