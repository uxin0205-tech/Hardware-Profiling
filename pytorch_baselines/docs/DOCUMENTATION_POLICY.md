# 文件治理與清理規範

更新日期：2026-07-16

## 1. 範圍

本規範只處理專案文件，不修改下列內容：

- Python 模型與 profiling 程式
- HLS、RTL、testbench 與 Vivado Tcl
- checkpoint、ONNX、量化結果、`.xmodel`、bitstream 與 PetaLinux 產物
- log、report、waveform、測試向量與其他原始驗證證據

文件清理採用政策 A：保留現行規範及原始技術證據，刪除已被取代的計畫、進度紀錄、重複報告，以及會誤導目前狀態的舊結論。

## 2. 文件來源優先順序

發生矛盾時，依下列順序判定目前狀態：

1. `docs/CURRENT_SYSTEM_FLOW_2026-07-16.md`：整體架構、目前完成度與下一步的主要入口。
2. `vitpose_deployment/FAILURE_REPORT_2026-07-16.md`：ViTPose DPU 部署嘗試與不接受結論的權威報告。
3. 現行工作規範：`docs/DPU_PHASE2_RUNBOOK.md`、`docs/YOLO11M_DPU_DEPLOYMENT_GATES.md`、`docs/TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md`、`docs/WORKFLOW.md`。
4. 有日期的量測與 gate 報告：作為當時執行證據，不得單獨用來覆蓋較新的現況文件。
5. 研究筆記、舊設計與舊計畫：只提供背景，不代表目前已完成或仍採用。

任何舊文件若寫著 `DPU_IP_COUNT=0`、DPU IP 不存在，或 custom IP 尚未授權，都不能覆蓋 2026-07-16 的 Vivado DPU repository probe 與目前 HLS fallback 決策。

## 3. 文件分類

### 3.1 現行入口與規範

保留並由 `docs/README.md` 統一索引：

- `docs/README.md`
- `docs/CURRENT_SYSTEM_FLOW_2026-07-16.md`
- `docs/PROJECT_MAP.md`
- `docs/WORKFLOW.md`
- `docs/TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md`
- `docs/DPU_PHASE2_RUNBOOK.md`
- `docs/YOLO11M_DPU_DEPLOYMENT_GATES.md`
- `docs/INT8_TRAINING_OFFICIAL_RESEARCH.md`

### 3.2 保留的日期化證據

以下文件即使描述未完成或失敗結果，也要保留，因為它們記錄可追溯的環境、量測、編譯或驗證事實：

- `docs/SETUP_STATUS_2026-07-13.md`
- `docs/BOARD_DPU_READINESS_REPORT_2026-07-13.md`
- `vitpose_deployment/FAILURE_REPORT_2026-07-16.md`
- `vitpose_deployment/reports/stage1_fp32_baseline.md`
- `vitpose_deployment/reports/compiler_probe_round_2026-07-15.md`
- `vitpose_deployment/reports/dpu_repository_probe.md`
- `vitpose_deployment/reports/openpose_reference_analysis_2026-07-15.md`
- `vitpose_deployment/reports/phase2_sync_addendum_2026-07-15.md`
- `vitpose_deployment/reports/vitpose_small_final_inspector_gate_2026-07-15_v2.md`
- `vitpose_deployment/reports/attempt_matrix.md`

其中 `phase2_sync_addendum_2026-07-15.md` 與 `attempt_matrix.md` 是歷史證據，不是現行決策入口。它們的早期判斷必須搭配較新的總流程與失敗報告閱讀。

### 3.3 已清理

下列文件已被取代、重複，或只是執行過程紀錄，已於 2026-07-16 刪除：

