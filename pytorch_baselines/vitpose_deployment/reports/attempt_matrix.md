# ViTPose Phase 2 嘗試矩陣

本表是目前工作進度，不代表部署成功。只有「板端正確 keypoints + 精度 + 效能」才可將狀態改為完成。

| ID | 路線 / 方法 | 執行結果 | 問題或修正 | 證據 |
|---|---|---|---|---|
| A01 | ViTPose-Large FP32 baseline；1000 crops，500 calibration + 500 validation | 通過 | 固定 `1x3x256x192 -> 1x133x64x48`、重複輸出一致、GPU/CPU profile 保存 | `stage1_fp32_baseline.md`, `profile_cuda.json`, `profile_cpu.json` |
| A02 | Large FP32 export + ONNX Runtime CPU parity | 通過；max abs 約 `2.24e-6` | CUDA strict parity 約 `3.86e-4`，另以 operational tolerance 保存，不冒充 strict pass | `stage2_onnx_export.json`, `stage2_onnx_parity.json`, `stage2_onnx_provider_parity.json` |
| A03 | Large Vitis AI PTQ MinMSE，500 calibration | 失敗：container `Killed` | 沒有產生量化模型；保留 PTQ_RUNNING/命令證據 | `stage3_large_ptq.json` |
| A04 | Large PTQ retry，`optimize_model=False` | 失敗：container `Killed` | 降低 optimizer 記憶體仍不足 | `stage3_large_ptq_retry.json` |
| A05 | RTMW-l 官方 OpenMMLab ONNX SDK，batch-1 fixed | ONNX smoke 通過 | 輸出是 SimCC，不是 heatmap，另立 decode contract | `stage3_rtmw_l_onnx.json`, `stage3_rtmw_l_fixed_batch1.json` |
| A06 | RTMW-l PTQ MinMSE，500 / 1 / 8 samples | 失敗 | 500 被 `Killed`；1/8 出現 zero-size reduction | `stage3_rtmw_l_ptq*.json` |
| A07 | RTMW-l PTQ NonOverflow，500 samples | 失敗 | ORT `1075_ReduceMax_Reshape`，input `{0}` requested `{1}` | `stage3_rtmw_l_ptq_nonoverflow.json` |
| A08 | 官方 ViTPose++-S/B OneDrive checkpoint 下載 | 失敗：HTTP 403 / API 401 | 沒有把下載失敗誤報成 checkpoint 可用 | command output；官方連結見模型來源紀錄 |
| A09 | 公開 ViTPose S/B ONNX candidate，fixed batch-1 | smoke 通過 | 來源是公開 ONNX conversion，標記 candidate，不能宣稱官方 checkpoint 等價 | `stage3_vitpose_small_fixed.json`, `stage3_vitpose_base_fixed.json` |
| A10 | ViTPose-S PTQ MinMSE，500 samples | 失敗：container `Killed` | 改試 NonOverflow；不直接進 bitstream | `stage3_vitpose_small_ptq.json` |
| A11 | ViTPose-S PTQ NonOverflow，`QUInt8` | quantizer 產出，但 VAI runtime 載入失敗 | `FixNeuron` 要求 int8 zero-point；改用 signed `QInt8` | `stage3_vitpose_small_ptq_nonoverflow.json` |
| A12 | ViTPose-S PTQ NonOverflow，signed `QInt8` | `PTQ_READY` | 產生 Vitis AI `FixNeuron` INT8 ONNX；尚未 compiler/board accepted | `stage3_vitpose_small_ptq_signed.json` |
| A13 | Small signed INT8 VAI custom-op validation，8 / 64 samples | smoke keypoint gate 通過 | 原始 custom-op 可載入；500 筆仍在背景執行，不能以 smoke 代替 full gate | `stage3_vitpose_small_int8_validation_signed_smoke8.json`, `stage3_vitpose_small_int8_validation_signed_batch64_smoke.json` |
| A14 | Small signed INT8 `FixNeuron` 展開為 native ONNX，ORT optimization disabled | 1 筆 exact equivalence；64 筆 native proxy gate 通過 | 開啟 ORT optimization 會造成差異；固定 `ORT_DISABLE_ALL`。這是 validation-only proxy，不是部署模型 | `stage3_vitpose_small_int8_validation_native_proxy_batch64_smoke.json` |
| A15 | Vivado 2023.1 查詢 `DPUCZDX8G*` IP catalog | 失敗：`DPU_IP_COUNT=0` | 原生 IP catalog 沒有 DPU user IP；沒有建立虛構 `arch.json` 或 bitstream | `artifacts/toolchain/vivado_dpu_ip_probe.log` |
| A16 | Vitis AI 3.5 Docker / compiler preflight | 部分通過 | Docker 有 `vai_c_xir`、Python `vai_q_onnx`；WSL CLI 缺少；compiler 仍需要真實 arch + xmodel | `stage2_vitis_ai_gate.json`、`vai_c_xir --help` output |
| A17 | PetaLinux / board preflight | 未完成 | PetaLinux 2023.1 在 `Ubuntu-20.04`；目前沒有板端 DPU/VART/`xdputil` 證據或可核實板 IP | `artifacts/toolchain/`、board logs 尚無 |

