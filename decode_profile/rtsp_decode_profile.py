#!/usr/bin/env python3
"""Profile RTSP decode time until a YOLO-readable RGB uint8 numpy frame is ready."""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import sys
import time
from pathlib import Path
from typing import Any

FRAME_BUDGET_1080P60_MS = 1000.0 / 60.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Measure RTSP decode latency until an RGB uint8 C-contiguous numpy buffer is ready for YOLO."
    )
    parser.add_argument("--rtsp-url", required=True, help="RTSP URL, for example rtsp://HOST:8554/test")
    parser.add_argument("--duration-sec", type=float, default=60.0, help="Total run time including warm-up")
    parser.add_argument("--warmup-sec", type=float, default=5.0, help="Initial seconds excluded from summary")
    parser.add_argument("--width", type=int, default=1920, help="Expected decoded frame width")
    parser.add_argument("--height", type=int, default=1080, help="Expected decoded frame height")
    parser.add_argument("--fps", type=float, default=60.0, help="Target source FPS used for budget reporting")
    parser.add_argument("--yolo-width", type=int, default=None, help="Optional YOLO input width")
    parser.add_argument("--yolo-height", type=int, default=None, help="Optional YOLO input height")
    parser.add_argument("--output-csv", default="results.csv", help="Per-frame CSV output path")
    parser.add_argument("--output-json", default="summary.json", help="Summary JSON output path")
    parser.add_argument("--opencv-buffer-size", type=int, default=1, help="Requested OpenCV capture buffer size")
    return parser.parse_args()


