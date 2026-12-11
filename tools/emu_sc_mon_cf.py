#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""Run SIDECHAIN's MON ColdFire handlers (mon_fmt, mon_widget, mon_step) straight from a
KYOTI image under Unicorn (cfv4e), stubbing the stock calls they reach.

Only MON = 3 counts as ON (2026-12-09, Modwerk #2789): 0/1 (an older save, stock's hidden 1) and
garbage show OFF and step from OFF.

usage: tools/emu_sc_mon_cf.py <mainos.bin> <patch_sidechain unit base, hex> <its ELF>
  e.g. tools/emu_sc_mon_cf.py out/KYOTI/mainos_kyoti_v1.8bc.bin 400d7494 out/patch_sidechain.elf
  (the unit base is the build log's "patch_sidechain N@<base>"; standalone: 400d7000)"""
import subprocess, sys, struct
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A7, UC_M68K_REG_D0, UC_M68K_REG_PC, UC_CPU_M68K_CFV4E

img_path, unit_base, elf = sys.argv[1], int(sys.argv[2], 16), sys.argv[3]
img = open(img_path, "rb").read()
BASE = 0x40000400
syms = {}
for line in subprocess.run(["m68k-elf-nm", elf], capture_output=True, text=True).stdout.splitlines():
    p = line.split()
    if len(p) == 3:
        syms[p[2]] = int(p[0], 16)
off = lambda s: unit_base + syms[s] - 0x400d7000
STEP_TALLY, FMT_ONOFF, SWITCH_FN = 0x4003249c, 0x4003c14c, 0x40046f10
MAGIC, STACK = 0x00200000, 0x00110000

# the unit in the image must be the one the ELF describes
text = subprocess.run(["m68k-elf-objcopy", "-O", "binary", "-j", ".text", elf, "/dev/stdout"],
                      capture_output=True).stdout
at = unit_base - BASE
assert img[at:at + len(text)] == text, "image bytes at the unit base differ from the ELF"

def run(entry, args, stop_at):
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    size = (len(img) + 0xfff) & ~0xfff
    uc.mem_map(BASE & ~0xfff, size + 0x1000)
    uc.mem_write(BASE, img)
    uc.mem_map(0x00100000, 0x20000)
    uc.mem_map(MAGIC, 0x1000)
    sp = STACK - 4 * (len(args) + 1)
    uc.mem_write(sp, struct.pack(">I", MAGIC) + b"".join(struct.pack(">I", a & 0xffffffff) for a in args))
    uc.reg_write(UC_M68K_REG_A7, sp)
    out = {}

    def hook(uc, addr, size, _):
        sp = uc.reg_read(UC_M68K_REG_A7)
        rd = lambda o: struct.unpack(">I", uc.mem_read(sp + o, 4))[0]
        if addr == STEP_TALLY:            # tally(enc, delta) -> delta, then rts
            uc.reg_write(UC_M68K_REG_D0, rd(8))
            uc.reg_write(UC_M68K_REG_A7, sp + 4)
            uc.reg_write(UC_M68K_REG_PC, rd(0))
        elif addr in (FMT_ONOFF, SWITCH_FN) and addr == stop_at:
            out["v"] = rd(8 if addr == FMT_ONOFF else 16); uc.emu_stop()
        elif addr == MAGIC:
            v = uc.reg_read(UC_M68K_REG_D0); out["v"] = v - (1 << 32) if v >> 31 else v; uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(entry, 0, count=10000)
    return out.get("v")

bad = 0
def check(name, got, want):
    global bad
    ok = got == want
    bad += not ok
    print(f"  [{'ok ' if ok else 'FAIL'}] {name}: got {got} want {want}")

for v in (0, 1, 2, 3, 0x7b, 0xff):
    want = 1 if v == 3 else 0
    check(f"mon_fmt({v:#x}) -> {'ON' if want else 'OFF'}", run(off("mon_fmt"), [0x00100100, v], FMT_ONOFF), want)
    check(f"mon_widget({v:#x}) -> {'right' if want else 'left'}",
          run(off("mon_widget"), [0, 0, 0, v], SWITCH_FN), want)
# the switch as the FX SETUP loop drives it: stock SWITCH_FN runs for real and prints the label
# through the formatter it is handed (24(%sp), the row's A = mon_fmt) with the widget's 0/1
# (0x40046f78). Stop at that sprintf and read the string it prints.
SPRINTF = 0x40013a08
def label(v):
    uc = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    uc.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    uc.mem_map(BASE & ~0xfff, ((len(img) + 0xfff) & ~0xfff) + 0x1000)
    uc.mem_write(BASE, img)
    uc.mem_map(0x00100000, 0x20000)
    uc.mem_map(MAGIC, 0x1000)
    args = [0x00101000, 0x00101100, 0, v, 0, off("mon_fmt"), 0]   # ctx, page, x, value, flags 0, A, d3
    sp = STACK - 4 * (len(args) + 1)
    uc.mem_write(sp, struct.pack(">I", MAGIC) + b"".join(struct.pack(">I", a & 0xffffffff) for a in args))
    uc.reg_write(UC_M68K_REG_A7, sp)
    out = {}
    def hook(uc, addr, size, _):
        if addr == 0x40012254:                   # the switch's frame draw (flags 0): a plain rts
            sp = uc.reg_read(UC_M68K_REG_A7)
            uc.reg_write(UC_M68K_REG_PC, struct.unpack(">I", uc.mem_read(sp, 4))[0])
            uc.reg_write(UC_M68K_REG_A7, sp + 4)
        elif addr == SPRINTF:
            s = struct.unpack(">I", uc.mem_read(uc.reg_read(UC_M68K_REG_A7) + 8, 4))[0]
            o = s - BASE
            out["s"] = img[o:img.index(b"\0", o)].decode() if 0 <= o < len(img) else hex(s)
            uc.emu_stop()
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(off("mon_widget"), 0, count=20000)
    return out.get("s")
for v in (0, 1, 2, 3, 0x7b):
    check(f"switch label, MON {v:#x} (mon_widget -> stock switch -> its formatter)", label(v),
          "ON" if v == 3 else "OFF")
for v, d, want in ((1, 1, 3), (1, -1, 2), (0, 1, 3), (0x7b, 1, 3), (0x7b, -1, 2), (2, 1, 3), (2, -1, 2),
                   (3, -1, 2), (3, 1, 3), (3, 5, 3), (2, -5, 2)):
    check(f"mon_step(value {v:#x}, turn {d:+d}) -> {want}", run(off("mon_step"), [0, d, v], None), want)
print("ALL GOOD" if not bad else f"FAIL -- {bad}")
sys.exit(1 if bad else 0)
