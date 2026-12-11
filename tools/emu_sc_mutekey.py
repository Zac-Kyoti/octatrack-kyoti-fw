#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""MUTED SC KEY (patch_sidechain.s, SC_MUTEKEY): run sc_mutekey, get_sckey and set_sckey straight
from a KYOTI image under Unicorn (cfv4e) against voice-record fixtures.

sc_mutekey is entered as the frame builder's detour at 0x4000d0e4 would enter it; the stock record
writer it replays (0x40004bd4) is stubbed, and the run stops at its return address 0x4000d0ea.
Checked: the setting (only exactly 1 = DUCKS empty), mute and solo (stock's rule: not soloed and muted,
or any solo), FX1 and FX2, both pings, KEY OFF / out of range, other effects, the KGN byte written as
exactly 0x80 (not OR'd), registers and stack intact, and the row's getter/setter (both copies of the
setting written).

usage: tools/emu_sc_mutekey.py [out/KYOTI/mainos_kyoti_v1.8bc.bin [its _map.json]]"""
import json, pathlib, struct, sys
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import (UC_M68K_REG_A7, UC_M68K_REG_PC, UC_CPU_M68K_CFV4E,
                                UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3,
                                UC_M68K_REG_D4, UC_M68K_REG_A0, UC_M68K_REG_A1)

ROOT = pathlib.Path(__file__).resolve().parent.parent
img_path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "out/KYOTI/mainos_kyoti_v1.8bc.bin")
map_path = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else
                        str(img_path).replace("mainos_", "").replace(".bin", "_map.json"))
img = img_path.read_bytes()
sym = {k: int(v, 16) for k, v in json.loads(map_path.read_text())["symbols"]["patch_sidechain"].items()}
BASE, WRITER, BACK = 0x40000400, 0x40004bd4, 0x4000d0ea
MODE, SHADOW, MUTE_STATE, PING, RECORDS = 0x800000d4, 0x100fff64, 0x80000008, 0x800000e0, 0x80000110
MAGIC, STACK = 0x00200000, 0x00110000
assert img[0x4000d0e4 - BASE:0x4000d0ea - BASE] == b"\x4e\xf9" + sym["sc_mutekey"].to_bytes(4, "big"), \
    "0x4000d0e4 is not jmp sc_mutekey"

bad = 0
def check(name, ok, info=""):
    global bad
    bad += not ok
    print(f"  [{'ok ' if ok else 'FAIL'}] {name}" + (f"  ({info})" if info and not ok else ""))


def machine():
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    uc.mem_map(BASE & ~0xfff, ((len(img) + 0xfff) & ~0xfff) + 0x1000)
    uc.mem_write(BASE, img)
    uc.mem_map(0x80000000, 0x10000)
    uc.mem_map(0x100f0000, 0x10000)
    uc.mem_map(0x00100000, 0x20000)
    uc.mem_map(MAGIC, 0x1000)
    return uc


def rec(ping, t):
    return RECORDS + ping * 0x200 + t * 64


def frame(mode, mute=0, solo=0, ping=0, slots=(), regs=None):
    """slots: (track, fx 1|2, fx id, key, kgn). Returns (KGN bytes per slot, the record area of both
    pings before/after, registers, writer calls, sp)."""
    uc = machine()
    uc.mem_write(MODE, struct.pack(">I", mode & 0xffffffff))
    uc.mem_write(MUTE_STATE, struct.pack(">I", (mute << 8) | solo))
    uc.mem_write(PING, struct.pack(">I", ping))
    for t, fx, fid, key, kgn in slots:
        r = rec(ping, t)
        uc.mem_write(r + (55 if fx == 1 else 57), bytes([fid]))
        uc.mem_write(r + (38 if fx == 1 else 50), bytes([key, kgn]))
    before = bytes(uc.mem_read(RECORDS, 0x400))
    regs = regs or {UC_M68K_REG_D0: 0x11111111, UC_M68K_REG_D1: 0x22222222, UC_M68K_REG_D2: 0x33333333,
                    UC_M68K_REG_D3: 0x44444444, UC_M68K_REG_D4: 0x55555555, UC_M68K_REG_A0: 0x66666666,
                    UC_M68K_REG_A1: 0x77777777}
    for r, v in regs.items():
        uc.reg_write(r, v)
    sp = STACK - 0x40
    uc.reg_write(UC_M68K_REG_A7, sp)
    calls = []
    n = [0]

    def hook(uc, addr, size, _):
        n[0] += addr not in (WRITER, BACK)
        s = uc.reg_read(UC_M68K_REG_A7)
        if addr == WRITER:                       # the stock record writer: here a plain rts
            calls.append(addr)
            ret = struct.unpack(">I", uc.mem_read(s, 4))[0]
            uc.reg_write(UC_M68K_REG_A7, s + 4)
            uc.reg_write(UC_M68K_REG_PC, ret)
        elif addr == BACK:
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(sym["sc_mutekey"], 0, count=5000)
    after = bytes(uc.mem_read(RECORDS, 0x400))
    pc = uc.reg_read(UC_M68K_REG_PC)
    kgn = [after[rec(ping, t) - RECORDS + (39 if fx == 1 else 51)] for t, fx, *_ in slots]
    out_regs = {r: uc.reg_read(r) for r in regs}
    return dict(kgn=kgn, before=before, after=after, regs=out_regs, want_regs=regs, calls=len(calls), n=n[0],
                sp=uc.reg_read(UC_M68K_REG_A7), sp0=sp, pc=pc)


COMP, DELAY = 0x18, 0x08
print("sc_mutekey (the frame hook):")
# T2 FX2 COMPRESSOR keyed from T1 (KEY 1), KGN 64; T3 FX1 COMPRESSOR keyed from T3 (KEY 3), KGN 100
S = ((1, 2, COMP, 1, 64), (2, 1, COMP, 3, 100))
r = frame(0, mute=0b1, slots=S)
check("DUCKS ticked (0), T1 muted: records untouched", r["after"] == r["before"])
check("returns to 0x4000d0ea, stock writer called once, sp and registers intact",
      r["pc"] == BACK and r["calls"] == 1 and r["sp"] == r["sp0"] and r["regs"] == r["want_regs"])
r = frame(1, mute=0b1, slots=S)
check("DUCKS empty (1), T1 muted: T2's KGN (KEY T1) = 0x80, T3's (KEY T3) kept", r["kgn"] == [0x80, 100], r["kgn"])
diff = [i for i in range(0x400) if r["after"][i] != r["before"][i]]
check("... and nothing else in either ping's records changes", diff == [rec(0, 1) - RECORDS + 51], diff)
check("... registers d0-d4/a0/a1 and sp intact", r["regs"] == r["want_regs"] and r["sp"] == r["sp0"])
r = frame(1, mute=0, slots=S)
check("empty, nothing muted: untouched", r["after"] == r["before"])
r = frame(1, mute=0b100, slots=S)
check("empty, T3 muted: T3-keyed FX1 slot = 0x80, T1-keyed kept", r["kgn"] == [64, 0x80], r["kgn"])
r = frame(1, solo=0b100, slots=S)
check("empty, T3 soloed: T1 is cut -> its key 0x80; T3's key kept", r["kgn"] == [0x80, 100], r["kgn"])
r = frame(1, mute=0b1, solo=0b1, slots=S)
check("empty, T1 muted AND soloed: T1's key kept (a soloed track plays, stock 0x40004db8); "
      "T3 cut by the solo -> 0x80", r["kgn"] == [64, 0x80], r["kgn"])
r = frame(1, mute=0b1, ping=1, slots=S)
check("ping 1: writes ping 1's record only", r["kgn"] == [0x80, 100] and
      r["after"][:0x200] == r["before"][:0x200])
r = frame(1, mute=0xff, slots=((0, 1, COMP, 0, 64), (1, 2, COMP, 9, 64), (2, 1, DELAY, 1, 64),
                                (3, 2, COMP, 0x7f, 64)))
check("empty, all muted: KEY OFF, KEY 9, KEY 127 and a DELAY slot untouched",
      r["after"] == r["before"], r["kgn"])
r = frame(1, mute=0b1, slots=((1, 2, COMP, 1, 0x7f),))
check("KGN 127 -> exactly 0x80 (written, not OR'd)", r["kgn"] == [0x80], r["kgn"])
r = frame(1, mute=0b10000000, slots=((0, 1, COMP, 8, 5), (7, 2, COMP, 8, 6)))
check("T8 muted: KEY T8 on T1 FX1 and on T8 FX2 (the master) -> 0x80", r["kgn"] == [0x80, 0x80], r["kgn"])
for mode in (2, 0xff, 0xffffffff, 0x100):
    r = frame(mode, mute=0b1, slots=S)
    check(f"setting {mode:#x} (not exactly 1) = ticked: untouched", r["after"] == r["before"])


def call(entry, args, mode=None):
    uc = machine()
    if mode is not None:
        uc.mem_write(MODE, struct.pack(">I", mode & 0xffffffff))
        uc.mem_write(SHADOW, struct.pack(">I", 0xdeadbeef))
    sp = STACK - 4 * (len(args) + 1)
    uc.mem_write(sp, struct.pack(">I", MAGIC) + b"".join(struct.pack(">I", a & 0xffffffff) for a in args))
    uc.reg_write(UC_M68K_REG_A7, sp)
    def hook(uc, addr, size, _):
        if addr == MAGIC:
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(entry, 0, count=2000)
    rd = lambda a: struct.unpack(">I", uc.mem_read(a, 4))[0]
    return uc.reg_read(UC_M68K_REG_D0), rd(MODE), rd(SHADOW)


def cstr(a):
    o = a - BASE
    return img[o:img.index(b"\0", o)].decode()


print("\nthe PERSONALIZE row:")
check(f"label: {cstr(sym['lbl_sckey'])!r}", cstr(sym["lbl_sckey"]) == "MUTED SC KEY DUCKS")
# ticked / empty as stock's PREVIEW WITHOUT FX getter (0x40068d38) draws a SET / clear value:
# move.l #<shown when set>,d0; tst.l 0x800000b0; bne.s rts; move.l #<shown when clear>,d0; rts
g = img[0x40068d38 - BASE:0x40068d38 - BASE + 20]
assert g[0:2] == b"\x20\x3c" and g[6:8] == b"\x4a\xb9" and g[12:13] == b"\x66" and g[14:16] == b"\x20\x3c", g.hex()
CHK_ON, CHK_OFF = struct.unpack(">I", g[2:6])[0], struct.unpack(">I", g[16:20])[0]
check(f"stock checkbox: set -> {CHK_ON:#x}, clear -> {CHK_OFF:#x} (from PREVIEW WITHOUT FX's getter)",
      (CHK_ON, CHK_OFF) == (0x400b5e90, 0x400b5e8e))
for mode, want in ((0, CHK_ON), (1, CHK_OFF), (2, CHK_ON), (0xffffffff, CHK_ON)):
    d0, _, _ = call(sym["get_sckey"], [], mode)
    check(f"getter, setting {mode:#x} -> {'ticked' if want == CHK_ON else 'empty'}", d0 == want, hex(d0))
# (word, delta, wrap, word after): tick = word != 1, + delta like stock's checkbox rows, word = 1 - tick
for mode, delta, wrap, want in ((0, 1, 1, 1), (1, 1, 1, 0), (0, 1, 0, 0), (1, 1, 0, 0), (1, -1, 0, 1),
                                (0, -1, 0, 1), (0, -1, 1, 1), (1, -1, 1, 0), (7, 1, 1, 1),
                                (0xffffffff, 1, 0, 0)):
    _, m, sh = call(sym["set_sckey"], [delta, wrap], mode)
    check(f"setter: setting {mode:#x}, delta {delta:+d}, wrap {wrap} -> {want} (runtime and shadow)",
          m == want and sh == want, f"runtime {m:#x} shadow {sh:#x}")

# ---- sc_norm (every SC build): the working store and the live lane, each judged by its own FX id ----
DBPTR, CUR_PART, LIVE_IDS, LANE, BLOB = 0x46c82456, 0x80000003, 0x80000ec4, 0x80000810, 0x00300000


NCOUNT = []                                        # instructions of the last norm() run


def norm(store_rows, lane_rows=(), part=1, ids=None, near=0):
    """rows: (track, fx 1|2, fx id, [slot 6..11]). Runs sc_norm once; returns the store and lane
    page-2 blocks per row afterwards. ids: a background byte for all 32 FX ids (rows written over
    it); near: a byte for the 8 bytes each side of the stored ids (the quick test's window)."""
    uc = machine()
    uc.mem_map(0x46c82000, 0x1000)
    uc.mem_map(BLOB, 0x100000)
    uc.mem_write(DBPTR, struct.pack(">I", BLOB))
    uc.mem_write(CUR_PART, bytes([part]))
    store = BLOB + 0x8ed80 + part * 0x18b2
    if near:
        uc.mem_write(store - 8, bytes([near]) * 8)
        uc.mem_write(store + 16, bytes([near]) * 8)
    if ids is not None:
        uc.mem_write(store, bytes([ids]) * 16)
        uc.mem_write(LIVE_IDS, bytes([ids]) * 16)
    for t, fx, fid, blk in store_rows:
        uc.mem_write(store + (fx - 1) * 8 + t, bytes([fid]))
        uc.mem_write(store + 0x2f2 + t * 30 + (12 if fx == 1 else 18), bytes(blk))
    for t, fx, fid, blk in lane_rows:
        uc.mem_write(LIVE_IDS + (fx - 1) * 8 + t, bytes([fid]))
        uc.mem_write(LANE + t * 72 + (0x32 if fx == 1 else 0x38), bytes(blk))
    sp = STACK - 4
    uc.mem_write(sp, struct.pack(">I", MAGIC))
    uc.reg_write(UC_M68K_REG_A7, sp)
    n = [0]
    def hook(uc, addr, size, _):
        if addr == MAGIC:
            uc.emu_stop()
        else:
            n[0] += 1
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(sym["sc_norm"], 0, count=20000)
    NCOUNT[:] = [n[0]]
    s = [list(uc.mem_read(store + 0x2f2 + t * 30 + (12 if fx == 1 else 18), 6)) for t, fx, *_ in store_rows]
    l = [list(uc.mem_read(LANE + t * 72 + (0x32 if fx == 1 else 0x38), 6)) for t, fx, *_ in lane_rows]
    return s, l, uc.reg_read(UC_M68K_REG_A7) == STACK


print("\nsc_norm (every SC build):")
OFF = [0, 2, 0, 64, 0, 127]                        # RMS kept (0 here); the side-chain's defaults
for blk, want, why in (
        ([0, 1, 127, 0, 0, 0], OFF, "stock's own 1/127/0/0/0 (KEY > 8)"),
        ([0, 1, 8, 0, 0, 0], OFF, "stock's, KEY pulled to 8 by the load (OT DEMO Part 2 T1 FX2)"),
        ([0, 2, 8, 0, 0, 0], OFF, "the same, saved after MON was fixed"),
        ([0, 3, 8, 0, 0, 0], OFF, "the same with MON ON (Andrey's silent master)"),
        ([1, 2, 8, 0, 0, 0], [1] + OFF[1:], "RMS 1 is kept"),
        ([0, 2, 8, 1, 0, 0], [0, 2, 8, 1, 0, 0], "KEY T8, KGN 1: the user's"),
        ([0, 2, 8, 0, 1, 0], [0, 2, 8, 0, 1, 0], "KEY T8, KBAS 20 Hz: the user's"),
        ([0, 2, 8, 0, 0, 1], [0, 2, 8, 0, 0, 1], "KEY T8, KWID 1: the user's"),
        ([0, 3, 8, 64, 0, 127], [0, 3, 8, 64, 0, 127], "KEY T8 at the side-chain's defaults: the user's"),
        ([0, 2, 7, 0, 0, 0], [0, 2, 7, 0, 0, 0], "KEY T7, the rest 0: the user's"),
        ([0, 1, 8, 5, 0, 0], [0, 2, 8, 5, 0, 0], "KEY T8, KGN 5, MON 1: only MON -> OFF"),
        ([0, 2, 0, 0, 0, 0], [0, 2, 0, 0, 0, 0], "KEY OFF, the rest 0: untouched")):
    (s,), (l,), spok = norm([(1, 2, COMP, blk)], [(1, 2, COMP, blk)])
    check(f"{why}: store {s == want and 'ok' or s}, lane {l == want and 'ok' or l}",
          s == want and l == want and spok, f"want {want}")
(s1, s2), (l1,), _ = norm([(2, 1, COMP, [0, 1, 8, 0, 0, 0]), (3, 2, DELAY, [0, 1, 8, 0, 0, 0])],
                          [(4, 1, DELAY, [0, 1, 8, 0, 0, 0])])
check("FX1 COMPRESSOR reset; a DELAY's identical bytes (store and lane) untouched",
      s1 == OFF and s2 == [0, 1, 8, 0, 0, 0] and l1 == [0, 1, 8, 0, 0, 0], f"{s1} {s2} {l1}")

# the quick test (2026-12-09 trim): every one of the 32 FX id positions, every part alignment, is
# found; ids around and between that are not COMPRESSOR change nothing
miss = []
for part in (0, 1, 2, 3):
    for src in ("store", "lane"):
        for fx in (1, 2):
            for t in range(8):
                row = [(t, fx, COMP, [0, 1, 127, 0, 0, 0])]
                s_, l_, _ = norm(row if src == "store" else [], row if src == "lane" else [],
                                 part=part, ids=0x0f)
                got = (s_ or l_)[0]
                if got != OFF:
                    miss.append((part, src, fx, t, got))
check("quick test finds a COMPRESSOR at each of the 32 id positions, parts 0-3 (both alignments)",
      not miss, miss[:4])
for bg, near in ((0x00, 0), (0x17, 0x18), (0x19, 0x18), (0x98, 0)):
    _, (l,), _ = norm([], [(2, 1, DELAY, [0, 1, 127, 0, 0, 0])], ids=bg, near=near)
    check(f"no COMPRESSOR (ids {bg:#04x}, neighbours {near:#04x}): a DELAY's bytes untouched",
          l == [0, 1, 127, 0, 0, 0], l)

print("\ninstructions (Unicorn count, one call):")
for part in (0, 1):
    norm([], ids=0, part=part); q = NCOUNT[0]
    print(f"  sc_norm, no COMPRESSOR, part {part}: {q}")
norm([], ids=0x18, near=0); w = NCOUNT[0]
print(f"  sc_norm, a COMPRESSOR in all 32 slots (worst case): {w}")
norm([(1, 2, COMP, [0, 2, 3, 64, 0, 127])], ids=0); c1 = NCOUNT[0]
print(f"  sc_norm, one keyed COMPRESSOR (store only): {c1}")
for mode, mute in ((0, 0b1), (1, 0), (1, 0b1)):
    r = frame(mode, mute=mute, slots=S)
    print(f"  sc_mutekey, {'empty ' if mode == 1 else 'ticked'} mute {mute:#04x}: {r['n']}")

print("\nALL GOOD" if not bad else f"\nFAIL -- {bad}")
sys.exit(1 if bad else 0)
