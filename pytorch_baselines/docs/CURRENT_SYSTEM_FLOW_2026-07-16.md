# PYNQ-ZU Edge AI Current System Flow

更新日期：2026-07-16

這份文件把目前 workspace 的 Host 模型、Phase 1 video hardware、DPU/Vitis AI、custom HLS IP、PetaLinux 與板端工作整理成單一入口。它描述的是「目前實際狀態」，不是只描述理想流程。

## 1. 先講結論

目前專案不是一條已經走通的 deployment flow，而是三個已經部分完成、最後仍未匯合的區域：

1. Host software baseline 已可執行：影片經兩個 YOLO 與 ViTPose，輸出 per-frame JSON。
2. Phase 1 video overlay 已建立：`TPG/VPSS -> VDMA -> PS DDR`，但它沒有 DPU。
3. WholeBody Pose 的 DPU 模型路線已被最新證據判定為 `NOT_ACCEPTED`，目前改走 custom HLS IP fallback；第一個 `16x16 INT8 GEMM` tile 已通過功能與 AXI stall 測試，但 300 MHz OOC 的專案 WNS margin gate 尚未通過。

因此現在不應先做 embedded platform、PetaLinux image 或 SD card。現在的直接工作是先關閉 GEMM tile 的功能、reset、AXI、timing、resource gate，再把 tile 整合到一個獨立的 Vivado Phase 2 design 上板測試。

## 2. 哪些文件狀態優先

不同日期的文件保存了當時的證據，因此有些舊結論已被後來報告修正。判讀順序如下：

1. [`../vitpose_deployment/FAILURE_REPORT_2026-07-16.md`](../vitpose_deployment/FAILURE_REPORT_2026-07-16.md)：WholeBody Pose 最新權威狀態，也包含 DPU repository 修正結論。
2. 現有 HLS/Vivado raw reports：GEMM tile 的實際 C/RTL、AXI、timing、resource 證據。
3. [`TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md`](TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md)、[`DPU_PHASE2_RUNBOOK.md`](DPU_PHASE2_RUNBOOK.md)：工具與 DPU artifact 契約，仍有效，但 DPU overlay 目前不是 WholeBody Pose 的下一步。
4. [`DOCUMENTATION_POLICY.md`](DOCUMENTATION_POLICY.md)：文件來源優先順序、歷史證據與清理規則。
5. `phase2_vitpose_accel/README.md` 是較早的歷史快照，不能覆蓋 7 月 16 日的新證據。

最重要的狀態修正：DPU repository 並沒有缺失。Vivado 2023.1 已找到 `xilinx.com:ip:dpuczdx8g:4.1`，單核心 B1024/URAM=14 的 temporary IP 也已通過 `validate_ip`。目前 WholeBody Pose 的主要問題是 model mapping/accuracy，而不是 IP discovery。

## 3. 整個系統的關係

```mermaid
flowchart LR
    subgraph Host["Windows Host"]
        Video["MP4 / camera frame"] --> Golden["PyTorch golden pipeline\nYOLO + ViTPose"]
        Golden --> Json["JSON / heatmaps / keypoints\naccuracy and latency evidence"]
        Model["PyTorch / ONNX model"] --> VAI["Vitis AI 3.5 Docker\nInspector / PTQ / XIR compiler"]
    end

    subgraph FPGA["FPGA hardware"]
        Phase1["Phase 1 video IP\nTPG/HDMI -> VPSS -> VDMA"] --> DDR["PS DDR buffers"]
        DPU["DPUCZDX8G\nCNN accelerator"] <--> DDR
        Custom["Custom HLS accelerator\nTransformer/GEMM path"] <--> DDR
    end

    subgraph Linux["Board Linux"]
        Peta["PetaLinux / PYNQ image"] --> Runtime["VART/XIR for DPU\nor PYNQ MMIO for custom IP"]
    end

    Vivado["Vivado 2023.1\nBD, AXI, clock/reset, bitstream"] --> FPGA
    HLS["Vitis HLS 2023.1\nC/C++ -> RTL IP"] --> Custom
    Vivado --> XSA["XSA"] --> Peta
    Vivado --> Arch["exact arch.json"] --> VAI
    VAI --> XModel["compiled .xmodel"] --> Runtime
    Runtime --> DPU
    Runtime --> Custom
    DDR --> Result["bbox / 133 keypoints / profiling"]
```

