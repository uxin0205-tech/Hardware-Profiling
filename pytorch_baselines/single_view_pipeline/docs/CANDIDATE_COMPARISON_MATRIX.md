# 候選比較矩陣

## 1. 使用規則

這份矩陣不是用來「選數字最好看」的模型，而是確保每個候選在相同條件下留下 evidence。

### 不可混用的概念

- **Numeric precision**：FP32、FP16、INT8。
- **Model accuracy**：mAP、precision、recall、OKS、PCK。
- **Host latency**：PC GPU/CPU 上的時間。
- **Board latency**：PYNQ-ZU 上含 DPU/CPU subgraph 與 runtime scheduling 的時間。

INT8 代表數值格式，不代表 accuracy 一定合格；ONNX export 成功也不代表 Vitis AI compiler 或 PYNQ-ZU runtime 成功。

### 比較限制

1. 不同 dataset、split、metric、confidence/NMS threshold 的 accuracy 不得直接排名。
2. Synthetic/random input latency 不能當 accuracy evidence。
3. COCO validation 只能當通用 detection baseline，不能代替實際棒球 domain validation。
4. 未量測欄位填 `unknown`，不以理論估算冒充實測。
5. 先過 accuracy gate，再進 Vitis AI compile gate；compile 通過後才進 board runtime gate。

## 2. Detection candidates

### 2.1 已有 evidence

| ID | Candidate | Input | Numeric precision | Accuracy dataset | mAP50-95 | Precision | Recall | Host timing | Vitis AI compile | Board p95 | Status |
|---|---|---:|---|---|---:|---:|---:|---|---|---|---|
| D0 | YOLO11m baseline | 640 | Accuracy run：PyTorch validation default；synthetic latency：FP16 | COCO val2017, 5000 images | 0.5100 | 0.7408 | 0.6152 | val inference 11.15 ms/image；FP16 synthetic total 24.379 ms/frame | unknown | unknown | reference |
| D1 | YOLO11m, no retrain | 512 | PyTorch validation default | COCO val2017, 5000 images | 0.4931 | 0.7234 | 0.6050 | val inference 10.56 ms/image | unknown | unknown | proposed |
| D2 | YOLO11m, no retrain | 416 | PyTorch validation default | COCO val2017, 5000 images | 0.4700 | 0.7045 | 0.5842 | val inference 11.73 ms/image | unknown | unknown | proposed |
| D3 | YOLO11s | 640 | PyTorch FP16 inference | domain accuracy unknown | unknown | unknown | unknown | synthetic total 20.347 ms/frame | unknown | unknown | proposed |
| D4 | YOLO11m ONNX INT8 export smoke | 640 | ONNX INT8 PTQ | COCO8 calibration, 4 images | unknown | unknown | unknown | unknown | unknown | unknown | export-smoke-only |
| D5 | YOLO11m 512, 4-epoch fine-tune | 512 | PyTorch validation default | COCO val2017, 5000 images | 0.4671 | 0.6970 | 0.5912 | val inference 9.02 ms/image | unknown | unknown | experiment-not-selected |
| D6 | `yolo11m_bat.pt` | runtime default | PyTorch/CUDA | dataset/provenance unknown | unknown | unknown | unknown | single-view stage 10.96 ms/frame | unknown | unknown | blocked-handoff |

Interpretation：

- D1 相對 D0 的 COCO mAP50-95 delta 是 `-0.0169`；是否可接受必須由 application threshold 決定。
- D2 delta 是 `-0.0399`，下降較明顯。
- D5 顯示一次短期 fine-tune 沒有改善，但不能推論所有 fine-tune/QAT 都失敗。
- D3 缺相同 dataset accuracy，現在只能說 Host synthetic latency 較低，不能說它是最佳模型。
- D4 只有 export smoke evidence，calibration 只有 4 images，不能當正式 INT8 accuracy。

### 2.2 Detection candidate 必填欄位

| 欄位 | D0 | D1 | D2 | D3 | D4 | D5 | D6 |
|---|---|---|---|---|---|---|---|
| Weight SHA256 | 演算法端提供 | 演算法端提供 | 演算法端提供 | 演算法端提供 | 演算法端提供 | 演算法端提供 | 演算法端提供 |
| Domain dataset version | unknown | unknown | unknown | unknown | unknown | unknown | unknown |
| Per-class bat recall | 不適用/另模型 | 不適用/另模型 | 不適用/另模型 | unknown | unknown | unknown | unknown |
| Per-class ball recall | unknown | unknown | unknown | unknown | unknown | unknown | 依 class definition |
| Inspector result | unknown | unknown | unknown | unknown | unknown | unknown | unknown |
| Compiler result | unknown | unknown | unknown | unknown | unknown | unknown | unknown |
| CPU fallback ratio | unknown | unknown | unknown | unknown | unknown | unknown | unknown |
| Board p50/p95 | unknown | unknown | unknown | unknown | unknown | unknown | unknown |
| End-to-end drop rate | unknown | unknown | unknown | unknown | unknown | unknown | unknown |

