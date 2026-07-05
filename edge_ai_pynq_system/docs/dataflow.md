# Dataflow

```text
Camera HDMI
  -> PYNQ-ZU HDMI In
  -> HDMI RX / Video Front-End IP
  -> AXI4-Stream Video
  -> PL Preprocessing
     - RGB/BGR handling
     - crop
     - resize
     - letterbox
     - color conversion if needed
  -> YOLO Input Tensor Buffer in DDR
  -> YOLO Hardware Inference / DPU
  -> YOLO Output Buffer in DDR
  -> PS Post-processing
     - bbox decode
     - NMS
     - confidence filter
     - top-K selection
     - tracking
     - result packet packaging
  -> Wi-Fi
  -> Host
     - Re-ID
     - multi-view fusion
     - trajectory fusion
     - visualization
```

## Data Plane

Video data plane 應盡量保持 streaming。除非 downstream IP 或 debug path 明確需要，否則不要引入 full 1080p frame buffer。

## Control Plane

Control plane 要和 pixel data 分開：

- preprocessing configuration：crop window、resize target、color order、letterbox fill。
- buffer descriptors：YOLO input tensor buffer A/B address 與 stride。
- inference status：frame ID、buffer ownership、error flags。
- postprocess policy：confidence threshold、top-K limit、NMS settings。

## Integration Risk

早期最高風險是 pixel format mismatch、frame boundary propagation、inference latency 周圍 buffering 不足，以及 prototype evaluation 時不小心引入 Python full-frame copies。