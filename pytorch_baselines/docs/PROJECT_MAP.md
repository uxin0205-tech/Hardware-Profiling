# Project Map

## 1. 範圍與實際狀態

實際 workspace：

```text
C:\Users\uxin0\hardware_profiling\pytorch_baselines
```

這個資料夾同時承擔四種工作，但它們不是同一條 runtime：

| 區域 | 目的 | 現在的狀態 |
| --- | --- | --- |
| `single_view_pipeline/` | 讀取影片、偵測 person/ball/bat、對 person crop 做 ViTPose wholebody、輸出 JSON | 已有 Host CUDA smoke test 與 profiling 證據 |
| `scripts/` + `requirements-*.txt` | YOLO baseline、latency、COCO 驗證、輸入尺寸實驗、fine-tuning、ONNX export/分析 | Host-side 工具集，與板端 DPU 分開 |
| `docker/vitis-ai/` | Vitis AI PyTorch/ONNX quantizer、XIR compiler 的 host environment | CPU image 與 ONNX image 已建立驗證流程；仍需要目標 `arch.json` 才能編譯板端模型 |
| `docs/` + `outputs/` | 保存架構、決策、報告與實驗輸出 | `outputs/` 是生成物，不是 source of truth |

最重要的界線：目前資料夾可以完成「Host 推論、profiling、模型格式/量化前置、Vitis AI host 工具驗證」，但不能單靠這個資料夾產生或假設目前 PYNQ-ZU 已有 DPU。

## 2. 整體資料流

### 2.1 目前可執行的 single-view software flow

```mermaid
flowchart TD
    A[MP4 video path] --> B[cv2.VideoCapture]
    B --> C[Frame: BGR HxWx3]
    C --> D[YOLO11m detector]
    D --> E[person bbox]
    E --> F[expand bbox by 1.25]
    F --> G[crop original BGR frame]
    G --> H[ViTPose wholebody]
    H --> I[133 keypoints mapped to full frame]
    D --> J[sports ball class 32]
    C --> K[YOLO11m bat model]
    I --> L[per-frame JSON record]
    J --> L
    K --> L
    L --> M[video_stem_results.json]
```

### 2.2 未來 DPU flow 的正確分界

```mermaid
flowchart LR
    A[Video source / TPG / HDMI] --> B[VPSS resize]
    B --> C[VDMA S2MM]
    C --> D[PS DDR RGB888 uint8]
    D --> E[software or hardware input adapter]
    E --> F[INT8 xmodel tensor layout/scale]
    F --> G[DPU runner via VART]
    G --> H[output tensor adapter]
    H --> I[decode and NMS]
    I --> J[compact result / JSON / stream]
```

`single_view_pipeline/main.py` 不是 DPU runner。它是 Host PyTorch/Ultralytics/自製 ViTPose 的參考流程；未來移植時，應以它的輸入輸出行為作為 golden reference，再替換 detector/pose stage。

## 3. Single-view pipeline 的詳細責任

詳細流程與介面：[`single_view_pipeline/ARCHITECTURE.md`](../single_view_pipeline/ARCHITECTURE.md)

| Stage | 目前實作 | 輸入 | 輸出 |
| --- | --- | --- | --- |
| 啟動與 device | `main()`, `get_device()` | CLI video path、可用 CUDA | 三個模型、`cv2.VideoCapture`、device |
| Person/ball detection | `process_frame()` + `yolo11m.pt` | BGR frame | person bbox、sports ball bbox |
| Bbox expansion | `expand_bbox_xyxy()` | `[x1,y1,x2,y2]`、frame 尺寸、factor `1.25` | clamp 後的 bbox |
| Person crop | `crop_frame()` | 原始 frame、expanded bbox | crop image + crop origin |
| Wholebody pose | `ViTPoseFlash` | person crops | 每人 133 個 wholebody keypoints |
| Bat detection | `process_frame()` + `yolo11m_bat.pt` | 同一張 BGR frame | bat bbox 與可選 keypoints |
| 座標回映 | `offset_keypoints()` | crop-local keypoints、origin | full-frame keypoints |
| 輸出 | `main()` | frame records | `<video_stem>_results.json` |

目前模型檔的角色：