def percentile(values: list[float], percent: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * (percent / 100.0)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[int(rank)]
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def average(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def ms(start: float, end: float) -> float:
    return (end - start) * 1000.0


def validate_args(args: argparse.Namespace) -> None:
    if args.duration_sec <= 0:
        raise SystemExit("--duration-sec must be > 0")
    if args.warmup_sec < 0 or args.warmup_sec >= args.duration_sec:
        raise SystemExit("--warmup-sec must be >= 0 and less than --duration-sec")
    if args.width <= 0 or args.height <= 0 or args.fps <= 0:
        raise SystemExit("--width, --height, and --fps must be > 0")
    if (args.yolo_width is None) != (args.yolo_height is None):
        raise SystemExit("--yolo-width and --yolo-height must be specified together")
    if args.yolo_width is not None and (args.yolo_width <= 0 or args.yolo_height <= 0):
        raise SystemExit("--yolo-width and --yolo-height must be > 0")


def build_summary(
    args: argparse.Namespace,
    rows: list[dict[str, Any]],
    measured_wall_sec: float,
    cv2_version: str,
    numpy_version: str,
) -> dict[str, Any]:
    ok_rows = [row for row in rows if row["ok"]]
    failed_rows = [row for row in rows if not row["ok"]]
    total_values = [row["total_ms"] for row in ok_rows]
    read_values = [row["read_decode_ms"] for row in ok_rows]
    rgb_values = [row["rgb_convert_ms"] for row in ok_rows]
    contiguous_values = [row["contiguous_ms"] for row in ok_rows]
    resize_values = [row["yolo_resize_ms"] for row in ok_rows]
    achieved_fps = len(ok_rows) / measured_wall_sec if measured_wall_sec > 0 else 0.0
    target_budget_ms = 1000.0 / args.fps
    p95_total = percentile(total_values, 95)
    return {
        "input": {
            "rtsp_url": args.rtsp_url,
            "expected_width": args.width,
            "expected_height": args.height,
            "target_fps": args.fps,
            "duration_sec": args.duration_sec,
            "warmup_sec": args.warmup_sec,
            "yolo_width": args.yolo_width,
            "yolo_height": args.yolo_height,
        },
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "opencv": cv2_version,
            "numpy": numpy_version,
        },
        "results": {
            "measured_frames": len(ok_rows),
            "dropped_or_failed_frames": len(failed_rows),
            "measured_wall_sec": measured_wall_sec,
            "achieved_fps": achieved_fps,
            "avg_total_ms": average(total_values),
            "p50_total_ms": percentile(total_values, 50),
            "p95_total_ms": p95_total,
            "p99_total_ms": percentile(total_values, 99),
            "max_total_ms": max(total_values) if total_values else None,
            "avg_read_decode_ms": average(read_values),
            "avg_rgb_convert_ms": average(rgb_values),
            "avg_contiguous_ms": average(contiguous_values),
            "avg_yolo_resize_ms": average(resize_values),
            "target_frame_budget_ms": target_budget_ms,
            "meets_target_p95_budget": bool(p95_total is not None and p95_total <= target_budget_ms),
            "meets_1080p60_p95_budget": bool(p95_total is not None and p95_total <= FRAME_BUDGET_1080P60_MS),
        },
    }


def main() -> int:
    args = parse_args()
    validate_args(args)
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except ImportError as exc:
        print(f"Missing dependency: {exc}", file=sys.stderr)
        print("Install requirements.txt or use the board image's system OpenCV/numpy packages.", file=sys.stderr)
        return 2

    cap = cv2.VideoCapture(args.rtsp_url)
    if args.opencv_buffer_size > 0:
        cap.set(cv2.CAP_PROP_BUFFERSIZE, args.opencv_buffer_size)
    if not cap.isOpened():
        print(f"Failed to open input: {args.rtsp_url}", file=sys.stderr)
        return 1

    rows: list[dict[str, Any]] = []
    start = time.perf_counter()
    warmup_end = start + args.warmup_sec
    end_time = start + args.duration_sec
    measured_start: float | None = None
    measured_end: float | None = None
    frame_id = 0

    while time.perf_counter() < end_time:
        loop_start = time.perf_counter()
        ok, frame = cap.read()
        after_read = time.perf_counter()
        in_measurement = after_read >= warmup_end
        if in_measurement and measured_start is None:
            measured_start = loop_start
        if not ok or frame is None:
            if in_measurement:
                rows.append({"frame_id": frame_id, "read_decode_ms": ms(loop_start, after_read), "rgb_convert_ms": 0.0, "contiguous_ms": 0.0, "yolo_resize_ms": 0.0, "total_ms": ms(loop_start, after_read), "ok": False, "error": "capture_read_failed"})
                frame_id += 1
                measured_end = after_read
            continue
        if not in_measurement:
            continue

        error = ""
        if frame.shape[1] != args.width or frame.shape[0] != args.height:
            error = f"decoded_shape_{frame.shape[1]}x{frame.shape[0]}_expected_{args.width}x{args.height}"
        rgb_start = time.perf_counter()
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        after_rgb = time.perf_counter()
        contiguous_start = time.perf_counter()
        yolo_ready = np.ascontiguousarray(rgb, dtype=np.uint8)
        after_contiguous = time.perf_counter()
        resize_ms = 0.0
        after_resize = after_contiguous
        if args.yolo_width is not None and args.yolo_height is not None:
            resize_start = time.perf_counter()
            resized = cv2.resize(yolo_ready, (args.yolo_width, args.yolo_height), interpolation=cv2.INTER_LINEAR)
            yolo_ready = np.ascontiguousarray(resized, dtype=np.uint8)
            after_resize = time.perf_counter()
            resize_ms = ms(resize_start, after_resize)
        if yolo_ready.dtype != np.uint8:
            error = error or f"unexpected_dtype_{yolo_ready.dtype}"
        if not yolo_ready.flags["C_CONTIGUOUS"]:
            error = error or "not_c_contiguous"
        if yolo_ready.ndim != 3 or yolo_ready.shape[2] != 3:
            error = error or f"unexpected_shape_{tuple(yolo_ready.shape)}"

        rows.append({"frame_id": frame_id, "read_decode_ms": ms(loop_start, after_read), "rgb_convert_ms": ms(rgb_start, after_rgb), "contiguous_ms": ms(contiguous_start, after_contiguous), "yolo_resize_ms": resize_ms, "total_ms": ms(loop_start, after_resize), "ok": error == "", "error": error})
        frame_id += 1
        measured_end = after_resize

    cap.release()
    measured_wall_sec = max(0.0, measured_end - measured_start) if measured_start is not None and measured_end is not None else 0.0
    output_csv = Path(args.output_csv)
    output_json = Path(args.output_json)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    output_json.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = ["frame_id", "read_decode_ms", "rgb_convert_ms", "contiguous_ms", "yolo_resize_ms", "total_ms", "ok", "error"]
    with output_csv.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = build_summary(args, rows, measured_wall_sec, cv2.__version__, np.__version__)
    with output_json.open("w", encoding="utf-8") as json_file:
        json.dump(summary, json_file, indent=2, ensure_ascii=False)
        json_file.write("\n")

    results = summary["results"]
    print(f"Measured frames: {results['measured_frames']}")
    print(f"Dropped/failed frames: {results['dropped_or_failed_frames']}")
    print(f"Achieved FPS: {results['achieved_fps']:.3f}")
    if results["p95_total_ms"] is not None:
        print(f"p95 total latency: {results['p95_total_ms']:.3f} ms")
        print(f"Target frame budget: {results['target_frame_budget_ms']:.3f} ms")
        print(f"Meets target p95 budget: {results['meets_target_p95_budget']}")
    print(f"CSV: {output_csv}")
    print(f"JSON: {output_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
