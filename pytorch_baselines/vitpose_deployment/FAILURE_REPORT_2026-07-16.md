# WholeBody Pose Phase 2 Authoritative Failure Report — 2026-07-16

status: `NOT_ACCEPTED`

This report supersedes earlier status conclusions while preserving all raw reports and artifacts. It is the authoritative current report. No board keypoints, accepted `.xmodel`, full bitstream, AP, throughput, stability or SD-image success is claimed.

## Corrected toolchain state

- Target: `xczu5eg-sfvc784-1-e`.
- Vivado/Vitis HLS: 2023.1; Vitis AI: 3.5.
- Existing DPU repository: `tools/vitis_ai_dpu_v3.0/DPUCZDX8G_ip_repo_VAI_v3.0`.
- Vivado found `xilinx.com:ip:dpuczdx8g:4.1`.
- A one-core B1024/URAM temporary IP passed `validate_ip`.
- The current blocker is model mapping/accuracy, not DPU IP discovery.

## ViTPose route

### ViTPose++-Large — `NOT_ACCEPTED`

- NNDCT calibration and forward succeeded with output `[1,133,64,48]`.
- Inspector repeatedly placed LayerNorm, GELU, Softmax, MatMul, Select, Reshape and Transpose around CPU/DPU boundaries.
- Large evidence includes 324 partition records, 149 records with DPU subgraph number 0 and 102 CPU operators.
- Mode-2 export failed in `_mem_layout_changed(node)` because deploy optimizer received a `NoneType` memory layout.
- Fixing only the exporter would not remove repeated Transformer switching.

Evidence: `artifacts/compiler_probe/nndct_large_b1024/` and `artifacts/compiler_probe/inspector_large_b1024/`.

### ViTPose++-Small — `BLOCKED_NO_GENUINE_CHECKPOINT`

- Official WholeBody configuration and OneDrive checkpoint URL were identified.
- The official URL returned HTTP 403; no genuine Small `.pth`/`.pt` exists locally.
- Local Small ONNX files are conversion/interface candidates and cannot establish official checkpoint provenance or final AP.

Evidence: `reports/vitpose_small_final_inspector_gate_2026-07-15_v2.md`.

## RTMW route

### RTMW-l — `NOT_ACCEPTED`

- Official PyTorch checkpoint loaded successfully.
- Input: `[1,3,256,192]`.
- Outputs: `simcc_x=[1,133,384]`, `simcc_y=[1,133,512]`.
- Coarse backbone+neck outputs: `[1,512,16,12]` and `[1,1024,8,6]`.
- Full-graph Inspector traced 455 ops, then Vitis AI 3.5 crashed in device-allocation post-processing with `IndexError: list index out of range`; RTMCC/ScaleNorm head operations had already been assigned to CPU.
- Original SiLU backbone report contains 230 raw `aten::silu*` conversion-failure matches and 458 raw CPU-assignment matches. The report repeats nodes in summary/detail sections, but the switching is distributed throughout the backbone.
- SiLU-to-Hardswish rewrite produced zero CPU assignments and an explicit `All the operators are assigned to the DPU` result for the backbone.
- Zero-shot Hardswish one-crop displacement: median `50.8945 px`, p95 `105.2110 px`.
- Teacher/student recovery used 500 calibration crops, 30 epochs, 1,890 steps and independent 100-crop validation.
- Final high-confidence validation displacement: median `2.2361 px`, p95 `9.8615 px`; p95 failed the required `6 px` gate.
- PTQ, accepted xmodel and overlay are intentionally not attempted from this candidate.

Evidence:

- `artifacts/compiler_probe/inspector_rtmw_l_backbone_b1024/`
- `artifacts/compiler_probe/inspector_rtmw_l_backbone_hardswish_b1024/`
- `reports/rtmw_l_hardswish_distill500_e30.json`

### RTMW-m — `NOT_ACCEPTED`

- Official checkpoint SHA256: `6C481E4F9D3BED228984CF274289378151332AC7932812AD16DE77749AE2CFAF`.
- Its CSPNeXt backbone also uses SiLU.
- Original report contains 194 raw SiLU conversion-failure matches and 386 raw CPU-assignment matches.
- One-crop Hardswish displacement: median `53.0094 px`, p95 `112.0493 px`.
- Repeating RTMW-l's full distillation is rejected because the architecture failure is the same and RTMW-m starts from lower official accuracy.

Evidence:

- `artifacts/compiler_probe/inspector_rtmw_m_backbone_b1024/`
- `reports/rtmw_m_hardswish_diagnostic_1.json`

## Invalid xmodel inventory

The following files are retained only as failed raw-ONNX-to-compiler probes:

- `artifacts/compiler_probe/small_b1024/vitpose_small_b1024.xmodel` — 73,310 bytes.
- `artifacts/compiler_probe/small_vaiq_b1024/vitpose_small_vaiq_b1024.xmodel` — 73,309 bytes.

They came from empty/zero-op XIR graphs and are not deployment models. No accepted `.xmodel` exists.

## Current decision

- ViTPose++-Large, RTMW-l and RTMW-m DPU routes are closed as `NOT_ACCEPTED`.
- Genuine ViTPose++-Small remains unavailable.
- RTMW PTQ, DPU overlay, PetaLinux, Jupyter and SD-card work are out of scope at this stopping point.
- The preserved evidence authorizes only the custom-IP fallback's first bounded implementation: one reusable `16x16 INT8` GEMM tile.
- LayerNorm, Softmax, GELU, multi-tile replication and full Transformer sequencing remain gated on the single tile passing functional, AXI backpressure, synthesis, timing and resource checks.

## Next measurable gate

Implement `C[16x16] = A[16x16] x B[16x16]` with signed INT8 inputs and signed INT32 accumulation/output. Required evidence is NumPy/C++ parity, C simulation, HLS synthesis, RTL co-simulation, AXI stall/backpressure behavior, reset behavior, resource report and timing report. Passing this gate does not constitute WholeBody Pose deployment.
