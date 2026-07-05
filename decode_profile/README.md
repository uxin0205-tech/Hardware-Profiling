# decode_profile

Board-side benchmark for measuring how long one RTSP frame takes to become a YOLO-readable numpy buffer.

Pipeline under test:

```text
RTSP receive/decode -> decoded BGR frame -> RGB uint8 -> C-contiguous numpy -> optional YOLO resize
```

This version does not run YOLO inference. It measures input preparation only.

## Requirements

```bash
python3 -m pip install -r requirements.txt
```

If the board image already provides OpenCV and numpy through system packages, prefer those instead of installing `opencv-python` with pip.

## Basic Run

Windows command style:

```bat
python rtsp_decode_profile.py ^
  --rtsp-url rtsp://HOST:8554/test ^
  --duration-sec 60 ^
  --warmup-sec 5 ^
  --width 1920 ^
  --height 1080 ^
  --fps 60 ^
  --output-csv results.csv ^
  --output-json summary.json
```

Linux board command style:

```bash
python3 rtsp_decode_profile.py \
  --rtsp-url rtsp://HOST:8554/test \
  --duration-sec 60 \
  --warmup-sec 5 \
  --width 1920 \
  --height 1080 \
  --fps 60 \
  --output-csv results.csv \
  --output-json summary.json
```

Optional YOLO-size buffer preparation:

```bash
python3 rtsp_decode_profile.py \
  --rtsp-url rtsp://HOST:8554/test \
  --yolo-width 640 \
  --yolo-height 640
```

## YOLO-Ready Buffer Definition

- dtype: `uint8`
- channel order: `RGB`
- memory: C-contiguous numpy array
- shape without resize: `(1080, 1920, 3)`
- shape with resize: `(yolo_height, yolo_width, 3)`

## Output Columns

- `frame_id`: measured frame index after warm-up.
- `read_decode_ms`: time inside `VideoCapture.read()`, including waiting, RTSP receive, and decode work exposed by OpenCV.
- `rgb_convert_ms`: BGR to RGB conversion time.
- `contiguous_ms`: C-contiguous `uint8` numpy materialization/copy time.
- `yolo_resize_ms`: optional resize time; zero if no YOLO size is requested.
- `total_ms`: time from before `read()` until YOLO-ready buffer is available.
- `ok`: whether the measured frame satisfies expected buffer format.
- `error`: shape mismatch or capture failure detail.

Summary JSON includes measured frames, failed frames, achieved FPS, p50/p95/p99 latency, stage averages, and budget checks.

## 1080p60 Decision Rule

1080p60 has a frame budget of about `16.67 ms/frame`.

Use `p95_total_ms <= 16.67` as the practical pass condition for stable 1080p60 input preparation. If average latency passes but p95 or p99 fails, the pipeline can still build queue latency or drop frames under real-time YOLO use.

## Interpretation

- High `read_decode_ms`: RTSP receive/decode path is dominant.
- High `rgb_convert_ms`: color conversion is dominant.
- High `contiguous_ms`: numpy copy or memory bandwidth is dominant.
- High `yolo_resize_ms`: YOLO input resize/layout preparation is dominant.
- `ok=false` rows are dropped or unusable frames.

## Limits

OpenCV `VideoCapture.read()` does not expose pure network time and pure decoder time separately. This script measures the board-visible end-to-end cost of getting a decoded frame from OpenCV.

If hardware YOLO later requires DMA buffer ownership, cache flush, or a special layout, add that handoff into the measured path before treating the number as final hardware input latency.
