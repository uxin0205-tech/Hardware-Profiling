import argparse
import json
import sys
from pathlib import Path


EXPECTED_SHAPE = [640, 640, 3]
EXPECTED_DTYPE = "uint8"
REQUIRED_IP_TOKENS = ["axi_vdma", "v_tpg", "v_proc_ss"]


def fail(errors, message):
    errors.append(message)
    print("FAIL", message)


def ok(message):
    print("OK", message)


def load_json(path):
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def check_common(data, errors):
    if data.get("overlay_loaded") is True:
        ok("overlay_loaded true")
    else:
        fail(errors, "overlay_loaded is not true")

    ip_dict = data.get("ip_dict", {})
    names = " ".join(ip_dict.keys()).lower()
    for token in REQUIRED_IP_TOKENS:
        if token in names:
            ok("ip_dict contains " + token)
        else:
            fail(errors, "ip_dict missing token " + token)

    frames = data.get("allocated_frames", [])
    if len(frames) == 3:
        ok("allocated_frames count 3")
    else:
        fail(errors, "allocated_frames count is %s, expected 3" % len(frames))
    for item in frames:
        idx = item.get("index")
        if item.get("shape") == EXPECTED_SHAPE:
            ok("allocated frame %s shape %s" % (idx, EXPECTED_SHAPE))
        else:
            fail(errors, "allocated frame %s bad shape %r" % (idx, item.get("shape")))
        if item.get("dtype") == EXPECTED_DTYPE:
            ok("allocated frame %s dtype uint8" % idx)
        else:
            fail(errors, "allocated frame %s bad dtype %r" % (idx, item.get("dtype")))
        if int(item.get("physical_address", 0)) != 0:
            ok("allocated frame %s has physical address" % idx)
        else:
            fail(errors, "allocated frame %s missing physical address" % idx)


def check_verify(data, errors):
    vdma = data.get("vdma_programming", {})
    status = int(vdma.get("status", 0))
    error_bits = status & 0x0000FFF0
    if error_bits == 0:
        ok("VDMA S2MM status has no error bits")
    else:
        fail(errors, "VDMA S2MM error bits set: 0x%08x" % error_bits)

    if int(vdma.get("vsize", -1)) == 640:
        ok("VDMA VSIZE 640")
    else:
        fail(errors, "VDMA VSIZE bad: %r" % vdma.get("vsize"))
    if int(vdma.get("hsize", -1)) == 1920:
        ok("VDMA HSIZE 1920")
    else:
        fail(errors, "VDMA HSIZE bad: %r" % vdma.get("hsize"))
    if int(vdma.get("stride", -1)) == 1920:
        ok("VDMA STRIDE 1920")
    else:
        fail(errors, "VDMA STRIDE bad: %r" % vdma.get("stride"))

    frames = data.get("frames", [])
    if len(frames) == 3:
        ok("verified frame count 3")
    else:
        fail(errors, "verified frame count is %s, expected 3" % len(frames))

    hashes = []
    for item in frames:
        idx = item.get("index")
        if item.get("shape") == EXPECTED_SHAPE:
            ok("verified frame %s shape %s" % (idx, EXPECTED_SHAPE))
        else:
            fail(errors, "verified frame %s bad shape %r" % (idx, item.get("shape")))
        if item.get("dtype") == EXPECTED_DTYPE:
            ok("verified frame %s dtype uint8" % idx)
        else:
            fail(errors, "verified frame %s bad dtype %r" % (idx, item.get("dtype")))
        if int(item.get("nonzero", 0)) > 0:
            ok("verified frame %s nonzero content" % idx)
        else:
            fail(errors, "verified frame %s all zero" % idx)
        hashes.append(item.get("sha256_16k", ""))

    if len(set(hashes)) > 1:
        ok("frame hashes show update/diversity")
    else:
        fail(errors, "frame hashes do not show diversity; frame update is not proven")


def main():
    parser = argparse.ArgumentParser(description="Analyze Phase 1 board-side overlay JSON results")
    parser.add_argument("json_path")
    parser.add_argument("--expect", choices=["smoke", "verify"], required=True)
    args = parser.parse_args()

    data = load_json(args.json_path)
    errors = []
    status = data.get("status")
    print("PHASE1_BOARD_ANALYZE_START", args.json_path, "status=", status)

    check_common(data, errors)

    if args.expect == "smoke":
        if status == "SMOKE_PASS":
            ok("status SMOKE_PASS")
        else:
            fail(errors, "expected SMOKE_PASS, got %r" % status)
    else:
        if status == "VERIFY_PASS":
            ok("status VERIFY_PASS")
        else:
            fail(errors, "expected VERIFY_PASS, got %r" % status)
        check_verify(data, errors)

    if data.get("errors"):
        fail(errors, "board JSON contains errors: %r" % data.get("errors"))

    if errors:
        print("PHASE1_BOARD_ANALYZE_FAIL errors=%d" % len(errors))
        return 1
    print("PHASE1_BOARD_ANALYZE_PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