這張圖裡有兩種完全不同的 accelerator flow：

- DPU flow：模型必須經過 Vitis AI，產生與 `arch.json` 相符的 compiled `.xmodel`，板端需要 VART/XIR。這條路適合 YOLO/CNN，但目前 WholeBody Pose 模型沒有通過。
- Custom IP flow：C/C++ 經 Vitis HLS 變成 RTL IP，再由 Vivado 接到 PS DDR/AXI。它不使用 `.xmodel`、`arch.json` 或 VART；板端可以先用 PYNQ `Overlay`、`allocate` 與 MMIO 控制。

## 4. 每個工具到底負責什麼

| 工具/環境 | 位置 | 責任 | 主要產物 | 目前是否需要 |
| --- | --- | --- | --- | --- |
| Windows `.venv` | Windows | Host golden inference、ONNX parity、accuracy、profiling | JSON、ONNX、heatmaps、keypoints | 需要，作為正確性基準 |
| Vitis AI 3.5 Docker | Docker Desktop | DPU Inspector、PTQ/QAT、XIR compile | quantized/deploy/compiled `.xmodel` | WholeBody 暫停；YOLO DPU 路線仍會需要 |
| Vitis HLS 2023.1 | Windows | 把 GEMM/custom accelerator C++ 轉成 RTL/IP | HLS RTL/IP、csynth、cosim reports | 現在的主要工具 |
| Vivado 2023.1 | Windows | PS、AXI、DDR、clock/reset、interrupt、implementation | `.bit`、`.hwh`、`.xsa`、timing/resource reports | 現在的主要工具 |
| Vitis IDE 2023.1 | Windows | 建 embedded application 或 Vitis acceleration platform | `.xpfm`、`xclbin`、app | 現在不是主線 |
| PetaLinux 2023.1 | WSL `Ubuntu-20.04` | 由 XSA 建 kernel/device tree/rootfs/boot image | `BOOT.BIN`、`image.ub`、SD image | 等 Phase 2 XSA/板端需求確定後再用 |
| PYNQ-ZU | board | 載入 overlay、配置 DDR buffer、執行 accelerator、量效能 | 實板 output 與 profile | Vivado system bitstream 完成後使用 |

### Embedded platform 為什麼常出現在教學裡

`tools/vitis_ai_dpu_v3.0/.../prj/Vitis/` 是 Vitis acceleration flow。它先需要一個 `.xpfm` embedded platform，再由 `v++` link DPU kernel，通常產生 `xclbin` 和 SD card package。該 reference design 是 ZCU102/ZCU104、Vitis AI 3.0/Vitis 2022.2 時代的範例，不可直接當成目前 PYNQ-ZU 的平台。

目前專案原本選的是 Vivado integration flow；現在的 custom HLS IP 也可以直接由 Vivado 整合。所以你現在不需要先去找 embedded platform，也不需要先建立 `.xpfm`。

## 5. Artifact 彼此如何交接

### DPU 路線

```text
PyTorch/ONNX
  -> Vitis AI Inspector/PTQ
  -> deploy XIR .xmodel
  -> vai_c_xir + exact arch.json
  -> compiled .xmodel
  -> board VART/XIR
```

```text
Vivado DPU design
  -> .bit + .hwh + .xsa + exact arch.json
              |       |             |
              |       |             +-> Vitis AI compiler
              |       +-> PetaLinux
              +-> board PL/PYNQ metadata
```

`bit/hwh/xsa/arch.json` 必須來自同一個 DPU configuration，compiled `.xmodel` 必須使用該 `arch.json`，PetaLinux image 必須使用該 `.xsa`。

### Custom HLS IP 路線

