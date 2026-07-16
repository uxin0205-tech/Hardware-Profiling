# DPU IP repository probe

## Scope

This report records the DPU repository discovery and Vivado-only configuration probes for the independent ViTPose Phase 2. It does not claim compiler, bitstream, board, or performance success.

## Repository found

- Path: `tools/vitis_ai_dpu_v3.0/DPUCZDX8G_ip_repo_VAI_v3.0`
- IP metadata: `xilinx.com:ip:dpuczdx8g:4.1`
- Target part tested: `xczu5eg-sfvc784-1-e`
- The repository also contains Vitis AI v3.0-era TRD/runtime files. Those files are not proof of Vitis AI 3.5 runtime compatibility.

## Attempts and results

1. Initial Vivado probe used the native catalog only and queried `*DPUCZDX8G*`: `DPU_IP_COUNT=0`. This was incomplete because no user repository was registered and the catalog name is lowercase.
2. Corrected Vivado Tcl probe set `ip_repo_paths`, ran `update_ip_catalog`, and queried `*dpu*`: `IP_DEF_COUNT=1`, `xilinx.com:ip:dpuczdx8g:4.1`.
3. A temporary IP instance was created on the target part: `create_ip` succeeded; the IPI-only warning was expected for this block.
4. First configuration attempt used the XCI file path as the Vivado object. `CONFIG.*` writes were rejected; the default instance was validated, so that result was not accepted as a B1024 proof.
5. Corrected configuration used `[get_ips dpu_b1024_uram_probe]` and set:
   - `VER_DPU_NUM=1`
   - `ARCH=1024`
   - `URAM_N_USER=14`
   - `S_AXI_CLK_INDEPENDENT=1`

The corrected instance reported `ARCH_PP=8`, `ARCH_ICP=8`, `ARCH_OCP=8`, `SUM_URAM_N=14.0`, and `DNNDK_PRINT` identified `Number of DPU Cores:1;Arch of DPU:B1024`; `validate_ip` succeeded.

## Current decision

The DPU IP repository is already present and usable by Vivado 2023.1 for IP registration and parameter validation. No download is required now. This does not yet authorize a bitstream: Vitis AI 3.5 compiler partition, `.xmodel`, timing/resource implementation, board keypoints, and board performance remain pending.

## Evidence

- `artifacts/toolchain/vivado_dpu_ip_create_probe.log`
- `artifacts/toolchain/vivado_dpu_b1024_uram_probe2.log`
- `scripts/query_vivado_dpu_ip_repo.tcl`
