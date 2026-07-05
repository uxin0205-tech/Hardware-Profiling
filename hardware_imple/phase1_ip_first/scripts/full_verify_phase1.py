import ast
import hashlib
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
RESULTS = REPORTS / "phase1_full_verification_results.txt"


def log(lines, message):
    print(message)
    lines.append(message)


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(condition, lines, message):
    if condition:
        log(lines, "OK " + message)
        return 0
    log(lines, "FAIL " + message)
    return 1


def run_command(lines, args):
    log(lines, "RUN " + " ".join(str(a) for a in args))
    completed = subprocess.run(
        args,
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    for line in completed.stdout.splitlines():
        log(lines, "  " + line)
    return completed.returncode


def check_files(lines):
    errors = 0
    expected = [
        ("scripts/create_phase1_ip_bd.tcl", 1000),
        ("scripts/apply_phase1_bd_layout.tcl", 1000),
        ("scripts/run_apply_phase1_bd_layout.bat", 100),
        ("scripts/build_phase1_bitstream_nospace.tcl", 1000),
        ("scripts/run_build_phase1_bitstream_nospace.bat", 100),
        ("scripts/package_pynq_overlay.bat", 100),
        ("scripts/run_verify_phase1_contract.bat", 100),
        ("scripts/verify_phase1_contract.py", 1000),
        ("scripts/analyze_board_overlay_results.py", 1000),
        ("scripts/run_analyze_board_results.bat", 100),
        ("scripts/offline_board_overlay_test.py", 1000),
        ("scripts/run_offline_board_overlay_tests.bat", 100),
        ("scripts/run_board_overlay_preflight.ps1", 1000),
        ("scripts/run_board_overlay_smoke.ps1", 1000),
        ("scripts/run_board_overlay_verify.ps1", 1000),
        ("pynq/phase1_overlay_smoke.py", 100),
        ("pynq/phase1_overlay_bringup.py", 1000),
        ("pynq/phase1_board_overlay_verify.py", 1000),
        ("export/phase1_ip_bd.bit", 1000),
        ("export/phase1_ip_bd.hwh", 1000),
        ("export/phase1_ip_bd.xsa", 1000),
        ("export/pynq_overlay/phase1_ip_bd.bit", 1000),
        ("export/pynq_overlay/phase1_ip_bd.hwh", 1000),
        ("export/pynq_overlay/phase1_overlay_smoke.py", 100),
        ("export/pynq_overlay/phase1_overlay_bringup.py", 1000),
        ("export/pynq_overlay/phase1_board_overlay_verify.py", 1000),
        ("reports/build_phase1_bitstream_nospace.log", 1000),
    ]
    for rel, min_size in expected:
        path = ROOT / rel
        errors += require(path.exists(), lines, f"{rel} exists")
        if path.exists():
            errors += require(path.stat().st_size >= min_size, lines, f"{rel} size >= {min_size}")
    return errors


def check_powershell_scripts(lines):
    errors = 0
    for rel in [
        "scripts/run_board_overlay_preflight.ps1",
        "scripts/run_board_overlay_smoke.ps1",
        "scripts/run_board_overlay_verify.ps1",
    ]:
        text = (ROOT / rel).read_text(encoding="utf-8")
        errors += require("ssh.exe" in text, lines, rel + " uses ssh.exe")
        if "preflight" not in rel:
            errors += require("scp.exe" in text, lines, rel + " uses scp.exe")
            errors += require("phase1_board_overlay_verify.py" in text, lines, rel + " runs board verifier")
        else:
            errors += require("import pynq" in text, lines, rel + " checks pynq import")
            errors += require("TCP port 22" in text, lines, rel + " checks TCP 22")
    return errors


def check_python(lines):
    errors = 0
    for rel in [
        "scripts/verify_phase1_contract.py",
        "scripts/analyze_board_overlay_results.py",
        "scripts/offline_board_overlay_test.py",
        "pynq/phase1_overlay_smoke.py",
        "pynq/phase1_overlay_bringup.py",
        "pynq/phase1_board_overlay_verify.py",
        "export/pynq_overlay/phase1_overlay_smoke.py",
        "export/pynq_overlay/phase1_overlay_bringup.py",
        "export/pynq_overlay/phase1_board_overlay_verify.py",
    ]:
        path = ROOT / rel
        try:
            ast.parse(path.read_text(encoding="utf-8"))
            log(lines, "OK Python AST " + rel)
        except Exception as exc:
            errors += 1
            log(lines, "FAIL Python AST %s: %s" % (rel, exc))
    return errors


def check_markdown_chinese(lines):
    errors = 0
    md_files = list((ROOT / "docs").glob("*.md")) + list((ROOT / "reports").glob("*.md"))
    errors += require(len(md_files) > 0, lines, "Markdown files discovered")
    for path in sorted(md_files):
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT).as_posix()
        errors += require(any("\u4e00" <= ch <= "\u9fff" for ch in text), lines, rel + " contains Chinese prose")
    return errors


