#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""CLYPS C2-AI check (route A, OT DEMO): [NO] with the Multi showing hides it, as a [CUE] tap does, and Clyps stays
open; a second [NO] closes Clyps. Reopened, Clyps shows no Multi; a [CUE] tap brings the remembered one back. A lone
[NO] without a Multi closes Clyps at once.

  python3 tools/check_clyps_multi_no.py IMAGE MAP   (MAP: patch_clyps_dram symbols cl_open, cl_grp, cl_gsave)"""
import json, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
img = str(pathlib.Path(sys.argv[1]).resolve()); mp = sys.argv[2]
m = json.load(open(mp))["symbols"]["patch_clyps_dram"]
cl = {k: int(v, 16) if isinstance(v, str) else v for k, v in m.items()}
os.chdir(OCTABAM); sys.path.insert(0, str(OCTABAM / "tools")); import toolpath  # noqa
sys.path.insert(0, str(OCTABAM / "tools" / "emu")); import emu_rtos as er
card, staged = er.stage_project(str(pathlib.Path("~/Desktop/OT Backup/KYOTI/OT DEMO").expanduser()), "OCTABAM", "OT DEMO",
                                tree=f"out/_emu_c2ai_multi_{os.getpid()}")
r, rt = er.attach(img, card, ips=3990.0, pit_clock_hz=264e6, quantum=4096, step_quantum=32, tick=True)
if not rt.gate_m6a()[0]:
    rt.run(ms=1000, until=lambda x: x.gate_m6a()[0])
rt.load_project_live("OCTABAM", staged, run_ms=6000)
u = rt.uc
rd = lambda ad, n: int.from_bytes(bytes(u.mem_read(ad, n)), "big")
def callm(addr, *args, budget=4_000_000):
    rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
    sp0 = u.reg_read(er.eb.UC_M68K_REG_A7); r_ = rt.call_as_main(addr, args=args, budget=budget)
    u.reg_write(er.eb.UC_M68K_REG_A7, sp0); return r_
def key(code, ev, ms=60):
    if ev and 0x10 <= code <= 0x17: u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
    callm(0x40031734, code, ev); rt.run(ms=ms)
def tap(code): key(code, 1); key(code, 0)
PTN, BANK, NO, CUE = 0x2E, 0x2F, 0x32, 0x2A
fails = []
def check(c, w):
    print(f"   {'ok  ' if c else 'FAIL'} {w}", flush=True)
    if not c: fails.append(w)
op = lambda: rd(cl["cl_open"], 1); grp = lambda: rd(cl["cl_grp"], 2)
def openc(): key(PTN, 1); key(BANK, 1); key(BANK, 0); key(PTN, 0)
rt.run(ms=300); tap(NO)                               # the SET DATE/TIME dialog
openc(); check(op() == 1, "Clyps open")
key(CUE, 1); key(0x10, 1); key(0x10, 0); key(0x11, 1); key(0x11, 0); key(CUE, 0)   # [CUE] + T1 + T2: a Multi
check(grp() == 0b11, f"the Multi T1 + T2 shows ({grp():#x})")
tap(NO)
check(op() == 1, "first [NO]: Clyps stays open")
check(grp() == 0 and rd(cl["cl_gsave"], 2) == 0b11, f"first [NO]: the Multi hidden, remembered ({grp():#x}, {rd(cl['cl_gsave'], 2):#x})")
tap(NO)
check(op() == 0, "second [NO]: Clyps closed")
openc(); check(op() == 1 and grp() == 0, "reopened: no Multi")
key(CUE, 1, ms=40); key(CUE, 0)                      # a [CUE] tap
check(grp() == 0b11, f"[CUE] tap: the remembered Multi back ({grp():#x})")
key(CUE, 1, ms=40); key(CUE, 0)
check(grp() == 0 and op() == 1, "[CUE] tap again: hidden, Clyps open")
tap(NO); check(op() == 0, "no Multi: one [NO] closes Clyps")
print("ALL GOOD" if not fails else f"FAILED: {fails}")
sys.exit(1 if fails else 0)
