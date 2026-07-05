# Phase 1 IP-first 實作與驗證總報告

## 目的

本報告記錄 Phase 1 的 Vivado IP-first 前處理 MVP 如何從 `TPG -> VPSS -> VDMA -> PS DDR -> PYNQ Python overlay` 建立到本機可驗證狀態。此階段目標是先完成 Vivado IP Block Design、bitstream、PYNQ overlay artifacts 與 640x640 RGB888 frame buffer contract；真 HDMI、真 DPU、板端 DDR frame 內容驗證留到下一階段。

## 最終資料流

```text
Video Test Pattern Generator
-> AXI4-Stream Register Slice
-> AXI4-Stream Data FIFO
-> Video Processing Subsystem
-> AXI4-Stream Data FIFO
-> AXI VDMA S2MM
-> Zynq UltraScale+ PS DDR
-> PYNQ Python 讀取 640x640x3 uint8 buffers
```

## Control path

```text
Zynq UltraScale+ PS M_AXI_HPM0_FPD
-> SmartConnect
-> TPG s_axi_CTRL
-> VPSS s_axi_ctrl
-> VDMA S_AXI_LITE
```

這條 path 是 PYNQ Python 或未來 Vitis application 用來設定 IP registers 的 AXI-Lite control plane。

## DDR path

```text
VDMA M_AXI_S2MM
-> SmartConnect
-> Zynq UltraScale+ PS S_AXI_HPC0_FPD
-> DDR
```

VPSS 也有 `m_axi_mm` 接到同一條 memory SmartConnect；目前 Phase 1 的外部 frame output 由 VDMA S2MM 寫入 PS DDR。

## 使用的 IP

| 角色 | IP | VLNV |
| --- | --- | --- |
| 影像來源 | Video Test Pattern Generator | `xilinx.com:ip:v_tpg:8.2` |
| stream timing isolation | AXI4-Stream Register Slice | `xilinx.com:ip:axis_register_slice:1.1` |
| short buffering | AXI4-Stream Data FIFO | `xilinx.com:ip:axis_data_fifo:2.0` |
| resize / preprocessing | Video Processing Subsystem | `xilinx.com:ip:v_proc_ss:2.3` |
| stream-to-DDR | AXI VDMA | `xilinx.com:ip:axi_vdma:6.3` |
| PS / DDR / AXI-Lite | Zynq UltraScale+ MPSoC PS | `xilinx.com:ip:zynq_ultra_ps_e:3.5` |
| reset | Processor System Reset | `xilinx.com:ip:proc_sys_reset:5.0` |
| interconnect | SmartConnect | `xilinx.com:ip:smartconnect:1.0` |

## 重要設計決策

1. 採用 IP-first，不再把自寫 Verilog RTL 當作主線硬體實作。
2. TPG 作為 simulation-first / no-HDMI source，讓後段 VPSS/VDMA/DDR path 可以先驗證。
3. AXI4-Stream video 採 RGB888 contract：3 components、8-bit/component、1 sample/clock。
4. VDMA 只啟用 S2MM，因為 Phase 1 只需要把 VPSS output 寫入 DDR。
5. VDMA frame stores 保持 3，因此 PYNQ bring-up 需要配置三個 frame buffers，並設定 `S2MM_SA1/SA2/SA3`。
6. bitstream build 使用 no-space build root `C:\tmp\phase1_ip_build`，避開 Vitis HLS 對含空白路徑的限制。

## 640x640 RGB888 contract

Vivado BD 固定保證 stream width 與 RGB888 方向一致：

```text
TDATA_NUM_BYTES = 3
NUM_VIDEO_COMPONENTS = 3
MAX_DATA_WIDTH = 8
SAMPLES_PER_CLOCK = 1
```

PYNQ runtime 必須設定：

```text
VPSS output = 640x640 RGB888
VDMA S2MM VSIZE = 640
VDMA S2MM HSIZE = 640*3 = 1920 bytes
VDMA S2MM STRIDE = 1920 bytes，或板端需要時改成對齊後 stride
VDMA S2MM SA1/SA2/SA3 = 三個 frame buffer physical address
```

PYNQ buffer contract：