```text
gemm16_int8.cpp + testbench
  -> Vitis HLS C simulation
  -> HLS synthesis
  -> C/RTL co-simulation + AXI stall test
  -> exported RTL/IP
  -> Vivado PS + AXI-Lite + AXI DDR + interrupt + clock/reset
  -> .bit + .hwh + .xsa
  -> PYNQ MMIO/buffer smoke or later PetaLinux driver
```

Custom IP 不需要 `arch.json` 或 `.xmodel`。`arch.json` 只描述 DPU target，不描述一般 HLS IP。

## 6. 目前實際完成到哪裡

| 區域 | 狀態 | 已有證據 | 還缺什麼 |
| --- | --- | --- | --- |
| Host single-view pipeline | PASS | 294 frames、JSON、約 60.22 ms/frame、16.61 FPS | 這是 Host GPU，不是板端 |
| FP32 WholeBody baseline | PASS | 1,000 crops；500 calibration + 500 validation；`1x3x256x192 -> 1x133x64x48` | 無板端結果 |
| Phase 1 video overlay | 部分完成 | 148/180 MHz bit/hwh/xsa、timing/resource、現有板端 overlay 可被 PYNQ/XRT 看見 | 完整 TPG/VPSS/VDMA capture contract 仍應保留實板證據 |
| DPU IP preflight | PASS | `dpuczdx8g:4.1`、B1024、1 core、URAM=14、`validate_ip` | 沒有完整 DPU system bitstream |
| ViTPose Large DPU route | NOT_ACCEPTED | Transformer repeated CPU/DPU switching；mode-2 export failure | 路線已關閉 |
| ViTPose Small | BLOCKED | official checkpoint HTTP 403，沒有 genuine `.pth/.pt` | genuine checkpoint/provenance |
| RTMW-l/m DPU route | NOT_ACCEPTED | operator mapping/accuracy gate failure | 路線已關閉 |
| Accepted WholeBody `.xmodel` | 不存在 | 兩個 tiny xmodel 是 zero-op invalid probe | valid model mapping + accuracy + compiler gate |
| GEMM16 custom tile | 部分通過 | bit-exact tests、C/RTL co-sim PASS、4-channel AXI stall PASS、300 MHz routed design | WNS margin gate、active reset、full-system integration |
| Phase 2 PetaLinux/SD | 未建立 | PetaLinux commands 已安裝可載入 | Phase 2 XSA、runtime decision、project/image |
| Board DPU/VART | 不存在 | 現有 board 有 XRT/zocl/PYNQ，但無 `xdputil`/VART/XIR/DPU | matching image、DPU design、runtime、model |

### GEMM16 tile 的最新數值

- 功能：6 組 test vectors bit-exact；C/RTL co-simulation PASS。
- AXI stall：`gmem_a AR`、`gmem_b AR`、`gmem_c AW`、`gmem_c W` 各強制 stall 一次，6/6 RTL transactions 與 post-check 通過。
- HLS estimate：123 cycles latency、124 cycles interval；300 MHz 下約 0.410 us/tile。
- Routed timing：300.030 MHz，WNS `+0.092 ns`、TNS `0`、WHS `+0.019 ns`。
- 專案自訂 gate：要求 setup WNS `>= 0.200 ns`，所以 `run_impl_300mhz_v2.tcl` 最後仍判定失敗。
- Routed resource：4,914 LUT、13,540 registers、6 BRAM tiles、256 DSP、0 URAM。
- DRC：101 個 Warning，包含 100 個 `DPIP-2` DSP input pipelining 建議與 1 個 `RTSTAT-10`；沒有列出 Error/Critical Warning，但 warning 仍需在 full-system integration 前處理或明確接受。

這代表 tile 已經證明「算得對且能承受基本 AXI backpressure」，但還不能稱為完整 hardware gate PASS。

## 7. 你現在應該做什麼

### Step 0：只開現在需要的環境

開一個 Windows Vitis/Vivado terminal：

```powershell
cmd /k "call C:\Xilinx\Vitis\2023.1\settings64.bat"
```

目前 custom IP 工作不需要同時開 PetaLinux。只有要建立 Linux image 時才另開：

