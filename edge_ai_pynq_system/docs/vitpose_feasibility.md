# ViTPose Feasibility

ViTPose / ViTPose++ 很可能是主要 bottleneck，但 full ViTPose-L custom accelerator 風險很高。這部分要先當成 profiling problem，而不是直接進入 RTL implementation。

## 必要量測

- exact ViTPose model；
- input crop size；
- number of persons per frame；
- worst-case person count；
- per-person latency；
- batch pose latency；
- pose 是否每 frame 都跑；
- top-K filtering 是否可接受；
- tracking 是否能補 intermediate frames；
- smaller pose model 的 accuracy tradeoff。

## Acceleration Levels

| Level | Description | Risk |
| --- | --- | --- |
| 1 | PYNQ-ZU 只輸出 bbox / ROI / feature；Host 跑 ViTPose。 | Low |
| 2 | PYNQ-ZU 跑 smaller pose model 或 top-K pose jobs。 | Medium |
| 3 | 對 ViTPose 部分 sub-block 做 custom accelerator：GEMM、QKV projection、attention、MLP、LayerNorm、transformer block。 | High |
| 4 | Full ViTPose accelerator。 | Very high |

## 第一個 Feasibility Experiment

用實際 YOLO detections 量測 software ViTPose latency：

1. 收集代表性 frames。
2. 跑 YOLO 並保存 top-K person crops。
3. 分別量 per-crop 與 batched ViTPose。
4. 依 person count 回報 latency distribution。
5. 評估 tracking 是否能補 skipped/intermediate frames。