# Buffer Architecture

不是每個 stage 都需要存完整 1080p frame。

```text
HDMI In
  -> AXI4-Stream video
  -> PL resize / crop / color conversion
  -> DDR YOLO input tensor buffer A/B
  -> DPU / YOLO
  -> DDR YOLO output buffer
  -> PS postprocess
  -> Wi-Fi result packet
```

## Stage Buffering

| Stage | Buffering |
| --- | --- |
| HDMI / AXI4-Stream | Streaming。初期避免 full-frame buffer。 |
| PL preprocessing | 盡量用 streaming 與 line buffers。 |
| YOLO input | DDR tensor buffer。建議 double buffering。 |
| YOLO output | DDR output tensor buffer。 |
| PS postprocess | 讀 compact output tensors，寫 compact result packets。 |
| Wi-Fi | 只需要 result queue，不需要 raw frame queue。 |

## Ownership Contract

Double buffering 時，每個 tensor buffer 都需要明確 ownership state：

- free；
- being written by preprocessing；
- ready for inference；
- being consumed by DPU；
- ready for postprocess。

避免 buffer reuse 模糊不清。Frame ID 與 timestamp 應跟著 buffer descriptor 走，而不只是在 final packet 才出現。