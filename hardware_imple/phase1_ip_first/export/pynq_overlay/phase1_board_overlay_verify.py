import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from pynq import MMIO, Overlay, allocate


DEFAULT_BIT = "/home/xilinx/phase1_overlay/phase1_ip_bd.bit"
DEFAULT_OUT = "/home/xilinx/phase1_overlay/phase1_board_verify_results.json"

INPUT_WIDTH = 1920
INPUT_HEIGHT = 1080
OUTPUT_WIDTH = 640
OUTPUT_HEIGHT = 640
CHANNELS = 3
BYTES_PER_PIXEL = 3
FRAME_STORES = 3

TPG_AP_CTRL = 0x00
TPG_HEIGHT = 0x10
TPG_WIDTH = 0x18
TPG_BKGND_ID = 0x20
TPG_COLOR_FORMAT = 0x40
TPG_AUTO_RESTART_START = 0x81
TPG_COLOR_RGB = 0
TPG_PATTERN_TEMPORAL_RAMP = 3

VDMA_S2MM_DMACR = 0x30
VDMA_S2MM_DMASR = 0x34
VDMA_S2MM_VSIZE = 0xA0
VDMA_S2MM_HSIZE = 0xA4
VDMA_S2MM_STRIDE = 0xA8
VDMA_S2MM_SA = [0xAC, 0xB0, 0xB4]

VDMA_CR_RUNSTOP = 0x00000001
VDMA_CR_TAIL_EN_OR_CIRCULAR_PARK = 0x00000002
VDMA_CR_RESET = 0x00000004


def find_ip(ip_dict, token):
    token = token.lower()
    matches = []
    for name, meta in ip_dict.items():
        fields = [
            name,
            str(meta.get("type", "")),
            str(meta.get("driver", "")),
            str(meta.get("fullpath", "")),
        ]
        if token in " ".join(fields).lower():
            matches.append((name, meta))
    return matches


def require_one_ip(ip_dict, token):
    matches = find_ip(ip_dict, token)
    if len(matches) != 1:
        raise RuntimeError("expected one IP matching %r, got %d: %s" % (token, len(matches), [m[0] for m in matches]))
    return matches[0]


def ip_summary(overlay):
    items = {}
    for name, meta in overlay.ip_dict.items():
        items[name] = {
            "type": str(meta.get("type", "")),
            "phys_addr": int(meta.get("phys_addr", 0)),
            "addr_range": int(meta.get("addr_range", 0)),
            "driver": str(meta.get("driver", "")),
        }
    return items


def reset_vdma_s2mm(mmio):
    mmio.write(VDMA_S2MM_DMACR, VDMA_CR_RESET)
    deadline = time.time() + 1.0
    while time.time() < deadline:
        if (mmio.read(VDMA_S2MM_DMACR) & VDMA_CR_RESET) == 0:
            return
        time.sleep(0.001)
    raise TimeoutError("VDMA S2MM reset did not clear")


def decode_vdma_status(value):
    bits = [
        (0, "Halted"),
        (1, "Idle"),
        (4, "VDMAIntErr"),
        (5, "VDMASlvErr"),
        (6, "VDMADecErr"),
        (7, "SOFEarlyErr"),
        (8, "EOLEarlyErr"),
        (11, "SOFLateErr"),
        (12, "FrmCnt_Irq"),
        (13, "DlyCnt_Irq"),
        (14, "Err_Irq"),
        (15, "EOLLateErr"),
    ]
    return [name for bit, name in bits if value & (1 << bit)]


def program_tpg(mmio, pattern):
    mmio.write(TPG_HEIGHT, INPUT_HEIGHT)
    mmio.write(TPG_WIDTH, INPUT_WIDTH)
    mmio.write(TPG_BKGND_ID, pattern)
    mmio.write(TPG_COLOR_FORMAT, TPG_COLOR_RGB)
    mmio.write(TPG_AP_CTRL, TPG_AUTO_RESTART_START)
    return {
        "height": mmio.read(TPG_HEIGHT),
        "width": mmio.read(TPG_WIDTH),
        "background_id": mmio.read(TPG_BKGND_ID),
        "color_format": mmio.read(TPG_COLOR_FORMAT),
        "ap_ctrl": mmio.read(TPG_AP_CTRL),
    }


def program_vdma(mmio, frames):
    line_bytes = OUTPUT_WIDTH * BYTES_PER_PIXEL
    reset_vdma_s2mm(mmio)
    mmio.write(VDMA_S2MM_DMACR, VDMA_CR_RUNSTOP | VDMA_CR_TAIL_EN_OR_CIRCULAR_PARK)
    for offset, frame in zip(VDMA_S2MM_SA, frames):
        mmio.write(offset, int(frame.physical_address))
    mmio.write(VDMA_S2MM_STRIDE, line_bytes)
    mmio.write(VDMA_S2MM_HSIZE, line_bytes)
    mmio.write(VDMA_S2MM_VSIZE, OUTPUT_HEIGHT)
    status = mmio.read(VDMA_S2MM_DMASR)
    return {
        "status": int(status),
        "decoded_status": decode_vdma_status(status),
        "vsize": int(mmio.read(VDMA_S2MM_VSIZE)),
        "hsize": int(mmio.read(VDMA_S2MM_HSIZE)),
        "stride": int(mmio.read(VDMA_S2MM_STRIDE) & 0xFFFF),
        "frame_addresses": [int(frame.physical_address) for frame in frames],
    }


