# 現有模型 Baseline

## 1. 這份文件回答什麼

這份 baseline 只描述目前交付的 Host CUDA inference pipeline 與已存在的本機量測。它不替演算法端決定 accuracy 可以下降多少，也不把 Host/COCO 結果當成 PYNQ-ZU board proof。

Evidence level：

- **confirmed-code**：可由目前 source code 直接確認。
- **confirmed-local**：已由本機 artifact 或 profiling 記錄確認，但大型 artifact 不放進 Git。
- **unknown**：現有交付物無法回答，必須由指定 owner 補證據。

## 2. 現有交付物

Git 只發布以下小型檔案：

| 檔案 | 用途 | Evidence |
|---|---|---|
| [`main.py`](../main.py) | 完整 detection、pose、postprocess 與 CLI | confirmed-code |
| [`requirements.txt`](../requirements.txt) | Host Python/CUDA dependencies | confirmed-code |
| [`ARCHITECTURE.md`](../ARCHITECTURE.md) | 既有架構與 profiling 摘要 | confirmed-local |

執行時另外需要下列未提交模型：

| Runtime artifact | 本機大小 | `main.py` 是否載入 | 說明 |
|---|---:|---|---|
| `yolo11m.pt` | 38.80 MiB | 是 | person 與 COCO sports ball detector |
| `yolo11m_bat.pt` | 40.28 MiB | 是 | bat detector/keypoint model；training provenance 未提供 |
| `splitted_vitpose+_large_coco_wholebody_half.pth` | 588.68 MiB | 是 | ViTPose+ Large WholeBody FP16 |
| `yolo11m.onnx` | 76.89 MiB | 否 | 存在於本機，但目前 CLI 不使用 |
| `yolo11m_bat.onnx` | 80.00 MiB | 否 | 存在於本機，但目前 CLI 不使用 |

## 3. 已確認 dataflow

```text
MP4 file
  -> OpenCV VideoCapture
  -> BGR uint8 frame
      -> YOLO yolo11m.pt
          -> person bbox -> 1.25x bbox expansion -> person crops
              -> all crops batched into ViTPose+ Large
              -> 133 whole-body keypoints per person
          -> sports ball bbox -> bbox center keypoint
      -> YOLO yolo11m_bat.pt
          -> bat bbox + optional two keypoints
  -> frame_index/persons/bats/balls
  -> one JSON list written after the complete video
```

重要行為：

- `CONF_THRESHOLD = 0.25`。
- 每一個 video frame 都執行兩次 YOLO，沒有 detection frame skipping。
- 所有偵測到的 person 都進入 ViTPose，不是固定只跑一位 pitcher。
- ViTPose wrapper 使用 `torch.float16`，`IMAGE_SIZE = [192, 256]`；程式中的順序是 width、height。
- OpenCV 輸入是 BGR；ViTPose preprocessing 內部執行 `BGR2RGB`。
- Output JSON 沒有 timestamp、source camera ID、coordinate-system version 或 explicit frame validity。

## 4. 現有 output contract

```json
{
  "frame_index": 0,
  "persons": [
    {
      "class": "person",
      "bbox": [0.0, 0.0, 0.0, 0.0],
      "confidence": 0.0,
      "keypoints": [[0.0, 0.0, 0.0]]
    }
  ],
  "bats": [],
  "balls": []
}
```

目前 bbox 是 `xyxy` full-frame coordinate；person keypoints 先在 crop 上推論，再 offset 回原始 frame。這些規則雖可由 code 確認，但正式 handoff 仍應加入 schema version、pixel coordinate convention 與 frame ID/timestamp。

## 5. 現有量測

### 5.1 Single-view pipeline Host CUDA

既有同步 stage profiling 記錄：

| Stage | ms/frame | 證據限制 |
|---|---:|---|
| Video read/decode | 3.83 | 測試影片與 Host 環境限定 |
| YOLO person/ball | 12.47 | PyTorch/Ultralytics Host CUDA |
| ViTPose | 30.37 | 這段測試每 frame 平均約 4 個 person |
| YOLO bat | 10.96 | 自訂 bat weight，accuracy 未知 |
| Postprocess | 1.17 | 不含 network transport |
| JSON write equivalent | 1.28 | 實際為影片結束後一次寫檔 |
| Reported total | 60.22 | 約 16.61 FPS；不是 board FPS |

