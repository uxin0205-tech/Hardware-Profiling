# Single-View Pose Pipeline

Detects persons, bats, and balls in a video and writes per-frame keypoints to JSON (YOLO11 + ViTPose+ wholebody).

**Requirements:** Python 3.10+, NVIDIA GPU with CUDA 12.8 support.

> 本 repository 只發布 source code 與分析文件。模型權重、影片、dataset、完整 inference output 與 profiling binary 不會提交到 Git；執行前必須另外取得 `weights/` 所需檔案。

```bash
pip install -r requirements.txt
python main.py path/to/video.mp4
```

Output is written next to the input video as `<name>_results.json`.

Smoke test: `python main.py data/20230908000001.MP4`

## 下一個 milestone

目前程式是 Host CUDA inference baseline，不是 PYNQ-ZU / Vitis AI deployment。模型選型前，請依序閱讀：

1. [現有模型 baseline](docs/CURRENT_MODEL_BASELINE.md)
2. [模型交接問題表](docs/MODEL_HANDOFF_CHECKLIST.md)
3. [候選比較矩陣](docs/CANDIDATE_COMPARISON_MATRIX.md)

責任分工：

- **硬體端**：量測 frame contract、latency、bandwidth、buffer、Vitis AI compile 與 board runtime。
- **演算法端**：提供 domain validation dataset、acceptance threshold、model provenance 與各候選 accuracy。
- **共同決策**：只有兩邊 evidence 同時完整，才決定 YOLO11m/s、640/512、INT8 PTQ 或 QAT。
