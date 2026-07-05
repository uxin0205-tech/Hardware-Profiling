#!/usr/bin/env python3
"""Benchmark CPU-side NumPy/OpenCV operations on synthetic 1080p RGB frames."""

from __future__ import annotations

import argparse
import csv
import statistics
import time
from pathlib import Path

import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover
    cv2 = None


def time_op(name: str, frames: int, bytes_per_frame: int, func) -> dict[str, str]:
    samples = []
    for _ in range(frames):
        t0 = time.perf_counter()
        func()
        samples.append((time.perf_counter() - t0) * 1000)
    ms = statistics.mean(samples)
    fps = 1000.0 / ms if ms else 0.0
    mbps = (bytes_per_frame * fps) / 1_000_000
    return {"operation": name, "ms/frame": f"{ms:.3f}", "FPS": f"{fps:.3f}", "MB/s": f"{mbps:.3f}"}


def markdown(rows: list[dict[str, str]]) -> str:
    headers = ["operation", "ms/frame", "FPS", "MB/s"]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row[key] for key in headers) + " |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frames", type=int, default=100)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()

    frame = np.random.randint(0, 256, (1080, 1920, 3), dtype=np.uint8)
    dst = np.empty_like(frame)
    rows = [
        time_op("np.copyto", args.frames, frame.nbytes, lambda: np.copyto(dst, frame)),
        time_op("RGB to BGR", args.frames, frame.nbytes, lambda: frame[:, :, ::-1].copy()),
        time_op("crop 640x640 ROI", args.frames, 640 * 640 * 3, lambda: frame[220:860, 640:1280, :].copy()),
    ]

    if cv2 is not None:
        rows.extend(
            [
                time_op("RGB to GRAY", args.frames, frame.nbytes, lambda: cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)),
                time_op("resize to 640x640", args.frames, 640 * 640 * 3, lambda: cv2.resize(frame, (640, 640))),
                time_op("resize to 320x320", args.frames, 320 * 320 * 3, lambda: cv2.resize(frame, (320, 320))),
                time_op("JPEG encode", args.frames, frame.nbytes, lambda: cv2.imencode(".jpg", frame)),
            ]
        )
    else:
        rows.append({"operation": "OpenCV ops", "ms/frame": "skipped", "FPS": "cv2 missing", "MB/s": "skipped"})

    print(markdown(rows))
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(markdown(rows) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
