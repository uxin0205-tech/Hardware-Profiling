# AXI4-Stream RGB888 Grayscale HLS IP

Prototype HLS block：

```text
Input : AXI4-Stream RGB888 video
Output: AXI4-Stream RGB888 video

Y = (77*R + 150*G + 29*B) >> 8
out = {Y, Y, Y}
```

## Interface Contract

- 一個 AXI4-Stream word 在 bits `[23:0]` 放一個 RGB888 pixel。
- `R = data[23:16]`，`G = data[15:8]`，`B = data[7:0]`。
- `tuser` 保留，用於 start-of-frame。
- `tlast` 保留，用於 end-of-line。
- 若平台 wrapper 使用 `tkeep`，則 `tkeep` 保留。
- Target initiation interval 是 1 pixel/cycle。
- 此 block 不改 resolution、frame timing 或 packet boundaries。

如果 upstream HDMI IP 輸出 BGR888，應在此 IP 前先 swap channels，或明確調整 extraction order。

## Files

- `grayscale.hpp`
- `grayscale.cpp`
- `tb_grayscale.cpp`
- `script.tcl`

## Vitis HLS

```bash
vitis_hls -f script.tcl
```

C simulation 與 synthesis 通過後，export as RTL IP，並在 Vivado 中接到 AXI4-Stream video source 與 sink 之間。

## 此 Prototype 尚未關閉的硬體風險

- Selected HDMI/video IP 的實際 stream word packing。
- Pixel clock 與 AXI stream clock domain plan。
- Final block design 中的 reset polarity 與 reset sequencing。
- Final video clock 下的 timing closure。
- Unit test 之外的 full-frame video protocol compliance。