```powershell
wsl -d Ubuntu-20.04 -- bash -lc "source /home/uxin0/Xilinx/petalinux/2023.1/settings.sh; exec bash"
```

不要在 PowerShell 執行 `settings64.sh`。Windows 使用 `.bat`；WSL Bash 使用 `source settings.sh`。

### Step 1：關閉 GEMM16 單 tile gate

目的：證明單一計算 primitive 的功能、protocol、reset、timing 與資源都達標，才允許加入下一個 Transformer block。

目前可重跑：

```powershell
$Gemm = "C:\Users\uxin0\hardware_profiling\hardware_imple\phase2_vitpose_accel\hls\gemm16_int8"
Set-Location $Gemm

& "C:\Xilinx\Vitis_HLS\2023.1\bin\vitis_hls.bat" -f .\scripts\run_csim.tcl
& "C:\Xilinx\Vitis_HLS\2023.1\bin\vitis_hls.bat" -f .\scripts\run_csynth.tcl
& "C:\Xilinx\Vitis_HLS\2023.1\bin\vitis_hls.bat" -f .\scripts\run_cosim.tcl
& .\scripts\run_axi_stall_v3.ps1
```

接著重跑 OOC implementation：

```powershell
Set-Location "C:\Users\uxin0\hardware_profiling\hardware_imple\phase2_vitpose_accel\vivado\gemm16_ooc"
& "C:\Xilinx\Vivado\2023.1\bin\vivado.bat" `
  -mode batch -source .\run_impl_300mhz_v2.tcl `
  -log .\runs\300mhz\vivado_impl_v2.log `
  -journal .\runs\300mhz\vivado_impl_v2.jou
