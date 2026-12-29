#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""MUTED SC KEY (patch_sidechain.s, SC_MUTEKEY): run sc_mutekey, get_sckey and set_sckey straight
from a KYOTI image under Unicorn (cfv4e) against voice-record fixtures.

sc_mutekey is entered as the frame builder's detour at 0x4000d0e4 would enter it; the stock record
writer it replays (0x40004bd4) is stubbed, and the run stops at its return address 0x4000d0ea.
Checked: the setting (only exactly 1 = INACTIVE), mute and solo (stock's rule: not soloed and muted,
or any solo), FX1 and FX2, both pings, KEY OFF / out of range, other effects, the KGN byte written as
exactly 0x80 (not OR'd), registers and stack intact, and the row's getter/setter (both copies of the
setting written).

usage: tools/emu_sc_mutekey.py [out/KYOTI/mainos_kyoti_v1.9bc.bin [its _map.json]]"""
import json, pathlib, struct, sys
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import (UC_M68K_REG_A7, UC_M68K_REG_PC, UC_CPU_M68K_CFV4E,
                                UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_D2, UC_M68K_REG_D3,
                                UC_M68K_REG_D4, UC_M68K_REG_A0, UC_M68K_REG_A1)

ROOT = pathlib.Path(__file__).resolve().parent.parent
img_path = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "out/KYOTI/mainos_kyoti_v1.9bc.bin")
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
    """slots: (track, fx 1|2, fx id, key, kgn[, mon]); mon defaults to 2 (OFF). Returns (KGN bytes per slot, the record area of both
    pings before/after, registers, writer calls, sp)."""
    uc = machine()
    uc.mem_write(MODE, struct.pack(">I", mode & 0xffffffff))
    uc.mem_write(MUTE_STATE, struct.pack(">I", (mute << 8) | solo))
    uc.mem_write(PING, struct.pack(">I", ping))
    for t, fx, fid, key, kgn, *mon in slots:
        r = rec(ping, t)
        uc.mem_write(r + (55 if fx == 1 else 57), bytes([fid]))
        uc.mem_write(r + (37 if fx == 1 else 49), bytes([mon[0] if mon else 2, key, kgn]))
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
check("ACTIVE (0), T1 muted: records untouched", r["after"] == r["before"])
check("returns to 0x4000d0ea, stock writer called once, sp and registers intact",
      r["pc"] == BACK and r["calls"] == 1 and r["sp"] == r["sp0"] and r["regs"] == r["want_regs"])
r = frame(1, mute=0b1, slots=S)
check("INACTIVE (1), T1 muted: T2's KGN (KEY T1) = 0x80, T3's (KEY T3) kept", r["kgn"] == [0x80, 100], r["kgn"])
diff = [i for i in range(0x400) if r["after"][i] != r["before"][i]]
check("... and nothing else in either ping's records changes", diff == [rec(0, 1) - RECORDS + 51], diff)
check("... registers d0-d4/a0/a1 and sp intact", r["regs"] == r["want_regs"] and r["sp"] == r["sp0"])
r = frame(1, mute=0, slots=S)
check("INACTIVE, nothing muted: untouched", r["after"] == r["before"])
r = frame(1, mute=0b100, slots=S)
check("INACTIVE, T3 muted: T3-keyed FX1 slot = 0x80, T1-keyed kept", r["kgn"] == [64, 0x80], r["kgn"])
r = frame(1, solo=0b100, slots=S)
check("INACTIVE, T3 soloed: T1 is cut -> its key 0x80; T3's key kept", r["kgn"] == [0x80, 100], r["kgn"])
r = frame(1, mute=0b1, solo=0b1, slots=S)
check("INACTIVE, T1 muted AND soloed: T1's key kept (a soloed track plays, stock 0x40004db8); "
      "T3 cut by the solo -> 0x80", r["kgn"] == [64, 0x80], r["kgn"])
r = frame(1, mute=0b1, ping=1, slots=S)
check("ping 1: writes ping 1's record only", r["kgn"] == [0x80, 100] and
      r["after"][:0x200] == r["before"][:0x200])
r = frame(1, mute=0xff, slots=((0, 1, COMP, 0, 64), (1, 2, COMP, 9, 64), (2, 1, DELAY, 1, 64),
                                (3, 2, COMP, 0x7f, 64)))
check("INACTIVE, all muted: KEY OFF, KEY 9, KEY 127 and a DELAY slot untouched",
      r["after"] == r["before"], r["kgn"])
r = frame(1, mute=0b1, slots=((1, 2, COMP, 1, 0x7f),))
check("KGN 127 -> exactly 0x80 (written, not OR'd)", r["kgn"] == [0x80], r["kgn"])
r = frame(1, mute=0b10000000, slots=((0, 1, COMP, 8, 5), (7, 2, COMP, 8, 6)))
check("T8 muted: KEY T8 on T1 FX1 and on T8 FX2 (the master) -> 0x80", r["kgn"] == [0x80, 0x80], r["kgn"])
# MON ON (only 3) keeps the muted key audible in MON: its slot is skipped (the author, 2026-12-28)
r = frame(1, mute=0b1, slots=((1, 2, COMP, 1, 64, 3), (2, 1, COMP, 1, 100, 3)))
check("INACTIVE, T1 muted, MON ON on FX2 and FX1: both KGN kept (MON plays the key)",
      r["after"] == r["before"], r["kgn"])
r = frame(1, mute=0b1, slots=((1, 2, COMP, 1, 64, 3), (2, 1, COMP, 1, 100, 2), (3, 2, COMP, 1, 50, 2),
                              (4, 1, COMP, 1, 70, 3)))
check("INACTIVE, T1 muted, mixed MON: only the MON OFF slots -> 0x80", r["kgn"] == [64, 0x80, 0x80, 70], r["kgn"])
diff = [i for i in range(0x400) if r["after"][i] != r["before"][i]]
check("... and only their KGN bytes change", diff == [rec(0, 2) - RECORDS + 39, rec(0, 3) - RECORDS + 51], diff)
for mon in (0, 1, 2, 4, 0x83, 0xff):
    r = frame(1, mute=0b1, slots=((1, 2, COMP, 1, 64, mon), (2, 1, COMP, 1, 100, mon)))
    check(f"INACTIVE, T1 muted, MON byte {mon:#x} (not 3 = OFF): both -> 0x80", r["kgn"] == [0x80, 0x80], r["kgn"])
r = frame(1, solo=0b100, slots=((1, 2, COMP, 1, 64, 3), (2, 1, COMP, 1, 100, 2)))
check("INACTIVE, T1 cut by T3's solo: MON ON slot kept, MON OFF slot 0x80", r["kgn"] == [64, 0x80], r["kgn"])
r = frame(0, mute=0b1, slots=((1, 2, COMP, 1, 64, 2),))
check("ACTIVE, MON OFF: untouched (as before)", r["after"] == r["before"])
for mode in (2, 0xff, 0xffffffff, 0x100):
    r = frame(mode, mute=0b1, slots=S)
    check(f"setting {mode:#x} (not exactly 1) = ACTIVE: untouched", r["after"] == r["before"])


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
check(f"label: {cstr(sym['lbl_sckey'])!r}", cstr(sym["lbl_sckey"]) == "MUTED SC KEY")
# ACTIVE / INACTIVE as text, as MUTE MODE's getter: the right-hand column gets a string pointer in d0
for mode, want in ((0, "ACTIVE"), (1, "INACTIVE"), (2, "ACTIVE"), (0xffffffff, "ACTIVE")):
    d0, _, _ = call(sym["get_sckey"], [], mode)
    check(f"getter, setting {mode:#x} -> {want}", cstr(d0) == want, hex(d0))
# (word, delta, wrap, word after): index 0 ACTIVE, 1 INACTIVE = the word; [YES] wraps, LEFT/RIGHT clamp
for mode, delta, wrap, want in ((0, 1, 1, 1), (1, 1, 1, 0), (0, 1, 0, 1), (1, 1, 0, 1), (1, -1, 0, 0),
                                (0, -1, 0, 0), (0, -1, 1, 1), (1, -1, 1, 0), (7, 1, 1, 1),
                                (0xffffffff, 1, 0, 1)):
    _, m, sh = call(sym["set_sckey"], [delta, wrap], mode)
    check(f"setter: setting {mode:#x}, delta {delta:+d}, wrap {wrap} -> {want} (runtime and shadow)",
          m == want and sh == want, f"runtime {m:#x} shadow {sh:#x}")

# sc_norm (the per-frame KEY > 8 scan) is gone since 2026-12-27 (Modwerk #3216), sc_key127 (the Part
# validator's clamp turned into a reset) since 2026-12-28: KEY RANGE, every KEY above 8 is OFF
# (tools/emu_sc_keyrange.py; tools/diag_sc_norm_drop.py runs the load paths).
check("sc_norm is gone: not in sc_cf, both page-2 copiers (0x4000cae8, 0x40003d1c) stock",
      "sc_norm" not in sym and all(img[a - BASE:a - BASE + 6] == bytes.fromhex("47f980000a50")
                                   for a in (0x4000cae8, 0x40003d1c)))
check("sc_key127 is gone: not in sc_cf, both validator stores (0x400028ea, 0x4000295a) stock",
      not any(k.startswith("sc_key127") for k in sym)
      and img[0x400028ea - BASE:0x400028ea - BASE + 10] == bytes.fromhex("200153801940000c5282")
      and img[0x4000295a - BASE:0x4000295a - BASE + 10] == bytes.fromhex("20015380194000125282"))

print("\ninstructions (Unicorn count, one call):")
for mode, mute in ((0, 0b1), (1, 0), (1, 0b1)):
    r = frame(mode, mute=mute, slots=S)
    print(f"  sc_mutekey, {'INACTIVE' if mode == 1 else 'ACTIVE  '} mute {mute:#04x}: {r['n']}")
r = frame(1, mute=0b1, slots=((1, 2, COMP, 1, 64, 3), (2, 1, COMP, 3, 100)))
print(f"  sc_mutekey, INACTIVE mute 0x01, the T1-keyed slot MON ON: {r['n']}")

print("\nALL GOOD" if not bad else f"\nFAIL -- {bad}")
sys.exit(1 if bad else 0)
