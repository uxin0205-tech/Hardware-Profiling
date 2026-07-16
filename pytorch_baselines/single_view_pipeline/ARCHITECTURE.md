# Single-View Pipeline 架構整理

## 目前狀態

- 程式位置：`C:\Users\uxin0\hardware_profiling\pytorch_baselines\single_view_pipeline`
- 入口點：`main.py`
- 執行方式：CLI 傳入一個 video path，逐 frame 做 detection / pose / bat keypoints，最後輸出 JSON。
- 主要模型：
  - `weights/yolo11m.pt`：person / sports ball detection
  - `weights/yolo11m_bat.pt`：bat detection / bat keypoints
  - `weights/splitted_vitpose+_large_coco_wholebody_half.pth`：ViTPose+ wholebody pose
- 已在 Host CUDA 環境跑過 smoke test：
  - input：`data/20230908000001.MP4`
  - output：`data/20230908000001_results.json`
  - processed frames：294
  - profiling：約 `60.22 ms/frame`，約 `16.61 FPS`

## Context7 MCP 狀態

已把 Context7 MCP 加到本機 Codex 設定檔：

```toml
[mcp_servers.context7]
url = 'https://mcp.context7.com/mcp'
startup_timeout_ms = 40000
```

設定檔位置：

```powershell
C:\Users\uxin0\.codex\config.toml
```

注意：Codex 的 MCP server 通常在新 thread 啟動時載入。這個設定已寫入，但目前既有 thread 尚未暴露 `context7` 工具。要真正使用 Context7：

1. 關掉或另開一個新的 Codex task/thread。
2. 在新 prompt 裡加上 `use context7`，例如：

```text
請查 ultralytics YOLO 8.4.90 的最新 API，確認 YOLO(...)(frame, device=..., verbose=False) 的用法。use context7
```

如果之後需要 API key 或更高 rate limit，可以把設定改成：

```toml
[mcp_servers.context7]
url = 'https://mcp.context7.com/mcp'
http_headers = { "CONTEXT7_API_KEY" = "YOUR_API_KEY" }
startup_timeout_ms = 40000
```

## 如何跑起來

從 repo root 執行：

```powershell
cd "C:\Users\uxin0\hardware_profiling\pytorch_baselines\single_view_pipeline"
..\.venv\Scripts\python.exe main.py data\20230908000001.MP4
```

輸出會寫到輸入影片旁邊：

```text
data\20230908000001_results.json
```

requirements 宣告：

```text
torch==2.11.0+cu128
torchvision==0.26.0+cu128
ultralytics==8.4.90
opencv-python==5.0.0.93
numpy==2.4.4
```

目前 `.venv` 實測可跑，差異是 `ultralytics==8.4.87`，不是 requirements 的 `8.4.90`。已確認這個 minor version 差異沒有阻止 smoke test。

## Repository Inventory Summary

目前這個 zip 解壓後的程式碼很集中：

```text
single_view_pipeline/
  README.md
  requirements.txt
  main.py
  data/
    20230908000001.MP4
    20230908000001_results.json
  weights/
    yolo11m.pt
    yolo11m_bat.pt
    splitted_vitpose+_large_coco_wholebody_half.pth
```

`codebase-memory-mcp` 已索引此 repo，主要結果：

- project：`C-Users-uxin0-hardware_profiling-pytorch_baselines`
- nodes：270
- edges：478
- detected entrypoint：`single_view_pipeline/main.py::main`
- detected packages：`numpy`、`opencv-python`、`torch`、`torchvision`、`ultralytics`

## Architecture Map

```mermaid
flowchart TD
    A["Input video file<br/>MP4 via cv2.VideoCapture"] --> B["main()<br/>load weights, select device"]
    B --> C["Frame loop<br/>cap.read()"]
    C --> D["YOLO yolo11m.pt<br/>person + sports ball"]
    D --> E["Person bbox expansion<br/>crop_frame()"]
    E --> F["ViTPoseFlash<br/>wholebody 133 keypoints"]
    D --> G["Ball center keypoint<br/>bbox_center_keypoint()"]
    C --> H["YOLO yolo11m_bat.pt<br/>bat + optional keypoints"]
    F --> I["Merge per-frame result"]
    G --> I
    H --> I
    I --> J["JSON output<br/><video_stem>_results.json"]
```

## Components

| Component | Owner file | Responsibility | Evidence |
|---|---|---|---|
| CLI runner | `main.py:965` | Parse video path, check weights, select device, open video, loop frames, write JSON | `argparse`, `cv2.VideoCapture`, `json.dump` |
| Device selection | `main.py:903` | Use CUDA only if `torch.cuda.is_available()` and a small conv probe succeeds | `get_device()` |
| Person / ball detector | `main.py:913` | Run `YOLO(yolo11m.pt)` and split class `0` person / class `32` sports ball | `process_frame()` |
| Person crop builder | `main.py:859`, `main.py:871` | Expand bbox by `PERSON_CROP_PADDING = 1.25`, crop frame into per-person image | `expand_bbox_xyxy()`, `crop_frame()` |
| ViTPose wrapper | `main.py:798` | Convert crops to model input, run ViTPose, convert heatmaps to full-image keypoints | `ViTPoseFlash.forward()` |
| ViT backbone + heatmap head | `main.py:768`, `main.py:501`, `main.py:650` | Implement ViTPose model stack in local code | `ViTPose`, `ViT`, `TopdownHeatmapSimpleHead` |
| Heatmap postprocess | `main.py:124` | Decode heatmaps into keypoints and confidence values | `keypoints_from_heatmaps()` |
| Bat detector | `main.py:948` | Run `YOLO(yolo11m_bat.pt)`, filter class `1`, attach bbox/keypoints | `process_frame()` |
| JSON sink | `main.py:989` | Write list of per-frame records next to input video | `json.dump(results, f, indent=2)` |

