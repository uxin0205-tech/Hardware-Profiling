# Model Handoff Analysis 文件設計

## 目標

把目前只具備 Host GPU inference 能力的 `single_view_pipeline`，整理成可與演算法端、硬體端及指導老師共同檢查的模型選型資料包。文件必須回答三件事：

1. 現有程式與模型已證實能做什麼。
2. 哪些 accuracy 與模型來源資訊必須由演算法端補齊。
3. 哪些 latency、bandwidth、buffer、Vitis AI compile 與 board runtime 證據由硬體端負責。

## 核心決策

模型選型不能由硬體端單方面決定 accuracy 可以下降多少。硬體端提供可量測限制，演算法端在同一個 domain validation dataset 上提供 accuracy 結果；兩邊資料同時完整後，才可比較 YOLO11m、YOLO11s、640、512、INT8 PTQ 或 QAT。

## 發布範圍

本分支只加入：

- `pytorch_baselines/single_view_pipeline/main.py`
- `pytorch_baselines/single_view_pipeline/README.md`
- `pytorch_baselines/single_view_pipeline/requirements.txt`
- `pytorch_baselines/single_view_pipeline/ARCHITECTURE.md`
- 本次產生的 Markdown 分析與規格文件
- 防止大型模型與資料誤提交的局部 `.gitignore`

明確排除：

- `.pt`、`.pth`、`.onnx`、`.xmodel`
- 影片、datasets、完整 inference JSON、profiling binary
- Vivado bitstream、XSA、cache、run directory
- 主工作區既有修改、刪除與本機 `main` 上尚未推送的兩個 commits

## 文件結構

### CURRENT_MODEL_BASELINE.md

以 `confirmed / local evidence / unknown` 區分事實，整理 dataflow、輸入輸出、模型檔案、現有 profiling、執行限制及不能從現有資料推導的結論。

### MODEL_HANDOFF_CHECKLIST.md

依責任拆成：

- 演算法端：dataset、ground truth、metric、model provenance、quantization、輸入前處理與可接受門檻。
- 硬體端：frame contract、latency、bandwidth、buffer、Vitis AI inspector/compiler、`.xmodel` 與板端量測。
- 共同決策：同資料集、同 metric、同候選版本與完整 evidence link。

### CANDIDATE_COMPARISON_MATRIX.md

分開比較 detection 與 pose，避免把不同資料集的 mAP 混在一起。候選若沒有 domain accuracy、compiler result 或 board latency，必須標為 `unknown`，不能以推測補值。

## 驗證

- Python syntax：`python -m py_compile main.py`
- 文件結構：檢查必要標題、禁止未完成佔位字樣、檢查 Markdown 相對連結。
- Git scope：只允許上述 `single_view_pipeline` 與 `docs/superpowers` 路徑。
- 大型檔案：Git index 中不得出現排除副檔名或超過 10 MiB 的新檔。
- Repository baseline：記錄 `edge_ai_pynq_system` 5 tests 通過；root Wi-Fi test 因 `origin/main` 缺少 `pynq_wifi_experiments` 而為既存 import failure。

## 完成條件

- 初學者可以依三份文件完成下一次模型交接會議。
- 每個未確認欄位都有 owner 與所需 evidence。
- 沒有把 COCO accuracy、Host CUDA latency 或 ONNX export smoke test誤寫成 PYNQ-ZU board proof。
- Draft PR 不包含模型、影片、dataset 或既存 Vivado 變更。
