from __future__ import annotations

import json
import platform
import subprocess
import sys
from pathlib import Path


def try_import(name: str):
    try:
        module = __import__(name)
        return module, None
    except Exception as exc:  # pragma: no cover - diagnostic script
        return None, f"{type(exc).__name__}: {exc}"


def nvidia_smi() -> str | None:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.total",
                "--format=csv,noheader",
            ],
            text=True,
            stderr=subprocess.STDOUT,
            timeout=10,
        )
        return out.strip()
    except Exception:
        return None


def main() -> int:
    report: dict[str, object] = {
        "python": sys.version.replace("\n", " "),
        "executable": sys.executable,
        "platform": platform.platform(),
        "nvidia_smi": nvidia_smi(),
    }

    torch, torch_err = try_import("torch")
    if torch is None:
        report["torch_error"] = torch_err
        print(json.dumps(report, indent=2))
        print("FAIL: torch is not installed in this environment.")
        return 1

    report["torch_version"] = torch.__version__
    report["torch_cuda_built"] = getattr(torch.version, "cuda", None)
    report["cuda_available"] = bool(torch.cuda.is_available())
    report["cuda_device_count"] = torch.cuda.device_count()
    if torch.cuda.is_available():
        report["cuda_device_0"] = torch.cuda.get_device_name(0)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    x = torch.randn(512, 512, device=device)
    y = x @ x.T
    report["matmul_device"] = device
    report["matmul_mean"] = float(y.mean().detach().cpu())

    torchvision, torchvision_err = try_import("torchvision")
    report["torchvision"] = getattr(torchvision, "__version__", None) if torchvision else torchvision_err

    ort, ort_err = try_import("onnxruntime")
    if ort is not None:
        report["onnxruntime"] = ort.__version__
        report["onnxruntime_providers"] = ort.get_available_providers()
    else:
        report["onnxruntime"] = ort_err

    out_dir = Path(__file__).resolve().parents[1] / "outputs"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "smoke_torch_env.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print("PASS: PyTorch environment smoke test completed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
