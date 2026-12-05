#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""CLYPS Multi: the active track moves on its own only while a Multi is built (route A, OT DEMO; the author,
2026-12-05). Building it still selects each added track; once it exists, bringing it back ([CUE] tap) leaves the active
track where you left it -- a non-member or another member, with the Multi hidden or Clyps closed meanwhile.

Route A's key events do not pass the UI loop's tail, where the old move to a member lived (ut_pat -> cl_gview: the
newest member), so this checks the key handlers only; the tail's side is checked on the unit.

  python3 tools/check_clyps_multi_last.py IMAGE MAP   (MAP: patch_clyps_dram symbols cl_open, cl_grp)"""
import json, os, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
img = str(pathlib.Path(sys.argv[1]).resolve()); mp = sys.argv[2]
m = json.load(open(mp))["symbols"]["patch_clyps_dram"]
cl = {k: int(v, 16) if isinstance(v, str) else v for k, v in m.items()}
os.chdir(OCTABAM); sys.path.insert(0, str(OCTABAM / "tools")); import toolpath  # noqa
sys.path.insert(0, str(OCTABAM / "tools" / "emu")); import emu_rtos as er
card, staged = er.stage_project(str(pathlib.Path("~/Desktop/OT Backup/KYOTI/OT DEMO").expanduser()), "OCTABAM", "OT DEMO",
                                tree=f"out/_emu_multi_last_{os.getpid()}")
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
def cuetap(): key(CUE, 1, ms=40); key(CUE, 0)
PTN, BANK, NO, CUE = 0x2E, 0x2F, 0x32, 0x2A
TRK = lambda n: 0x10 + n - 1                          # TRACK n (1..8)
fails = []
def check(c, w):
    print(f"   {'ok  ' if c else 'FAIL'} {w}", flush=True)
    if not c: fails.append(w)
op = lambda: rd(cl["cl_open"], 1); grp = lambda: rd(cl["cl_grp"], 2)
act = lambda: (rd(0x80000000, 1) & 7) + 1 + (8 if rd(0x80000012, 4) else 0)   # T1..8 (MIDI 9..16)
def openc(): key(PTN, 1); key(BANK, 1); key(BANK, 0); key(PTN, 0)
rt.run(ms=300); tap(NO)                               # the SET DATE/TIME dialog
tap(TRK(2)); openc(); check(op() == 1 and act() == 2, f"Clyps open on T2 ({act()})")
print("build: [CUE] + T1 + T3 + T5")
key(CUE, 1)
for n in (1, 3, 5):
    key(TRK(n), 1); key(TRK(n), 0)
    check(act() == n, f"adding T{n} selects it ({act()})")
key(CUE, 0)
check(grp() == 0b10101, f"the Multi T1 + T3 + T5 shows ({grp():#x})")
print("in the Multi: TRACK 3; [CUE] tap (hidden); TRACK 2 (not a member); [CUE] tap")
tap(TRK(3)); check(act() == 3, f"T3 active in the Multi ({act()})")
cuetap(); check(grp() == 0 and act() == 3, f"hidden, T3 still ({act()})")
tap(TRK(2)); check(act() == 2, f"T2 active, the Multi hidden ({act()})")
cuetap(); check(grp() == 0b10101 and act() == 2, f"back: T2 stays active (not a member) ({act()})")
print("with the Multi showing on T2: TRACK 4 (not a member: nothing), TRACK 5 (a member)")
tap(TRK(4)); check(act() == 2, f"T4's key does nothing, T2 stays ({act()})")
tap(TRK(5)); check(act() == 5, f"T5 active ({act()})")
print("hidden; TRACK 1 (a member); [CUE] tap")
cuetap(); tap(TRK(1)); check(grp() == 0 and act() == 1, f"T1 active, the Multi hidden ({act()})")
cuetap(); check(grp() == 0b10101 and act() == 1, f"back: T1 stays ({act()})")
print("[NO] [NO] (Clyps closed); TRACK 4; reopen; [CUE] tap")
tap(NO); tap(NO); check(op() == 0, "Clyps closed")
tap(TRK(4)); check(act() == 4, f"T4 active, Clyps closed ({act()})")
openc(); check(op() == 1 and grp() == 0 and act() == 4, f"reopened on T4, no Multi ({act()})")
cuetap(); check(grp() == 0b10101 and act() == 4, f"back: T4 stays ({act()})")
print("building again: [CUE] + T1 (out: the view moves to a member), [CUE] + T6 (in: selected)")
key(CUE, 1); key(TRK(1), 1); key(TRK(1), 0); key(CUE, 0)
check(grp() == 0b10100 and act() in (3, 5), f"T1 out: a member active ({grp():#x}, T{act()})")
key(CUE, 1); key(TRK(6), 1); key(TRK(6), 0); key(CUE, 0)
check(grp() == 0b110100 and act() == 6, f"T6 in: T6 active ({grp():#x}, T{act()})")
cuetap(); tap(TRK(2)); cuetap()
check(grp() == 0b110100 and act() == 2, f"hidden, T2, back: T2 stays ({act()})")
tap(NO); tap(NO)
print("ALL GOOD" if not fails else f"FAILED: {fails}")
sys.exit(1 if fails else 0)
