#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""A linked VARISPEED / VARISPEED_EMUS unit under Unicorn, for routine-level comparisons
(tools/varispeed_poll_fuzz.py, tools/varispeed_frame_fuzz.py). Every allocated section of the
unit's ELF is loaded at its own address; the memory the routines read is mapped and zeroed."""
import subprocess
import tempfile
from pathlib import Path

from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import (UC_CPU_M68K_CFV4E, UC_M68K_REG_A0, UC_M68K_REG_A7,
                                UC_M68K_REG_D0, UC_M68K_REG_PC, UC_M68K_REG_SR)

STOP = 0x47e10000
MAPS = ((0x40000000, 0x200000), (0x40a00000, 0x100000), (0x10000000, 0x200000),
        (0x46100000, 0x10000), (0x46c80000, 0x10000), (0x80000000, 0x20000),
        (0x47e00000, 0x20000))


def symbols(elf):
    nm = subprocess.check_output(["m68k-elf-nm", str(elf)], text=True)
    return {s[2]: int(s[0], 16) for s in map(str.split, nm.splitlines()) if len(s) == 3}


def sections(elf):
    """[(name, vma, bytes)] for every allocated section with contents."""
    out = []
    head = subprocess.check_output(["m68k-elf-objdump", "-h", str(elf)], text=True).splitlines()
    for i, line in enumerate(head):
        f = line.split()
        if len(f) >= 7 and f[0].isdigit() and "LOAD" in head[i + 1] and "ALLOC" in head[i + 1]:
            with tempfile.TemporaryDirectory() as d:
                b = Path(d) / "s.bin"
                subprocess.check_call(["m68k-elf-objcopy", "-O", "binary", f"--only-section={f[1]}",
                                       str(elf), str(b)])
                out.append((f[1], int(f[3], 16), b.read_bytes()))
    return out


class Unit:
    def __init__(self, elf):
        self.elf = Path(elf)
        self.sym = symbols(self.elf)
        self.secs = sections(self.elf)
        self.cpu = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN)
        self.cpu.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
        for base, size in MAPS:
            self.cpu.mem_map(base, size)
        self.count = 0
        self.cpu.hook_add(UC_HOOK_CODE, self._tick)

    def _tick(self, *a):
        self.count += 1

    def reset(self, ranges=None):
        """Zero the given (addr, size) ranges (default: every mapped region), then reload the
        unit's own sections."""
        for base, size in (ranges or MAPS):
            self.cpu.mem_write(base, bytes(size))
        for _, vma, data in self.secs:
            self.cpu.mem_write(vma, data)

    def put(self, addr, value, size=4):
        self.cpu.mem_write(addr, (value & ((1 << (8 * size)) - 1)).to_bytes(size, "big"))

    def get(self, addr, n):
        return bytes(self.cpu.mem_read(addr, n))

    def call(self, entry, dregs=(), aregs=(), stack=(), limit=40000):
        """Run from entry until it returns to STOP (rts) or jumps to an absolute stop address.
        stack = longs above the return address. -> instruction count."""
        sp = STOP + 0xf000
        self.put(sp, STOP)
        for i, v in enumerate(stack):
            self.put(sp + 4 + 4 * i, v)
        for i, v in enumerate(dregs):
            self.cpu.reg_write(UC_M68K_REG_D0 + i, v & 0xffffffff)
        for i, v in enumerate(aregs):
            self.cpu.reg_write(UC_M68K_REG_A0 + i, v & 0xffffffff)
        self.cpu.reg_write(UC_M68K_REG_SR, 0x2500)
        self.cpu.reg_write(UC_M68K_REG_A7, sp)
        self.count = 0
        self.cpu.emu_start(entry, STOP, count=limit)
        return self.count

    def pc(self):
        return self.cpu.reg_read(UC_M68K_REG_PC)

    def dreg(self, i):
        return self.cpu.reg_read(UC_M68K_REG_D0 + i)

    def areg(self, i):
        return self.cpu.reg_read(UC_M68K_REG_A0 + i)
