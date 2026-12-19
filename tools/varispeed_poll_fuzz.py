#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""vf_adopt vs rp_swap (PR #9, octabam poll units): a wider randomized comparison than
varispeed_poll_test.py, with instruction counts per path. Run after build_varispeed.py:
  python3 tools/varispeed_poll_fuzz.py out [cases]
Randomizes the whole track record (both pages, slot bytes, VM, both VPs, old parks,
signatures, shadow copy drift), PART_B 0..3, rp_pb/rp_pp mismatches, tracks 0..7,
sample TSMODE/BPM per slot; also counts instructions per path."""
import random, subprocess, sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A7,
                                UC_M68K_REG_D0, UC_M68K_REG_PC, UC_M68K_REG_SR)

OUT = Path(sys.argv[1])
DB, STOP = 0x400e21e0, 0x47e10000
N = int(sys.argv[2]) if len(sys.argv) > 2 else 20000


def compare(unit):
    nm = subprocess.check_output(["m68k-elf-nm", unit.with_suffix(".elf")], text=True)
    sym = {s[2]: int(s[0], 16) for s in map(str.split, nm.splitlines()) if len(s) == 3}
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    for base, size in ((0x40000000, 0x200000), (0x10000000, 0x200000), (0x46c80000, 0x10000),
                       (0x80000000, 0x20000), (0x47e00000, 0x20000)):
        cpu.mem_map(base, size)
    code = unit.with_suffix(".bin").read_bytes()
    cpu.mem_write(sym["vem_frame"], code)
    cnt = [0]
    cpu.hook_add(UC_HOOK_CODE, lambda *a: cnt.__setitem__(0, cnt[0] + 1))

    def put(addr, value, size=4):
        cpu.mem_write(addr, value.to_bytes(size, "big"))

    put(sym["DB_PTR"], DB)
    PS = sym["PART_STRIDE"]
    OM, OP1, OP2, OS5 = sym["OFF_MACH"], sym["OFF_P1"], sym["OFF_P2"], sym["OFF_SLOT5"]
    SH = sym["SHADOW_ADJ"]
    lo, hi = OM, OS5 + 40          # the part block region we randomize / compare
    rng = random.Random(4242)
    VALS = [0, 0, 0, 0, 1, 4, 5, 19, 34, 49, 64, 79, 94, 124, 127, 0x50, 0x4f, 0x54, 0x43, 0x58]
    stats = {}

    def run(entry, st):
        cpu.mem_write(unit_data_lo, unit_data)          # fresh unit state each run
        cpu.reg_write(UC_M68K_REG_SR, 0x2500)
        cpu.reg_write(UC_M68K_REG_A7, STOP + 0xf000)
        put(STOP + 0xf000, STOP)
        for i, val in enumerate((0, st["t"] if entry == "rp_swap" else 99, st["t"], st["m"],
                                 st["cand"], 9, 123, 456)):
            cpu.reg_write(UC_M68K_REG_D0 + i, val)
        put(sym["rp_prev"], 0xffffffff); put(sym["rp_prev"] + 4, 0xffffffff)
        put(sym["rp_prev"] + 8, 0xffffffff); put(sym["rp_prev"] + 12, 0xffffffff)
        put(sym["rp_prev"] + st["t"] * 2, st["prev"], 2)
        put(sym["rp_pb"], st["pb"]); put(sym["rp_pp"], st["pp"], 1)
        cpu.mem_write(0x80000000, bytes(0x1000))
        put(sym["UI_TRACK"], st["ui"], 1); put(sym["PART_B"], st["part"], 1)
        cpu.mem_write(blk, bytes(st["data"]))
        cpu.mem_write(sblk, bytes(st["copy"]))
        for k2, (tm, bpm) in enumerate(st["sets"]):
            for table in ("SET_STATIC", "SET_FLEX"):
                base = sym[table] + k2 * sym["SET_STRIDE"]
                put(base + 0x110, tm); put(base + 0x114, bpm)
        cpu.mem_write(DB + sym["DIRTY_PARTS"], bytes(4)); put(DB + sym["DIRTY_DB2"], 0)
        cnt[0] = 0
        cpu.emu_start(sym[entry], STOP, count=20000)
        assert cpu.reg_read(UC_M68K_REG_PC) == STOP
        regs = [cpu.reg_read(UC_M68K_REG_D0 + i) for i in (0, 2, 3, 4, 6, 7)]
        mem = [(blk, hi - lo), (sblk, hi - lo), (0x80000000, 0x1000), (sym["rp_prev"], 16),
               (DB + sym["DIRTY_PARTS"], 4), (DB + sym["DIRTY_DB2"], 4)]
        return regs, [bytes(cpu.mem_read(a, n)) for a, n in mem], cnt[0]

    unit_data_lo = sym["vem_frame"]
    unit_data = code
    fails = 0
    for k in range(N):
        part = rng.randrange(4)
        t = rng.randrange(8)
        ui = rng.choice([x for x in range(8) if x != t])
        blk = DB + part * PS + lo
        sblk = SH + part * PS + lo
        data = bytearray(hi - lo)
        mach = rng.choice([0, 1, 0, 1, 0, 1, 2, 3, 4])
        data[t] = mach
        for j in range(8):
            if j != t:
                data[j] = rng.randrange(5)
        p1 = OP1 - lo + 30 * t
        p2 = OP2 - lo + 30 * t
        for j in range(30):
            data[p1 + j] = rng.choice(VALS) if rng.random() < 0.35 else 0
            data[p2 + j] = rng.choice(VALS) if rng.random() < 0.2 else 0
        for m in (0, 1):                      # TSTR, slot, PTCH
            data[p2 + 6 * m + 4] = rng.choice([0, 1, 2, 3, 4, 4, 4])
            data[p1 + 6 * m] = rng.choice([0, 4, 19, 34, 64, 65, 94, 124])
        if rng.random() < 0.15:               # a machine signature / BP mark
            data[p1 + 18:p1 + 21] = rng.choice([b"CX\x01", b"OT\x01", b"P\x00\x00", b"WV\x01"])
        s5 = OS5 - lo + 5 * t
        for j in range(5):
            data[s5 + j] = rng.choice([0, 0, 1, 2, 0x11, 0x23, 0x05, 0x40])
        data[s5 + 0] = rng.randrange(3); data[s5 + 1] = rng.randrange(3)
        copy = bytearray(data)
        if rng.random() < 0.2:
            for _ in range(rng.randrange(1, 4)):
                copy[p1 + rng.choice([18, 23, 14, 17, 0, 6])] = rng.choice(VALS)
        st = dict(t=t, m=mach if mach < 2 and rng.random() < 0.85 else rng.randrange(2),
                  cand=rng.randrange(2), part=part, ui=ui,
                  pp=part if rng.random() < 0.9 else rng.randrange(4),
                  pb=DB if rng.random() < 0.93 else DB + 4,
                  prev=rng.choice([0xffff] * 6 + [0x0100, 0x0001, 0, 0x0101, 0xfefe, 0xff00,
                                                  0x00ff, 0x01ff, 0xff01, 0x0100, 0x0001]),
                  data=data, copy=copy,
                  sets=[(rng.choice([0, 4, 2]), rng.choice([2880, 2880, 500, 8000, 720, 7200]))
                        for _ in range(3)])
        a = run("rp_swap", st)
        b = run("vf_adopt", st)
        if a[:2] != b[:2]:
            fails += 1
            if fails < 5:
                print("MISMATCH", k, {x: st[x] for x in ("t", "m", "cand", "part", "pp", "prev")})
        key = (st["prev"] == 0xffff, st["cand"], a[0][0] & 2 != 0)
        s = stats.setdefault(key, [0, 0, 0])
        s[0] += 1; s[1] += a[2]; s[2] += b[2]
    print(unit, f"{N} cases, {fails} mismatches")
    for key in sorted(stats):
        n, x, y = stats[key]
        print(f"  first_sight={key[0]!s:5} cand={key[1]} domain_on={key[2]!s:5}  n={n:5}  "
              f"rp_swap avg {x/n:6.1f}  vf_adopt avg {y/n:6.1f} instr")


for folder in ("vari_build/octabam_poll", "vari_build_vem_bp"):
    compare(OUT / folder / "vem_5407")
