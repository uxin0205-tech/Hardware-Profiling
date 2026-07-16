# PYNQ-ZU DPU Phase 2 Runbook

## 1. 目的

Phase 2 的目標是建立一套可以在 PYNQ-ZU 上執行 Vitis AI INT8 `.xmodel` 的完整 stack：

```text
Vivado DPU design
-> exact arch.json
-> PetaLinux image + VART/XIR/runtime/device tree
-> second SD card
-> board-side xdputil/VART smoke
-> target model .xmodel
-> end-to-end timing
```

這不是在目前 Windows `.venv` 內再 `pip install` 幾個套件。它包含 FPGA bitstream、Linux image、driver/runtime、model compiler target，四者必須對齊。

## 2. 版本鎖定

本專案採用：

| Component | Required |
| --- | --- |
| Target | PYNQ-ZU / `xczu5eg-sfvc784-1-e` |
| Vivado | 2023.1 |
| Vitis | 2023.1 |
| PetaLinux | 2023.1 |
| Vitis AI | 3.5, branch/tag `v3.5` |
| DPU family | DPUCZDX8G, Vitis AI 3.5 matrix lists IP 4.1 |
| Target architecture | Zynq UltraScale+ MPSoC |

Vitis AI 3.5 的官方相容性表將 Zynq UltraScale+ 的 toolchain 對應到 `Vivado/Vitis/PetaLinux 2023.1`；PetaLinux 2023.1 官方文件也明確要求 hardware design 由 Vivado 2023.1 匯出。參考：