- `single_view_pipeline/weights/yolo11m.pt`：person 與 sports ball detection；COCO class `0` 是 person，class `32` 是 sports ball。
- `single_view_pipeline/weights/yolo11m_bat.pt`：bat detection/optional keypoints；這是另一個模型，不能與 `yolo11m.pt` 視為同一組權重。
- `single_view_pipeline/weights/splitted_vitpose+_large_coco_wholebody_half.pth`：ViTPose+ wholebody checkpoint；由本地 `ViTPoseFlash` wrapper 載入。

### 3.1 `PERSON_CROP_PADDING = 1.25` 的真實意思

它不是把圖片放大 1.25 倍，也不是把模型 input 改成 1.25 倍。對每一個 person bbox，程式先計算 bbox 中心，再把 bbox 的寬與高各乘以 `1.25`，最後限制在原始 frame 邊界內，才從原始 frame 切出 crop。

例如原始 bbox 是 `x=100..300, y=200..600`：

```text
原始寬 = 200，原始高 = 400
擴張後寬 = 250，擴張後高 = 500
中心點不變
再將 x1/y1/x2/y2 clamp 到 frame 邊界
```

目的在於讓 ViTPose 看到人體周圍的上下文，減少手、腳或球拍貼近 bbox 邊緣時被截斷。代價是 crop 變大，ViTPose 的輸入像素與 GPU memory pressure 可能上升。

## 4. JSON 輸出契約

輸出是由 frame record 組成的 JSON list：

```json
{
  "frame_index": 0,
  "persons": [],
  "bats": [],
  "balls": []
}
```

person record：

```json
{
  "class": "person",
  "bbox": [x1, y1, x2, y2],
  "confidence": 0.0,
  "keypoints": [[x, y, score]]
}
```

ball record：

```json
{
  "class": "ball",
  "bbox": [x1, y1, x2, y2],
  "confidence": 0.0,
  "keypoints": [[cx, cy, confidence]]
}
```

這個 JSON 是軟體 golden output。若未來做 FPGA/DPU，應先用同一影片比對 detector/pose 的數值與誤差，再討論硬體加速。

## 5. Profiling 的意義

目前 single-view 的同步 CUDA profiling 證據約為：

| Stage | 時間 |
| --- | ---: |
| video read/decode | 3.83 ms/frame |
| YOLO person/ball | 12.47 ms/frame |
| ViTPose | 30.37 ms/frame |
| YOLO bat | 10.96 ms/frame |
| postprocess | 1.17 ms/frame |
| JSON write | 1.28 ms/frame |
| total | 60.22 ms/frame |

換算 `1000 / 60.22` 約為 `16.61 FPS`。所以目前不是 60 FPS pipeline；主要瓶頸是 ViTPose，其次是兩個 YOLO 推論。這個數字是 Host CUDA pipeline，不是 PYNQ-ZU DPU latency。

## 6. Host model experiment layer

| 檔案 | 作用 | 主要產物 |
| --- | --- | --- |
| `scripts/check_gpu_model_stack.py` | 檢查 torch/CUDA/GPU/ONNX Runtime providers | environment report |
| `scripts/smoke_torch_env.py` | 最小 torch tensor smoke test | console evidence |
| `scripts/profile_yolo11_latency.py` | synthetic 1080p RGB frame，量 preprocess/inference/NMS/total | `outputs/*.json`, `*.csv` |
| `scripts/analyze_yolo11_architecture.py` | 比較 YOLO11m/s layers、params、FLOPs | architecture summary |
| `scripts/validate_yolo11_dataset.py` | COCO/目標 dataset mAP、precision、recall | validation JSON + run directory |
| `scripts/prepare_coco_*.py` | 下載/準備 COCO train/val | dataset files |
| `scripts/train_yolo11m_compression_smoke.py` | 小型 compression/training smoke | training report |
| `scripts/train_yolo11m_imgsz512_finetune.py` | 512 input fine-tune/preflight | checkpoint + report |
| `scripts/export_yolo11m_int8_smoke.py` | ONNX/INT8 export smoke | ONNX/export report |
| `scripts/summarize_yolo11m_compression_results.py` | 合併不同輸入尺寸/量化/訓練結果 | comparison JSON/CSV |

這層的正確順序是：

```text
FP32/FP16 Host baseline
-> accuracy baseline
-> latency split
-> yolo11m vs yolo11s / input size experiment
-> ONNX export
-> Vitis AI quantization/operator check
-> target DPU compile
```

