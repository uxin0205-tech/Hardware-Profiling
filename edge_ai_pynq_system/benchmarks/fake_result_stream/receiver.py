#!/usr/bin/env python3
"""Receive fake result packets and report FPS, loss, latency, jitter, throughput."""

from __future__ import annotations

import argparse
import socket
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from protocol.result_packet import decode_binary, decode_json


def active_duration(received: int, first_arrival: float | None, last_arrival: float | None, elapsed: float) -> float:
    if first_arrival is not None and last_arrival is not None and last_arrival > first_arrival:
        return last_arrival - first_arrival
    return max(elapsed, 1e-9)


def received_fps(received: int, first_arrival: float | None, last_arrival: float | None, elapsed: float) -> float:
    if received <= 0:
        return 0.0
    return received / active_duration(received, first_arrival, last_arrival, elapsed)


def decode(payload: bytes, mode: str):
    if mode == "json":
        return decode_json(payload)
    return decode_binary(payload)


def recv_tcp_payload(conn: socket.socket) -> bytes | None:
    header = conn.recv(4)
    if not header:
        return None
    size = int.from_bytes(header, "big")
    chunks = []
    remaining = size
    while remaining:
        chunk = conn.recv(remaining)
        if not chunk:
            return None
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=5005)
    parser.add_argument("--transport", choices=["udp", "tcp"], default="udp")
    parser.add_argument("--mode", choices=["json", "binary"], default="binary")
    parser.add_argument("--seconds", type=float, default=10.0)
    args = parser.parse_args()

    sock_type = socket.SOCK_DGRAM if args.transport == "udp" else socket.SOCK_STREAM
    sock = socket.socket(socket.AF_INET, sock_type)
    sock.bind((args.host, args.port))
    sock.settimeout(1.0)
    conn = None
    if args.transport == "tcp":
        sock.listen(1)
        conn, _ = sock.accept()
        conn.settimeout(1.0)

    received = 0
    bytes_received = 0
    first_frame = None
    last_frame = None
    first_arrival = None
    last_arrival = None
    latencies_ms = []
    gaps_ms = []
    last_arrival = None
    start = time.perf_counter()

    try:
        while time.perf_counter() - start < args.seconds:
            try:
                if args.transport == "udp":
                    payload, _ = sock.recvfrom(65535)
                else:
                    payload = recv_tcp_payload(conn)
                    if payload is None:
                        break
            except socket.timeout:
                continue

            arrival = time.perf_counter()
            first_arrival = arrival if first_arrival is None else first_arrival
            last_arrival = arrival
            packet = decode(payload, args.mode)
            now_ns = time.time_ns()
            latencies_ms.append((now_ns - packet.timestamp_ns) / 1_000_000)
            if last_arrival is not None:
                gaps_ms.append((arrival - last_arrival) * 1000)
            last_arrival = arrival
            first_frame = packet.frame_id if first_frame is None else first_frame
            last_frame = packet.frame_id
            received += 1
            bytes_received += len(payload)
    finally:
        if conn:
            conn.close()
        sock.close()

    elapsed = max(time.perf_counter() - start, 1e-9)
    expected = 0 if first_frame is None or last_frame is None else last_frame - first_frame + 1
    lost = max(expected - received, 0)
    active_s = active_duration(received, first_arrival, last_arrival, elapsed)
    print(f"received_packets={received}")
    print(f"packet_loss={lost}")
    print(f"received_fps={received_fps(received, first_arrival, last_arrival, elapsed):.3f}")
    print(f"throughput_MBps={bytes_received / active_s / 1_000_000:.6f}")
    if latencies_ms:
        print(f"latency_ms_avg={statistics.mean(latencies_ms):.3f}")
        print(f"latency_ms_p95={statistics.quantiles(latencies_ms, n=20)[18] if len(latencies_ms) >= 20 else max(latencies_ms):.3f}")
    if len(gaps_ms) >= 2:
        print(f"jitter_ms_stdev={statistics.stdev(gaps_ms):.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
