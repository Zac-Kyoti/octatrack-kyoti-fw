# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""Before/after equivalence of the 2026-12-14 sc_cf trim (Modwerk base flash slot).
Links both versions at 0x400d7000, runs each changed routine under Unicorn (ColdFire V4e) with the
stock calls stubbed, and compares every observable result. Usage: python3 tools/verify_sc_cf_trim.py BEFORE.s AFTER.s
(BEFORE: `git show 324399e:modwerk-modules/sidechain-compressor/patch_sidechain.s`)"""
import random, struct, subprocess, sys, tempfile
from pathlib import Path
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_D0, UC_M68K_REG_D1, UC_M68K_REG_A7, UC_M68K_REG_PC, UC_CPU_M68K_CFV4E
D = [UC_M68K_REG_D0 + i for i in range(8)]
from unicorn.m68k_const import UC_M68K_REG_A0
A = [UC_M68K_REG_A0 + i for i in range(8)]

ORG = 0x400d7000
STUBS = {'STEP_TALLY': 0x4003249c, 'SPRINTF': 0x40013a08, 'FMT_ONOFF': 0x4003c14c, 'SWITCH_FN': 0x40046f10,
         'LIST_FN': 0x40046450}
LANE, LIVE_IDS, CUR_PART, DBPTR = 0x80000810, 0x80000ec4, 0x80000003, 0x46c82456
STACK = 0x10000000
RET = 0x20000000


def build(src):
    t = Path(tempfile.mkdtemp())
    subprocess.run(['m68k-elf-as', '-mcpu=54455', src, '-o', t / 'x.o'], check=True)
    subprocess.run(['m68k-elf-ld', '-Ttext=0x%x' % ORG, '-e', '0', t / 'x.o', '-o', t / 'x.elf'], check=True)
    subprocess.run(['m68k-elf-objcopy', '-O', 'binary', t / 'x.elf', t / 'x.bin'], check=True)
    syms = {}
    for line in subprocess.run(['m68k-elf-nm', t / 'x.elf'], capture_output=True, text=True, check=True).stdout.split('\n'):
        p = line.split()
        if len(p) == 3:
            syms[p[2]] = int(p[0], 16)
    return (t / 'x.bin').read_bytes(), syms


class Box:
    def __init__(self, image, syms):
        self.syms = syms
        u = self.u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, cpu=UC_CPU_M68K_CFV4E)
        u.mem_map(0x40000000, 0x200000)                 # code + stubs
        u.mem_map(0x46c00000, 0x200000)                 # DBPTR's page + the bank blob
        u.mem_map(0x80000000, 0x10000)                  # SRAM
        u.mem_map(STACK - 0x10000, 0x20000)
        u.mem_map(RET, 0x1000)
        u.mem_write(ORG, image)
        for a in list(STUBS.values()) + [RET]:
            u.mem_write(a, b'\x4e\x71')                  # nop: we stop on arrival
        self.stop_at = set(STUBS.values()) | {RET}

    def call(self, name, args=(), d0_after_tally=None, regs=None):
        u = self.u
        sp = STACK
        for a in reversed(args):
            sp -= 4; u.mem_write(sp, struct.pack('>I', a & 0xffffffff))
        sp -= 4; u.mem_write(sp, struct.pack('>I', RET))
        u.reg_write(UC_M68K_REG_A7, sp)
        for r, v in (regs or {}).items():
            u.reg_write(r, v)
        pc = self.syms[name]
        while True:
            u.emu_start(pc, 0, count=1)
            pc = u.reg_read(UC_M68K_REG_PC)
            if pc == STUBS['STEP_TALLY']:                # returns d0 = the tally, then rts
                u.reg_write(UC_M68K_REG_D0, d0_after_tally & 0xffffffff)
                s = u.reg_read(UC_M68K_REG_A7)
                pc = struct.unpack('>I', u.mem_read(s, 4))[0]
                u.reg_write(UC_M68K_REG_A7, s + 4)
                continue
            if pc in self.stop_at:
                s = u.reg_read(UC_M68K_REG_A7)
                return pc, s, bytes(u.mem_read(s, 32)), [u.reg_read(r) for r in D], [u.reg_read(r) for r in A]


def strings(box, stack):
    """sprintf's (buf, fmt, args...) with the format resolved to its text."""
    fmt = struct.unpack('>I', stack[8:12])[0]
    text = bytes(box.u.mem_read(fmt, 16)).split(b'\0')[0]
    return text, stack[4:8], stack[12:24]


