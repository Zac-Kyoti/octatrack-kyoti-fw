#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""The last VARISPEED / VARISPEED_EMUS FINAL that parked PTCH (and EMUS's TSNS) in NEIGHBOR's page bytes:
9b2e35a (2026-10-23, VRG2; KYOTI V1.6 / V1.7 carry the same unit). Projects saved by it, or by any older
build, are what rp_migrate's old-park path reads; tools/varispeed_quan_entry_test.py's final_vari /
final_off cases save a project with this build and load it into the image under test.

    python3 tools/varispeed_old_final.py        -> out/vari_old/mainos_varispeed_9b2e35a.bin (+ _emus)

Built from git in a detached scratch worktree (removed afterwards), each image checked against the FINAL pin
it had then (its own builder's seal). Already built: nothing to do."""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "9b2e35a"
OUT = ROOT / "out/vari_old"
IMAGES = {False: OUT / f"mainos_varispeed_{COMMIT}.bin", True: OUT / f"mainos_varispeed_emus_{COMMIT}.bin"}
PINS = {False: "ce4f769602d1231a", True: "dbf8cd68cf2180db"}     # the FINAL images' sha256 at 9b2e35a


def primary():
    out = subprocess.check_output(["git", "-C", str(ROOT), "worktree", "list", "--porcelain"], text=True)
    return Path(out.splitlines()[0].split(" ", 1)[1])


def build():
    if all(p.exists() for p in IMAGES.values()):
        return IMAGES
    import hashlib
    src = ROOT / "out/vari_old_src"
    prim = primary()
    if not src.exists():
        subprocess.check_call(["git", "-C", str(ROOT), "worktree", "add", "-q", "--detach", str(src), COMMIT])
        for d in ("vendor", "downloads", "ghidra_project"):
            if (prim / d).exists():
                (src / d).symlink_to(prim / d)
        (src / "out").mkdir(exist_ok=True)
        (src / "out/raw").symlink_to(prim / "out/raw")
        (src / "refs").mkdir(exist_ok=True)
        for r in (prim / "refs").iterdir():
            if r.is_dir() and not (src / "refs" / r.name).exists():
                (src / "refs" / r.name).symlink_to(r.resolve())
    OUT.mkdir(parents=True, exist_ok=True)
    for vem, builder, img in ((False, "build_varispeed.py", "mainos_varispeed.bin"),
                              (True, "build_varispeed_emus.py", "mainos_varispeed_emus.bin")):
        subprocess.run([sys.executable, f"tools/{builder}"], cwd=src, check=True, capture_output=True)
        data = (src / "out" / img).read_bytes()
        if not hashlib.sha256(data).hexdigest().startswith(PINS[vem]):
            sys.exit(f"{builder} at {COMMIT} did not rebuild its FINAL ({hashlib.sha256(data).hexdigest()[:16]})")
        IMAGES[vem].write_bytes(data)
    subprocess.check_call(["git", "-C", str(ROOT), "worktree", "remove", "--force", str(src)])
    shutil.rmtree(src, ignore_errors=True)
    return IMAGES


if __name__ == "__main__":
    for vem, p in build().items():
        print(("VARISPEED_EMUS " if vem else "VARISPEED      ") + str(p))
