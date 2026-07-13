# Model Handoff Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 發布一個不含大型模型、資料集與 Vivado 既存變更的 `single_view_pipeline` 原始碼與模型交接文件包。

**Architecture:** 以現有 Host CUDA pipeline 為 baseline，分別產生 baseline、handoff checklist、candidate matrix 三個文件。所有數字標示 evidence level，演算法 accuracy 與硬體 deployment evidence 分由不同 owner 負責，最後才進入共同 model-selection gate。

**Tech Stack:** Python 3.10+、PyTorch、Ultralytics、OpenCV、Markdown、Git、GitHub CLI。

## Global Constraints

- 文件預設使用繁體中文，保留 English technical handles。
- 不修改 `main.py` 的 inference behavior。
- 不提交 `.pt`、`.pth`、`.onnx`、`.xmodel`、影片、datasets、完整 inference JSON 或 profiling binary。
- 不把 Host CUDA 或 COCO 結果寫成 PYNQ-ZU board proof。
- 不包含主工作區既有 Vivado 變更或本機 `main` 的兩個額外 commits。

---

### Task 1: 加入可發布的 pipeline source 與安全邊界

**Files:**
- Create: `pytorch_baselines/single_view_pipeline/.gitignore`
- Create: `pytorch_baselines/single_view_pipeline/main.py`
- Create: `pytorch_baselines/single_view_pipeline/README.md`
- Create: `pytorch_baselines/single_view_pipeline/requirements.txt`
- Create: `pytorch_baselines/single_view_pipeline/ARCHITECTURE.md`

**Interfaces:**
- Consumes: 原始交付資料夾中的同名 source/document files。
- Produces: 可由 Git clone 取得、但需另行取得 weights 才能執行的 Host inference baseline。

- [ ] **Step 1: 機械式複製四個 publishable files**

只複製 `main.py`、`README.md`、`requirements.txt`、`ARCHITECTURE.md`，不得複製 `weights/`、`data/` 或 `single_view_pipeline_profile/`。

- [ ] **Step 2: 加入局部 ignore 規則**

```gitignore
weights/
data/
single_view_pipeline_profile/
*.pt
*.pth
*.onnx
*.xmodel
*.MP4
*.mp4
*.pstats
*_results.json
```

- [ ] **Step 3: 更新 README 的責任分工與文件入口**

README 必須連到三份正式文件，並明確說明 repository 不含 weights。

- [ ] **Step 4: 驗證 Python syntax**

Run:

```powershell
python -m py_compile pytorch_baselines\single_view_pipeline\main.py
```

Expected: exit code `0`，無 stdout/stderr。

### Task 2: 建立現有模型 baseline

**Files:**
- Create: `pytorch_baselines/single_view_pipeline/docs/CURRENT_MODEL_BASELINE.md`

**Interfaces:**
- Consumes: `main.py`、本機 profiling summary、model file sizes、294-frame output summary。
- Produces: confirmed/local evidence/unknown 三層事實表。

- [ ] **Step 1: 寫入 dataflow 與 IO contract**

必須包含兩次 YOLO、所有 person crop 進入 ViTPose、133 keypoints、JSON sink、OpenCV BGR 與 ViTPose `192x256`。

- [ ] **Step 2: 寫入 profiling 與限制**

必須區分 steady-state stage timing、whole-run cProfile、COCO validation、ONNX export smoke 與 board evidence。

- [ ] **Step 3: 寫入不能由現有資料回答的問題**

包含 domain accuracy、acceptable drop、Vitis AI compile、`.xmodel` tensor metadata 與 board p50/p95 latency。

### Task 3: 建立模型交接問題表

**Files:**
- Create: `pytorch_baselines/single_view_pipeline/docs/MODEL_HANDOFF_CHECKLIST.md`

**Interfaces:**
- Consumes: baseline unknowns。
- Produces: 每個問題的 owner、required evidence、blocking rule 與會議議程。

- [ ] **Step 1: 分開演算法端與硬體端責任**

演算法端負責 accuracy/dataset/model provenance；硬體端負責 latency/bandwidth/buffer/compiler/board evidence。

- [ ] **Step 2: 定義共同 model-selection gate**

任何候選若缺 domain accuracy、acceptance threshold、compiler result 或 board latency，不得標記為 selected。

- [ ] **Step 3: 加入可直接在會議上使用的提問句**

提問必須要求具體檔案、metric、數字、版本與 evidence path，避免只問「能不能變小」。

### Task 4: 建立候選比較矩陣

**Files:**
- Create: `pytorch_baselines/single_view_pipeline/docs/CANDIDATE_COMPARISON_MATRIX.md`

**Interfaces:**
- Consumes: current baseline 與已量測的 COCO/Host evidence。
- Produces: detection matrix、pose matrix、joint decision record。

- [ ] **Step 1: 預填已確認 baseline**

填入 YOLO11m 640、YOLO11m 512、YOLO11s 640、INT8 export smoke 與現有 ViTPose Large；未量測欄位寫 `unknown`。

- [ ] **Step 2: 定義比較規則**

不同 dataset 或 metric 的數字不得橫向排名；`numeric precision` 與 `model accuracy` 必須分欄。

- [ ] **Step 3: 定義進入 Vitis AI 的條件**

只有具備固定 input、preprocess contract、domain accuracy 與合法 model provenance 的候選可進 inspector/quantizer/compiler。

### Task 5: 驗證、提交與發布

**Files:**
- Verify: `pytorch_baselines/single_view_pipeline/**`
- Verify: `docs/superpowers/**`

**Interfaces:**
- Consumes: 所有本次文件與 source。
- Produces: `agent/model-handoff-analysis` branch 與 Draft PR。

- [ ] **Step 1: 執行文件與 Git scope audit**

Run:

```powershell
git diff --check
git status --short
git ls-files pytorch_baselines/single_view_pipeline
```

Expected: 無 whitespace error；只出現允許路徑。

- [ ] **Step 2: 執行排除檔案 audit**

Run:

```powershell
git ls-files | Select-String -Pattern '\.(pt|pth|onnx|xmodel|MP4|mp4|pstats)$'
```

Expected: 本次 `single_view_pipeline` scope 無 match。

- [ ] **Step 3: 明確 stage 與 commit**

```powershell
git add -- docs/superpowers pytorch_baselines/single_view_pipeline
git commit -m "Add model handoff analysis package"
```

- [ ] **Step 4: Push 與 Draft PR**

```powershell
git push -u origin agent/model-handoff-analysis
gh pr create --draft --base main --head agent/model-handoff-analysis
```

Expected: GitHub 回傳 Draft PR URL。
