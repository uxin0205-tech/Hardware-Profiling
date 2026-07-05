import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_DIR = ROOT / "reports" / "offline_board_tests"
LOG_PATH = REPORT_DIR / "offline_board_overlay_test_results.txt"
ANALYZER = ROOT / "scripts" / "analyze_board_overlay_results.py"


def make_ip_dict():
    return {
        "axi_vdma_0": {
            "type": "xilinx.com:ip:axi_vdma:6.3",
            "phys_addr": 0xA0000000,
            "addr_range": 0x10000,
        },
        "v_tpg_0": {
            "type": "xilinx.com:ip:v_tpg:8.2",
            "phys_addr": 0xA0010000,
            "addr_range": 0x10000,
        },
        "v_proc_ss_0": {
            "type": "xilinx.com:ip:v_proc_ss:2.3",
            "phys_addr": 0xA0100000,
            "addr_range": 0x100000,
        },
    }


def make_allocated_frames():
    base = 0x10000000
    frame_bytes = 640 * 640 * 3
    frames = []
    for idx in range(3):
        frames.append(
            {
                "index": idx,
                "shape": [640, 640, 3],
                "dtype": "uint8",
                "physical_address": base + idx * frame_bytes,
            }
        )
    return frames


def common_payload(status):
    return {
        "status": status,
        "overlay_loaded": True,
        "ip_dict": make_ip_dict(),
        "allocated_frames": make_allocated_frames(),
        "errors": [],
    }


def make_verified_frames(bad_shape=False, no_update=False):
    hashes = [
        "a" * 64,
        "a" * 64 if no_update else "b" * 64,
        "a" * 64 if no_update else "c" * 64,
    ]
    frames = []
    for idx in range(3):
        shape = [639, 640, 3] if bad_shape and idx == 1 else [640, 640, 3]
        frames.append(
            {
                "index": idx,
                "shape": shape,
                "dtype": "uint8",
                "physical_address": 0x10000000 + idx * 640 * 640 * 3,
                "nonzero": 4096 + idx,
                "sha256_16k": hashes[idx],
                "min": 0,
                "max": 255,
                "mean": 20.0 + idx,
                "pixel_0_0": [idx, idx + 1, idx + 2],
                "pixel_center": [idx + 3, idx + 4, idx + 5],
            }
        )
    return frames


def make_verify_payload(bad_shape=False, no_update=False):
    payload = common_payload("VERIFY_PASS")
    payload["vdma_programming"] = {
        "status": 0,
        "decoded_status": [],
        "vsize": 640,
        "hsize": 1920,
        "stride": 1920,
        "frame_addresses": [f["physical_address"] for f in payload["allocated_frames"]],
    }
    payload["frames"] = make_verified_frames(bad_shape=bad_shape, no_update=no_update)
    return payload


def write_json(name, payload):
    path = REPORT_DIR / name
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def run_analyzer(lines, json_path, expect, should_pass):
    cmd = [sys.executable, str(ANALYZER), str(json_path), "--expect", expect]
    lines.append("RUN " + " ".join(cmd))
    completed = subprocess.run(
        cmd,
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in completed.stdout.splitlines():
        lines.append("  " + line)
    passed = completed.returncode == 0
    if passed == should_pass:
        lines.append("OK expected_exit json=%s should_pass=%s" % (json_path.name, should_pass))
        return 0
    lines.append(
        "FAIL unexpected_exit json=%s returncode=%d should_pass=%s"
        % (json_path.name, completed.returncode, should_pass)
    )
    return 1


def main():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    lines = ["PHASE1_OFFLINE_BOARD_TEST_START"]
    errors = 0

    smoke_pass = write_json("mock_smoke_pass.json", common_payload("SMOKE_PASS"))
    verify_pass = write_json("mock_verify_pass.json", make_verify_payload())
    bad_shape = write_json("mock_verify_bad_shape.json", make_verify_payload(bad_shape=True))
    no_update = write_json("mock_verify_no_update.json", make_verify_payload(no_update=True))

    errors += run_analyzer(lines, smoke_pass, "smoke", True)
    errors += run_analyzer(lines, verify_pass, "verify", True)
    errors += run_analyzer(lines, bad_shape, "verify", False)
    errors += run_analyzer(lines, no_update, "verify", False)

    if errors:
        lines.append("PHASE1_OFFLINE_BOARD_TEST_FAIL errors=%d" % errors)
    else:
        lines.append("PHASE1_OFFLINE_BOARD_TEST_PASS")

    LOG_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
