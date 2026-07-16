# Vitis AI、Vivado、Vitis 與 PetaLinux 開發流程

本文件是 PYNQ-ZU WholeBody Pose / ViTPose Phase 2 的工具鏈主入口。它說明各工具的責任、產物如何交接，以及模型、FPGA 與 Linux 如何配對。

目前採用的版本組合是：`Vivado 2023.1`、`Vitis 2023.1`、`Vitis HLS 2023.1`、`PetaLinux 2023.1`、`Vitis AI 3.5`、`DPUCZDX8G v4.1`。Vitis AI 3.5 官方確認這組 2023.1 工具鏈相容。[Release notes](https://xilinx.github.io/Vitis-AI/3.5/html/docs/reference/release_notes.html)

> 狀態語意：**已驗證** 代表本機或板端已有 command/log 證據；**尚未建立** 代表流程與產物定義完成，但尚未宣稱可用。

## 1. 工具分工

| 工具/環境 | 在哪裡執行 | 負責什麼 | 不負責什麼 | 主要產物 |
| --- | --- | --- | --- | --- |
| Windows + PowerShell | Windows Host | 執行 Host Python baseline、啟動 Docker、呼叫 Vivado | 不能取代板端 runtime | profiling CSV/JSON、Host golden output |
| Vivado 2023.1 | `C:\Xilinx\Vivado\2023.1` | PS、DPU、AXI、clock/reset、video IP、implementation | 不量化模型 | `.bit`、`.hwh`、`.xsa`、timing/resource reports |
| Vitis HLS 2023.1 | `C:\Xilinx\Vitis_HLS\2023.1` | 將 C/C++ custom accelerator 轉為 Vivado IP | 不編譯 DPU `.xmodel` | HLS IP、RTL、HLS reports |
| Vitis IDE 2023.1 | `C:\Xilinx\Vitis\2023.1` | 可選的 embedded software/platform 開發 | 本專案不作為 DPU deployment 主流程 | application/platform artifacts |
| Vitis AI 3.5 Docker | Docker/WSL Host | Inspector、PTQ/QAT、XIR compiler、AI profiler | 不產生 FPGA bitstream、不等於板端 DPU | quant config、deploy/compiled `.xmodel` |
| PetaLinux 2023.1 | Ubuntu-20.04 WSL | 以 `.xsa` 建 kernel、device tree、rootfs、boot image | 不做模型量化 | `BOOT.BIN`、`image.ub`、SD image staging |
| PYNQ-ZU board | aarch64 board | 載入硬體與 OS、VART job、實際推論與 profiling | 不負責 Vivado implementation | DPU/VART logs、keypoints、board profile |

### Vivado：決定板子上有什麼硬體

Vivado 建立 `xczu5eg-sfvc784-1-e` 的硬體系統。Phase 2 會有 Zynq MPSoC Processing System、單核心 DPUCZDX8G、DDR AXI 路徑、AXI-Lite control、GIC interrupt，以及各 clock/reset domain。若日後需要 crop/resize/normalize 或自訂 Transformer engine，可把 Vitis HLS 產生的 IP 加進同一個 block design。

Vivado 的關鍵輸出：

- `.bit`：真正寫入 PL 的 FPGA configuration。
- `.hwh`：PYNQ/開發工具讀取的硬體 metadata。
- `.xsa`：提供 PetaLinux 的完整 hardware description。
- `arch.json`：由**實際 DPU configuration** 產生、提供 Vitis AI compiler 的目標能力描述。

Vivado 不會讀取 `.pth` 並把模型自動轉成 DPU 指令；模型轉換由 Vitis AI 負責。

### Vitis、Vitis HLS 與 Vitis AI：名稱相近，工作不同

- **Vitis IDE** 是 AMD 的 embedded/software platform 工具，可建立 application 或 Vitis platform。
- **Vitis HLS** 是 C/C++ 到 RTL/IP 的硬體設計工具。
- **Vitis AI** 是 DPU 模型量化、編譯、runtime 與 profiler 工具鏈。

本專案選擇 **Vivado integration flow**：DPUCZDX8G 直接整合在 Vivado block design，板端以 standalone VART/XIR 執行。這條路徑不建立 Vitis acceleration platform、不產生 `xclbin`，也不以 XRT 作為 DPU runtime。AMD 文件同樣區分 Vivado 與 Vitis flow，並說明 Zynq UltraScale+ 的 Vivado flow 不使用 XRT。[Deployment flow](https://xilinx.github.io/Vitis-AI/3.5/html/docs/workflow-model-deployment.html)

### Vitis AI：決定模型能否在這顆 DPU 上執行

Vitis AI 在 Docker 中把訓練完成的 FP32 graph 檢查、量化並編譯成 DPU 可執行的 `.xmodel`。它不是 FPGA 編譯器，因此一定要有 Vivado 產生的 exact `arch.json` 才能完成 target compile。

```text
FP32 PyTorch / ONNX
  -> Model Inspector
  -> PTQ 或 QAT
  -> deploy XIR .xmodel
  -> vai_c_xir + exact arch.json
  -> compiled .xmodel
```

對 PyTorch NNDCT flow，batch 必須為 1 才能產生供 compiler 使用的 deploy XMODEL；`vai_c_xir` 的典型形式如下。[Vitis AI quantization](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Running-Quantization-and-Getting-the-Result) [Compiling for DPU](https://docs.amd.com/r/en-US/ug1414-vitis-ai/Compiling-for-DPU)

```bash
vai_c_xir \
  -x quantized_model.xmodel \
  -a arch.json \
  -o compiled \
  -n model_name
```

Docker 只提供 Host-side 工具環境。Docker 內 `vai_c_xir` 可執行，不代表板端已有 DPU、VART、`xdputil` 或可用的 `.xmodel`。

### PetaLinux：讓硬體變成可以開機的板端系統

PetaLinux 讀取 Vivado 匯出的 `.xsa`，據此產生與 hardware design 一致的 boot components、Linux、device tree 與 rootfs。DPU deployment 需要把 VART/XIR、DPU device-tree、CMA contiguous memory、SSH/Python 等板端需求放進同一個 image。

`BOOT.BIN` 與 `image.ub` 必須來自 Phase 2 的 XSA；不能把 Phase 1 bitstream、PYNQ 2024.1 image、Vitis AI 3.5 model 任意混搭。最終使用第二張 SD 卡，不覆蓋現有 PYNQ image。

### VART、XIR 與 xdputil：只在板端驗證 DPU 執行

- **XIR**：描述量化、編譯後 graph 與 DPU subgraph。
- **VART**：以 C++/Python API 載入 `.xmodel`、配置 tensor buffer、提交/等待 DPU job。
- **xdputil**：板端診斷工具，用來檢查 DPU、model 與 runtime 資訊。

三者都不會取代 Vivado synthesis 或 Vitis AI quantization。VART 的 job submission、collection 與 application integration 是 DPU deployment 的最後一段。[VART overview](https://xilinx.github.io/Vitis-AI/3.5/html/docs/workflow-model-deployment.html)

## 2. 三條平行工作線如何匯合

```mermaid
flowchart LR
    subgraph M[Model track: Windows + Vitis AI Docker]
        M1["ViTPose .pth\nFP32 baseline"] --> M2["Fixed batch-1 ONNX\nParity check"]
        M2 --> M3["Model Inspector\noperator/subgraph gate"]
        M3 --> M4["PTQ/QAT\nquantized deploy XMODEL"]
        M4 --> M5["vai_c_xir + arch.json\ncompiled .xmodel"]
    end
    subgraph H[Hardware track: Vivado 2023.1]
        H1["PS + DPUCZDX8G\nAXI/IRQ/clock/reset"] --> H2["Synthesis + implementation\nTiming/CDC/DRC"]
        H2 --> H3["bit/hwh/xsa\nexact arch.json"]
    end
    subgraph L[Linux track: Ubuntu WSL + PetaLinux]
        L1["Phase 2 XSA"] --> L2["Kernel + device tree\nVART/XIR + CMA"]
        L2 --> L3["BOOT.BIN + image.ub\nsecond SD card"]
    end
    H3 --> L1
    H3 --> M5
    M5 --> B["PYNQ-ZU board\nVART smoke + profile"]
    L3 --> B
    B --> O["133 keypoints +\nacceptance/failure report"]
```

三條線只有在下列契約同時成立時才能匯合：

1. `.xsa`、`.bit`、`.hwh`、`arch.json` 必須來自同一次、同一 DPU configuration 的 Vivado design。
2. compiled `.xmodel` 必須使用該 exact `arch.json`。
3. PetaLinux image 必須由相同 `.xsa` 建立，並包含匹配的 VART/XIR runtime。
4. 板端程式必須從 `.xmodel` tensor metadata 取得 layout、shape、dtype 和 fix-point/scale；不能假設 NCHW/NHWC 或任意 INT8 scale。
5. deployment manifest 必須記錄所有版本與 SHA-256，讓 board failure 能追溯到對應的 hardware/model。

## 3. 產物契約：誰產生、誰消費

| Artifact | 產生者 | 消費者 | 必要規則 |
| --- | --- | --- | --- |
| `.pth/.pt` | PyTorch training/checkpoint | FP32 baseline、ONNX exporter、Vitis AI quantizer | 不直接給 DPU 執行 |
| `.onnx` | PyTorch ONNX export | ONNX Runtime parity、Inspector、ONNX PTQ | 固定 batch 1、同 Host preprocessing |
| `quant_info.json` / quant config | Vitis AI quantizer | quantized evaluation、deploy export | 記錄 tensor quantization position/scale |
| deploy `.xmodel` | PyTorch NNDCT quantizer | `vai_c_xir` | 不是最終 target executable |
| compiled `.xmodel` | `vai_c_xir` + `arch.json` | board VART | 與 DPU fingerprint/architecture 配對 |
| `arch.json` | exact DPU hardware configuration | Inspector/compiler/manifest | 不能從其他 board 或 reference design 借用 |
| `.bit/.hwh` | Vivado implementation | FPGA manager/PYNQ/manifest | 必須通過 timing/CDC/DRC |
| `.xsa` | Vivado export hardware | PetaLinux | 僅能供相同版本 PetaLinux flow 使用 |
| `BOOT.BIN/image.ub/rootfs` | PetaLinux | second SD card / board boot | 必須含正確 device tree 與 runtime |
| manifest | deployment scripts | audit、acceptance、failure report | 記錄 hash、版本、tensor contract |

建議 manifest 至少記錄：`vivado`、`vitis`、`petalinux`、`vitis_ai`、part、DPU IP/config、`.bit/.xsa/arch.json/.xmodel` SHA-256、VART/XIR/xdputil version、model input/output tensor metadata。

## 4. ViTPose 的實際資料與控制流程

目前 Host pipeline 已確定下列 contract：

```text
BGR frame + person bbox
  -> PERSON_CROP_PADDING = 1.25
  -> crop + affine warp to 192x256
  -> RGB/normalize tensor, batch 1
  -> pose runner
  -> heatmap [1,133,64,48]
  -> ARM/Host decode
  -> crop/frame coordinate restoration
  -> 133 x [x, y, score]
```

這個 contract 是模型候選、量化與板端 runner 的共同介面。DPU-only 第一版不把 640x640 RGB888 的 VDMA frame layout 直接當成模型 tensor；VDMA 到 crop/adapter 的轉換、tensor layout、cache ownership 都必須另列證據。

ViTPose 的最大風險不是 `.pth` 無法搬到板子，而是 Transformer graph 中的 `LayerNorm`、`Softmax`、`GELU`、`MatMul` 可能無法形成連續 DPU subgraph。Model Inspector 是 bitstream 前的必要 gate；若 repeated encoder block 出現反覆 CPU/DPU switching，該候選不可當作 DPU deployment 模型。[Model development and Inspector](https://xilinx.github.io/Vitis-AI/3.5/html/docs/workflow-model-development.html)

## 5. 從零到板端的逐階段操作

| Stage | 在哪裡做 | 輸入 -> 輸出 | 成功證據 | 失敗時停止並記錄 |
| --- | --- | --- | --- | --- |
| S0 version lock | Windows/WSL/Docker | tool paths -> version report | 2023.1 + Vitis AI 3.5 command output | 任一版本缺失或混用 |
| S1 Host baseline | Windows `.venv` | video/crops -> FP32 heatmaps/keypoints | deterministic crop/coordinate test、profile | crop 少於 1,000、shape 不一致 |
| S2 ONNX parity | Windows/ONNX Runtime | FP32 model -> fixed batch-1 ONNX | shape、numerical parity report | export/ORT mismatch |
| S3 DPU feasibility | Vitis AI Docker | ONNX/FP graph + exact arch -> Inspector report | no repeated CPU/DPU switching | unsupported operator/partition failure |
| S4 INT8 selection | Vitis AI Docker | calibration set -> quantized/compiled model | AP/drop/displacement gate、compiled `.xmodel` | AP drop >1.5 或無 compiler output |
| S5 hardware overlay | Vivado | DPU design -> `.bit/.hwh/.xsa/arch.json` | WNS/TNS、CDC、DRC、resource reports | timing/resource/AXI integration failure |
| S6 Linux image | PetaLinux WSL | Phase 2 XSA -> boot/rootfs image | build log、manifest、runtime packages | device tree/runtime/CMA build failure |
| S7 board smoke | PYNQ-ZU | image + xmodel -> 133-point output | `xdputil`、VART/XIR、golden comparison | missing DPU/runtime/fingerprint mismatch |
| S8 acceptance | PYNQ-ZU | two crops -> profile CSV/report | >=60 crops/s、p95 <=33.3 ms、30 min stability | complete `FAILURE_REPORT.md` |

常用入口命令留在各專用文件：

- Host/Docker command：[`WORKFLOW.md`](WORKFLOW.md)
- Docker image/tool details：[`../docker/vitis-ai/README.md`](../docker/vitis-ai/README.md)
- DPU、PetaLinux、SD image、board bring-up：[`DPU_PHASE2_RUNBOOK.md`](DPU_PHASE2_RUNBOOK.md)
- ViTPose Phase 2 現況與 gates：[`CURRENT_SYSTEM_FLOW_2026-07-16.md`](CURRENT_SYSTEM_FLOW_2026-07-16.md)

## 6. 現況與不能誤解的 PASS

**已驗證**：Windows Host Python baseline、Vitis AI CPU Docker、ONNX Docker tool check、Ubuntu-20.04 WSL、PetaLinux 2023.1 command smoke 都有現有記錄。[Setup status](SETUP_STATUS_2026-07-13.md)

**尚未建立**：Phase 2 DPU overlay、exact `arch.json`、Phase 2 XSA、PetaLinux project/image、板端 VART/XIR/`xdputil`、可在 board 執行的 `.xmodel`。

因此下列結果都不是「ViTPose 已部署」：

- Docker 成功啟動。
- `vai_c_xir` 在 Host 找得到。
- ONNX 成功 export。
- PYNQ 能載入既有 Phase 1 video overlay。
- Vivado 只完成 bitstream，尚未完成 matching Linux/runtime/model。

真正的部署成功需要同時有：matching bitstream、PetaLinux/VART/XIR、exact arch.json 編譯的 `.xmodel`、板端正確的 133-point 輸出，以及效能/穩定性 evidence。

## 7. 排錯索引

| 現象 | 第一個查閱位置 | 常見原因 |
| --- | --- | --- |
| Docker 可跑但無法 compile target model | Docker README、S3 Inspector report | 沒有 exact `arch.json`，或模型 operator 不支援 |
| `.xmodel` 在 board 無法載入 | manifest、`xdputil`、VART log | architecture/fingerprint/runtime mismatch |
| PetaLinux build 失敗 | PetaLinux build log、XSA hash | XSA/tool version/device-tree/recipe 不一致 |
| Vivado WNS/TNS 失敗 | Phase 2 timing report | clock target 過高、routing、CDC 或 IP configuration |
| DPU throughput 差 | board profiling CSV | DDR/CMA/cache、ARM preprocessing/decode、CPU partition |
| keypoints 與 Host 不同 | crop metadata、golden heatmaps、tensor metadata | BGR/RGB、affine、layout、scale 或 coordinate restoration mismatch |

每一個失敗都必須保存完整 command、原始 log、版本、model/bitstream/arch hash、量測數字與下一個候選；不得用推測補齊結果。

## 8. 短版判斷規則

1. 先拿到 DPU design 的 exact `arch.json`，再編譯 target `.xmodel`。
2. 先通過 Inspector/quantization gate，才值得投入 DPU hardware build。
3. 先用 DPU-only overlay + fixed crop smoke，後續才整合 Phase 1 video pipeline。
4. 任何模型、bitstream、Linux image、runtime 改版後，都重新確認 manifest 和 board smoke。
5. 若 ViTPose graph 無法有效映射，保存證據並依 Phase 2 design 評估 Base/Small、RTMW，最後才考慮自訂 Transformer IP。
