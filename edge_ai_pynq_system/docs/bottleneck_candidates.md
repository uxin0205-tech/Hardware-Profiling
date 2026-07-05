# Bottleneck Candidates

This table is the next-week profiling checklist. Each row is a hypothesis to test, not a confirmed bottleneck.

| # | Candidate | Risk | Measurement / verification | First next action |
| --- | --- | --- | --- | --- |
| 1 | HDMI input / capture path | Clock, reset, and frame-boundary mistakes make the pipeline unverifiable. | AXI4-Stream testbench, frame counter, `tuser/tlast` waveform checks. | Build HDMI-like stream source plan and verify frame markers. |
| 2 | PS-side frame copy | HDMI -> DDR -> Python/NumPy -> DDR can waste bandwidth and latency. | NumPy copy benchmark. | Run `benchmarks/numpy_opencv/benchmark.py`. |
| 3 | RGB/BGR conversion | Full-frame color conversion can consume several ms or more. | OpenCV color-convert benchmark. | Capture p50/p95 for `cvtColor`. |
| 4 | Resize / letterbox 1080p to 640x640 | If PS/OpenCV resize is near 20 ms, it fails 60 FPS budget. | OpenCV resize benchmark. | Compare against 16.67 ms and 33.33 ms budgets. |
| 5 | DDR / VDMA / tensor buffer ownership | Bad stride, cache coherency, or ping-pong ownership can corrupt data or add latency. | Bandwidth estimate, buffer-transfer timing, descriptor review. | Define buffer A/B address, stride, writer, reader, and cache policy. |
| 6 | YOLO inference | YOLO11m is about 68B FLOPs; DPU/PL latency is not proven. | DPU/accelerator benchmark; initially model complexity estimate. | Record official model summary and planned compile path. |
| 7 | YOLO postprocess / NMS | Many boxes can make PS-side postprocess a control bottleneck. | Synthetic YOLO output benchmark. | Keep NMS on PS first, then measure with representative output sizes. |
| 8 | Person crop / ROI generation | Pose preprocessing scales with detected person count. | Crop/resize benchmark for N_person = 1, 2, 4, 8. | Add person-count rows to latency model. |
| 9 | ViTPose per-person inference | `T_pose_total = N_person * T_pose_per_person`. | Software latency or model static analysis. | Treat as feasibility candidate, not first hardware target. |
| 10 | Wi-Fi compact result transmission | Raw frames are impossible; compact results need jitter/loss checks. | `iperf3` and fake compact-result stream. | Reuse existing UDP result-stream benchmark. |

## Budget Rules

| Target | Budget |
| --- | --- |
| 60 FPS | 16.67 ms/frame |
| 30 FPS | 33.33 ms/frame |

Any stage near the full frame budget must either move to PL/DPU, run less often, be batched, or be removed from the per-frame path.
