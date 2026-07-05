# PYNQ-ZU Edge AI Video Processing System

這個 repository 是 one-camera PYNQ-ZU edge AI video module 的 system analysis 與 prototype workspace。

目前目標不是完成最終 FPGA design，而是先把 dataflow、bandwidth、latency budget、HW/SW split、buffer architecture 與 prototype benchmarks 做到可檢查、可量測，讓下一步硬體決策有依據。

## 目標資料流

```text
GoPro / Camera HDMI 1080p60
  -> PYNQ-ZU HDMI In
  -> HDMI RX / video front-end
  -> AXI4-Stream Video
  -> PL preprocessing
  -> DDR YOLO input tensor buffer A/B
  -> YOLO / DPU inference
  -> DDR YOLO output buffer
  -> PS postprocess
  -> Wi-Fi compact result packet
  -> Host backend
```

Raw 1080p60 RGB888 約為 373 MB/s。Wi-Fi 先假設約 9 MB/s，所以 edge module 不應傳 raw frames，只能傳 compact results：bbox、keypoints、features、track IDs 與 trajectory metadata。

## Repository Layout

```text
docs/                         system specification and analysis
scripts/bandwidth_calculator.py
benchmarks/fake_result_stream UDP/TCP JSON/binary result stream benchmark
benchmarks/numpy_opencv       CPU-side NumPy/OpenCV benchmark
notebooks/                    PYNQ HDMI input inspection notebook
protocol/                     result packet spec and Python helpers
hls/axi_stream_grayscale      simple AXI4-Stream RGB888 grayscale HLS IP
vivado/video_pipeline_experiments
tests/                        reusable Python logic 的 unit tests
```

## Quick Checks

```bash
python -m unittest discover -s tests
python scripts/bandwidth_calculator.py --csv bandwidth.csv
```

fake result stream receiver 與 sender 需要在兩個 terminal 執行：

```bash
python benchmarks/fake_result_stream/receiver.py --transport udp --mode binary
python benchmarks/fake_result_stream/sender.py --transport udp --mode binary --fps 60
```

CPU-side video operation benchmark：

```bash
python benchmarks/numpy_opencv/benchmark.py --frames 100 --csv numpy_opencv.csv --markdown numpy_opencv.md
```

在 PYNQ-ZU board 上開啟 `notebooks/hdmi_input_format_test.ipynb`，用來檢查 PS-side `readframe()` format。最終 pipeline 應避免不必要的 Python full-frame reads。

## Next Week HDMI / YOLO Planning Artifacts

These files implement the current HDMI In + YOLO-on-board planning pass:

```text
docs/hdmi_to_yolo_pipeline.md     HDMI In / AXI4-Stream / YOLO tensor path study
docs/yolo11m_board_flow.md        YOLO11m architecture sources and board deployment flow
docs/bottleneck_candidates.md     profiling hypotheses and measurement table
scripts/profiling_checklist.py    printable CSV/Markdown profiling checklist
```

Useful commands:

```bash
python scripts/profiling_checklist.py --csv profiling_checklist.csv
python benchmarks/numpy_opencv/benchmark.py --frames 100 --csv numpy_opencv.csv --markdown numpy_opencv.md
```

