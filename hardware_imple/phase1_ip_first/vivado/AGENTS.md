# AGENTS.md

此資料夾存放 Vivado project / block design / generated IP output。

## Rules

- 主要 project：`phase1_ip_bd/phase1_ip_bd.xpr`。
- 目標板/part：Zynq UltraScale+ PYNQ-ZU Development Board, `xczu5eg-sfvc784-1-e`。
- 修改 block design 前先確認 IP dataflow、clock/reset、AXI4-Lite control、AXI4-Stream video、VDMA DDR path。
- 不要手動亂刪 Vivado generated folders；需要清理時先備份或明確說明。
- 每次 export overlay 必須產出匹配的 `.bit` 與 `.hwh`。
