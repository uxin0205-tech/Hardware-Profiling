# 系統規格

## 範圍

建立一個 per-camera edge AI module，平台是 PYNQ-ZU。功能包含 HDMI video input、本地 preprocessing、object detection、可選的 pose/feature extraction，以及透過 Wi-Fi 輸出 compact result。

這個階段只做 analysis 與 prototype。Repository 需要回答：

- data 從哪裡進來；
- data 在哪些 stage 被轉換；
- 哪些 buffer 是必要的；
- 各 stage 需要多少 bandwidth；
- 哪些功能適合 PL/DPU；
- 第一版 prototype 哪些部分應留在 PS 或 Host。

## Input Assumptions

| 項目 | 假設 |
| --- | --- |
| Source | GoPro / camera HDMI |
| Resolution | 1920 x 1080 |
| Frame rate | 60 FPS |
| Software format | `uint8` RGB NumPy array |
| Hardware video format | AXI4-Stream video |
| Expected pixel format | RGB888 |
| Bits per component | 8 |
| Bits per pixel | 24 |

如果 HDMI/video IP 輸出 BGR888，需要在 preprocessing 加入簡單的 BGR-to-RGB channel swap。

## 第一版 Prototype 邊界

第一版 prototype 先聚焦 one camera + one PYNQ-ZU board。Multi-camera fusion 先放在 Host backend，等 single-camera measurement 穩定後再擴展。

## 成功標準

1. 明確排除 raw frame over Wi-Fi 的架構。
2. Video preprocessing 有 PL streaming-oriented design path。
3. YOLO input/output buffers 與 post-processing contracts 已定義。
4. ViTPose acceleration 在承諾 RTL 前先做 profiling。
5. Benchmarks 可產生 bandwidth、FPS、latency、jitter 與 CPU operation cost。