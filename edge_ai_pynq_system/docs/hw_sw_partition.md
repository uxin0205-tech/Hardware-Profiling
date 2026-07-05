# Hardware / Software Partition

## 建議第一版分工

| Function | First placement | Reason |
| --- | --- | --- |
| HDMI input | PL/video IP | 原生 video path。 |
| RGB/BGR swap | PL preprocessing | 簡單 streaming transform。 |
| Crop/resize/letterbox | PL preprocessing | 避免 Python full-frame copies。 |
| YOLO inference | DPU / PL where available | 較合理的 acceleration target。 |
| YOLO postprocess / NMS | PS first | Threshold 與 model output format 比較容易修改。 |
| Tracking/top-K | PS first | Control-heavy 且 policy-dependent。 |
| ViTPose | Host 或 smaller PS/DPU experiment first | Full custom ViTPose accelerator 風險高。 |
| Multi-view fusion | Host | 跨 camera 的 global state。 |
| Wi-Fi packetization | PS | Compact metadata path。 |

## Acceleration Order

1. 先讓 data movement 與 result output 可量測。
2. 量測 YOLO input preprocessing 與 inference latency。
3. 用代表性的 person crops 量測 ViTPose。
4. 在 custom transformer RTL 前先嘗試 top-K / tracking reuse。
5. 只有在 profiling 指出 GEMM/QKV/attention/MLP/LayerNorm 是 bottleneck，且 bandwidth feasible 時，才考慮 custom ViTPose sub-block acceleration。