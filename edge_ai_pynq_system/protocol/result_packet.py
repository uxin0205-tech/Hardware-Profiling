#!/usr/bin/env python3
"""Compact result packet helpers for Wi-Fi streaming benchmarks."""

from __future__ import annotations

import json
import struct
import time
from dataclasses import asdict, dataclass


HEADER = struct.Struct("!H Q Q H")
BBOX = struct.Struct("!H f f f f f")


@dataclass
class ResultPacket:
    camera_id: int
    frame_id: int
    timestamp_ns: int
    object_count: int
    bboxes: list[dict]
    keypoints: list[list[list[float]]]
    feature: list[float]

    @classmethod
    def fake(
        cls,
        frame_id: int,
        object_count: int = 2,
        include_keypoints: bool = False,
        include_feature: bool = False,
        camera_id: int = 0,
    ) -> "ResultPacket":
        bboxes = []
        for idx in range(object_count):
            bboxes.append(
                {
                    "class_id": 0,
                    "confidence": 0.80 + idx * 0.01,
                    "x": 80.0 + idx * 20,
                    "y": 120.0 + idx * 15,
                    "w": 96.0,
                    "h": 180.0,
                }
            )
        keypoints = []
        if include_keypoints:
            keypoints = [[[float(k), float(k + 1), 0.9] for k in range(17)] for _ in range(object_count)]
        feature = [0.01 * i for i in range(128)] if include_feature else []
        return cls(
            camera_id=camera_id,
            frame_id=frame_id,
            timestamp_ns=time.time_ns(),
            object_count=object_count,
            bboxes=bboxes,
            keypoints=keypoints,
            feature=feature,
        )


def encode_json(packet: ResultPacket) -> bytes:
    return json.dumps(asdict(packet), separators=(",", ":")).encode("utf-8")


def decode_json(payload: bytes) -> ResultPacket:
    data = json.loads(payload.decode("utf-8"))
    return ResultPacket(**data)


def encode_binary(packet: ResultPacket) -> bytes:
    chunks = [HEADER.pack(packet.camera_id, packet.frame_id, packet.timestamp_ns, packet.object_count)]
    for bbox in packet.bboxes:
        chunks.append(
            BBOX.pack(
                bbox["class_id"],
                bbox["confidence"],
                bbox["x"],
                bbox["y"],
                bbox["w"],
                bbox["h"],
            )
        )
    return b"".join(chunks)


def decode_binary(payload: bytes) -> ResultPacket:
    camera_id, frame_id, timestamp_ns, object_count = HEADER.unpack_from(payload, 0)
    bboxes = []
    offset = HEADER.size
    for _ in range(object_count):
        class_id, confidence, x, y, w, h = BBOX.unpack_from(payload, offset)
        bboxes.append(
            {
                "class_id": class_id,
                "confidence": confidence,
                "x": x,
                "y": y,
                "w": w,
                "h": h,
            }
        )
        offset += BBOX.size
    return ResultPacket(
        camera_id=camera_id,
        frame_id=frame_id,
        timestamp_ns=timestamp_ns,
        object_count=object_count,
        bboxes=bboxes,
        keypoints=[],
        feature=[],
    )
