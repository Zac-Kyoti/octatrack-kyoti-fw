#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare octabam's frame poll with rp_swap. Run with Unicorn after build_varispeed.py."""
import random
import subprocess
from pathlib import Path

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A7,
                                UC_M68K_REG_D0, UC_M68K_REG_PC, UC_M68K_REG_SR)

OUT = Path(__file__).resolve().parents[1] / "out"
DB, STOP = 0x400e21e0, 0x47e10000


def compare(unit):
    nm = subprocess.check_output(["m68k-elf-nm", unit.with_suffix(".elf")], text=True)
    sym = {s[2]: int(s[0], 16) for s in map(str.split, nm.splitlines()) if len(s) == 3}
    cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
    cpu.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    for base, size in ((0x40000000, 0x200000), (0x10000000, 0x200000), (0x46c80000, 0x10000),
                       (0x80000000, 0x20000), (0x47e00000, 0x20000)):
        cpu.mem_map(base, size)
    cpu.mem_write(sym["vem_frame"], unit.with_suffix(".bin").read_bytes())

    def put(addr, value, size=4):
        cpu.mem_write(addr, value.to_bytes(size, "big"))

    put(sym["DB_PTR"], DB)
    for table in ("SET_STATIC", "SET_FLEX"):
        put(sym[table] + 0x114, 2880)
    part = DB + sym["OFF_MACH"]
    shadow = sym["SHADOW_ADJ"] + sym["OFF_P1"]

    def run(entry):
        cpu.reg_write(UC_M68K_REG_SR, 0x2500)
        cpu.reg_write(UC_M68K_REG_A7, STOP + 0xf000)
        put(STOP + 0xf000, STOP)
        # rp_swap takes the track in d1. vf_adopt takes it in d2.
        for i, val in enumerate((0, track if entry == "rp_swap" else 99,
                                 track, machine, candidate, 9, 123, 456)):
            cpu.reg_write(UC_M68K_REG_D0 + i, val)
        cpu.mem_write(sym["rp_prev"], bytes(16))
        put(sym["rp_prev"] + track * 2, prev, 2)
        put(sym["rp_pb"], bank)
        put(sym["rp_pp"], 0, 1)
        cpu.mem_write(part, bytes(data))
        cpu.mem_write(shadow, bytes(copy))
        cpu.mem_write(0x80000810, bytes(1600))
        cpu.emu_start(sym[entry], STOP, count=5000)
        assert cpu.reg_read(UC_M68K_REG_PC) == STOP
        regs = [cpu.reg_read(UC_M68K_REG_D0 + i) for i in (0, 2, 3, 4, 6, 7)]
        memory = [(part, 720), (shadow, 720), (0x80000810, 1600), (sym["rp_prev"], 16)]
        return regs, [cpu.mem_read(a, n) for a, n in memory]

    rng = random.Random(1729)
    for k in range(4000):
        track, machine, candidate = rng.randrange(1, 8), rng.randrange(2), rng.randrange(2)
        bank = DB if k % 17 else DB + 4
        prev = rng.choice([0xffff] * 3 + [1, 256, 0xfefe, 0, 257])
        data = bytearray(720)
        data[track] = machine
        i = sym["OFF_P1"] - sym["OFF_MACH"] + track * 30
        setup = i + sym["OFF_P2"] - sym["OFF_P1"]
        data[setup + 4 + 6 * machine] = rng.choice([0, 1, 4, 4])
        data[setup + 4 + 6 * (1 - machine)] = rng.choice([0, 0, 1, 4])
        data[i + 6 * machine] = rng.choice([4, 19, 64, 65, 94])
        data[i + 14 + 3 * machine] = rng.choice([0, 0, 0, 60])
        if k % 9 == 0:
            data[i + 23] = 54  # legacy FLEX pitch
        if k % 13 == 0:
            data[i + 18:i + 21] = b"CX\x01"
        copy = data[8:] + bytes(8)
        if k % 11 == 0:
            copy[track * 30 + 18] = 99
        for table in ("SET_STATIC", "SET_FLEX"):
            put(sym[table] + 0x110, 4 * (k % 2))
        assert run("rp_swap") == run("vf_adopt"), (unit, k, track, machine, candidate, prev)
    print(unit, "4000 matching polls")


if __name__ == "__main__":
    for folder in ("vari_build/octabam_poll", "vari_build_vem_bp"):
        compare(OUT / folder / "vem_5407")
