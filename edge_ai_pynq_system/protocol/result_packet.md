# Result Packet

Result packet 是每個 frame 的 compact metadata message。

## Logical Fields

| Field | Type | Notes |
| --- | --- | --- |
| `camera_id` | uint16 | Per-camera edge module ID。 |
| `frame_id` | uint64 | Monotonic frame counter。 |
| `timestamp_ns` | uint64 | Sender timestamp，用來估 latency。 |
| `object_count` | uint16 | Packet 中的 detection 數量。 |
| `bboxes` | list | `class_id`、`confidence`、`x`、`y`、`w`、`h`。 |
| `keypoints` | optional list | 通常是 COCO-style pose 的每人 17 keypoints。 |
| `feature` | optional list | Re-ID 或 compact embedding vector。 |

## Binary Benchmark Layout

目前 binary benchmark layout 刻意保持 compact：

```text
header:
  camera_id    uint16
  frame_id     uint64
  timestamp_ns uint64
  object_count uint16

repeated bbox:
  class_id     uint16
  confidence   float32
  x            float32
  y            float32
  w            float32
  h            float32
```

Keypoints 與 feature vectors 先放在 JSON mode。若要把 binary layout 用於 production，延伸前應加入 version byte。