# Vivado IP 學習與操作 Runbook

本文件用來學習 IP-first flow。目標不是先寫 RTL，而是先理解 Vivado IP Integrator 如何把 TPG、VPSS、VDMA、PS、AXI-Lite、DDR path 接成可 validate、可產生 bitstream 的前處理系統。

## 1. 重新產生 block design

在 Windows PowerShell 或 cmd 執行：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_create_phase1_ip_bd.bat
```

成功時 log 會看到：

```text
PHASE1_IP_BD_VALIDATE_PASS
```

Vivado project 會建立在：

```text
vivado\phase1_ip_bd
```

## 2. 開啟 Vivado GUI 檢查 IP

```bat
"C:\Xilinx\2025.1\Vivado\bin\vivado.bat" vivado\phase1_ip_bd\phase1_ip_bd.xpr
```

進入 GUI 後打開：

```text
IP Integrator -> phase1_ip_bd.bd
```

建議依序檢查：

1. `v_tpg_0`：TPG 影像來源，先當作沒有 HDMI source 時的模擬輸入。
2. `axis_register_slice` / `axis_data_fifo`：AXI4-Stream backpressure 與 timing isolation。
3. `v_proc_ss_0`：scaler / preprocessing block，未來負責 1920x1080 到 640x640。
4. `axi_vdma_0`：S2MM stream-to-DDR writer，負責把 VPSS output 寫到 PS DDR。
5. `zynq_ultra_ps_e_0`：PS、DDR、AXI-Lite control master、HPC DDR slave port。
6. `smartconnect_ctrl`：PS 到各 IP register 的 AXI-Lite control path。
7. `smartconnect_mem`：VDMA/VPSS 到 PS DDR 的 memory path。

## 3. 產生 bitstream

因為正式專案路徑 `C:\Users\uxin0\hardware profiling` 含有空白，部分 Vitis HLS 相關 IP 在 synthesis / implementation 時會拒絕含空白路徑。請使用 no-space build script：

```bat
cd "C:\Users\uxin0\hardware profiling\hardware_imple\phase1_ip_first"
scripts\run_build_phase1_bitstream_nospace.bat
```

這個 script 會在下列路徑建置：

```text
C:\tmp\phase1_ip_build
```

成功後會把結果複製回：

```text
export\phase1_ip_bd.bit
export\phase1_ip_bd.hwh
export\phase1_ip_bd.xsa
```

log 中應看到：

```text
Bitgen Completed Successfully.
write_bitstream completed successfully
PHASE1_BITSTREAM_EXPORT_DONE
```

## 4. IP-first 與 Verilog MVP 的關係

Verilog MVP 已經證明幾個 protocol 原則：

- AXI4-Stream frame marker 要對齊。
- backpressure 時資料必須保持 stable。
- buffer ownership 要明確。
- 下游慢時不能 overwrite 尚未 consume 的 buffer。

IP-first 設計把這些功能盡量交給 Vivado IP。Verilog MVP 現在只作為 protocol reference，不是主線 implementation。

## 5. 下一步學習重點

完成 bitstream 後，下一步不是再改 RTL，而是在 PYNQ Python 中做 register-level bring-up：

1. 載入 `.bit` / `.hwh`。
2. 確認 `ol.ip_dict` 解析出的 TPG、VPSS、VDMA 名稱。
3. 配置 `640x640x3 uint8` frame buffer。
4. 設定 VDMA S2MM address、HSIZE、VSIZE、stride。
5. 設定 VPSS output 為 640x640 RGB888。
6. 啟動 TPG pattern。
7. 讀回 DDR buffer，確認 shape 與像素內容。
