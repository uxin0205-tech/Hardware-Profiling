# Bandwidth Analysis

以下估算使用 decimal MB：`1 MB = 1,000,000 bytes`。

| Stream | MB/frame | MB/s @ 60 FPS | Mbps |
| --- | ---: | ---: | ---: |
| 1080p60 RGB888 | 6.220800 | 373.248000 | 2985.984 |
| 1080p60 BGR888 | 6.220800 | 373.248000 | 2985.984 |
| 1080p60 YUV422 | 4.147200 | 248.832000 | 1990.656 |
| 1080p60 NV12 | 3.110400 | 186.624000 | 1492.992 |
| 640x640 RGB888 | 1.228800 | 73.728000 | 589.824 |
| 320x320 RGB888 | 0.307200 | 18.432000 | 147.456 |
| 256x192 RGB888 | 0.147456 | 8.847360 | 70.779 |
| bbox-only result，約 256 B | 0.000256 | 0.015360 | 0.123 |
| keypoints result，約 1024 B | 0.001024 | 0.061440 | 0.492 |
| feature-vector result，約 4096 B | 0.004096 | 0.245760 | 1.966 |

## Link Comparison

| Link | 假設 payload bandwidth |
| --- | ---: |
| Wi-Fi | 9 MB/s |
| Ethernet | 125 MB/s |
| USB3.0 | 625 MB/s |
| DDR | 19.2 GB/s |

## 結論

- Raw 1080p60 RGB888 不能透過 Wi-Fi 傳輸。
- 即使 320x320 RGB888 at 60 FPS 也高於 9 MB/s Wi-Fi 假設。
- 256x192 RGB888 at 60 FPS 在不含 protocol overhead 時才勉強低於 9 MB/s，仍不是好的 Wi-Fi 架構。
- Wi-Fi 應只傳 compact results：bbox、pose keypoints、feature vectors、track IDs 與 timestamps。
- DDR raw capacity 不是第一個限制，但 repeated full-frame copies 仍會浪費 latency、power、cache 與 bus arbitration budget。

重新產生此表：

```bash
python scripts/bandwidth_calculator.py --csv bandwidth.csv
```