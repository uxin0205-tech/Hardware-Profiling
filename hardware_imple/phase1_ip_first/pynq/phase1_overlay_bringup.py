import argparse
import time

import numpy as np
from pynq import MMIO, Overlay, allocate


BIT_PATH = "/home/xilinx/phase1_overlay/phase1_ip_bd.bit"
WIDTH = 640
HEIGHT = 640
CHANNELS = 3
BYTES_PER_PIXEL = 3
FRAME_STORES = 3

VDMA_S2MM_DMACR = 0x30
VDMA_S2MM_DMASR = 0x34
VDMA_S2MM_VSIZE = 0xA0
VDMA_S2MM_HSIZE = 0xA4
VDMA_S2MM_STRIDE = 0xA8
VDMA_S2MM_SA1 = 0xAC
VDMA_S2MM_SA2 = 0xB0
VDMA_S2MM_SA3 = 0xB4

VDMA_CR_RS = 0x00000001
VDMA_CR_RESET = 0x00000004
VDMA_CR_CIRCULAR_PARK = 0x00000002


def find_ip(ip_dict, token):
    token = token.lower()
    matches = []
    for name, meta in ip_dict.items():
        text = " ".join(
            [
                name,
                str(meta.get("type", "")),
                str(meta.get("driver", "")),
                str(meta.get("fullpath", "")),
            ]
        ).lower()
        if token in text:
            matches.append((name, meta))
    return matches


def print_ip_summary(overlay):
    print("IP summary from .hwh:")
    for name in sorted(overlay.ip_dict.keys()):
        meta = overlay.ip_dict[name]
        print(
            "  {name}: type={type} phys_addr={addr} addr_range={rng}".format(
                name=name,
                type=meta.get("type"),
                addr=hex(meta.get("phys_addr", 0)),
                rng=hex(meta.get("addr_range", 0)),
            )
        )


def get_single_ip(overlay, token):
    matches = find_ip(overlay.ip_dict, token)
    if len(matches) != 1:
        names = [name for name, _ in matches]
        raise RuntimeError("Expected one IP matching %r, got %d: %s" % (token, len(matches), names))
    return matches[0]


def reset_s2mm(mmio):
    mmio.write(VDMA_S2MM_DMACR, VDMA_CR_RESET)
    deadline = time.time() + 1.0
    while time.time() < deadline:
        if (mmio.read(VDMA_S2MM_DMACR) & VDMA_CR_RESET) == 0:
            return
        time.sleep(0.001)
    raise TimeoutError("VDMA S2MM reset did not clear")


def decode_s2mm_status(status):
    names = []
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
    for bit, name in bits:
        if status & (1 << bit):
            names.append(name)
    return names


def program_vdma_s2mm(mmio, frames):
    line_bytes = WIDTH * BYTES_PER_PIXEL
    reset_s2mm(mmio)

    mmio.write(VDMA_S2MM_DMACR, VDMA_CR_RS | VDMA_CR_CIRCULAR_PARK)
    for offset, frame in zip([VDMA_S2MM_SA1, VDMA_S2MM_SA2, VDMA_S2MM_SA3], frames):
        mmio.write(offset, int(frame.physical_address))
    mmio.write(VDMA_S2MM_STRIDE, line_bytes)
    mmio.write(VDMA_S2MM_HSIZE, line_bytes)
    mmio.write(VDMA_S2MM_VSIZE, HEIGHT)

    status = mmio.read(VDMA_S2MM_DMASR)
    print("VDMA S2MM status:", hex(status), decode_s2mm_status(status))


def main():
    parser = argparse.ArgumentParser(description="Phase 1 PYNQ overlay bring-up helper")
    parser.add_argument("--bit", default=BIT_PATH, help="Path to phase1_ip_bd.bit on the PYNQ board")
    parser.add_argument(
        "--program-vdma",
        action="store_true",
        help="Program VDMA S2MM registers. Use after TPG/VPSS producer settings are understood.",
    )
    args = parser.parse_args()

    overlay = Overlay(args.bit)
    overlay.download()
    print("Loaded overlay:", args.bit)
    print_ip_summary(overlay)

    vdma_name, vdma_meta = get_single_ip(overlay, "axi_vdma")
    print("Selected VDMA:", vdma_name, hex(vdma_meta["phys_addr"]), hex(vdma_meta["addr_range"]))

    for token in ["v_tpg", "v_proc_ss"]:
        matches = find_ip(overlay.ip_dict, token)
        print("Matches for %s:" % token, [name for name, _ in matches])
        for name, _ in matches:
            obj = getattr(overlay, name.replace("/", "_"), None)
            if obj is not None and hasattr(obj, "register_map"):
                print("  register_map for", name)
                print(obj.register_map)

    frames = []
    for index in range(FRAME_STORES):
        frame = allocate(shape=(HEIGHT, WIDTH, CHANNELS), dtype=np.uint8)
        frame[:] = 0
        frame.flush()
        frames.append(frame)

    print("Allocated frames:")
    for index, frame in enumerate(frames):
        print("  frame%d:" % index, frame.shape, frame.dtype, hex(frame.physical_address))
    print("Expected RGB888 VDMA S2MM: hsize=%d vsize=%d stride=%d" % (WIDTH * 3, HEIGHT, WIDTH * 3))

    vdma_mmio = MMIO(vdma_meta["phys_addr"], vdma_meta["addr_range"])
    print("Initial VDMA S2MM status:", hex(vdma_mmio.read(VDMA_S2MM_DMASR)))

    if args.program_vdma:
        program_vdma_s2mm(vdma_mmio, frames)
        time.sleep(0.5)
        for index, frame in enumerate(frames):
            frame.invalidate()
            arr = np.asarray(frame)
            print("Frame%d check:" % index, arr.shape, arr.dtype)
            print("Frame%d sample pixels:" % index, arr[0, 0, :], arr[HEIGHT // 2, WIDTH // 2, :])
    else:
        print("VDMA not programmed. Re-run with --program-vdma after TPG/VPSS runtime setup is ready.")


if __name__ == "__main__":
    main()
