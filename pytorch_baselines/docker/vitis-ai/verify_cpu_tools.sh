#!/usr/bin/env bash
set -eo pipefail

cd /workspace/pytorch_baselines
source /opt/vitis_ai/conda/etc/profile.d/conda.sh
conda activate vitis-ai-pytorch

printf 'mounted project: '
pwd
python - <<'PY'
from pytorch_nndct.apis import torch_quantizer

print("PASS: pytorch_nndct quantizer API")
PY

command -v vai_c_xir
vai_c_xir --help >/dev/null 2>&1
printf 'PASS: vai_c_xir\n'
printf 'INFO: vai_q_onnx is not included in this PyTorch CPU image.\n'
printf 'INFO: xdputil is a target-side runtime utility and is not included in this host image.\n'
