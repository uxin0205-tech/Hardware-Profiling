# Setup Status 2026-07-13

## Host readiness

以下結果是本次在實際 Windows 使用者環境與 `Ubuntu-20.04` WSL 的驗證結果：

| Check | Result |
| --- | --- |
| WSL distro | `Ubuntu-20.04` registered and starts |
| Ubuntu version | `20.04.6 LTS (Focal Fossa)` |
| Linux architecture | `x86_64` |
| Linux user | `uxin0` |
| Root filesystem | about `954 GB` available |
| GCC | `9.4.0` |
| Python | `3.8.10` |
| `/bin/sh` | `/usr/bin/bash` |
| Docker Desktop | running after WSL integration repair |
| Docker Compose in Ubuntu | `v5.1.4` |
| Windows/Ubuntu Docker daemon | Server `29.5.3` |
| Vitis AI CPU verification | PASS |
| Vitis AI ONNX verification | PASS |
| PetaLinux host packages | installed, including `gcc-multilib` |
| PetaLinux tools | installed at `/home/uxin0/Xilinx/petalinux/2023.1` |
| PetaLinux command smoke | PASS; WSL unsupported-OS and missing-TFTP warnings remain |

## Docker integration repair performed

Docker Desktop originally integrated only with the `Ubuntu` distro while the active shell was `Ubuntu-20.04`. The integration list was updated to include `Ubuntu-20.04`, a backup was written outside the repo at `C:\tmp\docker-settings-store.json.codex-backup`, and Docker Desktop was restarted.

The final evidence was:

```text
/usr/bin/docker
Docker Compose version v5.1.4
Server=29.5.3
```

The repo's two Vitis AI checks also passed after the repair:

```text
PASS: pytorch_nndct quantizer API
PASS: vai_q_onnx import
PASS: vai_c_xir
```

## PetaLinux status

The PetaLinux 2023.1 tools are installed in the Ubuntu-20.04 WSL Linux filesystem. Use the normal user `uxin0`, not root:

```bash
source /home/uxin0/Xilinx/petalinux/2023.1/settings.sh
echo "$PETALINUX"
command -v petalinux-create
command -v petalinux-config
command -v petalinux-build
```

The installer reported that WSL is not an officially supported OS and that no TFTP server is installed. These warnings do not prevent the tool commands from loading. Do not move the installed directory after installation; its environment files contain the installation path.

No PetaLinux project, boot image, SD card image, or DPU runtime has been built yet. Those steps wait for the final DPU-containing Vivado 2023.1 XSA.

## Not changed

- No PYNQ-ZU SD card was written.
- No board overlay or current Phase 1 bitstream was modified.
- No Docker image or container was deleted.
- No password was written to the workspace or scripts.
