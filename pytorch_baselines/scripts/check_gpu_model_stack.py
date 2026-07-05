from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs"
MODEL_CACHE = ROOT / "model_cache"
os.environ.setdefault("HF_HOME", str(MODEL_CACHE / "huggingface"))
os.environ.setdefault("TRANSFORMERS_CACHE", str(MODEL_CACHE / "huggingface" / "transformers"))
os.environ.setdefault("TORCH_HOME", str(MODEL_CACHE / "torch"))
os.environ.setdefault("ULTRALYTICS_CONFIG_DIR", str(MODEL_CACHE / "ultralytics"))


def run_nvidia_smi() -> str | None:
    try:
        return subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total,memory.used,utilization.gpu",
                "--format=csv,noheader",
            ],
            text=True,
            stderr=subprocess.STDOUT,
            timeout=10,
        ).strip()
    except Exception:
        return None


def timed_cuda_matmul(torch):
    device = torch.device("cuda")
    torch.cuda.synchronize()
    a = torch.randn(2048, 2048, device=device)
    b = torch.randn(2048, 2048, device=device)
    for _ in range(3):
        _ = a @ b
    torch.cuda.synchronize()
    start = time.perf_counter()
    c = a @ b
    torch.cuda.synchronize()
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    return elapsed_ms, float(c.mean().detach().cpu())


def verify_onnx_cuda(torch, onnxruntime):
    import numpy as np

    class TinyModel(torch.nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.net = torch.nn.Sequential(
                torch.nn.Conv2d(3, 8, kernel_size=3, padding=1),
                torch.nn.ReLU(),
                torch.nn.AdaptiveAvgPool2d((1, 1)),
                torch.nn.Flatten(),
                torch.nn.Linear(8, 4),
            )

        def forward(self, x):
            return self.net(x)

    onnx_path = OUT_DIR / "tiny_cuda_check.onnx"
    model = TinyModel().eval().cuda()
    sample = torch.randn(1, 3, 64, 64, device="cuda")
    with torch.no_grad():
        torch_out = model(sample).detach().cpu().numpy()
    torch.onnx.export(
        model,
        sample,
        str(onnx_path),
        input_names=["input"],
        output_names=["output"],
        opset_version=18,
    )

    providers = onnxruntime.get_available_providers()
    if "CUDAExecutionProvider" not in providers:
        return {
            "available_providers": providers,
            "session_providers": None,
            "max_abs_diff": None,
            "ok": False,
            "reason": "CUDAExecutionProvider is not available.",
        }

    session = onnxruntime.InferenceSession(str(onnx_path), providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
    ort_out = session.run(None, {"input": sample.detach().cpu().numpy().astype(np.float32)})[0]
    max_abs_diff = float(np.max(np.abs(torch_out - ort_out)))
    return {
        "available_providers": providers,
        "session_providers": session.get_providers(),
        "max_abs_diff": max_abs_diff,
        "ok": max_abs_diff < 1e-4 and "CUDAExecutionProvider" in session.get_providers(),
        "onnx_path": str(onnx_path),
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MODEL_CACHE.mkdir(parents=True, exist_ok=True)

    import torch
    import torchvision
    import torchaudio
    import onnxruntime

    # Importing torch before ORT preloads CUDA/cuDNN DLLs from the PyTorch wheel.
    try:
        onnxruntime.preload_dlls()
    except AttributeError:
        pass

    import accelerate
    import safetensors
    import timm
    import transformers
    import ultralytics

    report: dict[str, object] = {
        "python": sys.version.replace("\n", " "),
        "executable": sys.executable,
        "nvidia_smi": run_nvidia_smi(),
        "torch": torch.__version__,
        "torch_cuda_built": torch.version.cuda,
        "cuda_available": bool(torch.cuda.is_available()),
        "cuda_device_count": torch.cuda.device_count(),
        "torchvision": torchvision.__version__,
        "torchaudio": torchaudio.__version__,
        "onnxruntime": onnxruntime.__version__,
        "onnxruntime_available_providers": onnxruntime.get_available_providers(),
        "transformers": transformers.__version__,
        "accelerate": accelerate.__version__,
        "safetensors": safetensors.__version__,
        "timm": timm.__version__,
        "ultralytics": ultralytics.__version__,
        "HF_HOME": os.environ["HF_HOME"],
        "TORCH_HOME": os.environ["TORCH_HOME"],
        "ULTRALYTICS_CONFIG_DIR": os.environ["ULTRALYTICS_CONFIG_DIR"],
    }

    if not torch.cuda.is_available():
        report["ok"] = False
        report["reason"] = "torch.cuda.is_available() is False."
        (OUT_DIR / "gpu_model_stack_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 1

    report["cuda_device_0"] = torch.cuda.get_device_name(0)
    report["cuda_capability_0"] = torch.cuda.get_device_capability(0)
    elapsed_ms, mean_value = timed_cuda_matmul(torch)
    report["cuda_matmul_2048_ms"] = elapsed_ms
    report["cuda_matmul_mean"] = mean_value
    report["onnx_cuda_check"] = verify_onnx_cuda(torch, onnxruntime)
    report["ok"] = bool(report["onnx_cuda_check"]["ok"])

    (OUT_DIR / "gpu_model_stack_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["ok"]:
        print("PASS: GPU model stack is ready for PyTorch CUDA and ONNXRuntime CUDA inference.")
        return 0
    print("FAIL: GPU model stack check did not pass.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())