## 3. Pose candidates

| ID | Candidate | Crop | Keypoints | Numeric precision | Accuracy dataset/metric | Current latency | Vitis AI compile | Board p95/person | Status |
|---|---|---:|---:|---|---|---|---|---|---|
| P0 | ViTPose+ Large WholeBody | 192x256 | 133 | PyTorch FP16 | unknown | 30.37 ms/frame stage in 294-frame run；平均約 4 persons/frame | unknown | unknown | reference-only |
| P1 | Smaller ViTPose variant | fixed | 需求決定 | FP16/INT8 candidate | unknown | unknown | unknown | unknown | proposed |
| P2 | RTMPose tiny/small | fixed | 需求決定 | FP16/INT8 candidate | unknown | unknown | unknown | unknown | proposed |
| P3 | YOLO11-pose n/s | fixed | model-defined | FP16/INT8 candidate | unknown | unknown | unknown | unknown | proposed |
| P4 | Host/GPU ViTPose baseline | 192x256 | 133 | Host FP16 | domain metric unknown | network + Host GPU 尚未量測 | 不需 DPU | 不適用 | architecture-option |

P0 的 weight 約 `588.68 MiB`，且目前程式會處理所有 person。第一版若只需要 pitcher 或少數關節，應先由演算法/application owner 凍結需求，不能由硬體端自行刪 keypoints 或 layer。

## 4. Scheduling candidates

模型與執行頻率要分開比較。相同模型可有不同 schedule：

| ID | Detection cadence | Pose cadence | Person policy | Tracking/interpolation | Accuracy impact | End-to-end p95 | Status |
|---|---|---|---|---|---|---|---|
| S0 | every frame | every detected person, every frame | all persons | none | unknown | Host reported 60.22 ms/frame steady-state | reference |
| S1 | every 2 frames | 15 FPS | pitcher only | required | unknown | unknown | proposed |
| S2 | every 3 frames | 10 FPS | pitcher only | required | unknown | unknown | proposed |
| S3 | every frame | Host/GPU asynchronous | selected persons | queue required | unknown | unknown | architecture-option |

降頻不是免費加速：必須另外驗證 missed event、tracking drift、timestamp alignment、queue overflow 與 worst-case latency。

## 5. Joint decision record

### 5.1 Hard gates

候選必須同時通過：

```text
domain critical-class metric >= approved acceptance threshold
AND Vitis AI compiler result == pass
AND CPU fallback ratio <= approved limit
AND board end-to-end p95 <= frame budget
AND dropped-frame rate <= approved limit
AND input/output tensor contract == runtime contract
```

Frame budget：

- 30 FPS：`33.33 ms/frame`
- 60 FPS：`16.67 ms/frame`

### 5.2 Decision table

| Decision field | Value |
|---|---|
| Target release | 第一版 PYNQ-ZU demo |
| Target FPS | 由老師/application owner 在 handoff meeting 凍結 |
| Detection acceptance metric | 由演算法端提出、老師簽認 |
| Pose acceptance metric | 由演算法端提出、老師簽認 |
| Max persons `K` | 共同凍結 |
| Selected detection candidate | 尚未選定 |
| Selected pose candidate | 尚未選定 |
| Selected schedule | 尚未選定 |
| Selection evidence links | 通過所有 hard gates 後填入 |

現在不應選定任一 candidate，因為 domain validation、acceptance threshold、compiler result 與 board p95 都還不完整。

## 6. 建議執行順序

1. 演算法端補齊 D6 與 P0 的 provenance、domain accuracy、pre/postprocess。
2. 老師凍結 30/60 FPS、critical-class thresholds、max persons `K` 與 pose cadence。
3. 先比較 D0、D1、D3 的 domain accuracy；不要先對所有候選做 Vitis AI。
4. 將 accuracy 合格的 1–2 個候選送入 inspector/quantizer/compiler。
5. 從 `.xmodel` 讀取 tensor metadata，對齊 Phase 1 DDR frame contract。
6. 在 PYNQ-ZU 回報 p50/p95、throughput、drop rate、CPU fallback 與完整 command/log。
7. 回到本矩陣做共同選定與簽認。
