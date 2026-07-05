#!/usr/bin/env python3
"""Bandwidth estimates for the PYNQ-ZU edge AI video pipeline."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path


LINKS_MBPS = {
    "Wi-Fi 9 MB/s": 9,
    "Ethernet 125 MB/s": 125,
    "USB3.0 625 MB/s": 625,
    "DDR 19.2 GB/s": 19_200,
}


@dataclass(frozen=True)
class Metrics:
    bytes_per_frame: float
    mb_per_frame: float
    mb_per_s: float
    mbps: float


def scenario_metrics(width: int, height: int, fps: int, bytes_per_pixel: float) -> Metrics:
    bytes_per_frame = width * height * bytes_per_pixel
    mb_per_frame = bytes_per_frame / 1_000_000
    mb_per_s = mb_per_frame * fps
    return Metrics(
        bytes_per_frame=bytes_per_frame,
        mb_per_frame=mb_per_frame,
        mb_per_s=mb_per_s,
        mbps=mb_per_s * 8,
    )


def packet_metrics(bytes_per_packet: int, fps: int) -> Metrics:
    mb_per_frame = bytes_per_packet / 1_000_000
    mb_per_s = mb_per_frame * fps
    return Metrics(
        bytes_per_frame=bytes_per_packet,
        mb_per_frame=mb_per_frame,
        mb_per_s=mb_per_s,
        mbps=mb_per_s * 8,
    )


def _row(name: str, metrics: Metrics) -> dict[str, str]:
    return {
        "name": name,
        "MB/frame": f"{metrics.mb_per_frame:.6f}",
        "MB/s": f"{metrics.mb_per_s:.6f}",
        "Mbps": f"{metrics.mbps:.3f}",
        "fits_wifi": "yes" if metrics.mb_per_s <= LINKS_MBPS["Wi-Fi 9 MB/s"] else "no",
        "fits_ethernet": "yes" if metrics.mb_per_s <= LINKS_MBPS["Ethernet 125 MB/s"] else "no",
        "fits_usb3": "yes" if metrics.mb_per_s <= LINKS_MBPS["USB3.0 625 MB/s"] else "no",
        "fits_ddr": "yes" if metrics.mb_per_s <= LINKS_MBPS["DDR 19.2 GB/s"] else "no",
    }


def format_rows() -> list[dict[str, str]]:
    scenarios = [
        ("1080p60 RGB888", scenario_metrics(1920, 1080, 60, 3)),
        ("1080p60 BGR888", scenario_metrics(1920, 1080, 60, 3)),
        ("1080p60 YUV422", scenario_metrics(1920, 1080, 60, 2)),
        ("1080p60 NV12", scenario_metrics(1920, 1080, 60, 1.5)),
        ("640x640 RGB888 @ 60FPS", scenario_metrics(640, 640, 60, 3)),
        ("320x320 RGB888 @ 60FPS", scenario_metrics(320, 320, 60, 3)),
        ("256x192 RGB888 @ 60FPS", scenario_metrics(256, 192, 60, 3)),
        ("bbox-only result @ 60FPS", packet_metrics(256, 60)),
        ("keypoints result @ 60FPS", packet_metrics(1_024, 60)),
        ("feature-vector result @ 60FPS", packet_metrics(4_096, 60)),
    ]
    return [_row(name, metrics) for name, metrics in scenarios]


def markdown_table(rows: list[dict[str, str]]) -> str:
    headers = ["name", "MB/frame", "MB/s", "Mbps", "fits_wifi", "fits_ethernet", "fits_usb3", "fits_ddr"]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(row[key] for key in headers) + " |")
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

    rows = format_rows()
    print(markdown_table(rows))
    if args.csv:
        write_csv(rows, args.csv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
