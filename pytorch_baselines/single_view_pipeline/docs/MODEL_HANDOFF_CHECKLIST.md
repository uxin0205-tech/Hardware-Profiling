# 模型交接問題表

## 1. 先說清楚責任

### 你／硬體端負責

- 把可接受的 input contract、latency、bandwidth、buffer 與 board 資源量出來。
- 用 Vitis AI inspector/quantizer/compiler 和 VART 產生 target-aware evidence。
- 說明哪些結果是 Host、哪些是 synthesis/compiler、哪些才是 board runtime。

### 演算法端負責

- 提供 model provenance、domain validation dataset、ground truth 與 evaluation command。
- 在共同接受的 dataset/metric 上回報 FP16、INT8 PTQ、QAT、較小模型或較小 input 的 accuracy。
- 說明 application 可以接受的最低 precision/recall/mAP/PCK/OKS。

### 老師／共同決策負責

- 決定第一版是 30 FPS 還是 60 FPS。
- 決定 accuracy acceptance threshold 與重要 class 的最低 recall。
- 決定 pose 必須每 frame 執行，或允許降頻、tracking、interpolation。

核心原則：

> 硬體端不單方面決定 accuracy 可以掉多少；演算法端也不能只交一個 weight 就要求硬體端保證 realtime。

## 2. 演算法端交接清單

### 2.1 Model provenance

| 檢查 | 要求的 evidence | Blocking rule |
|---|---|---|
| [ ] Model 名稱與版本 | model card、weight filename、SHA256 | 沒有 hash，不進候選矩陣 |
| [ ] Source repository/commit | Git URL + commit ID 或 release tag | 無法重現，不進量化 |
| [ ] Training dataset | dataset card、來源、影像數、授權 | 不清楚資料來源，不發布 |
| [ ] Train/val/test split | split file 或生成 script | 沒有獨立 validation，不做 accuracy 結論 |
| [ ] Class mapping | class ID、名稱、ignore policy | 與 runtime class ID 不一致即阻擋 |
| [ ] Label policy | person、pitcher、bat、ball 的標註規則 | 定義不清，不比較 recall |
| [ ] Preprocessing | color order、resize/letterbox、normalization、dtype | 與硬體 contract 不一致即阻擋 |
| [ ] Postprocessing | confidence、NMS IoU、max detections | 門檻不同時不可橫向比較 |
| [ ] License | model、dataset、code license | 不允許部署則停止 |

### 2.2 Accuracy evidence

| 檢查 | 要求的 evidence | 建議 metric |
|---|---|---|
| [ ] Domain validation dataset | 實際 GoPro/棒球場景、固定版本 | dataset version + image/frame count |
| [ ] Detection overall | evaluation JSON/CSV + command | mAP50-95、mAP50、precision、recall |
| [ ] Critical-class result | person/pitcher、bat、ball 分 class | per-class recall 優先 |
| [ ] Small-object result | ball 的 pixel-size bins | recall by object area |
| [ ] Pose result | 相同 crop/person policy | OKS mAP、PCK 或 application error |
| [ ] Failure cases | false positive/negative examples | 可追溯 frame ID |
| [ ] Acceptance threshold | 老師簽認的最低門檻 | 每個 critical class 分開定義 |

不能只交「看起來差不多」的 demo video。至少要有 command、dataset version、raw metric file 與可重現 environment。

### 2.3 Deployment candidates

每一個候選都要單獨回答：

- [ ] PyTorch weight 與 SHA256。
- [ ] 固定 input shape，例如 `1x3x640x640` 或 `1x3x512x512`。
- [ ] Export command、ONNX opset、input/output tensor names。
- [ ] FP32/FP16 baseline accuracy。
- [ ] INT8 方法是 PTQ 或 QAT。
- [ ] Calibration dataset 與 sample count。
- [ ] Quantized accuracy 與相對 baseline delta。
- [ ] Unsupported operators 或 custom postprocess。
- [ ] 是否允許 detection frame skipping。
- [ ] 是否允許只保留 pitcher ROI。

## 3. 硬體端交付清單

### 3.1 Frame 與 buffer contract

| 檢查 | 必須記錄 |
|---|---|
| [ ] Input source | TPG、HDMI、file replay 或 camera |
| [ ] Input format | width、height、FPS、RGB/BGR、bits/channel |
| [ ] AXI4-Stream Video | TDATA width、TUSER SOF、TLAST EOL、TKEEP |
| [ ] VPSS output | 640/512、RGB888、resize/letterbox policy |
| [ ] VDMA S2MM | VSIZE、HSIZE、STRIDE、frame stores、addresses |
| [ ] DDR buffer | shape、dtype、physical address、owner、cache flush/invalidate |
| [ ] Frame identity | frame_id、timestamp、dropped/invalid flag |
| [ ] Backpressure | FIFO full/empty、VDMA error、overflow evidence |
| [ ] Clock/reset | clock frequency、reset polarity/sequence、CDC/RDC evidence |

