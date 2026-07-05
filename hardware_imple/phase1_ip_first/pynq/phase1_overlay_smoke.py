from pynq import Overlay, allocate
import numpy as np


BIT_PATH = "/home/xilinx/phase1_overlay/phase1_ip_bd.bit"
WIDTH = 640
HEIGHT = 640
CHANNELS = 3
BYTES_PER_PIXEL = 3


def main():
    overlay = Overlay(BIT_PATH)
    overlay.download()

    print("Loaded overlay:", BIT_PATH)
    print("IP names from .hwh:")
    for name in sorted(overlay.ip_dict.keys()):
        print("  ", name)

    frame = allocate(shape=(HEIGHT, WIDTH, CHANNELS), dtype=np.uint8)
    frame[:] = 0
    frame.flush()

    print("Allocated frame:")
    print("  shape:", frame.shape)
    print("  dtype:", frame.dtype)
    print("  physical_address:", hex(frame.physical_address))
    print("Expected VDMA S2MM settings:")
    print("  hsize bytes:", WIDTH * BYTES_PER_PIXEL)
    print("  vsize lines:", HEIGHT)
    print("  stride bytes:", WIDTH * BYTES_PER_PIXEL)

    print("")
    print("Next manual steps:")
    print("  1. Use overlay.ip_dict names to locate TPG, VPSS, and VDMA.")
    print("  2. Program VPSS output to 640x640 RGB888.")
    print("  3. Program VDMA S2MM frame address to frame.physical_address.")
    print("  4. Start VDMA S2MM, VPSS, then TPG.")
    print("  5. Invalidate frame and check np.asarray(frame).shape == (640, 640, 3).")


if __name__ == "__main__":
    main()