def main():
    before, after = Box(*build(sys.argv[1])), Box(*build(sys.argv[2]))
    rng = random.Random(1214)
    n = 0
    # mon_step(enc, delta, value): every value 0..3 (count 4) and more, tallies -5..5
    for value in list(range(0, 8)) + [0xff, 0x7fffffff]:
        for tally in range(-5, 6):
            r = [b.call('mon_step', (0x1234, tally, value), d0_after_tally=tally) for b in (before, after)]
            assert r[0][0] == r[1][0] == RET and r[0][3][0] == r[1][3][0], ('mon_step', value, tally, r[0][3][0], r[1][3][0])
            n += 1
    # key_list_fix: the flags long at 20(%sp) (5th argument), every bit pattern class
    for _ in range(2000):
        args = tuple(rng.getrandbits(32) for _ in range(6))
        r = [b.call('key_list_fix', args) for b in (before, after)]
        assert r[0][0] == r[1][0] == STUBS['LIST_FN'] and r[0][2] == r[1][2], ('key_list_fix', args)
        n += 1
    # hp_fmt / lp_fmt: every value a knob can hold (0..127) and beyond
    for name in ('hp_fmt', 'lp_fmt'):
        for value in range(0, 256):
            r = [b.call(name, (0x80001000, value)) for b in (before, after)]
            assert r[0][0] == r[1][0] == STUBS['SPRINTF'], (name, value)
            assert strings(before, r[0][2]) == strings(after, r[1][2]), (name, value, strings(before, r[0][2]), strings(after, r[1][2]))
            n += 1
    # sc_norm: random parts with COMPRESSORs everywhere; edge cases on the page-2 bytes (gone since
    # 2026-12-27, Modwerk #3216: compared only while both copies still have it)
    for trial in range(4000 if all('sc_norm' in b.syms for b in (before, after)) else 0):
        part = rng.randrange(4)
        blob = 0x46c10000
        state = {}
        def edge():
            mon = rng.choice([0, 1, 2, 3, 4, rng.randrange(256)])
            key = rng.choice([0, 1, 7, 8, 8, 8, 9, 127, rng.randrange(256)])
            rest = rng.choice([(0, 0, 0), (0, 0, 1), (0, 1, 0), (1, 0, 0), (64, 0, 127),
                               tuple(rng.randrange(256) for _ in range(3))])
            return bytes([rng.randrange(256), mon, key]) + bytes(rest)
        store = 0x8ed80 + part * 0x18b2
        ids = bytes(rng.choice([0x18, 0x18, 0x17, 0]) for _ in range(16))
        live = bytes(rng.choice([0x18, 0x18, 0x0c, 0]) for _ in range(16))
        pages = {}
        for t in range(8):
            for off in (12, 18):
                pages[blob + store + 0x2f2 + t * 30 + off - 1] = edge()  # slot 6 sits at +off: a1 = it
            for off in (0x32, 0x38):
                pages[LANE + t * 72 + off - 1] = edge()
        results = []
        for b in (before, after):
            b.u.mem_write(0x80000000, bytes(0x10000))
            b.u.mem_write(0x46c10000, bytes(0x100000))
            b.u.mem_write(CUR_PART, bytes([part]))
            b.u.mem_write(DBPTR, struct.pack('>I', blob))
            b.u.mem_write(blob + store, ids)
            b.u.mem_write(LIVE_IDS, live)
            for a, v in pages.items():
                b.u.mem_write(a + 1, v)                    # a1 = a+1 = slot 6; the stray first byte before it
            regs = {D[i]: rng.getrandbits(32) for i in range(8)} if False else {D[i]: 0x11111111 * (i + 1) for i in range(8)}
            regs.update({A[i]: 0x40404040 + i for i in range(3)})
            pc, s, _, d, a = b.call('sc_norm', regs=regs)
            mem = b''.join(bytes(b.u.mem_read(x + 1, 6)) for x in sorted(pages))
            results.append((pc, s, d, a, mem))
        assert results[0] == results[1], ('sc_norm', trial)
        n += 1
    print('equivalent: %d cases (mon_step, key_list_fix, hp_fmt, lp_fmt, sc_norm)' % n)


if __name__ == '__main__':
    main()
