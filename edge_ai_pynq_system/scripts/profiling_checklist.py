#!/usr/bin/env python3
"""Print the next-week profiling checklist for the HDMI-to-YOLO pipeline."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

ROWS = [
    {
        "stage": "HDMI input / capture path",
        "where": "PL video IP",
        "risk": "clock/reset/frame-boundary mistakes",
        "measurement": "AXI4-Stream testbench, frame counter, tuser/tlast waveform checks",
        "budget_check": "must preserve 1080p60 stream timing",
        "next_action": "verify HDMI-like stream source and frame markers",
    },
    {
        "stage": "PS-side frame copy",
        "where": "PS/DDR",
        "risk": "full-frame copies waste bandwidth and latency",
        "measurement": "NumPy copy benchmark",
        "budget_check": "compare p95 to 16.67 ms and 33.33 ms",
        "next_action": "run benchmarks/numpy_opencv/benchmark.py",
    },
    {
        "stage": "RGB/BGR conversion",
        "where": "PS first, PL target",
        "risk": "full-frame cvtColor may become preprocessing bottleneck",
        "measurement": "OpenCV color-convert benchmark",
        "budget_check": "compare p95 to frame budgets",
        "next_action": "move to PL if PS cost is high",
    },
    {
        "stage": "Resize / letterbox 1080p to 640x640",
        "where": "PS baseline, PL scaler target",
        "risk": "OpenCV resize can exceed 60 FPS budget",
        "measurement": "OpenCV resize benchmark",
        "budget_check": "16.67 ms for 60 FPS, 33.33 ms for 30 FPS",
        "next_action": "study Video Processing Subsystem / Scaler IP",
    },
    {
        "stage": "DDR / VDMA / tensor buffer ownership",
        "where": "PL + DDR + PS control",
        "risk": "stride/cache/ping-pong ownership errors",
        "measurement": "bandwidth estimate, descriptor review, transfer timing",
        "budget_check": "avoid repeated full-frame DDR round trips",
        "next_action": "define buffer A/B owner, stride, alignment, cache policy",
    },
    {
        "stage": "YOLO inference",
        "where": "DPU / accelerator placeholder",
        "risk": "YOLO11m latency not proven on board",
        "measurement": "DPU/accelerator latency benchmark; initial FLOPs estimate",
        "budget_check": "board latency must fit selected 30/60 FPS mode",
        "next_action": "record model summary and compile path",
    },
    {
        "stage": "YOLO postprocess / NMS",
        "where": "PS first",
        "risk": "many boxes can make control-heavy postprocess slow",
        "measurement": "synthetic YOLO output benchmark",
        "budget_check": "postprocess must not stall tensor buffers",
        "next_action": "measure representative output sizes before PL rewrite",
    },
    {
        "stage": "Person crop / ROI generation",
        "where": "PS baseline, PL candidate",
        "risk": "cost scales with detected person count",
        "measurement": "crop/resize benchmark for N_person = 1,2,4,8",
        "budget_check": "include N_person multiplier in latency table",
        "next_action": "add person-count rows to report",
    },
    {
        "stage": "ViTPose per-person inference",
        "where": "Host/PS feasibility first",
        "risk": "T_pose_total = N_person * T_pose_per_person",
        "measurement": "software latency or model static analysis",
        "budget_check": "do not treat as constant frame latency",
        "next_action": "keep as high-risk bottleneck candidate",
    },
    {
        "stage": "Wi-Fi compact result transmission",
        "where": "PS Wi-Fi + Host",
        "risk": "raw frame impossible; compact result jitter/loss still matters",
        "measurement": "iperf3 and fake compact-result stream",
        "budget_check": "packet rate must handle 30/60 FPS result traffic",
        "next_action": "reuse UDP result-stream benchmark",
    },
]


def markdown_table(rows: list[dict[str, str]]) -> str:
    headers = ["stage", "where", "risk", "measurement", "budget_check", "next_action"]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row[h] for h in headers) + " |")
    return "\n".join(lines)


def write_csv(rows: list[dict[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Optional CSV output path.")
    args = parser.parse_args()

    print(markdown_table(ROWS))
    if args.csv:
        write_csv(ROWS, args.csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