```

通過條件：

1. C simulation 與 C/RTL co-simulation bit-exact PASS。
2. 四個 AXI channel 的 forced stall evidence PASS。
3. 補上 idle/active transaction 期間 reset 的測試；reset 後不應重複或遺失 transaction。
4. 300 MHz setup WNS 達專案 gate `>=0.200 ns`，或先正式決定較低 clock 並保存理由。
5. DRC/methodology 沒有 Error/Critical Warning；`DPIP-2` warnings 要評估是否透過 DSP input pipeline 修正。
6. 保存 latency、II、LUT/FF/BRAM/DSP、完整 command 與 raw log。

目前最直接的 engineering 問題是：先改善 multiply/DSP input pipeline 讓 300 MHz margin 達標，或明確建立較低 clock profile。不要因為 WNS 是正值就忽略專案已定義的 0.2 ns margin gate。

### Step 2：先定義 custom accelerator 的 system contract

目的：避免直接把 GEMM 複製成大量 tiles，最後才發現 DDR、buffer、quantization 或 control 不成立。

必須先寫清楚：

1. Data plane：A/B/C tensor 的 signedness、tile layout、row/column order、128-bit lane order、alignment、DDR address 與 weight reuse。
2. Control plane：AXI-Lite register map、pointer registers、start/busy/done/error/interrupt、reset value、illegal command 行為。
3. Memory ownership：PS 配 buffer、何時 `flush()`、IP 何時讀寫、何時 `invalidate()`，避免 cache incoherency。
4. Clock/reset：AXI-Lite clock、m_axi/data clock、compute clock、reset polarity、release sequence、CDC/RDC。
5. Performance：單 tile 目前每次從 DDR 讀 A/B 並寫 C，若沒有 on-chip reuse，memory traffic 會主導整個 Transformer。
6. Verification：random/reference vectors、stall、reset during active、multiple jobs、timeout、bad address/length、long-run。

通過條件是形成可以被 Vivado、PYNQ software 與 testbench 共用的 I/O contract；在這之前不要新增 LayerNorm、Softmax、GELU 或多 tile replication。

### Step 3：建立獨立的 Phase 2 Vivado system

目的：把已驗證的 HLS IP 接到真正的 Zynq PS/DDR，而不是只做 OOC implementation。

最小 block design：

```text
PS M_AXI_HPM -> AXI-Lite -> gemm16 control registers
gemm16 m_axi gmem_a/b/c -> SmartConnect -> PS HP/HPC -> DDR
gemm16 interrupt -> PS GIC
PS clock -> clock/reset blocks -> control/data/compute domains
```

需要產生：

- `.bit`：載入 FPGA PL。
- `.hwh`：PYNQ 解析 IP 與 register map。
- `.xsa`：未來 PetaLinux 或 Vitis software 使用。
- address、clock/reset、CDC、DRC、timing、resource reports。

驗證順序：先 `validate_bd_design`，再 synthesis，接著 implementation/timing/DRC，最後才產 bitstream。OOC WNS 不能代替 full BD timing，因為加入 PS、SmartConnect、clock converter 與 routing 後結果會改變。

### Step 4：先用現有 PYNQ image 做 custom IP board smoke

目的：最短路徑驗證 HLS IP 的真實 DDR/MMIO 行為。這一步通常不需要 VART，也不必先建立 PetaLinux image。

板端測試程式應做：

```text
Overlay(bit/hwh)
-> allocate A/B/C physically contiguous buffers
-> pack signed INT8 A/B
-> flush A/B cache
-> write physical addresses to AXI-Lite registers
-> start and wait done/interrupt with timeout
-> invalidate C cache
-> unpack signed INT32 output
-> compare against NumPy matmul
```

必測案例：zero、identity、max/min、random、連續多次 job、active reset、forced timeout。記錄 register values、physical addresses、latency p50/p95、output mismatch、temperature 與 memory growth。

### Step 5：再決定是否需要 PetaLinux

只有下列需求出現時，才進 PetaLinux：

- 需要自動從 SD boot 到固定 Phase 2 hardware/software image。
- 需要正式 device tree、kernel/UIO/driver、interrupt handling 或 daemon。
- 要把 DPU/VART 與 custom IP 放進同一個 matching runtime image。
- 要做可重現的 production-like deployment manifest。

屆時在 WSL Linux filesystem 建 project，不要放在 `/mnt/c`：

```bash
source /home/uxin0/Xilinx/petalinux/2023.1/settings.sh
mkdir -p "$HOME/work/pynq_zu_phase2"
cd "$HOME/work/pynq_zu_phase2"
petalinux-create -t project --template zynqMP --name pynq_zu_phase2
cd pynq_zu_phase2
petalinux-config --get-hw-description=/mnt/c/path/to/phase2_xsa_directory
```

成功條件：由同一 XSA 建出 boot artifacts，device tree/driver/CMA 與 hardware address/interrupt 一致，並用第二張 SD 卡測試，不覆蓋現有 Phase 1 image。

### Step 6：擴充到 Transformer engine

GEMM tile 上板通過後，才按小步驟增加能力：

1. 多 tile GEMM 與 weight reuse。
2. on-chip activation/weight buffering 與 ping-pong。
3. quantization/requantization contract。
4. LayerNorm。
5. GELU。
6. Softmax/attention。
7. multi-layer sequencing 與 residual path。
8. 完整 ViTPose-S/候選模型 accuracy comparison。

每一步都重新跑 C reference、C/RTL、AXI stall/reset、synthesis、full Vivado timing/resource、board correctness 與 performance。不能用 GEMM tile PASS 外推完整 Transformer 會 PASS。

### Step 7：最後才整合完整 Edge AI pipeline

預期的混合系統方向是：

```text
HDMI/TPG
-> VPSS 640x640 RGB888
-> VDMA -> DDR
-> YOLO detector（未來可用 DPU）
-> person bbox / crop / affine
-> custom WholeBody accelerator
-> ARM decode / coordinate restore
-> person + bat + ball + 133 keypoints JSON
```

這裡 YOLO 的 DPU 路線與 WholeBody custom IP 路線是兩個獨立 gate。DPU 仍需要 exact `arch.json`、compiled `.xmodel`、VART/XIR/PetaLinux；custom IP 則需要自己的 register/buffer/driver contract。最後才做 DDR bandwidth、QoS、CMA、cache ownership 與兩個 accelerator 競爭 memory 的整體 profiling。

## 8. 現在不要做的事情

- 不要先建立 Vitis embedded platform；目前沒有 `.xpfm/xclbin` 主線需求。
- 不要先建立 PetaLinux project；目前還沒有 final Phase 2 XSA。
- 不要拿 ZCU102/ZCU104 的 `arch.json` 編譯 PYNQ-ZU model。
- 不要把 raw ONNX 直接傳給 `vai_c_xir`；先前已產生 zero-op invalid xmodel。
- 不要把 current Phase 1 bitstream 當 DPU bitstream。
- 不要把 GEMM OOC timing met 當成 full-system timing pass；0.2 ns margin gate目前仍失敗。
- 不要一次加入完整 Transformer；先完成單 tile 的 reset/timing/system/board gate。

## 9. 每次工作時要開哪些東西

| 工作 | Windows Vitis/Vivado env | Docker | PetaLinux WSL | Board |
| --- | --- | --- | --- | --- |
| Host Python baseline | 不需要 | 不需要 | 不需要 | 不需要 |
| Vitis AI PTQ/Inspector | 不需要 | 需要 | 不需要 | 不需要 |
| GEMM HLS C/RTL | 需要 | 不需要 | 不需要 | 不需要 |
| Vivado BD/bitstream | 需要 | 不需要 | 不需要 | 不需要 |
| PYNQ custom-IP smoke | Host 只需傳 artifacts | 不需要 | 不需要 | 需要 |
| PetaLinux image | 產生 XSA 時需要 | 視 runtime recipe | 需要 | 最後需要 |
| DPU VART inference | Vivado 先產 DPU hardware | Vitis AI compile 需要 | PetaLinux 需要 | 需要 |

不是所有環境都要同時 source。每個 terminal 只載入它負責的工具，artifacts 透過檔案交接。

## 10. 下一個明確成功標準

現在下一個 milestone 不是「PetaLinux 能開」或「Vitis 能找到 platform」，而是：

```text
GEMM16 tile
  = bit-exact C/RTL
  + AXI backpressure
  + idle/active reset
  + accepted 300 MHz margin or documented lower clock
  + bounded resources
  + independent Vivado system integration
  + PYNQ board NumPy parity
