# PYNQ-ZU Overlay 使用與板端驗證 Runbook

本文件教你如何在 PYNQ-ZU board 上使用 Phase 1 overlay，並產生可回傳給 Codex 檢查的驗證證據。這份文件是板端流程；Windows 本機端的 Vivado/IP/bitstream 驗證已由 `reports/phase1_final_implementation_report.md` 與 `reports/phase1_full_verification_results.txt` 記錄。

## 1. 你要複製到板子的檔案

Windows 端已經產生 deploy folder：

```text
C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first\export\pynq_overlay
```

裡面應該有：

```text
phase1_ip_bd.bit
phase1_ip_bd.hwh
phase1_overlay_smoke.py
phase1_overlay_bringup.py
phase1_board_overlay_verify.py
```

把整個資料夾內容放到 PYNQ-ZU：

```text
/home/xilinx/phase1_overlay/
```

## 2. Overlay 是什麼

PYNQ overlay 是 `.bit` 加 `.hwh` 的組合：

- `.bit`：載入 FPGA PL 的 bitstream。
- `.hwh`：讓 PYNQ Python 知道有哪些 IP、base address、address range。

最小載入方式：

```python
from pynq import Overlay

ol = Overlay("/home/xilinx/phase1_overlay/phase1_ip_bd.bit")
ol.download()
print(ol.ip_dict.keys())
```

若 `.bit` 與 `.hwh` 同名並放在同一資料夾，PYNQ 會自動讀 `.hwh`。

## 3. 第一階段：smoke test

### 方法 0：Host preflight

先確認 Host 可以用 SSH 連到 PYNQ-ZU，且板上有 Python/PYNQ：

```powershell
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_preflight.ps1 -BoardIp 192.168.50.80 -User xilinx
```

成功時會看到：

```text
PHASE1_BOARD_PREFLIGHT_PASS
```

注意：這個 preflight 使用 SSH `BatchMode=yes`，目的是避免腳本卡住等密碼。如果你的板子還沒設定 SSH key，這一步可能會失敗；此時可以先用手動 SSH 登入確認帳號密碼，或先設定 SSH key，再回來跑一鍵腳本。

### 方法 A：從 Windows Host 一鍵上傳並執行

在 Windows 端執行：

```powershell
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_smoke.ps1 -BoardIp 192.168.50.80 -User xilinx
```

成功後 Host 端會拿到：

```text
reports\phase1_board_smoke_results.json
```

### 方法 B：手動在 PYNQ board 上執行

在 PYNQ board 上執行：

```bash
cd /home/xilinx/phase1_overlay
python3 phase1_board_overlay_verify.py --mode smoke
```

成功時應看到：

```text
PHASE1_BOARD_RESULT SMOKE_PASS
```

這個階段會驗證：

- overlay 可載入。
- `.hwh` 可解析。
- `axi_vdma_0`、`v_tpg_0`、`v_proc_ss_0` 可在 `ip_dict` 找到。
- 三個 `(640, 640, 3)` `uint8` buffers 可配置。
- 結果寫入 `/home/xilinx/phase1_overlay/phase1_board_verify_results.json`。

## 4. 第二階段：VPSS runtime setup gate

Phase 1 的最終目標是：

```text
TPG -> VPSS -> VDMA -> DDR -> Python 讀回 640x640x3 uint8 buffers
```

TPG 和 VDMA register map 已在板端 verifier 中實作；但 VPSS 是 subsystem IP，官方 software flow 主要透過 `XVprocSs_*` driver 設定 input/output stream。PYNQ Python 若沒有現成 VPSS driver，不能安全地亂 poke VPSS 內部 offset。

因此 verify 模式預設會停在 VPSS gate：

```bash
python3 phase1_board_overlay_verify.py --mode verify
```

若尚未由其他 driver/notebook 設定 VPSS，預期會看到：

```text
PHASE1_BOARD_RESULT VPSS_CONFIG_REQUIRED
```

這不是 overlay 載入失敗，而是表示還缺 VPSS runtime configuration。

## 5. 若你已經設定 VPSS

如果你已經用其他 notebook、PYNQ driver、或 Vitis/VART/helper 設定 VPSS output 為 `640x640 RGB888`，再執行：

Windows Host 一鍵方式：

```powershell
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
powershell -ExecutionPolicy Bypass -File scripts\run_board_overlay_verify.ps1 -BoardIp 192.168.50.80 -User xilinx -VpssAlreadyConfigured
```

板端手動方式：

```bash
python3 phase1_board_overlay_verify.py --mode verify --vpss-already-configured
```

這會做：

- 設定 TPG：input `1920x1080`、RGB、temporal ramp pattern。
- 設定 VDMA S2MM：
  - `VSIZE = 640`
  - `HSIZE = 1920`
  - `STRIDE = 1920`
  - `SA1/SA2/SA3 = 三個 buffer physical address`
- 等待 frame 寫入。
- invalidate 三個 buffers。
- 檢查 shape、dtype、nonzero count、sample pixels、hash。

成功時應看到：

```text
PHASE1_BOARD_RESULT VERIFY_PASS
```

## 6. 要回傳給 Codex 的證據

請把這個檔案內容貼回來或交給 Codex 讀：

```text
/home/xilinx/phase1_overlay/phase1_board_verify_results.json
```

如果用 Host 腳本，它會自動下載到：