Phase 1 最低 evidence：

- 三個 DDR buffers 都是 `640x640x3 uint8`。
- `VSIZE=640`、`HSIZE=1920`、`STRIDE=1920`。
- 不同 frame hash 會更新。
- VDMA 無 error/overflow。
- 量測 frame interval，而不只看 buffer 能讀。

### 3.2 Performance contract

| Metric | 30 FPS gate | 60 FPS gate | Evidence |
|---|---:|---:|---|
| Frame interval | <= 33.33 ms | <= 16.67 ms | board timestamp |
| End-to-end p95 | 由老師確認 | 由老師確認 | capture-to-result trace |
| Dropped frames | 由老師確認 | 由老師確認 | frame_id gap counter |
| Detection cadence | 每 frame 或降頻 | 每 frame 或降頻 | runtime schedule |
| Pose cadence | 每 frame 或 5–15 FPS | 每 frame 或 5–15 FPS | runtime schedule |
| Max persons `K` | 固定需求 | 固定需求 | worst-case test clip |

`p95` 是主要 realtime gate；只回報 mean 不能證明 jitter 下仍穩定。

### 3.3 Vitis AI / DPU evidence

- [ ] Board part：`xczu5eg-sfvc784-1-e`。
- [ ] Vitis AI version、Docker image/tag。
- [ ] DPU architecture/arch JSON 或實際 overlay DPU fingerprint。
- [ ] Inspector report。
- [ ] Quantizer command、calibration log。
- [ ] Compiler command、compiler report、unsupported subgraphs。
- [ ] `.xmodel` SHA256。
- [ ] VART 讀出的 input/output dtype、shape、layout、scale/fix-point。
- [ ] DPU subgraph 與 CPU fallback 比例。
- [ ] Board p50/p95 latency、throughput、power/temperature context。
- [ ] End-to-end latency包含 preprocess、DPU、postprocess 與 scheduling。

## 4. 可直接拿去問演算法端的句子

請一次問一個具體問題，並要求 evidence：

1. 「請提供 `yolo11m_bat.pt` 的 training repository commit、weight SHA256、dataset version、class mapping 與 validation command。」
2. 「bat 與 ball 在實際 GoPro 棒球場景的 per-class recall 是多少？老師可接受的最低 recall 是多少？」
3. 「目前需要全部 133 個 whole-body keypoints，還是只需要投球分析使用的關節集合？請列出 keypoint IDs。」
4. 「第一版最多同時處理幾位 person？是否可先鎖定 pitcher，只對一個 ROI 跑 pose？」
5. 「請用同一份 domain validation set 比較 640 FP16、512 FP16、INT8 PTQ、INT8 QAT；回傳 raw metrics 與 command。」
6. 「Detection 是否允許每 2–3 frames 執行一次？Pose 是否允許 5–15 FPS，再由 tracking/interpolation 補時間軸？」
7. 「是否有已通過 Vitis AI inspector/compiler 的 candidate？若有，請提供 version、command、report 與 `.xmodel` metadata。」

## 5. 一次 30 分鐘會議怎麼跑

### 0–5 分鐘：凍結 application gate

- 第一版 30 FPS 或 60 FPS。
- Critical classes。
- 最多 person 數 `K`。
- Detection/Pose cadence。
- Accuracy threshold 的 owner 與確認日期。

### 5–15 分鐘：演算法端交接

- 確認 weight、dataset、metrics、pre/postprocess。
- 把缺少 evidence 的項目直接標成 `unknown`。
- 不在會議中用印象猜 accuracy。

### 15–25 分鐘：硬體端限制

- 展示 frame/buffer contract。
- 展示目前 Host latency，但明確標記不是 board proof。
- 說明下一個 Vitis AI inspector/compiler 與 board profile gate。

### 25–30 分鐘：留下可執行 action

每個 action 都記錄：

| 欄位 | 寫法 |
|---|---|
| Owner | 具體人名或 team |
| Artifact | 檔名、report 或 command output |
| Metric | 明確單位與 dataset |
| Due | 明確日期 |
| Blocking decision | 缺少時阻擋哪個 candidate |

## 6. 共同 Model-Selection Gate

候選只有在以下全部成立時才能標記為 `selected`：

- [ ] Domain validation dataset 與 acceptance threshold 已凍結。
- [ ] Accuracy command 可重現，且 critical-class metrics 過門檻。
- [ ] Input/preprocess/output contract 已凍結。
- [ ] Vitis AI inspector/compiler 通過，CPU fallback 在可接受範圍。
- [ ] `.xmodel` tensor metadata 已與 runtime buffer 對齊。
- [ ] PYNQ-ZU p50/p95、throughput、drop rate 已量測。
- [ ] 30/60 FPS end-to-end gate 通過。

任一項缺少時，status 只能是 `proposed`、`measuring` 或 `blocked`，不能寫成已選定。