## 7. Docker 內到底放了什麼

Docker 設定在 [`docker/vitis-ai/`](../docker/vitis-ai/)：

### CPU service

- Compose service：`vitis-ai`
- Base image：`xilinx/vitis-ai-pytorch-cpu:ubuntu2004-3.5.0.306`
- 工作目錄：`/workspace/pytorch_baselines`
- Mount：Windows 專案根目錄 bind mount 到 `/workspace/pytorch_baselines`
- Conda environment：`vitis-ai-pytorch`
- 可用責任：PyTorch Vitis AI quantizer API、NNDCT、XIR compiler `vai_c_xir`
- `vai_q_pytorch` 的意義：在這個 image 內通常是 Python `pytorch_nndct` API，不一定存在同名 shell command。

### ONNX service

- Compose service：`vitis-ai-onnx`
- Derived image：`local/vitis-ai-onnx:3.5`
- Build source：Vitis AI Git branch `v3.5`
- Pinned packages：`onnx==1.14.1`、`onnxruntime==1.14.1`、`onnxruntime_extensions`、`protobuf`
- Installed tool：Vitis AI `vai_q_onnx`
- Compiler：沿用 `vai_c_xir`

`onnx==1.14.1` 與 `onnxruntime==1.14.1` 是刻意固定的相容性選擇；較新的 ONNX Runtime API 曾造成 Vitis AI ONNX quantizer import error。不要把這個 pin 隨意升級。

### Docker 不包含的東西

- 不包含目前 PYNQ-ZU 的 DPU bitstream。
- 不會自動產生與板子匹配的 `arch.json`。
- 不等於板端 VART/XIR/`xdputil` runtime。
- 不會把普通 `.pt` 直接變成目前板子可執行的 `.xmodel`。

## 8. 目前硬體邊界

已確認的 Phase 1 data path 是：

```text
TPG/future HDMI -> VPSS -> AXI VDMA S2MM -> PS DDR -> PYNQ Python
```

已確認的軟硬體 frame contract：

```text
640 x 640 x 3 RGB888 uint8 in PS DDR
```

這是 video/VDMA buffer contract，不是 DPU tensor contract。DPU adapter 之後仍要依 quantized `.xmodel` metadata 取得 layout、dtype、scale/fix-point 與 buffer ownership。

目前板端尚未具備：

1. DPU IP instance。
2. 與 DPU bitstream 產生時完全對應的 `arch.json`。
3. 可由此板端 image 使用的 VART/XIR/`xdputil` runtime。
4. YOLO11/ViTPose `.xmodel` 的板端 execution evidence。

因此「Docker verification PASS」只表示 Host 工具可用，不表示板端 DPU 已可跑。

## 9. 建議的硬體化順序

```text
1. 保留目前 Phase 1 SD/overlay 作為回復點
2. Vivado/Vitis/PetaLinux 2023.1 建立新 Phase 2 design
3. 在 target part xczu5eg-sfvc784-1-e 上整合 DPUCZDX8G
4. 固定 AXI-Lite control、DPU M_AXI DDR、interrupt、clock/reset、CMA
5. 產生 .bit/.hwh/XSA 與 exact arch.json
6. 用同一 XSA 建 PetaLinux image，加入 VART/runtime/device tree
7. 第二張 SD 開機，先驗證 DPU/runtime，再編譯 model
8. 先 YOLO11s INT8，後 YOLO11m；最後再處理 ViTPose
```

硬體整合時必須另外檢查 AXI burst/alignment、AXIS valid-ready/backpressure、clock/reset domain、CDC/RDC、VDMA frame boundary、DDR bandwidth、CMA 連續記憶體與 output tensor ownership。

## 10. 這個資料夾目前不負責的事情

- 不負責產生 Vivado IP/bitstream；真正的 hardware project 在上層 `hardware_imple/phase1_ip_first`，且目前既有 overlay 是 Phase 1。
- 不負責安裝 AMD 授權/下載需要登入的 Vivado 或 PetaLinux installer。
- 不負責把目前 PYNQ image 改成 DPU image。
- 不負責宣稱 60 FPS；每一個 FPS 都要附 timing split 與 workload。
- 不負責把 mAP smoke dataset 結果當成正式 COCO/目標場景 accuracy。