```python
frames = [allocate(shape=(640, 640, 3), dtype=np.uint8) for _ in range(3)]
```

## 產出 artifacts

| 檔案 | 用途 |
| --- | --- |
| `export/phase1_ip_bd.bit` | PYNQ overlay 載入 PL bitstream |
| `export/phase1_ip_bd.hwh` | PYNQ 解析 IP、base address、hierarchy |
| `export/phase1_ip_bd.xsa` | Vitis platform / application flow |
| `export/pynq_overlay/phase1_ip_bd.bit` | 板端 deploy copy |
| `export/pynq_overlay/phase1_ip_bd.hwh` | 板端 deploy copy |
| `export/pynq_overlay/phase1_overlay_smoke.py` | 安全 smoke test，不 program IP |
| `export/pynq_overlay/phase1_overlay_bringup.py` | 進階 bring-up，可 program VDMA S2MM |
| `export/pynq_overlay/phase1_board_overlay_verify.py` | 板端 overlay verifier，產生 JSON 證據 |

## 主要腳本

| 腳本 | 功能 |
| --- | --- |
| `scripts/create_phase1_ip_bd.tcl` | 建立 IP BD、接 data/control/memory path、跑 `validate_bd_design` |
| `scripts/run_create_phase1_ip_bd.bat` | 呼叫 Vivado batch 產生 BD |
| `scripts/apply_phase1_bd_layout.tcl` | 開啟既有 BD，執行 `regenerate_bd_layout`，保存較清楚的 Block Design 版面 |
| `scripts/run_apply_phase1_bd_layout.bat` | 呼叫 Vivado batch 重新整理 BD layout |
| `scripts/build_phase1_bitstream_nospace.tcl` | 在 `C:\tmp\phase1_ip_build` 建置 bitstream 並 export artifacts |
| `scripts/run_build_phase1_bitstream_nospace.bat` | 呼叫 no-space bitstream build |
| `scripts/package_pynq_overlay.bat` | 產生 `export/pynq_overlay` deploy package |
| `scripts/verify_phase1_contract.py` | 檢查 artifacts、RGB888 token、HWH address map、VDMA S2MM offsets |
| `scripts/run_verify_phase1_contract.bat` | 執行 contract verifier |
| `scripts/full_verify_phase1.py` | 執行完整本機驗證 |
| `scripts/run_full_phase1_verification.bat` | 完整驗證入口 |
| `scripts/run_board_overlay_preflight.ps1` | Host 端檢查 SSH/TCP/Python/PYNQ/遠端目錄條件 |
| `scripts/run_board_overlay_smoke.ps1` | Host 端上傳 overlay、執行板端 smoke verifier、抓回 JSON |
| `scripts/run_board_overlay_verify.ps1` | Host 端上傳 overlay、執行板端 verify、抓回 JSON |
| `scripts/analyze_board_overlay_results.py` | Host 端分析板端 JSON，檢查 smoke/verify pass criteria |
| `scripts/run_analyze_board_results.bat` | 執行 JSON analyzer |
| `scripts/offline_board_overlay_test.py` | 不連 PYNQ-ZU 的離線 overlay JSON/analyzer regression test |
| `scripts/run_offline_board_overlay_tests.bat` | 執行離線 overlay 測試 |

## HWH address map

目前 `.hwh` 解析出的 AXI-Lite base address：

| IP | Base address |
| --- | --- |
| `axi_vdma_0` | `0xA0000000` |
| `v_tpg_0` | `0xA0010000` |
| `v_proc_ss_0` | `0xA0100000` |

VDMA S2MM offsets：

| Register | Offset |
| --- | --- |
| `S2MM_VDMACR` | `0x30` |
| `S2MM_VDMASR` | `0x34` |
| `S2MM_VSIZE` | `0xA0` |
| `S2MM_HSIZE` | `0xA4` |
| `S2MM_FRMDLY_STRIDE` | `0xA8` |
| `S2MM_SA1` | `0xAC` |
| `S2MM_SA2` | `0xB0` |
| `S2MM_SA3` | `0xB4` |

## 已執行驗證

### Vivado validate / bitstream

`reports/build_phase1_bitstream_nospace.log` 中有以下 marker：