```

這個 milestone 通過後，才決定下一個 Transformer primitive。整個 WholeBody Pose deployment 只有在板端輸出正確 133 keypoints、accuracy、latency、throughput 與 long-run stability 都有證據後才算完成。

## 11. 主要證據索引

- 工具與 artifact 契約：[`TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md`](TOOLCHAIN_RELATION_AND_DEVELOPMENT_FLOW.md)
- 原本 DPU runbook：[`DPU_PHASE2_RUNBOOK.md`](DPU_PHASE2_RUNBOOK.md)
- Host/board readiness：[`BOARD_DPU_READINESS_REPORT_2026-07-13.md`](BOARD_DPU_READINESS_REPORT_2026-07-13.md)
- 最新 WholeBody 判定：[`../vitpose_deployment/FAILURE_REPORT_2026-07-16.md`](../vitpose_deployment/FAILURE_REPORT_2026-07-16.md)
- DPU repository 修正：[`../vitpose_deployment/reports/dpu_repository_probe.md`](../vitpose_deployment/reports/dpu_repository_probe.md)
- Large/RTMW mapping evidence：[`../vitpose_deployment/reports/phase2_sync_addendum_2026-07-15.md`](../vitpose_deployment/reports/phase2_sync_addendum_2026-07-15.md)
- Phase 1 系統：`../../hardware_imple/phase1_ip_first/docs/ip_first_architecture.md`
- GEMM HLS source：`../../hardware_imple/phase2_vitpose_accel/hls/gemm16_int8/src/gemm16_int8.cpp`
- GEMM HLS report：`../../hardware_imple/phase2_vitpose_accel/hls/gemm16_int8/gemm16_int8_prj/solution_300mhz/syn/report/gemm16_int8_csynth.rpt`
- GEMM OOC timing/resource：`../../hardware_imple/phase2_vitpose_accel/vivado/gemm16_ooc/runs/300mhz/`
