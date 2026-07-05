# Fake Result Stream Benchmark

這個 benchmark 用來量 compact result streaming，在 UDP/TCP 與 JSON/binary payload 下的行為。

Terminal 1：

```bash
python receiver.py --transport udp --mode binary --seconds 10
```

Terminal 2：

```bash
python sender.py --transport udp --mode binary --fps 60 --seconds 10
```

輸出 metrics：

- received FPS；
- 依 frame ID gap 計算 packet loss；
- 由 sender timestamp 估 latency；
- inter-arrival jitter；
- throughput。