- [Vitis AI 3.5 version compatibility](https://xilinx.github.io/Vitis-AI/3.5/html/docs/reference/version_compatibility.html)
- [PetaLinux 2023.1 installation requirements](https://docs.amd.com/r/2023.1-English/ug1144-petalinux-tools-reference-guide/Installation-Requirements)
- [PetaLinux 2023.1 installing the tool](https://docs.amd.com/r/2023.1-English/ug1144-petalinux-tools-reference-guide/Installing-the-PetaLinux-Tool)

不要用 Vivado 2025.1 匯出 XSA，再拿 PetaLinux 2023.1 建 image。也不要把目前板上的 PYNQ 2024.1 image 假設成 Vitis AI 3.5 target runtime。

## 3. 已知的現況與停止條件

目前板端已確認的是 Phase 1 video overlay：

```text
TPG/VPSS -> AXI VDMA S2MM -> PS DDR -> PYNQ Python
```

目前 overlay 沒有 DPU instance；板上也沒有可以被 audit 找到的 `xdputil`、VART/XIR runtime、matching `arch.json`。因此以下任何一步都不能跳過：

1. 不用目前 Phase 1 `.bit/.hwh` 當 DPU overlay。
2. 不用 stale `loaded.xclbin` 當 Zynq target；它不是這張板子的 DPU design。
3. 不把 host Docker 的 `vai_c_xir` 當成 board-side `xdputil`。
4. 不用任意網路上找到的 `arch.json` 編譯模型。

## 4. Windows 安裝檢查

Vivado installer 的 product selection 應包含：

- Vivado 2023.1
- Vitis 2023.1
- Zynq UltraScale+ MPSoC device support
- Cable/board drivers（若需要 JTAG）

建議保留現有 Vivado 2025.1；2023.1 以 side-by-side 方式安裝。安裝完成後，在 PowerShell 確認：

```powershell
Test-Path 'C:\Xilinx\Vivado\2023.1\bin\vivado.bat'
Test-Path 'C:\Xilinx\Vitis\2023.1\bin\vitis.bat'
```

如果 Vitis 路徑不存在，從 Unified Installer 的 Modify 補裝，不需要移除 2025.1。

## 5. WSL/PetaLinux host

PetaLinux 2023.1 官方列出的 supported Ubuntu 包含 Ubuntu 20.04 LTS 與 22.04 LTS 系列；本 workspace 先採用 Ubuntu 20.04 WSL 以降低舊版 Yocto/工具相容性風險。WSL distro 必須由實際 Windows 使用者帳號安裝，不要在 Codex sandbox 帳號下判定結果。

在「系統管理員 PowerShell」執行：

```powershell
wsl --install --distribution Ubuntu-20.04 --web-download
```

完成重開機後，在 Ubuntu 裡確認：

```bash
cat /etc/os-release
uname -m
```

預期是 Ubuntu 20.04 系列與 `x86_64`。PetaLinux tool 在 Linux host 上以一般使用者安裝；`sudo` 只用於安裝 host packages。官方文件禁止以 root 執行 PetaLinux build。

## 6. PetaLinux 安裝

PetaLinux 2023.1 已安裝在 `/home/uxin0/Xilinx/petalinux/2023.1`。使用一般使用者載入環境；不要以 root 執行 PetaLinux build：

```bash
sudo apt-get update
sudo apt-get install -y \
  gawk wget git diffstat unzip texinfo gcc build-essential chrpath socat cpio \
  python3 python3-pip python3-pexpect xz-utils debianutils iputils-ping \
  libegl1-mesa libsdl1.2-dev xterm autoconf libtool zlib1g-dev \
  net-tools libncurses5-dev libssl-dev flex bison bc
```

```bash
source /home/uxin0/Xilinx/petalinux/2023.1/settings.sh
echo "$PETALINUX"
command -v petalinux-create
command -v petalinux-config
command -v petalinux-build
```

`aarch64` 是 Zynq UltraScale+ MPSoC 需要的 eSDK architecture。官方 installer 也提醒安裝後不要搬移整個 PetaLinux 目錄，因為路徑會被寫入 eSDK environment。

## 7. Vivado DPU design 順序

先複製/另開 Phase 1 design workspace，保留原始 Phase 1 可回復版本。不要直接覆蓋原工程。整合時要留下以下證據：

1. target part：`xczu5eg-sfvc784-1-e`。
2. PS configuration 與 DDR 參數不變或有明確變更紀錄。
3. DPU AXI-Lite control 接到 PS control master。
4. DPU M_AXI memory ports 接到可達 PS DDR 的 SmartConnect/HP/HPC path。
5. interrupt 接到 PS GIC，並保留 software-visible interrupt mapping。
6. DPU clock/reset 與 video/AXI clock domain 分開記錄；跨 domain 使用明確 CDC/AXIS register slice/FIFO。
7. VDMA frame path 保持 `640x640 RGB888 uint8`，DPU input adapter 另外負責 INT8 tensor layout/scale。
8. 產生 bitstream、HWH、XSA 與 compiler 使用的 exact `arch.json`。

AXI/stream 確認項目：

- AXI4-Lite register address decode、WSTRB、reset value、start/done/error semantics。
- AXI4 memory burst length、address alignment、outstanding transaction 與 DDR bandwidth。
- AXI4-Stream `TVALID/TREADY/TLAST/TUSER`、backpressure、FIFO full/empty 與 frame boundary。
- reset release sequence、CDC/RDC、DPU idle/flush 行為。
- input/output buffer cache coherency、CMA contiguous allocation 與 ownership transition。

## 8. PetaLinux image 順序

用同一份 Vivado 2023.1 export 的 XSA 建立 project：

```bash
source /home/uxin0/Xilinx/petalinux/2023.1/settings.sh
mkdir -p "$HOME/work/pynq_zu_dpu_phase2"
cd "$HOME/work/pynq_zu_dpu_phase2"
petalinux-create -t project --template zynqMP --name pynq_zu_dpu_phase2
cd pynq_zu_dpu_phase2
petalinux-config --get-hw-description=/mnt/d/path/to/phase2_xsa
```

接著在 PetaLinux configuration 中確認：

- target machine/PS hardware configuration 與 XSA 一致。
- FPGA manager/bitstream loading path。
- kernel device tree 有 DPU binding/interrupt/memory node。
- Vitis AI 3.5 VART/XIR/runtime recipe 與 flow 一致。
- CMA 大小足以容納 model/activation buffers。
- rootfs 有 Python、SSH、必要的 XRT/VART 或 standalone VART runtime。

PetaLinux 2023.1 的 Vitis AI recipes 同時存在 Vivado flow 與 Vitis flow；要選與實際 design 一致的那一條，不能兩套 recipe 都加入。這是 system integration decision，不是只改一個 pip package。

建立 image：

```bash
petalinux-config -c rootfs
petalinux-build
petalinux-package --boot \
  --fsbl images/linux/zynqmp_fsbl.elf \
  --fpga images/linux/system.bit \
  --pmufw images/linux/pmufw.elf \
  --u-boot images/linux/u-boot.elf \
  --force
```

實際 boot component 名稱以 build output 為準；在未確認檔案存在前，不要直接寫入 SD 卡。

## 9. Artifact manifest gate

在寫入第二張 SD 卡前，必須建立一個 manifest，至少包含：

```text
toolchain:
  vivado: 2023.1
  vitis: 2023.1
  petalinux: 2023.1
  vitis_ai: 3.5
hardware:
  part: xczu5eg-sfvc784-1-e
  bit_sha256: <sha256>
  hwh_sha256: <sha256>
  xsa_sha256: <sha256>
  arch_json_sha256: <sha256>
runtime:
  vart_version: <package-version>
  xir_version: <package-version>
  xdputil_version: <reported-version>
model:
  xmodel_sha256: <sha256>
  input_shape: <from-xmodel-metadata>
  input_dtype: <from-xmodel-metadata>
```

任何一項缺失都不能稱為「完整可部署」。

## 10. Board bring-up gate

用第二張 SD 卡開機後，先只做 read-only checks：

```bash
uname -a
command -v xdputil
xdputil --version || xdputil --help
find /opt /usr /home/xilinx -type f -name arch.json 2>/dev/null
python3 -c "import vart, xir; print('VART/XIR import PASS')"
```

再確認 overlay 與 DPU device/node：

```bash
find /lib/firmware /home/xilinx -maxdepth 4 \( -name '*.bit' -o -name '*.hwh' -o -name '*.xclbin' \) -print
ls -l /dev/dri /dev/fpga* 2>/dev/null
dmesg | grep -Ei 'dpu|vart|xrt|zocl|fpga' | tail -n 80
```

最後才用一個已知、與該 `arch.json` 編譯的 `.xmodel` 做 VART runner smoke，並記錄 input prepare、DPU execute、output readback、decode/NMS、end-to-end latency。

## 11. 模型部署順序

先部署 `YOLO11s` INT8，原因是它的 compute/resource risk 比 `YOLO11m` 小；只有 compiler/operator support、memory、accuracy 與 timing 都通過後，再測 `YOLO11m`。ViTPose wholebody 需要另做 operator coverage、input/output contract、memory footprint 與可能的 partitioning 評估，不應與 YOLO DPU bring-up 綁在同一個第一里程碑。

## 12. 完成定義

Phase 2 只有在以下條件都通過時才算完成：

1. Vivado 2023.1 能重現 target design 並產生 bitstream/XSA。
2. `arch.json` 的 hash 與 compiler command/bitstream manifest 對得上。
3. PetaLinux image 由同一 XSA 建立並能從第二張 SD 開機。
4. Board-side `xdputil`、VART/XIR import 與 DPU device evidence 通過。
5. YOLO11s INT8 `.xmodel` compile 與 VART execution 通過。
6. board output 與 Host golden reference 的格式/數值誤差有紀錄。
7. timing report 包含 frame capture、VDMA/DDR、input adapter、DPU、postprocess 與 total latency。
