# Vitis AI 3.5 compiler probe round — 2026-07-15

This is a diagnostic record only. No result below is a WholeBody Pose deployment or board acceptance result.

## Inputs and target

- Model attempted: `artifacts/models/vitpose_official/vitpose_plus_small_wholebody_256x192_int8_signed.onnx`
- Candidate target: `DPUCZDX8G_ISA1_B1024`, taken from the Vitis AI 3.5 runtime target list.
- This target is consistent with the Vivado IP probe (`ARCH=1024`, PP/ICP/OCP=`8/8/8`), but the final URAM/fingerprint/bitstream alignment is not yet proven.

## Attempts

| Attempt | Method | Result | Evidence |
|---|---|---|---|
| C01 | Run `vai_c_xir.py` with a container `/tmp/arch_b1024.json` | Failed before model parsing: arch file was not visible/correctly passed | `artifacts/compiler_probe/small_b1024/compiler.log` |
| C02 | Write arch JSON to bind-mounted `/out`, then run compiler | Input file was malformed (`{target:DPU...}n`) due shell quoting; not a model result | `artifacts/compiler_probe/small_b1024/compiler_retry.log` |
| C03 | Correct JSON plus `vitis-ai-pytorch` environment PATH | Frontend/backend ran, but ONNX was treated as XIR: `op num: 0`, `DPU subgraph number 0`; an empty `.xmodel` was emitted | `artifacts/compiler_probe/small_b1024/compiler_path_fixed.log`, `vitpose_small_b1024.xmodel` |
| C04 | Deserialize C03 output with XIR API | Confirmed empty graph: graph name empty, root ops `0`, child subgraphs `0` | XIR readback command output |
| C05 | Use repository v3.0 `resnet50.xmodel` as valid-XIR control | Vitis AI 3.5 backend crashed with `XIR_SUBGRAPH_CREATE_CHILDREN_FOR_NONLEAF` | `artifacts/compiler_probe/resnet50_b1024/compiler.log` |

## Environment findings

- `vai_c_xir.py`, `xcompiler`, `xir`, and `target-factory` are present in the `vitis-ai-pytorch` environment, but that environment is not activated by the image default PATH.
- `xcompiler --version` after PATH correction reported `3.5.0`; target-factory and XIR also reported `3.5.0`.
- The image's XNN-C CLI source only exposes TensorFlow/TensorFlow2/Caffe model types; it does not expose an ONNX conversion command.
- Therefore passing a quantized ONNX file directly to `vai_c_xir.py` is invalid for this route and can silently produce an empty xmodel.

## Decision

The DPU IP repository is available and Vivado IP validation passed, but the current ONNX artifact has not reached a valid Vitis AI 3.5 XIR/DPU compilation path. No `.xmodel` from C03 is accepted. No bitstream was generated and no board test was attempted.

## Next viable paths

1. Obtain a Vitis AI 3.5-compatible PyTorch/NNDCT-to-XIR export path and a real ViTPose checkpoint/model graph; then rerun Model Inspector and compiler with the exact B1024 architecture.
2. Use a supported Vitis AI 3.5 ONNX deployment flow only if it produces a non-empty XIR graph and DPU subgraph; verify operator partition before any bitstream work.
3. If Transformer operators still do not form a continuous DPU subgraph, apply the project's RTMW fallback gates before considering custom hardware.
