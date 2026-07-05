# Latency Budget

第一個有意義的 latency target 是 one-camera real-time operation at 60 FPS input。60 FPS 的 frame period 是 16.67 ms。

## Budget Template

| Stage | Target | Notes |
| --- | ---: | --- |
| HDMI RX / video front-end | TBD | 需要在 board 上量測。 |
| PL preprocessing | 1 frame streaming latency plus line buffers | 盡量 target 1 pixel/cycle。 |
| DDR write for YOLO tensor | TBD | 取決於 DMA/video buffer path。 |
| YOLO / DPU inference | TBD | 依 model size 與 quantization 量測。 |
| YOLO postprocess / NMS | TBD | 在 PS 上量測；可能需要 top-K。 |
| Pose / feature extraction | TBD | 如果加入 ViTPose，預期會是 bottleneck。 |
| Packet packaging | < 1 ms | Compact results 應該很小。 |
| Wi-Fi send | TBD | 用 fake stream benchmark 量 latency 與 jitter。 |

## ViTPose Note

ViTPose 可能主導 latency，特別是每個 person crop 都跑一次時。不要在 profiling 前承諾 full ViTPose-L accelerator：

- exact model；
- crop size；
- persons per frame；
- per-person latency；
- batching behavior；
- top-K filtering effect；
- tracking reuse across frames。