```text
PHASE1_IP_BD_VALIDATE_PASS
Bitgen Completed Successfully.
write_bitstream completed successfully
PHASE1_BITSTREAM_EXPORT_DONE
```

同一份 log 沒有 `ERROR:` 或 `CRITICAL WARNING:` marker。

### Contract verifier

執行：

```bat
scripts\run_verify_phase1_contract.bat
```

預期結果：

```text
PHASE1_CONTRACT_PASS
```

此 verifier 檢查：

- `.bit/.hwh/.xsa` 存在且大小合理。
- `export/pynq_overlay` deploy package 完整。
- BD Tcl 保留 RGB888 stream 設定。
- BD Tcl 保留 PS AXI-Lite control path 與 PS HPC DDR path。
- `.hwh` 中 base address 符合預期。
- VDMA S2MM offsets 符合 PYNQ bring-up script。
- VDMA frame stores 為 3。

### Full verification

執行：

```bat
scripts\run_full_phase1_verification.bat
```

預期結果：

```text
PHASE1_FULL_VERIFICATION_PASS
```

此 verifier 會重跑 package、重跑 contract verifier，並額外檢查：

- Python scripts 可被 `ast.parse`。
- 所有 docs/reports Markdown 都包含中文主體。
- Vivado log marker 存在且沒有 error marker。
- deploy package 中 `.bit/.hwh/.py` 與 source/export 檔案 hash 一致。
- HWH address map 仍符合預期。
- `phase1_board_overlay_verify.py` 會被納入 deploy package 並通過 Python AST 檢查。
- 離線 overlay JSON/analyzer 測試會被執行，並要求 `PHASE1_OFFLINE_BOARD_TEST_PASS`。
- Block Design IP guide 會被檢查，必須包含 `TPG`、`VPSS`、`VDMA`、`AXI4-Stream`、`AXI4-Lite` 與 layout 操作說明。
- Runtime / VPSS / VDMA / YOLO guide 會被檢查，必須包含 `runtime`、`VPSS`、`VDMA`、`DDR`、`allocate`、`physical_address`、`invalidate` 與 `YOLO`。

完整輸出會寫入：

```text
reports/phase1_full_verification_results.txt
```

### Offline board overlay tests

依照目前需求，若暫時不連接 PYNQ-ZU board，可以先執行：

```bat
scripts\run_offline_board_overlay_tests.bat
```

這個測試會建立 mock board result JSON，然後用 `scripts/analyze_board_overlay_results.py` 檢查四個 scenario：

| Scenario | 預期 | 驗證目的 |
| --- | --- | --- |
| `mock_smoke_pass.json` | analyzer pass | overlay load / IP dictionary / 三個 buffer allocation 的 smoke criteria 可被接受 |
| `mock_verify_pass.json` | analyzer pass | `640x640x3 uint8`、VDMA size/stride、nonzero content、frame hash diversity 可被接受 |
| `mock_verify_bad_shape.json` | analyzer fail | frame shape 不是 `[640, 640, 3]` 時必須被抓到 |
| `mock_verify_no_update.json` | analyzer fail | 三個 frame hash 都相同時，不能宣稱 frame update 已被證明 |

成功 marker：

```text
PHASE1_OFFLINE_BOARD_TEST_PASS
```

輸出位置：

```text
reports/offline_board_tests/offline_board_overlay_test_results.txt
```

這層驗證的意義是：在沒有實際 board 的情況下，先確認 Host 端 pass/fail criteria、JSON schema 與 analyzer 不會誤放明顯壞掉的結果。它不是硬體驗證，不能取代真實 overlay load、TPG/VPSS/VDMA programming、VDMA 寫 DDR、cache invalidate 或 frame content readback。

### Block Design layout / readability

為了讓 Vivado Block Design 比較容易閱讀，新增：

```bat
scripts\run_apply_phase1_bd_layout.bat
```

這個腳本會開啟：

```text
vivado/phase1_ip_bd/phase1_ip_bd.xpr
```

並對 `phase1_ip_bd.bd` 執行 Vivado `regenerate_bd_layout`，然後重新 `validate_bd_design` 與 `save_bd_design`。它的目的只是整理視覺版面，不改變 IP 功能、AXI address、stream width 或 VDMA 設定。

