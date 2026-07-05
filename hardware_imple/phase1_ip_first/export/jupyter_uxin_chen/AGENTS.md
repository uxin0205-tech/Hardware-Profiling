# AGENTS.md

此資料夾是準備上傳到 PYNQ Jupyter `/tree/uxin chen` 的部署包。

## Contents

- `.bit` / `.hwh`：PYNQ Overlay 必要檔案。
- `.ipynb`：使用者主要操作入口。
- `README.md`：上傳與執行順序。

## Rules

- 此資料夾內容應可直接複製到 Jupyter `uxin chen` 目錄。
- 不放 host-only `.bat` / `.ps1`。
- 不放明文密碼。
- 若更新 overlay，必須同步更新 `.bit` 與 `.hwh`。
