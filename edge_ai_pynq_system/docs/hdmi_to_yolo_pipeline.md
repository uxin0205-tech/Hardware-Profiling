# HDMI In to YOLO Pipeline Plan

This note defines the first hardware path to study before a real HDMI source or YOLO accelerator is available. The goal is to make the video dataflow and profiling points explicit, not to claim a finished bitstream.

## Target Dataflow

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
  -> YOLO output buffer
  -> PS postprocess / NMS
  -> bbox / person ROI / compact result
  -> Wi-Fi / Host
```

First-pass rule: keep the main image path in PL/AXI4-Stream as long as possible. Avoid this slow prototype path as the primary design:

```text
HDMI In -> DDR -> Python NumPy -> OpenCV resize/cvtColor -> YOLO
```

## Vivado IP Study List

| IP / block | Role in first pipeline | Notes to verify |
| --- | --- | --- |
| HDMI RX / Video In | Receives physical HDMI when hardware source exists. | Board-specific HDMI front-end, pixel format, clocking, reset. |
| Video In to AXI4-Stream | Converts video timing to AXI4-Stream Video. | `tuser` start-of-frame, `tlast` end-of-line, `tvalid/tready` behavior. |
| Test Pattern Generator | Simulation-first source when HDMI source is missing. | Use 1080p60 pattern to exercise downstream stream logic. |
| Video Timing Controller | Generates or checks timing. | Needed if the selected video source/sink requires timing signals. |
| AXI4-Stream FIFO | Absorbs small backpressure and clock uncertainty. | Does not replace a real frame buffer for long stalls. |
| Video Processing Subsystem / Scaler | Resize 1920x1080 to YOLO input size. | Confirm RGB888 input/output, 640x640 support, latency, clock rate. |
| Color Space Converter | Fixes RGB/BGR/YUV ordering if needed. | Verify source pixel format before inserting this block. |
| VDMA / Frame Buffer Write | Writes selected frames/tensors to DDR. | Define stride, alignment, buffer ownership, cache policy. |
| AXI DMA | Moves tensors/results for accelerator or PS access. | Use only for tensor/result transfers, not repeated full-frame Python copies. |
| Zynq UltraScale+ PS | Control, postprocess, packetization. | Owns registers, buffer descriptors, result output. |
| Processor System Reset | Reset synchronization. | Reset polarity and sequence must match each clock domain. |
| Clocking Wizard | Generates video/AXI clocks. | 1080p60 RGB requires at least one pixel per cycle near 124.4 MHz effective rate. |

## AXI4-Stream Video Contract

Assumption for first design notes:

```text
tdata: one RGB888 pixel in 24 bits unless selected IP packs differently
tvalid/tready: valid-ready transfer, one accepted pixel when both are high
tuser: asserted on first pixel of frame
tlast: asserted on last pixel of each line
```

Do not connect downstream IP until these are confirmed from the selected Vivado IP documentation or simulation waveforms.

## Clock and Reset Plan

| Domain | Candidate blocks | Risk |
| --- | --- | --- |
| HDMI pixel/video clock | HDMI RX, Video In front-end | Board/source dependent. |
| AXI4-Stream video clock | scaler, color converter, formatter | Must sustain 1080p60 stream rate. |
| AXI memory clock | VDMA/DMA, DDR interconnect | Bandwidth and burst efficiency matter. |
| PS/control clock | AXI-Lite registers, interrupts | Control path must not block pixel stream. |

Every domain crossing needs an explicit IP-supported CDC path, async FIFO, or AXI interconnect crossing. Do not pass frame-control signals directly between unrelated clocks.

## Simulation-First Inputs

Use these in order:

1. Vivado Test Pattern Generator or AXI4-Stream video source at 1920x1080@60.
2. RTL/HLS testbench that emits frame-like AXI4-Stream pixels with correct `tuser` and `tlast`.
3. Video file converted to frame sequence, then fed into a software or HLS testbench.

First acceptance target:

```text
source emits frame boundaries
resize/color/formatter path preserves frame boundaries
output is a 640x640 RGB tensor candidate
placeholder YOLO output can be associated with frame_id and timestamp
```

## YOLO Placeholder Path

Until the accelerator/DPU path exists:

```text
640x640 RGB tensor buffer
  -> mock YOLO result generator
  -> bbox format
  -> PS postprocess / compact packet path
```

This keeps software-visible contracts testable without blocking on accelerator integration.
