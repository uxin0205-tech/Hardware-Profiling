import sys
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TCL = ROOT / "scripts" / "create_phase1_ip_bd.tcl"
HWH = ROOT / "export" / "phase1_ip_bd.hwh"
EXPORT = ROOT / "export"
PACKAGE = EXPORT / "pynq_overlay"


def fail(msg):
    print("FAIL:", msg)
    return 1


def require_file(path, min_size=1):
    if not path.exists():
        return fail("missing file %s" % path)
    if path.stat().st_size < min_size:
        return fail("file too small %s" % path)
    print("OK file:", path, path.stat().st_size)
    return 0


def require_text(text, token, label):
    if token not in text:
        return fail("missing %s token: %s" % (label, token))
    print("OK token:", label)
    return 0


def prop(node, name):
    for item in node.findall("PROPERTY"):
        if item.attrib.get("NAME") == name:
            return item.attrib.get("VALUE")
    return None


def parse_hwh_addresses():
    root = ET.parse(HWH).getroot()
    addresses = {}
    for mem in root.findall(".//MEMRANGE"):
        if mem.attrib.get("MEMTYPE") != "REGISTER":
            continue
        inst = mem.attrib.get("INSTANCE")
        base = mem.attrib.get("BASEVALUE")
        high = mem.attrib.get("HIGHVALUE")
        if inst and base:
            addresses[inst] = (base, high)
    return addresses


def parse_vdma_offsets():
    root = ET.parse(HWH).getroot()
    mod = root.find(".//MODULE[@FULLNAME='/axi_vdma_0']")
    if mod is None:
        return {}
    offsets = {}
    for reg in mod.findall(".//REGISTER"):
        offsets[reg.attrib.get("NAME")] = prop(reg, "ADDRESS_OFFSET")
    return offsets


def main():
    errors = 0

    for path, min_size in [
        (TCL, 1000),
        (HWH, 1000),
        (EXPORT / "phase1_ip_bd.bit", 1000),
        (EXPORT / "phase1_ip_bd.hwh", 1000),
        (EXPORT / "phase1_ip_bd.xsa", 1000),
        (PACKAGE / "phase1_ip_bd.bit", 1000),
        (PACKAGE / "phase1_ip_bd.hwh", 1000),
        (PACKAGE / "phase1_overlay_smoke.py", 100),
        (PACKAGE / "phase1_overlay_bringup.py", 100),
    ]:
        errors += require_file(path, min_size)

    if errors:
        print("PHASE1_CONTRACT_FAIL")
        return 1

    tcl = TCL.read_text(encoding="utf-8")
    for token, label in [
        ("CONFIG.MAX_DATA_WIDTH {8}", "TPG 8-bit component"),
        ("CONFIG.NUM_VIDEO_COMPONENTS {3}", "TPG 3 components"),
        ("CONFIG.TDATA_NUM_BYTES {3}", "AXIS RGB888 3 bytes"),
        ("CONFIG.C_MAX_DATA_WIDTH {8}", "VPSS 8-bit component"),
        ("CONFIG.C_NUM_VIDEO_COMPONENTS {3}", "VPSS 3 components"),
        ("CONFIG.C_SAMPLES_PER_CLK {1}", "VPSS 1 sample/clock"),
        ("CONFIG.c_include_s2mm {1}", "VDMA S2MM enabled"),
        ("CONFIG.c_include_mm2s {0}", "VDMA MM2S disabled"),
        ("CONFIG.c_num_fstores {3}", "VDMA frame stores"),
        ("M_AXI_HPM0_FPD", "PS AXI-Lite master path"),
        ("S_AXI_HPC0_FPD", "PS DDR HPC path"),
        ("v_tpg_0/m_axis_video", "TPG stream output"),
        ("v_proc_ss_0/m_axis", "VPSS stream output"),
        ("axi_vdma_0/S_AXIS_S2MM", "VDMA stream sink"),
    ]:
        errors += require_text(tcl, token, label)

    addresses = parse_hwh_addresses()
    expected = {
        "axi_vdma_0": "0xA0000000",
        "v_tpg_0": "0xA0010000",
        "v_proc_ss_0": "0xA0100000",
    }
    for inst, base in expected.items():
        got = addresses.get(inst, (None, None))[0]
        if got != base:
            errors += fail("address mismatch %s expected %s got %s" % (inst, base, got))
        else:
            print("OK address:", inst, got)

    offsets = parse_vdma_offsets()
    expected_offsets = {
        "S2MM_VDMACR": "0x30",
        "S2MM_VDMASR": "0x34",
        "S2MM_VSIZE": "0xA0",
        "S2MM_HSIZE": "0xA4",
        "S2MM_FRMDLY_STRIDE": "0xA8",
        "S2MM_SA1": "0xAC",
        "S2MM_SA2": "0xB0",
        "S2MM_SA3": "0xB4",
    }
    for reg, off in expected_offsets.items():
        got = offsets.get(reg)
        if got != off:
            errors += fail("VDMA offset mismatch %s expected %s got %s" % (reg, off, got))
        else:
            print("OK VDMA offset:", reg, got)

    print("INFO runtime_contract: PYNQ must program VPSS output 640x640 RGB888")
    print("INFO runtime_contract: VDMA S2MM VSIZE=640 HSIZE=1920 STRIDE=1920")
    print("INFO runtime_contract: VDMA S2MM frame stores=3, SA1/SA2/SA3 use three 640x640x3 buffers")
    print("INFO board_gate: DDR frame content is not proven until PYNQ board run")

    if errors:
        print("PHASE1_CONTRACT_FAIL")
        return 1
    print("PHASE1_CONTRACT_PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
