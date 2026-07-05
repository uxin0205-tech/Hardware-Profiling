# Wi-Fi Output Protocol

Wi-Fi 只傳 per-frame compact result packets，不傳 raw frames。

## Required Fields

- `camera_id`
- `frame_id`
- `timestamp_ns`
- `object_count`
- bbox list
- optional keypoints
- optional feature vector

## Modes

| Mode | Purpose |
| --- | --- |
| JSON | 方便 debug，但 payload 較大。 |
| Binary | Compact benchmark mode，用來量 latency 與 throughput。 |
| UDP | Overhead 低，但可能掉包。 |
| TCP | Reliable stream，但可能增加 queueing latency。 |

使用 fake stream benchmark，在相同 packet rate 下比較 UDP/TCP 與 JSON/binary。