def check_log_markers(lines):
    errors = 0
    log_path = ROOT / "reports" / "build_phase1_bitstream_nospace.log"
    text = log_path.read_text(encoding="utf-8", errors="replace")
    for token in [
        "PHASE1_IP_BD_VALIDATE_PASS",
        "Bitgen Completed Successfully.",
        "write_bitstream completed successfully",
        "PHASE1_BITSTREAM_EXPORT_DONE",
    ]:
        errors += require(token in text, lines, "Vivado log marker " + token)
    errors += require("ERROR:" not in text, lines, "Vivado no ERROR marker")
    errors += require("CRITICAL WARNING:" not in text, lines, "Vivado no CRITICAL WARNING marker")
    return errors


def check_package_consistency(lines):
    errors = 0
    pairs = [
        ("export/phase1_ip_bd.bit", "export/pynq_overlay/phase1_ip_bd.bit"),
        ("export/phase1_ip_bd.hwh", "export/pynq_overlay/phase1_ip_bd.hwh"),
        ("pynq/phase1_overlay_smoke.py", "export/pynq_overlay/phase1_overlay_smoke.py"),
        ("pynq/phase1_overlay_bringup.py", "export/pynq_overlay/phase1_overlay_bringup.py"),
        ("pynq/phase1_board_overlay_verify.py", "export/pynq_overlay/phase1_board_overlay_verify.py"),
    ]
    for a, b in pairs:
        pa = ROOT / a
        pb = ROOT / b
        same = pa.exists() and pb.exists() and sha256_file(pa) == sha256_file(pb)
        errors += require(same, lines, f"package copy matches {a} -> {b}")
    return errors


def check_hwh_contract(lines):
    errors = 0
    hwh = ROOT / "export" / "phase1_ip_bd.hwh"
    root = ET.parse(hwh).getroot()
    addresses = {}
    for mem in root.findall(".//MEMRANGE"):
        if mem.attrib.get("MEMTYPE") == "REGISTER":
            addresses[mem.attrib.get("INSTANCE")] = mem.attrib.get("BASEVALUE")
    expected = {
        "axi_vdma_0": "0xA0000000",
        "v_tpg_0": "0xA0010000",
        "v_proc_ss_0": "0xA0100000",
    }
    for name, base in expected.items():
        errors += require(addresses.get(name) == base, lines, f"HWH address {name}={base}")
    return errors


def main():
    REPORTS.mkdir(exist_ok=True)
    lines = []
    errors = 0
    log(lines, "PHASE1_FULL_VERIFICATION_START")
    log(lines, "ROOT " + str(ROOT))

    package_script = ROOT / "scripts" / "package_pynq_overlay.bat"
    contract_script = ROOT / "scripts" / "run_verify_phase1_contract.bat"
    errors += require(package_script.exists(), lines, "package script exists")
    errors += require(contract_script.exists(), lines, "contract script exists")
    if errors == 0:
        errors += require(run_command(lines, [str(package_script)]) == 0, lines, "package script exit 0")
        errors += require(run_command(lines, [str(contract_script)]) == 0, lines, "contract verifier exit 0")

    offline_script = ROOT / "scripts" / "run_offline_board_overlay_tests.bat"
    errors += require(offline_script.exists(), lines, "offline board overlay test script exists")
    if offline_script.exists():
        errors += require(run_command(lines, [str(offline_script)]) == 0, lines, "offline board overlay tests exit 0")

    errors += check_files(lines)
    errors += check_python(lines)
    errors += check_powershell_scripts(lines)
    errors += check_markdown_chinese(lines)
    errors += check_log_markers(lines)
    errors += check_package_consistency(lines)
    errors += check_hwh_contract(lines)

    layout_doc = ROOT / "docs" / "block_design_ip_guide.md"
    errors += require(layout_doc.exists(), lines, "block design IP guide exists")
    if layout_doc.exists():
        text = layout_doc.read_text(encoding="utf-8", errors="replace")
        for token in ["TPG", "VPSS", "VDMA", "AXI4-Stream", "AXI4-Lite", "regenerate_bd_layout"]:
            errors += require(token in text, lines, "block design IP guide mentions " + token)

    runtime_doc = ROOT / "docs" / "runtime_vpss_vdma_yolo_guide.md"
    errors += require(runtime_doc.exists(), lines, "runtime VPSS VDMA YOLO guide exists")
    if runtime_doc.exists():
        text = runtime_doc.read_text(encoding="utf-8", errors="replace")
        for token in ["runtime", "VPSS", "VDMA", "DDR", "allocate", "physical_address", "invalidate", "YOLO"]:
            errors += require(token in text, lines, "runtime guide mentions " + token)

    offline_log = ROOT / "reports" / "offline_board_tests" / "offline_board_overlay_test_results.txt"
    if offline_log.exists():
        offline_text = offline_log.read_text(encoding="utf-8", errors="replace")
        errors += require("PHASE1_OFFLINE_BOARD_TEST_PASS" in offline_text, lines, "offline board overlay test marker pass")
    else:
        errors += require(False, lines, "offline board overlay test log exists")

    log(lines, "INFO board_gate PYNQ board-side DDR frame content remains unverified on this host")
    if errors:
        log(lines, "PHASE1_FULL_VERIFICATION_FAIL errors=%d" % errors)
    else:
        log(lines, "PHASE1_FULL_VERIFICATION_PASS")
    RESULTS.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