def allocate_frames():
    frames = []
    for _ in range(FRAME_STORES):
        frame = allocate(shape=(OUTPUT_HEIGHT, OUTPUT_WIDTH, CHANNELS), dtype=np.uint8)
        frame[:] = 0
        frame.flush()
        frames.append(frame)
    return frames


def summarize_frames(frames):
    summaries = []
    for index, frame in enumerate(frames):
        frame.invalidate()
        arr = np.asarray(frame)
        raw = arr.tobytes()
        summaries.append(
            {
                "index": index,
                "shape": list(arr.shape),
                "dtype": str(arr.dtype),
                "physical_address": int(frame.physical_address),
                "min": int(arr.min()),
                "max": int(arr.max()),
                "mean": float(arr.mean()),
                "nonzero": int(np.count_nonzero(arr)),
                "sha256_16k": hashlib.sha256(raw[: 16 * 1024]).hexdigest(),
                "pixel_0_0": [int(x) for x in arr[0, 0, :]],
                "pixel_center": [int(x) for x in arr[OUTPUT_HEIGHT // 2, OUTPUT_WIDTH // 2, :]],
            }
        )
    return summaries


def frame_content_pass(frame_summaries):
    for item in frame_summaries:
        if item["shape"] != [OUTPUT_HEIGHT, OUTPUT_WIDTH, CHANNELS]:
            return False
        if item["dtype"] != "uint8":
            return False
        if item["nonzero"] == 0:
            return False
    return True


def probe_vpss(overlay, vpss_name):
    attr_name = vpss_name.replace("/", "_")
    obj = getattr(overlay, attr_name, None)
    result = {"attribute": attr_name, "object_found": obj is not None, "has_register_map": False}
    if obj is not None and hasattr(obj, "register_map"):
        result["has_register_map"] = True
        result["register_map_text"] = str(obj.register_map)
    return result


def main():
    parser = argparse.ArgumentParser(description="Phase 1 board-side PYNQ overlay verifier")
    parser.add_argument("--bit", default=DEFAULT_BIT)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--mode", choices=["smoke", "verify"], default="smoke")
    parser.add_argument("--tpg-pattern", type=int, default=TPG_PATTERN_TEMPORAL_RAMP)
    parser.add_argument(
        "--vpss-already-configured",
        action="store_true",
        help="Continue with VDMA/frame checks when VPSS was configured by another driver or notebook.",
    )
    args = parser.parse_args()

    results = {
        "mode": args.mode,
        "bit": args.bit,
        "expected_output_shape": [OUTPUT_HEIGHT, OUTPUT_WIDTH, CHANNELS],
        "expected_dtype": "uint8",
        "status": "STARTED",
        "errors": [],
    }

    try:
        overlay = Overlay(args.bit)
        overlay.download()
        results["overlay_loaded"] = True
        results["ip_dict"] = ip_summary(overlay)

        vdma_name, vdma_meta = require_one_ip(overlay.ip_dict, "axi_vdma")
        tpg_name, tpg_meta = require_one_ip(overlay.ip_dict, "v_tpg")
        vpss_name, vpss_meta = require_one_ip(overlay.ip_dict, "v_proc_ss")
        results["selected_ips"] = {"vdma": vdma_name, "tpg": tpg_name, "vpss": vpss_name}
        results["vpss_probe"] = probe_vpss(overlay, vpss_name)

        frames = allocate_frames()
        results["allocated_frames"] = [
            {"index": i, "shape": list(frame.shape), "dtype": str(frame.dtype), "physical_address": int(frame.physical_address)}
            for i, frame in enumerate(frames)
        ]

        if args.mode == "smoke":
            results["status"] = "SMOKE_PASS"
            return_code = 0
        else:
            if not args.vpss_already_configured:
                results["errors"].append(
                    "VPSS runtime setup is not proven by this script. Configure VPSS output to 640x640 RGB888 first, "
                    "or rerun with --vpss-already-configured after doing so."
                )
                results["status"] = "VPSS_CONFIG_REQUIRED"
                return_code = 2
            else:
                tpg_mmio = MMIO(int(tpg_meta["phys_addr"]), int(tpg_meta["addr_range"]))
                vdma_mmio = MMIO(int(vdma_meta["phys_addr"]), int(vdma_meta["addr_range"]))
                results["tpg_programming"] = program_tpg(tpg_mmio, args.tpg_pattern)
                results["vdma_programming"] = program_vdma(vdma_mmio, frames)
                time.sleep(1.0)
                results["frames"] = summarize_frames(frames)
                status = results["vdma_programming"]["status"]
                error_bits = status & 0x0000FFF0
                if error_bits:
                    results["errors"].append("VDMA S2MM error bits set: 0x%08x" % error_bits)
                if not frame_content_pass(results["frames"]):
                    results["errors"].append("Frame content check failed")
                results["status"] = "VERIFY_PASS" if not results["errors"] else "VERIFY_FAIL"
                return_code = 0 if not results["errors"] else 1
    except Exception as exc:
        results["status"] = "EXCEPTION"
        results["errors"].append(repr(exc))
        return_code = 1
    finally:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2, sort_keys=True), encoding="utf-8")
        print(json.dumps(results, indent=2, sort_keys=True))
        print("PHASE1_BOARD_RESULT", results["status"], "out=", str(out_path))

    return return_code


if __name__ == "__main__":
    raise SystemExit(main())
