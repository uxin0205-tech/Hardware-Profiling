# AGENTS.md

此資料夾存放 PYNQ-ZU board-side Jupyter Notebook 入口。

## Rules

- 給使用者執行的 Python workflow 必須優先放在 `.ipynb`。
- 不要在 notebook 內硬寫明文密碼；使用 `getpass()`。
- Notebook 文字用繁體中文，保留 English handles：`Overlay`, `TPG`, `VPSS`, `VDMA`, `DDR`, `AXI4-Stream`, `YOLO`。
- 若需要呼叫舊 `.py`，先在 notebook 說明它是 backend/legacy helper。
- 每個 notebook 結尾要有明確 PASS/FAIL 或 checklist。