Block Design 的詳細閱讀方式與每個 IP 的用途整理在：

```text
docs/block_design_ip_guide.md
```

### Runtime / VPSS / VDMA / YOLO learning guide

為了釐清 `runtime`、VPSS、VDMA、DDR buffer 與 YOLO handoff 的關係，新增：

```text
docs/runtime_vpss_vdma_yolo_guide.md
```

這份文件明確區分：

```text
VPSS = 處理影像與 resize，不負責把資料存到 DDR。
VDMA = 把 VPSS output AXI4-Stream Video 寫進 DDR。
DDR = Zynq PS 端記憶體，由 PYNQ allocate() 配置可被 DMA 使用的 buffer。
YOLO = 第一階段先使用 Python 讀到的 640x640x3 uint8 buffer；DPU/VART zero-copy handoff 留到下一階段。
```

同時補上 runtime 的意思：

```text
runtime = bitstream 已載入後，由 PYNQ Python 或 Vitis 程式設定 IP registers、配置 buffers、啟動 DMA、讀回結果的階段。
```

## 尚未完成的板端 gate

本機無法證明以下事項：

1. PYNQ-ZU 實際能載入 `phase1_ip_bd.bit`。
2. PYNQ Python 能成功解析 `.hwh` 並看到 TPG/VPSS/VDMA。
3. TPG/VPSS runtime register programming 已正確啟動 640x640 RGB888 output。
4. VDMA 實際把 frame 寫入 DDR。
5. `frames[0..2]` 讀回內容確實是更新中的 `640x640x3 uint8` 影像。
6. cache invalidate / flush、stride、color order 沒有問題。

因此完整硬體 goal 的最後 pass criteria 必須在 PYNQ-ZU 上補：

```text
Overlay load pass
IP dictionary contains TPG/VPSS/VDMA
VDMA status no error bits
frames[i].shape == (640, 640, 3)
frames[i].dtype == uint8
sample pixels change according to TPG pattern
```

板端驗證入口已補在：

```text
export/pynq_overlay/phase1_board_overlay_verify.py
docs/pynq_board_overlay_verification.md
```

若暫時不連板，只要先跑：

```bat
scripts\run_offline_board_overlay_tests.bat
scripts\run_full_phase1_verification.bat
```

這代表本機 artifact、PYNQ deploy package、HWH contract、中文文件規則、Python AST、Vivado log marker、以及 Host analyzer regression tests 都通過。

第一步先在 PYNQ-ZU 上跑：

```powershell
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_preflight.ps1 -BoardIp 192.168.50.80 -User xilinx
```

preflight 通過後，板端手動方式：

```bash
cd /home/xilinx/phase1_overlay
python3 phase1_board_overlay_verify.py --mode smoke
```

也可以從 Windows Host 一鍵執行：

```powershell
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_smoke.ps1 -BoardIp 192.168.50.80 -User xilinx
```

完整驗證在 VPSS 已設定成 `640x640 RGB888` 後執行：

```bash
python3 phase1_board_overlay_verify.py --mode verify --vpss-already-configured
```

Host 一鍵方式：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_verify.ps1 -BoardIp 192.168.50.80 -User xilinx -VpssAlreadyConfigured
```

板端會輸出：

```text
/home/xilinx/phase1_overlay/phase1_board_verify_results.json
```

若 JSON 中 `status == "VERIFY_PASS"`，才代表 PYNQ-ZU board-side gate 真正通過。

拿到 JSON 後，Host 端可用：

```bat
scripts\run_analyze_board_results.bat smoke reports\phase1_board_smoke_results.json
scripts\run_analyze_board_results.bat verify reports\phase1_board_verify_results.json
```

若 analyzer 輸出 `PHASE1_BOARD_ANALYZE_PASS`，才代表該 JSON 符合目前定義的 pass criteria。

## 結論

本機 Vivado/IP/PYNQ overlay 準備工作已完成並可重跑驗證。Phase 1 的剩餘風險集中在板端 runtime：TPG/VPSS register programming、VDMA 實際 streaming、DDR/cache coherency 與 RGB color order。下一步應直接在 PYNQ-ZU 上使用 `export/pynq_overlay` 進行板端 bring-up。
