# Workspace Documentation

這個資料夾是本專案文件的單一入口。目前可直接執行的是 Host profiling pipeline；Phase 1 video overlay 不含 DPU；WholeBody Pose 的 DPU 路線尚未通過接受 gate，目前先完成 custom HLS GEMM fallback。

## 先讀這三份

1. [`CURRENT_SYSTEM_FLOW_2026-07-16.md`](CURRENT_SYSTEM_FLOW_2026-07-16.md)：目前真正完成的部分、系統資料流、工具關係、HLS fallback 與下一步。
2. [`DOCUMENTATION_POLICY.md`](DOCUMENTATION_POLICY.md)：文件來源優先順序、保留證據、刪除規則與驗證標準。
3. [`PROJECT_MAP.md`](PROJECT_MAP.md)：目錄責任、程式資料流、輸入輸出契約與硬體邊界。

## 現行操作規範

- [`WORKFLOW.md`](WORKFLOW.md)：Host Python 環境、profiling 與量化實驗的日常命令。
- [`TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md`](TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md)：各工具責任及 artifact 契約。
- [`DPU_PHASE2_RUNBOOK.md`](DPU_PHASE2_RUNBOOK.md)：PYNQ-ZU DPU stack 的建置與驗證 gate；目前不是 WholeBody Pose 的直接下一步。
- [`YOLO11M_DPU_DEPLOYMENT_GATES.md`](YOLO11M_DPU_DEPLOYMENT_GATES.md)：YOLO11m DPU 部署接受條件。
- [`INT8_TRAINING_OFFICIAL_RESEARCH.md`](INT8_TRAINING_OFFICIAL_RESEARCH.md)：INT8 training/quantization 官方資料。

## 環境與部署證據

- [`SETUP_STATUS_2026-07-13.md`](SETUP_STATUS_2026-07-13.md)：本機工具與 PetaLinux host dependencies 實測狀態。
- [`BOARD_DPU_READINESS_REPORT_2026-07-13.md`](BOARD_DPU_READINESS_REPORT_2026-07-13.md)：板端 DPU readiness audit。
- [`../vitpose_deployment/FAILURE_REPORT_2026-07-16.md`](../vitpose_deployment/FAILURE_REPORT_2026-07-16.md)：WholeBody Pose DPU 路線的唯一權威失敗報告。
- [`../vitpose_deployment/reports/dpu_repository_probe.md`](../vitpose_deployment/reports/dpu_repository_probe.md)：Vivado DPUCZDX8G IP probe。
- [`../vitpose_deployment/reports/compiler_probe_round_2026-07-15.md`](../vitpose_deployment/reports/compiler_probe_round_2026-07-15.md)：Vitis AI compiler/inspector probe。
- [`../vitpose_deployment/reports/stage1_fp32_baseline.md`](../vitpose_deployment/reports/stage1_fp32_baseline.md)：FP32 baseline。
- [`../vitpose_deployment/reports/vitpose_small_final_inspector_gate_2026-07-15_v2.md`](../vitpose_deployment/reports/vitpose_small_final_inspector_gate_2026-07-15_v2.md)：ViTPose Small checkpoint 與 inspector gate。
- [`../vitpose_deployment/reports/attempt_matrix.md`](../vitpose_deployment/reports/attempt_matrix.md)：部署嘗試紀錄；早期結論必須搭配最新報告閱讀。
- [`../vitpose_deployment/reports/phase2_sync_addendum_2026-07-15.md`](../vitpose_deployment/reports/phase2_sync_addendum_2026-07-15.md)：Phase 2 歷史技術證據。
- [`../vitpose_deployment/reports/openpose_reference_analysis_2026-07-15.md`](../vitpose_deployment/reports/openpose_reference_analysis_2026-07-15.md)：OpenPose 參考分析。

## 子系統文件

- [`../single_view_pipeline/ARCHITECTURE.md`](../single_view_pipeline/ARCHITECTURE.md)：單影片姿態流程與 stage-level profiling。
- [`../docker/vitis-ai/README.md`](../docker/vitis-ai/README.md)：Vitis AI Docker image、container 工具與 ONNX flow。

## 文件中的狀態標記

- **已驗證**：曾用實際 command 或板端 audit 得到證據。
- **Host-only**：只在 Windows Python 或 Docker container 執行，不能推論板端可用。
- **尚未具備**：目前缺少硬體、runtime、模型或版本相容條件。
- **歷史證據**：保留當時輸入、命令與結果，但不能覆蓋較新的權威文件。

## 本 workspace 的一句話定義

這是一個「Host baseline + 模型壓縮/量化 + Vitis AI 部署驗證 + PYNQ-ZU custom accelerator」workspace；目前可直接執行 Host pipeline，Phase 2 應先完成 HLS GEMM 與獨立 Vivado system 的板端 NumPy parity，再決定 embedded platform、PetaLinux 與完整 DPU overlay。