# Vivado Video Pipeline Experiments

This folder collects Vivado block design notes, exported TCL, address maps, and screenshots for HDMI input, AXI4-Stream preprocessing, tensor buffers, and YOLO/DPU integration experiments.

The current goal is not a final bitstream. The first milestone is a simulation-first video path:

```text
HDMI_IN or simulated video source
  -> HDMI RX / Video In
  -> Video In to AXI4-Stream
  -> AXI4-Stream Video
  -> scaler / resize 1080p to 640x640
  -> color convert / RGB order fix
  -> YOLO input formatter / quantizer placeholder
  -> frame buffer / tensor buffer in DDR
  -> YOLO accelerator / DPU placeholder
  -> PS postprocess / NMS
  -> compact result output
```

## First Study Targets

- `docs/hdmi_to_yolo_pipeline.md`: HDMI/AXI4-Stream IP roles, interface assumptions, simulation-first source plan.
- `docs/yolo11m_board_flow.md`: YOLO11m architecture source, board deployment sequence, buffer contracts.
- `docs/bottleneck_candidates.md`: profiling hypotheses and measurement methods.

## Simulation-First Acceptance

Before integrating real HDMI or YOLO accelerator IP, verify:

- AXI4-Stream source emits a consistent frame size.
- `tuser` marks start-of-frame and `tlast` marks end-of-line.
- Downstream placeholder blocks preserve frame boundaries.
- Output candidate is a 640x640 RGB tensor or explicitly documented layout.
- Mock YOLO output can be tied back to `frame_id` and timestamp.

Do not treat experiments here as final integration until clock/reset, frame boundary, buffer ownership, and software-visible register contracts are written down and verified.