同一份本機 `cProfile` 的 whole-run total 是 `25.654755 s / 294 frames = 87.26 ms/frame`。它包含較完整的 Python run overhead，不能與 steady-state stage total 混成同一個 FPS。後續比較必須固定計時邊界並同時回報 p50、p95、mean。

294-frame output summary：

| 項目 | 數量 |
|---|---:|
| Frames | 294 |
| Person detections | 1180 |
| Bat detections | 219 |
| Ball detections | 1805 |

這些只是 prediction count。沒有 ground truth，所以不能據此計算 precision、recall、false positive 或 accuracy。

### 5.2 YOLO11 COCO/Host 實驗

以下為相同官方 COCO val2017（5000 images）的本機 validation：

| Candidate | mAP50-95 | Precision | Recall | Delta vs 640 |
|---|---:|---:|---:|---:|
| YOLO11m, imgsz 640 | 0.5100 | 0.7408 | 0.6152 | 0 |
| YOLO11m, imgsz 512, no retrain | 0.4931 | 0.7234 | 0.6050 | -0.0169 |
| YOLO11m, imgsz 416, no retrain | 0.4700 | 0.7045 | 0.5842 | -0.0399 |

本機另有一次 `imgsz512`、4 epochs fine-tune，mAP50-95 為 `0.4671`，低於未重訓的 512 結果。這只證明該次 training configuration 沒有改善結果，不代表所有 fine-tune 或 QAT 都會變差。

Host synthetic 1080p latency 記錄：

| Model | Total ms/frame | FPS | 限制 |
|---|---:|---:|---|
| YOLO11m FP16 | 24.379 | 41.02 | random frame、Host CUDA、不是 accuracy test |
| YOLO11s FP16 | 20.347 | 49.15 | random frame、Host CUDA、不是 board proof |

## 6. 現有硬體邊界

目前已提交的 Phase 1 contract 定義：

```text
TPG / future HDMI
  -> VPSS 640x640 RGB888
  -> VDMA S2MM
  -> three 640x640x3 uint8 DDR buffers

VSIZE = 640
HSIZE = 1920 bytes
STRIDE = 1920 bytes
```

來源：[Phase 1 contract verification](../../../hardware_imple/phase1_ip_first/docs/phase1_contract_verification.md)。

在 `origin/main` 的文件狀態中，真正從 DDR 讀回並證明內容持續更新仍是 board runtime gate。此 frame buffer 也不是最終 DPU tensor；真正的 dtype、layout、scale 與 fix-point 必須從 compiler/`.xmodel` metadata 取得。

## 7. 目前不能回答的問題

| 問題 | Owner | 為什麼現在不能回答 |
|---|---|---|
| 棒球 domain 的最低可接受 mAP/recall | 演算法端 + 老師 | 沒有 acceptance threshold |
| `yolo11m_bat.pt` 的正式 accuracy | 演算法端 | 沒有 dataset、split、label policy、metrics |
| INT8 後實際 accuracy drop | 演算法端 | 現有 INT8 ONNX 只有小型 export smoke evidence |
| 一幀最多處理幾位 person | 系統共同決策 | 程式現在處理所有人，需求卻未凍結 |
| 是否需要全部 133 pose keypoints | 演算法端 + application owner | 沒有下游 feature requirement |
| 任一候選能否編譯成目標 DPU `.xmodel` | 硬體端 | 尚無 target-aware inspector/compiler report |
| 任一候選的 PYNQ-ZU p50/p95 latency | 硬體端 | 尚無 VART board profiling |
| 30 FPS 或 60 FPS 哪個是第一版 acceptance gate | 老師 + 系統 owner | 需求仍寫 30–60 FPS |

## 8. Baseline 結論

目前最合理的下一步不是再盲目改模型，而是：

1. 用 [模型交接問題表](MODEL_HANDOFF_CHECKLIST.md) 取得 domain dataset、acceptance threshold 與 model provenance。
2. 用 [候選比較矩陣](CANDIDATE_COMPARISON_MATRIX.md) 在相同 dataset、metric、計時邊界下填入 evidence。
3. 只有通過 accuracy gate 的候選才進入 Vitis AI inspector/quantizer/compiler。
4. compiler 通過後，才在 PYNQ-ZU 量測 DDR frame contract、`.xmodel` tensor contract 與 board p50/p95 latency。
