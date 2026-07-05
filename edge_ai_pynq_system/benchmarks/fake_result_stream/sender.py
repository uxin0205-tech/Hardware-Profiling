#!/usr/bin/env python3
"""Send fake edge AI result packets at a fixed FPS over UDP or TCP."""

from __future__ import annotations

import argparse
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from protocol.result_packet import ResultPacket, encode_binary, encode_json


def connect(args: argparse.Namespace) -> socket.socket:
    family = socket.AF_INET
    sock_type = socket.SOCK_DGRAM if args.transport == "udp" else socket.SOCK_STREAM
    sock = socket.socket(family, sock_type)
    if args.transport == "tcp":
        sock.connect((args.host, args.port))
    return sock


def encode(packet: ResultPacket, mode: str) -> bytes:
    if mode == "json":
        return encode_json(packet)
    return encode_binary(packet)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5005)
    parser.add_argument("--transport", choices=["udp", "tcp"], default="udp")
    parser.add_argument("--mode", choices=["json", "binary"], default="binary")
    parser.add_argument("--fps", type=float, default=60.0)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--objects", type=int, default=4)
    parser.add_argument("--keypoints", action="store_true")
    parser.add_argument("--feature", action="store_true")
    args = parser.parse_args()

    interval = 1.0 / args.fps
    frame_count = int(args.seconds * args.fps)
    sock = connect(args)
    start = time.perf_counter()
    next_send = start
    bytes_sent = 0

    try:
        for frame_id in range(frame_count):
            packet = ResultPacket.fake(
                frame_id=frame_id,
                object_count=args.objects,
                include_keypoints=args.keypoints,
                include_feature=args.feature,
            )
            payload = encode(packet, args.mode)
            if args.transport == "udp":
                sock.sendto(payload, (args.host, args.port))
            else:
                sock.sendall(len(payload).to_bytes(4, "big") + payload)
            bytes_sent += len(payload)

            next_send += interval
            sleep_s = next_send - time.perf_counter()
            if sleep_s > 0:
                time.sleep(sleep_s)
    finally:
        sock.close()

    elapsed = time.perf_counter() - start
    print(f"sent_packets={frame_count}")
    print(f"elapsed_s={elapsed:.3f}")
    print(f"send_fps={frame_count / elapsed:.3f}")
    print(f"throughput_MBps={bytes_sent / elapsed / 1_000_000:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
