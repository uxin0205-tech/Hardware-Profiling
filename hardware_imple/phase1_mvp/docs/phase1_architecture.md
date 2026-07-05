# Phase 1 MVP Architecture

This folder implements a simulation-first Verilog MVP for the PYNQ-ZU HDMI-In to YOLO-input preprocessing path.

## Dataflow

```text
axis_frame_generator
  -> axis_protocol_checker
  -> preprocess_stub
  -> axis_protocol_checker
  -> tensor_formatter_stub
  -> double_buffer_manager
  -> dummy_dpu_consumer
```

## Assumptions

- Language: Verilog / Verilog-2001 style. No SystemVerilog interface, class, package, or SVA is used.
- Input stream: RGB888 placeholder on AXI4-Stream, `TDATA_WIDTH=24`.
- Default input frame: 1920x1080.
- Default YOLO tensor candidate: 640x640x3 bytes.
- Tensor layout: NHWC contiguous byte writes are implemented first.
- NCHW is intentionally not implemented in this MVP.
- DDR is stubbed as base address plus byte offset.
- DPU is stubbed by `dummy_dpu_consumer`.
- Policy: no frame drop; if both buffers are unavailable, upstream must be backpressured.

## AXI4-Stream Contract

- `tvalid` stays asserted until an accepted transfer when the source has data.
- `tdata`, `tuser`, and `tlast` remain stable while `tvalid=1` and `tready=0`.
- `tuser` marks only the first pixel of a frame.
- `tlast` marks only the final pixel of each line.
- One pixel is accepted when `tvalid && tready`.

## Placeholder Boundary

`preprocess_stub` is not a real scaler. It emits a deterministic 640x640-style stream after each input frame start so that downstream tensor formatting, double buffering, and DPU handoff can be verified before Xilinx video IP is integrated.

The current replacement map is:

| MVP block | Future Xilinx/IP block |
| --- | --- |
| `axis_frame_generator` | Test Pattern Generator, HDMI RX, Video In to AXI4-Stream |
| `preprocess_stub` | Video Processing Subsystem / Scaler and Color Space Converter |
| `tensor_formatter_stub` | PL tensor formatter / quantizer |
| `double_buffer_manager` | VDMA/AXI DMA descriptors plus PS-visible control/status |
| `dummy_dpu_consumer` | DPU or selected YOLO accelerator handoff |

## Buffer Ownership

The two-buffer state machine is:

```text
free
-> being_written_by_PL
-> ready_for_inference
-> being_consumed_by_DPU
-> ready_for_postprocess
-> free
```

In this MVP, `ready_for_postprocess` is represented as a one-cycle release state before the buffer returns to `free`.

## Clock and Reset

All MVP modules use one simulation clock and an active-high synchronous reset. This avoids pretending CDC is solved. Future HDMI/video/DMA integration must add explicit CDC/RDC structure or vendor clock-domain crossing IP where domains differ.