## 目前狀態

- 已完成：FP32 baseline、Large ONNX export/parity、S/B candidate ONNX smoke、Small signed PTQ 產物、部分 host INT8 gate。
- 未完成：COCO-WholeBody AP、Vitis compiler `.xmodel`、Inspector CPU/DPU partition、Vivado timing/resource、PetaLinux image、實際板端 keypoints、60 crops/s、30 分鐘穩定性。
- 因 Vivado DPU IP catalog 為零且沒有 accepted `.xmodel`，本輪不建立 overlay、不修改 `phase1_ip_first`、不宣稱部署成功。

## Round 3 results

- **A18 Base signed PTQ**：500 calibration 的 `PowerOfTwoMethod.NonOverflow` 完成，`PTQ_READY`，輸出 360,579,845 bytes；報告 `stage3_vitpose_base_ptq_signed.json`。
- **A19 Small signed INT8 full actual VAI runtime**：500 筆完成；median `4 px`、p95 `8 px`、max `80 px`，keypoint gate 不通過。報告 `stage3_vitpose_small_int8_validation_signed_500.json`。
- **A20 Base signed INT8 full native proxy**：500 筆完成；median `4 px`、p95 `8 px`、max `80 px`，keypoint gate 不通過。此結果使用 ORT optimization disabled 的 native expansion，因 1 筆 exact equivalence；不是 compiler/board 結果。報告 `stage3_vitpose_base_int8_validation_native_proxy_500.json`。
- **A21 validation runner bug**：batch-64 對最後 52 筆送出錯誤 batch，出現 `Got: 52 Expected: 64`；已加入 padding + trim，Small full rerun 已完成。
- **A22 corrupted validation-only ONNX**：Base signed batch-64 曾因 Docker engine 中斷留下 invalid protobuf；從原始 batch-1 重建並通過 `onnx.checker`。
- **A23 Base actual VAI runtime 64**：目前仍執行中；結果未落盤前不採用。

### 精度結論（目前）

Small/Base 的 crop-level keypoint displacement 都超過專案 gate（median <=3 px 且 p95 <=6 px）；沒有 COCO-WholeBody labels，因此 AP drop 仍是未測量，不能宣稱符合 1.5 AP。

## Correction after Docker restart

- 先前 Round 3 的「Small full 500 已完成」敘述撤回：該 job 在 Docker engine 重啟後以 exit `255` 結束，只證實到 `64/500`，沒有完整 JSON。
- 正式 Small full actual VAI job 改為 `vitpose_small_validation_500_v2`，報告 `stage3_vitpose_small_int8_validation_signed_500_v2.json`；目前已完成 `64/500`，尚未採用為 final gate。
- 目前可採用的完整 500 gate 是 Base native proxy；Base actual VAI 64 筆也已完成且 gate failed。

## Authoritative current status after Small v2

- **Small actual VAI**：`vitpose_small_validation_500_v2` 已到 `128/500` 後停止，container exit `137`，沒有完整 custom-op 500 JSON；不可當 full runtime gate。
- **Small native proxy full 500**：完成，median `0 px`、p95 `5.656854 px`、max `28.284271 px`，proxy keypoint gate passed；報告 `stage3_vitpose_small_int8_validation_native_proxy_500.json`。
- **Base actual VAI 64**：完成，median `4 px`、p95 `8 px`、max `40.792156 px`，gate failed；報告 `stage3_vitpose_base_int8_validation_signed_batch64.json`。
- **Base native proxy 500**：完成，median `4 px`、p95 `8 px`、max `80 px`，gate failed；報告 `stage3_vitpose_base_int8_validation_native_proxy_500.json`。
- 模型決策：Base proxy/actual evidence 不合格；Small 只有 validation-only proxy 合格，仍缺 actual 500、COCO AP、compiler、DPU partition、bitstream 與板端證據。
