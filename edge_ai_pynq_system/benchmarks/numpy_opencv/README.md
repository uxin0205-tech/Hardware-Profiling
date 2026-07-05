# NumPy / OpenCV Benchmark

這個 benchmark 會產生 synthetic 1920x1080 RGB `uint8` frames，並量測常見 PS-side operations：

- `np.copyto`；
- RGB to BGR；
- RGB to GRAY；
- resize to 640x640；
- resize to 320x320；
- crop 640x640 ROI；
- JPEG encode。

```bash
python benchmark.py --frames 100 --csv results.csv --markdown results.md
```

這個 benchmark 用來暴露 software copy/convert/resize cost。它不能取代 PL streaming preprocessing 的實測。