## Stage IO Table

| Stage | Owner files | Trigger | Inputs | Outputs | Format/schema | Timing | Validation | Confidence |
|---|---|---|---|---|---|---|---|---|
| S0 CLI start | `main.py` | manual CLI | `video` positional path | initialized models + video capture | file path, must exist | startup cost not separately measured | smoke test passed | confirmed |
| S1 Video decode | `main.py` | frame loop | MP4 file | BGR frame | `np.ndarray`, HxWx3, OpenCV BGR | measured ~3.83 ms/frame | OpenCV read processed 294 frames | confirmed |
| S2 Person/ball YOLO | `main.py` | function call | BGR frame | person boxes, ball boxes | Ultralytics result; bbox xyxy, conf, cls | measured ~12.47 ms/frame | output JSON contains persons/balls | confirmed |
| S3 Person crop | `main.py` | function call | person bbox + BGR frame | cropped person images + origins | list of BGR `np.ndarray`, origin `(x, y)` | included in postprocess ~1.17 ms/frame | 1180 person crops in profiling run | confirmed |
| S4 ViTPose wholebody | `main.py` | function call | list of person crops | full-frame person keypoints | each person keypoints list, 133 points with score | measured ~30.37 ms/frame | output JSON contains person keypoints | confirmed |
| S5 Bat YOLO | `main.py` | function call | BGR frame | bat bbox/keypoints | class `1`, bbox xyxy, optional keypoints | measured ~10.96 ms/frame | output JSON contains 219 bats | confirmed |
| S6 JSON write | `main.py` | end of video | list of per-frame dicts | `<stem>_results.json` | JSON list of frame records | measured ~1.28 ms/frame equivalent | file generated successfully | confirmed |

## Output JSON Contract

Top-level output is a JSON list. Each element is one frame:

```json
{
  "frame_index": 0,
  "persons": [],
  "bats": [],
  "balls": []
}
```

Person entry:

```json
{
  "class": "person",
  "bbox": [x1, y1, x2, y2],
  "confidence": 0.0,
  "keypoints": [[x, y, score]]
}
```

Ball entry:

```json
{
  "class": "ball",
  "bbox": [x1, y1, x2, y2],
  "confidence": 0.0,
  "keypoints": [[cx, cy, confidence]]
}
```

Bat entry:

```json
{
  "class": "bat",
  "bbox": [x1, y1, x2, y2],
  "confidence": 0.0,
  "keypoints": []
}
```

## Runtime / Profiling Interpretation

同步 CUDA profiling 的分段結果：

| Stage | Time |
|---|---:|
| video read/decode | 3.83 ms/frame |
| YOLO person/ball | 12.47 ms/frame |
| ViTPose | 30.37 ms/frame |
| YOLO bat | 10.96 ms/frame |
| postprocess | 1.17 ms/frame |
| JSON write | 1.28 ms/frame |
| total | 60.22 ms/frame |

結論：

- 主要瓶頸是 `ViTPose`，約佔一半 frame time。
- 其次是兩次 YOLO 推論，合計約 `23.43 ms/frame`。
- Video decode 不是主瓶頸。
- 目前 Host GPU 上約 `16.61 FPS`，不是 60 FPS pipeline。

## Risks / Gaps

- 沒有 unit tests；目前驗證依賴 smoke test 和 profiling run。
- `ultralytics` 實際版本是 `8.4.87`，requirements 寫 `8.4.90`。目前可跑，但如果遇到 API 差異，應用 Context7 查 `ultralytics` 當前文件或固定版本重裝。
- `main.py` 把 model implementation、preprocess、postprocess、CLI 全部放在同一檔。小型交付可接受，但後續若要優化或移植到 PYNQ-ZU / DPU，建議先拆成 `models.py`、`pipeline.py`、`io.py`、`profile.py`。
- 目前輸出一次累積所有 frames 再寫 JSON；長影片會佔用較多 RAM。若要跑長片，應改成 streaming JSONL 或 chunked writer。
- 若目標是 FPGA / PYNQ-ZU acceleration，這份程式目前是 Host PyTorch pipeline，不是 board-side DPU/Vitis AI pipeline。需要另外定義 frame contract、DPU-supported model、quantization/export、DDR buffer ownership 和 end-to-end timing。

## Next Checks

1. 用新 Codex thread 確認 Context7 tool 是否載入。
2. 用 Context7 查 `ultralytics` 和 `torch` 的版本文件，確認目前 inference call 沒有 deprecated API。
3. 若要優化 FPS，先做兩個最小實驗：
   - 關掉 bat YOLO，確認 FPS 上限。
   - 降低 ViTPose 執行頻率或換小模型，確認瓶頸是否下降。
4. 若要上 PYNQ-ZU，先不要直接搬這支 `main.py`；先定義 `RGB frame -> detector -> pose/keypoint result` 的資料格式與 latency budget。
