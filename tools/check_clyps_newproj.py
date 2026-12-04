#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""CLYPS C2-AG / C2-AH check (route A), a real project load (OT DEMO):
  load      no temp save (C2-AH: the originals retake never fills them); TRACK1 + [NO] says SAVE FIRST!, loads nothing
  temp      TRACK1 + [YES] saves, TRACK1 + [NO] then reloads it
  saveas    SAVE AS NEW's hook (cl_hsan, at stock's 0x40085078 `jsr 0x4000fa98(0xffff, 0)`, d2 = 1), Clyps open: the
            originals retaken (a name made since is in the snapshot), no temp save; C2-AI: the open view refreshed by
            the sys task without a key (cl_refresh ran at its loop tail, cl_rfq served)
  newproj   stock's empty-project routine 0x400909d8 (PROJECT > CHANGE > <CREATE EMPTY PROJECT>, case 0x40085170) with
            names and a temp save in place: no names, no temp save, TRACK1 + [NO] says SAVE FIRST!

  python3 tools/check_clyps_newproj.py IMAGE MAP   (MAP: a build map whose patch_clyps_dram symbols include NAMES,
      SNAMES, NAMESNAP, NAME_W, cl_svalid, cl_namesok, cl_s_savef2, cl_snapok, cl_nproj, cl_hsan)"""
import json, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
img = str(pathlib.Path(sys.argv[1]).resolve()); mp = sys.argv[2]
m = json.load(open(mp))["symbols"]["patch_clyps_dram"]
cl = {k: int(v, 16) if isinstance(v, str) else v for k, v in m.items()}
os.chdir(OCTABAM); sys.path.insert(0, str(OCTABAM / "tools")); import toolpath  # noqa
sys.path.insert(0, str(OCTABAM / "tools" / "emu")); import emu_rtos as er
card, staged = er.stage_project(str(pathlib.Path("~/Desktop/OT Backup/KYOTI/OT DEMO").expanduser()), "OCTABAM", "OT DEMO",
                                tree=f"out/_emu_c2ag_np_{os.getpid()}")
r, rt = er.attach(img, card, ips=3990.0, pit_clock_hz=264e6, quantum=4096, step_quantum=32, tick=True)
if not rt.gate_m6a()[0]:
    rt.run(ms=1000, until=lambda x: x.gate_m6a()[0])
rt.load_project_live("OCTABAM", staged, run_ms=6000)
u = rt.uc
rd = lambda ad, n: int.from_bytes(bytes(u.mem_read(ad, n)), "big")
notes = []
u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: notes.append(rd(u.reg_read(er.eb.UC_M68K_REG_A7) + 4, 4)),
           begin=0x4005A2B8, end=0x4005A2B8)
def callm(addr, *args, budget=4_000_000):
    rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
    sp0 = u.reg_read(er.eb.UC_M68K_REG_A7); r_ = rt.call_as_main(addr, args=args, budget=budget)
    u.reg_write(er.eb.UC_M68K_REG_A7, sp0); return r_
def key(code, ev):
    if ev and 0x10 <= code <= 0x17: u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
    callm(0x40031734, code, ev); rt.run(ms=60)
fails = []
def check(c, w):
    print(f"   {'ok  ' if c else 'FAIL'} {w}", flush=True)
    if not c: fails.append(w)
rt.run(ms=300); key(0x32, 1); key(0x32, 0)          # the SET DATE/TIME dialog
NW = cl["NAME_W"]; NB = (4096 * NW + 16 * NW + 4096 * NW)
sv = lambda: bytes(u.mem_read(cl["cl_svalid"], 16))
def tno(what, expect_first):
    n0 = len(notes)
    key(0x10, 1); key(0x32, 1); key(0x32, 0); key(0x10, 0)          # TRACK1 + [NO]
    got = notes[n0:]
    if expect_first:
        check(got == [cl["cl_s_savef2"]] and sv()[0] == 0, f"{what}: TRACK1 + [NO] -> one toast, SAVE FIRST!, nothing loaded ({[hex(x) for x in got]})")
    else:
        check(len(got) == 1 and got[0] != cl["cl_s_savef2"], f"{what}: TRACK1 + [NO] reloads the temp save")
def tyes():
    key(0x10, 1); key(0x31, 1); key(0x31, 0); key(0x10, 0)          # TRACK1 + [YES]
    check(sv()[0] == 1, "TRACK1 + [YES]: T1 temp saved")
print("load", flush=True)
check(sv() == b"\0" * 16, f"after the load: no temp save {sv().hex()}")
tno("after the load", True)
print("temp", flush=True)
tyes(); tno("after TRACK1 + [YES]", False)
print("saveas", flush=True)
u.mem_write(cl["NAMES"] + 2 * NW, b"SAVEAS\0\0\0\0")             # a name made since the load (bank A, pattern 1, T3)
check(bytes(u.mem_read(cl["NAMESNAP"] + 2 * NW, 6)) != b"SAVEAS", "before: not in the originals")
AI = "cl_rfpost" in cl or bool(os.environ.get("NP_FORCE_AI"))   # NP_FORCE_AI=1: the C2-AI step on an older image (expect FAIL)
if AI:
    key(0x2E, 1); key(0x2F, 1); key(0x2F, 0); key(0x2E, 0)     # [PTN] + [BANK]: Clyps open
    check(rd(cl["cl_open"], 1) == 1, "Clyps open")
    refs = []
    u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: refs.append(ad), begin=cl["cl_refresh"], end=cl["cl_refresh"])
rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
u.reg_write(er.eb.UC_M68K_REG_D2, 1)
callm(cl["cl_hsan"], 0xFFFF, 0, budget=40_000_000)
if AI:
    n_at = len(refs)
    rt.run(ms=300)                                           # no key: only the posted message can reach the tail
    check(n_at == 0 and len(refs) >= 1 and rd(cl["cl_rfq"], 1) == 0,
          f"SAVE AS NEW: the open view refreshed by the sys task, no key (cl_refresh {n_at} in the hook, {len(refs)} after)")
    key(0x32, 1); key(0x32, 0)                               # [NO]: Clyps closes
check(bytes(u.mem_read(cl["NAMESNAP"] + 2 * NW, 6)) == b"SAVEAS", "SAVE AS NEW: the originals retaken (the new name in them)")
check(rd(cl["cl_snapok"], 2) == 0xFFFF, "SAVE AS NEW: every bank's originals")
check(sv() == b"\0" * 16, f"SAVE AS NEW: no temp save {sv().hex()}")
tno("after SAVE AS NEW", True)
print("newproj", flush=True)
tyes()
u.mem_write(cl["NAMES"] + 2 * NW, b"BASS1\0\0\0\0\0")
u.mem_write(cl["SNAMES"] + 2 * NW, b"BASS1\0\0\0\0\0")
np0 = rd(cl["cl_nproj"], 1)
callm(0x400909D8, budget=40_000_000)                 # stock's empty project (its reset -> cl_rstall -> cl_rsdram)
rt.run(ms=500)
nm = bytes(u.mem_read(cl["NAMES"], NB))
check(not any(nm), f"names (every sequence's, the saved ones', the snapshot) all gone ({sum(1 for b in nm if b)} bytes set)")
check(sv() == b"\0" * 16, f"no temp save {sv().hex()}")
check(rd(cl["cl_namesok"], 1) == 1, "names usable")
check(rd(cl["cl_snapok"], 2) == 0xFFFF, f"originals taken for every bank ({rd(cl['cl_snapok'], 2):#x})")
check(rd(cl["cl_nproj"], 1) == np0 + 1, "counted as a project")
tno("in the new project", True)
tyes(); tno("in the new project, after TRACK1 + [YES]", False)
print("ALL GOOD" if not fails else f"FAILED: {fails}")
sys.exit(1 if fails else 0)
