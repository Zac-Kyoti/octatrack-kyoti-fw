#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""The author's reference for CLYPS' octabam unit: tools/clyps/patch_clyps.s linked as octabam's oracle
links a DRAM unit (tools/build/build_bus.py `_link`): m68k-elf-as -mcpu=54455 with the unit's declared
defsyms and its remix.inc (clyps_reload.s's text) on the include path, m68k-elf-ld -Ttext=REF_AT with the
same defsyms, objcopy -O binary. Prints the size, the sha256 and CL_BSS_OCTABAM (the DramRegion's size) of both
forms (alone, and with BLACKPYRAMIDS_303: DEFSYMS_BP), and checks them against REFERENCE / REFERENCE_BP / BSS_SIZE.

    python3 octabam-modules/clyps/reference.py
"""
import hashlib
import pathlib
import runpy
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / "tools/clyps/patch_clyps.s"
INC = ROOT / "tools/clyps/clyps_reload.s"


def link(at, defsyms):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "remix.inc").write_text(INC.read_text())
        defs = [x for n, v in defsyms for x in ("--defsym", f"{n}=0x{v:x}")]
        o, e, b = d / "u.o", d / "u.elf", d / "u.bin"
        subprocess.run(["m68k-elf-as", "-mcpu=54455", "-I", d, *defs, "-o", o, SRC], check=True)
        subprocess.run(["m68k-elf-ld", f"-Ttext=0x{at:x}", *[f"--defsym={n}=0x{v:x}" for n, v in defsyms],
                        "-o", e, o], check=True, capture_output=True)
        subprocess.run(["m68k-elf-objcopy", "-O", "binary", e, b], check=True)
        nm = subprocess.run(["m68k-elf-nm", e], capture_output=True, text=True, check=True).stdout
        syms = {f[2]: int(f[0], 16) for f in (l.split() for l in nm.splitlines()) if len(f) == 3}
        return b.read_bytes(), syms


def main():
    m = runpy.run_path(str(HERE / "manifest.py"), run_name="clyps_reference")
    bad = []
    for label, defs, (at, want) in (("REFERENCE", m["DEFSYMS"], m["REFERENCE"]),
                                    ("REFERENCE_BP", m["DEFSYMS_BP"], m["REFERENCE_BP"])):
        raw, syms = link(at, defs)
        got = hashlib.sha256(raw).hexdigest()
        bss = syms["CL_BSS_OCTABAM"]
        print(f"CLYPS octabam unit ({label}): {len(raw)} B linked at 0x{at:08x}, sha256 {got}; "
              f"CL_BSS_OCTABAM {bss} (0x{bss:x})")
        if got != want:
            bad.append(f"{label} sha256 is {want}")
        if bss != m["BSS_SIZE"]:
            bad.append(f"BSS_SIZE is {m['BSS_SIZE']}")
    if bad:
        sys.exit("manifest.py is stale: " + "; ".join(bad))
    print("manifest.py matches")

if __name__ == "__main__":
    main()
