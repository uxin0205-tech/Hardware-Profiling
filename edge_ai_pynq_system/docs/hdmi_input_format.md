# HDMI Input Format

目前 software assumption 是 `uint8` RGB NumPy frames。在 hardware 中可對應到 RGB888 AXI4-Stream video。

實際 PYNQ HDMI input path 必須在 board 上檢查：

- `hdmi_in.mode`；
- `frame.shape`；
- `frame.dtype`；
- `frame.nbytes`；
- pixel channel order；
- `readframe()` FPS。

使用：

```text
notebooks/hdmi_input_format_test.ipynb
```

注意：這個 notebook 只用來檢查 PS-side NumPy behavior。最終 video pipeline 不應依賴每 frame 都做 Python `readframe()`，除非量測證明 overhead 可以接受。