```text
reports\phase1_board_smoke_results.json
reports\phase1_board_verify_results.json
```

下載後可以在 Windows 端用 analyzer 做嚴格檢查：

```bat
scripts\run_analyze_board_results.bat smoke reports\phase1_board_smoke_results.json
scripts\run_analyze_board_results.bat verify reports\phase1_board_verify_results.json
```

成功時會看到：

```text
PHASE1_BOARD_ANALYZE_PASS
```

如果你只跑 smoke test，至少要看到：

```json
"status": "SMOKE_PASS"
```

如果你跑完整 verify，目標是：

```json
"status": "VERIFY_PASS"
```

並確認每個 frame 類似：

```json
"shape": [640, 640, 3],
"dtype": "uint8",
"nonzero": 大於 0
```

## 7. 常見失敗與判讀

| 狀態 | 意義 | 下一步 |
| --- | --- | --- |
| `EXCEPTION` | Python exception，例如檔案不存在、PYNQ import 失敗、IP 找不到 | 看 JSON 的 `errors` |
| preflight TCP 22 失敗 | Host 連不到板子的 SSH port | 檢查板子電源、IP、Wi-Fi/Ethernet、防火牆 |
| preflight SSH BatchMode 失敗 | SSH key 尚未設定或帳號不可用 | 先手動 SSH 登入或設定 SSH key |
| `SMOKE_PASS` | overlay 與 buffers 基本可用 | 進入 VPSS setup |
| `VPSS_CONFIG_REQUIRED` | 尚未證明 VPSS output 640x640 RGB888 | 需要 VPSS driver/notebook/helper |
| `VERIFY_FAIL` | VDMA 或 frame content 不符合 | 看 VDMA status bits、frame stats、cache/stride |
| `VERIFY_PASS` | 板端三個 640x640x3 buffers 已讀回且有內容 | Phase 1 board gate 通過 |
| `PHASE1_BOARD_ANALYZE_FAIL` | Host 端 JSON 分析未過 | 看 analyzer 的 `FAIL` 行 |

## 8. 完整通過標準

Phase 1 board-side pass criteria：

```text
Overlay load pass
IP dictionary contains TPG/VPSS/VDMA
TPG programmed to RGB test pattern source
VPSS output configured to 640x640 RGB888
VDMA S2MM no error bits
Three frames have shape [640, 640, 3]
Three frames have dtype uint8
Three frames have nonzero pixel content
JSON result status == VERIFY_PASS
```

## 9. 不連板子的離線測試

你目前如果只是要先測試流程，而不是實際連到 PYNQ-ZU，可以在 Windows Host 端跑離線測試：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_offline_board_overlay_tests.bat
```

這個測試不會連接 board、不會載入 `.bit`、也不會設定真實 TPG / VPSS / VDMA。它做的是：

1. 產生一份假的 `SMOKE_PASS` JSON。
2. 產生一份假的 `VERIFY_PASS` JSON，內容包含三個 `640x640x3 uint8` frame、VDMA `VSIZE/HSIZE/STRIDE`、不同 frame hash。
3. 產生一份故意錯的 frame shape JSON，確認 analyzer 會失敗。
4. 產生一份 frame hash 沒變化的 JSON，確認 analyzer 會把「frame update 未被證明」抓出來。

成功時會看到：

```text
PHASE1_OFFLINE_BOARD_TEST_PASS
```

離線測試輸出會寫到：

```text
reports\offline_board_tests\offline_board_overlay_test_results.txt
reports\offline_board_tests\mock_smoke_pass.json
reports\offline_board_tests\mock_verify_pass.json
reports\offline_board_tests\mock_verify_bad_shape.json
reports\offline_board_tests\mock_verify_no_update.json
```

請注意：離線測試只能證明「Host 端 analyzer 與 JSON pass/fail criteria 可以工作」。它不能證明 PYNQ-ZU 已實際載入 overlay，也不能證明 VDMA 已真的寫 DDR。真正硬體 gate 還是要依第 3 到第 6 節在板上跑。

## 10. 用最白話方式理解這三件事

你要做的三件事可以拆成這樣：

| 事情 | 白話意思 | 目前工具 |
| --- | --- | --- |
| 載入 overlay | 把 Vivado 產生的 FPGA 設計放進 PYNQ-ZU 的 PL | `Overlay("phase1_ip_bd.bit").download()` |
| 設定 TPG / VPSS / VDMA | 讓 TPG 產生測試畫面，VPSS 轉成 640x640，VDMA 寫進 DDR | `phase1_board_overlay_verify.py --mode verify --vpss-already-configured` |
| Python 讀回三個 buffers | 在 PS 端用 NumPy 看 DDR 裡的三張影像是不是 `640x640x3 uint8` 且有更新 | `phase1_board_verify_results.json` + `scripts\run_analyze_board_results.bat` |

最小學習順序建議：

1. 先跑 `scripts\run_offline_board_overlay_tests.bat`，理解 JSON 長什麼樣、pass/fail 怎麼判斷。
2. 再讀 `export\pynq_overlay\phase1_board_overlay_verify.py`，看 PYNQ Python 如何 `Overlay`、`allocate`、設定 VDMA registers。
3. 真正有板子時，先跑 smoke test，只確認 overlay 可載入與三個 buffers 可配置。
4. VPSS output 已能確定是 `640x640 RGB888` 後，再跑完整 verify。
