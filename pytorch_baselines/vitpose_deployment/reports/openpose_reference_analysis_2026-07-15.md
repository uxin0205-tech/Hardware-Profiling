# AMD OpenPose reference analysis — 2026-07-15

Reference:

`https://docs.amd.com/r/en-US/ug1354-xilinx-ai-sdk/vitis-ai-OpenPose`

## What the reference actually provides

The Vitis AI Library OpenPose example uses the pre-defined model name
`openpose_pruned_0_3`. The related Openpose Detection page identifies it as a
Caffe model, with a square `368x368` input and 14 body keypoints. The library
API accepts an image and returns an `OpenPoseResult`; the sample uses
`vitis::ai::OpenPose::create()` and `run()` rather than showing a new ONNX →
quantizer → compiler flow.

The 14-point skeleton is:

```text
head, neck,
left shoulder/elbow/wrist,
right shoulder/elbow/wrist,
left hip/knee/ankle,
right hip/knee/ankle
```

## Difference from this project

| Item | AMD OpenPose reference | Current ViTPose Phase 2 |
|---|---|---|
| Model | `openpose_pruned_0_3`, Caffe | ViTPose++ Large/Small, PyTorch/ONNX candidates |
| Input | Square `368x368` | Fixed `1x3x256x192` person crop |
| Output | 14 body keypoints / OpenPose result | `1x133x64x48` heatmaps, WholeBody 133 points |
| Runtime | Vitis AI Library model wrapper | Custom VART/XIR runner and heatmap decode still required |
| Model packaging | Existing Vitis AI Library model name/package | No accepted `.xmodel` yet |
| Scope | Body pose | COCO-WholeBody including face, hands and feet |

Therefore OpenPose cannot replace the requested ViTPose WholeBody model and
cannot be used to claim 133-keypoint accuracy or the project AP gate.

## What can be reused

The reference is useful for a separate board smoke-test path:

1. verify that the DPU overlay, VART/runtime and model package can load a
   known Vitis AI Library pose model;
2. verify image input, model input-size query, inference, output decoding and
   coordinate rescaling on the PYNQ-ZU;
3. measure the board-side runtime independently from the ViTPose graph;
4. use the same profiling categories required by the Phase 2 plan.

This would validate the board/runtime path only. It would not validate
ViTPose's Transformer mapping, 133-keypoint decoding, WholeBody accuracy, or
the `>=60 crops/s` requirement for ViTPose.

## Local asset check

The current workspace and the local `local/vitis-ai-onnx:3.5` image were
searched for `openpose_pruned_0_3`, `OpenPose`, and `.xmodel`. Only the
existing ResNet50 probe xmodel was found; no OpenPose model asset is locally
available. No board smoke test was run and no external model package was
downloaded as part of this reference check.

## Decision for the deployment plan

Keep OpenPose as an optional **runtime/overlay smoke-test model**, not as a
model fallback for the WholeBody objective. The primary blocker remains the
ViTPose Transformer CPU/DPU partitioning documented in the Phase 2 failure
reports.