- `docs/superpowers/plans/2026-07-14-apply-patch-probe.md`
- `docs/superpowers/plans/2026-07-13-int8-training-quantization-plan.md`
- `docs/superpowers/plans/2026-07-14-vitpose-pynq-zu-phase2-implementation.md`
- `docs/superpowers/plans/2026-07-14-vitpose-pynq-zu-phase2-implementation-reviewed.md`
- `docs/superpowers/specs/2026-07-13-int8-training-deployment-design.md`
- `docs/superpowers/specs/2026-07-14-vitpose-pynq-zu-phase2-design.md`
- `vitpose_deployment/FAILURE_REPORT.md`
- `vitpose_deployment/FAILURE_REPORT_ADDENDUM_2026-07-15.md`
- `vitpose_deployment/reports/stage4_toolchain_preflight.md`
- `vitpose_deployment/reports/plan_sync_status_2026-07-15.md`
- `vitpose_deployment/reports/execution_progress_2026-07-15.md`
- `vitpose_deployment/reports/execution_progress_2026-07-15_v2.md`
- `vitpose_deployment/reports/vitpose_small_final_inspector_gate_2026-07-15.md`

刪除理由：

- `FAILURE_REPORT.md` 與 addendum 已整合進 `FAILURE_REPORT_2026-07-16.md`。
- `stage4_toolchain_preflight.md` 保留了已被修正的 DPU IP 缺失結論。
- `execution_progress` 與 `plan_sync_status` 是過程狀態，不是可重複驗證的最終證據。
- 未帶 `_v2` 的 ViTPose Small inspector gate 已被 `_v2` 取代。
- `docs/superpowers` 內的舊 plan/spec 描述先前路線，已被目前總流程、部署 gate 與 HLS fallback 決策取代。

## 4. 清理時必須同步修改的文件

1. 重建 `docs/README.md`，只列現行入口、有效工作規範與保留證據。
2. 修改 `docs/CURRENT_SYSTEM_FLOW_2026-07-16.md`，移除對已刪 addendum 及舊 preflight/progress 文件的引用。
3. 檢查 `vitpose_deployment/FAILURE_REPORT_2026-07-16.md`，不得要求讀者回頭依賴已刪除的舊敘述文件；原始 artifacts 仍照常保留。
4. 新增 GEMM accelerator 指南時，HLS 與 RTL 必須共用同一份功能、介面、數值格式、reset、效能與驗證契約。

## 5. 新文件的命名與狀態規則

- 現行入口可以使用固定名稱；若內容是某次實驗證據，檔名必須帶 `YYYY-MM-DD`。
- 同一 gate 重跑時，不建立含糊的 `final`、`new`；使用日期及必要的 revision，並在索引中只指定一份權威版本。
- `plan`、`progress`、`sync status` 在工作完成後必須刪除，或把仍有效的規則合併進現行規範。
- 失敗不能只寫在進度筆記中；要留下命令、輸入、版本、輸出、判定 gate 及 artifact 路徑。
- 每份規範必須區分「已驗證」、「目前阻塞」與「預計執行」，不能把計畫寫成完成事實。

## 6. 驗證標準

清理完成必須同時滿足：

1. `docs/README.md` 能從整體流程導向所有現行規範與主要證據。
2. Markdown 相對連結不存在斷鏈。
3. 現行入口中不存在 `DPU_IP_COUNT=0` 或「DPU IP 不存在」的錯誤現況結論。
4. `FAILURE_REPORT_2026-07-16.md` 仍是 ViTPose DPU 路線的唯一權威失敗報告。
5. 原始 log、report、checkpoint、模型、bitstream 與測試證據完全不變。
6. Git diff 只包含文件索引、規範、必要引用修正與核准的舊 Markdown 刪除。

## 7. 目前技術路線摘要

- 主機端 PyTorch profiling pipeline 已可執行。
- Phase 1 是 TPG/VPSS/VDMA 視訊資料路徑，不含 DPU。
- ViTPose Large/Small 與 RTMW 的目前 DPU 部署路線尚未通過接受 gate。
- DPUCZDX8G repository 與 IP 已被 Vivado 2023.1 找到，早期「沒有 DPU IP」結論已失效。
- 目前 Phase 2 採 custom HLS fallback，先關閉 `gemm16_int8` 的 reset、300 MHz timing margin、DRC 與系統介面 gate。
- 在 accelerator contract、Vivado 整合與板端 NumPy parity 通過之前，不開始 embedded platform 與 PetaLinux image 工作。
