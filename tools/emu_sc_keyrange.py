#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""SIDECHAIN_COMPRESSOR KEY RANGE (2026-12-28) on a built image, bare Unicorn (no RTOS).

KEY keeps stock's count 128 and every KEY above 8 is OFF. This checks the ColdFire half:
  1. the descriptor: COMPRESSOR's KEY (slot 8) has count 128 on both FX tables, and its step
     handler, formatter and widget are the module's;
  2. stock's Part validator (0x40002318, every Part load) treats KEY exactly as on stock firmware
     (no clamp below 128): a COMPRESSOR saved on stock firmware (page 2 = 1 / 127 / 0 / 0 / 0) keeps
     its bytes, a hand-set KEY T8 / KGN -64 / KBAS OFF / KWID 0.5 too, and the KEY-slot byte of every
     effect, COMPRESSOR included, is what stock's validator leaves;
  3. key_fmt prints OFF, T1..T8 for 0..8 and OFF for 9..255;
  4. sw9_widget hands the stock switch position = value for 0..8 and position 0 (OFF) above 8,
     with the formatter getting the value itself;
  5. key_step keeps a turn on 0..8 and steps a KEY above 8 from OFF; called from the FX1 / FX2
     page-2 encoder handler (its return address), a stock row's KGN 0 -> 64 and KWID 0 -> 127 in
     the working Part, the battery-SRAM bank copy and the lane, a turned KGN or KWID kept, nothing
     else touched; from any other caller nothing is written.
The step tally (0x4003249c, per-encoder state) is stood in for at its entry: one step per detent.
The DSP half (KEY 9..255 = OFF in scdet) is tools/emu_sc_dsp3.py's; the load paths and a turn through
the real handler on a loaded project are tools/diag_sc_norm_drop.py's.

Run: <octabam venv python> tools/emu_sc_keyrange.py <mainos image> [--runtime FILE@ADDR]
--runtime maps an unpacked DRAM runtime (octabam: out/platform/runtime.raw @ its link address) for a
form whose sc_cf / sc_ui live there.
"""
import random, struct, sys, pathlib
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.m68k_const import *
ROOT = pathlib.Path(__file__).resolve().parents[1]
STOCK = ROOT / "out/raw/section_3_MAIN_OS.bin"
BASE, PART, SP, STOP = 0x40000400, 0x41000000, 0x47008000, 0x40000100
COMP, SPRING = 0x18, 0x15
FX1_TAB, FX2_TAB = 0x400d5f58, 0x400d5fdc
NONE_PAGE = 0x400d4618                                # stock's page for every unused FX id
SPRINTF, SW5, SW_TAB, TALLY = 0x40013a08, 0x40047254, 0x400bde2a, 0x4003249c
DBPTR, SRAM_BANK, CUR_TRACK = 0x46c82456, 0x1001614e, 0x80000000
BLOB = 0x42000000                                     # a bank blob of our own (0x9b340 B)
HANDLERS = {1: (0x4003ac68, 0x8f07e, 0x80000842), 2: (0x4003aa60, 0x8f084, 0x80000848)}
fails = []
RUNTIME = None


def check(name, ok, info=''):
    print(('  ok   ' if ok else '  FAIL ') + name + (('  ' + info) if info else ''))
    if not ok:
        fails.append(name)


def machine(img):
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN); u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    u.mem_map(0x40000000, ((len(img) + 0x400 + 0xfff) & ~0xfff) + 0x1000); u.mem_write(BASE, img)
    u.mem_map(PART, 0x10000); u.mem_map(0x47000000, 0x10000); u.mem_map(0x80000000, 0x10000)
    u.mem_map(0x46c00000, 0x100000); u.mem_map(0x10000000, 0x100000); u.mem_map(BLOB, 0xa0000)
    u.mem_write(STOP, b'\x4e\x71')
    if RUNTIME:
        rb, ra = RUNTIME; lo = ra & ~0xfff
        u.mem_map(lo, ((ra + len(rb) - lo) + 0xfff) & ~0xfff); u.mem_write(ra, rb)
    return u


def r32(u, a):
    return struct.unpack('>I', bytes(u.mem_read(a, 4)))[0]


def call(u, fn, args, ret=STOP, a1=0, until=None, count=2000000):
    sp = SP - 4 - 4 * len(args)
    u.mem_write(sp, struct.pack('>I' + 'I' * len(args), ret, *[x & 0xffffffff for x in args]))
    u.reg_write(UC_M68K_REG_A7, sp); u.reg_write(UC_M68K_REG_A1, a1)
    u.emu_start(fn, until or ret, count=count)
    return u.reg_read(UC_M68K_REG_D0)


def validate(img, part):
    u = machine(img); u.mem_write(PART, bytes(part))
    sp = SP - 8 - 96                                   # the entry's lea -96(%sp) and movem, done here
    u.mem_write(SP - 8, struct.pack('>II', STOP, PART)); u.mem_write(sp, bytes(40))
    u.reg_write(UC_M68K_REG_A7, sp)
    u.emu_start(0x40002320, STOP, count=2000000)
    return bytearray(u.mem_read(PART, 0x18b2))


def block(t, s):
    return 0x2f2 + t * 30 + 12 + 6 * s                 # RMS MON KEY KGN KBAS KWID


def main():
    global RUNTIME
    img = pathlib.Path(sys.argv[1]).read_bytes()
    if '--runtime' in sys.argv:
        f, a = sys.argv[sys.argv.index('--runtime') + 1].rsplit('@', 1)
        RUNTIME = (pathlib.Path(f).read_bytes(), int(a, 0))
    stock = STOCK.read_bytes()
    print('KEY RANGE on', sys.argv[1])
    u = machine(img)

    # ---- 1. the descriptor ----
    P = r32(u, FX1_TAB + 4 * COMP)
    check('FX1 and FX2 tables give COMPRESSOR one descriptor', P == r32(u, FX2_TAB + 4 * COMP), f'P {P:#x}')
    cnt, mn = r32(u, P + 0x9a + 32), r32(u, P + 0x6a + 32)
    check('KEY (slot 8): min 0, count 128 (stock\'s)', (mn, cnt) == (0, 128), f'min {mn}, count {cnt}')
    key_fmt, widget, key_step = r32(u, P + 0xca + 32), r32(u, P + 0xfa + 32), r32(u, P + 0x12a + 32)
    check('KEY has its own formatter, widget and step handler', all((key_fmt, widget, key_step)),
          f'fmt {key_fmt:#x}, widget {widget:#x}, step {key_step:#x}')

    # ---- 2. stock's Part validator ----
    cases = [  # (track, slot, page 2 in, page 2 expected out, what)
        (0, 0, [37, 1, 127, 0, 0, 0], [37, 1, 127, 0, 0, 0], "stock COMPRESSOR, FX1 (OT DEMO's 1/127/0/0/0): kept, KEY OFF"),
        (3, 1, [90, 1, 127, 0, 0, 0], [90, 1, 127, 0, 0, 0], "stock COMPRESSOR, FX2: kept"),
        (5, 0, [0, 2, 127, 64, 0, 127], [0, 2, 127, 64, 0, 127], "KEY 127 with SC-era MON/KGN/KWID: kept"),
        (1, 0, [10, 2, 8, 0, 0, 0], [10, 2, 8, 0, 0, 0], "KEY T8 / KGN -64 / KBAS OFF / KWID 0.5 by hand: kept"),
        (2, 1, [10, 3, 8, 0, 0, 0], [10, 3, 8, 0, 0, 0], "the same on FX2 with MON ON: kept"),
        (4, 0, [64, 3, 5, 70, 12, 33], [64, 3, 5, 70, 12, 33], "an ordinary setting: kept"),
        (6, 1, [64, 2, 0, 64, 0, 127], [64, 2, 0, 64, 0, 127], "SC defaults: kept"),
        (7, 0, [20, 100, 5, 70, 12, 33], [20, 3, 5, 70, 12, 33], "MON 100 too high: stock's clamp to 3"),
        (7, 1, [20, 9, 40, 70, 12, 33], [20, 3, 40, 70, 12, 33], "MON 9 clamped, KEY 40 kept (reads OFF)"),
    ]
    part = bytearray(0x18b2)
    for t, s, inp, _, _ in cases:
        part[8 * s + t] = COMP; part[block(t, s):block(t, s) + 6] = bytes(inp)
    out = validate(img, part)
    for t, s, inp, exp, what in cases:
        got = list(out[block(t, s):block(t, s) + 6])
        check('validator T%d FX%d %s' % (t + 1, s + 1, what), got == exp, 'got %s, want %s' % (got, exp))
    def stock_slot8(tab, fx):
        """this image's descriptor for FX id fx: slot 8's min and count as stock's"""
        sw = lambda a: struct.unpack('>I', stock[a - BASE:a - BASE + 4])[0]
        mine, theirs = r32(u, tab + 4 * fx), sw(tab + 4 * fx)
        if theirs == NONE_PAGE or not (0x40000400 <= theirs < 0x40000400 + len(stock)):
            return False                               # no effect on stock: another module may own the id
        try:
            return all(r32(u, mine + f + 32) == sw(theirs + f + 32) for f in (0x6a, 0x9a))
        except Exception:
            return False
    rnd = random.Random(128); n = 0; bad = []
    for rep in range(40):
        part = bytearray(0x18b2)
        for t in range(8):
            for s in range(2):
                fx = rnd.choice([i for i in range(32) if i != SPRING] + [COMP] * 8)
                part[8 * s + t] = fx
                part[block(t, s):block(t, s) + 6] = bytes(rnd.choice((127, 126, 9, 8, 200, rnd.randrange(256))) if k == 2
                                                          else rnd.randrange(128) for k in range(6))
        a, b = validate(img, part), validate(stock, part)
        for t in range(8):
            for s in range(2):
                fx = part[8 * s + t]
                tab = FX1_TAB if s == 0 else FX2_TAB
                if fx != COMP and not stock_slot8(tab, fx):
                    continue                           # an effect whose slot 8 this image redefines
                n += 1
                if a[block(t, s) + 2] != b[block(t, s) + 2]:
                    bad.append((part[8 * s + t], t + 1, s + 1, a[block(t, s) + 2], b[block(t, s) + 2]))
    check(f'validator: the KEY-slot byte as stock\'s validator leaves it, COMPRESSOR and every effect with stock\'s '
          f'descriptor, {n} slots', not bad, str(bad[:4]))

    # ---- 3. key_fmt ----
    BUF = 0x47000100

    def fmt_all(fn):
        out = []
        for v in range(256):
            u.mem_write(BUF, bytes(16)); call(u, fn, (BUF, v))
            out.append(bytes(u.mem_read(BUF, 16)).split(b'\0')[0].decode())
        return out
    texts, what = fmt_all(key_fmt), 'key_fmt'
    if len(set(texts)) == 1:                           # a wrapper (octabam's demand loader prints a
        code = bytes(u.mem_read(key_fmt, 0x40))        # placeholder while the effect is not loaded):
        for i in range(0, 0x3a, 2):                    # test the formatter it jumps to
            if code[i:i + 2] == b'\x4e\xf9':
                tgt = struct.unpack('>I', code[i + 2:i + 6])[0]
                if tgt != SPRINTF:
                    print(f'  (the descriptor\'s formatter {key_fmt:#x} prints {texts[0]!r} for every value: a wrapper; '
                          f'testing its target {tgt:#x})')
                    texts, what = fmt_all(tgt), f'key_fmt behind the wrapper {key_fmt:#x}'
                    break
    wrong = [(v, t) for v, t in enumerate(texts) if t != (f'T{v}' if 1 <= v <= 8 else 'OFF')]
    check(f'{what}: OFF, T1..T8, then OFF for 9..255', not wrong, str(wrong[:6]))

    # ---- 4. sw9_widget ----
    stock_tab = [r32(u, SW_TAB + 4 * i) for i in range(8)]
    seen = {}

    def at_sw5(uc, addr, size, ud):
        sp = uc.reg_read(UC_M68K_REG_A7)
        k = struct.unpack('>i', bytes(uc.mem_read(sp + 16, 4)))[0]
        lent = any(r32(uc, SW_TAB + 4 * i) != stock_tab[i] for i in range(8))
        seen['pos'] = -1 if k < 0 else 2 * k + (1 if lent else 0)
        uc.emu_stop()
    h = u.hook_add(UC_HOOK_CODE, at_sw5, begin=SW5, end=SW5)
    wrong = []
    for v in list(range(12)) + [33, 64, 127, 128, 200, 255]:
        seen.clear()
        call(u, widget, (10, 20, 2, v, 0, key_fmt, 0x47000200))
        for i, g in enumerate(stock_tab):              # stopped at SW5: give a lent entry back here
            u.mem_write(SW_TAB + 4 * i, struct.pack('>I', g))
        want = v if v <= 8 else 0
        if seen.get('pos') != want:
            wrong.append((v, seen.get('pos')))
    u.hook_del(h)
    check('sw9_widget: position = value for 0..8, position 0 (OFF) above 8', not wrong, str(wrong[:6]))

    # ---- 5. key_step ----
    def tally(uc, addr, size, ud):                    # one step per detent: d0 = delta, return
        sp = uc.reg_read(UC_M68K_REG_A7)
        uc.reg_write(UC_M68K_REG_D0, r32(uc, sp + 8))
        uc.reg_write(UC_M68K_REG_PC, r32(uc, sp)); uc.reg_write(UC_M68K_REG_A7, sp + 4)
    u.hook_add(UC_HOOK_CODE, tally, begin=TALLY, end=TALLY)
    writes = []
    u.hook_add(UC_HOOK_MEM_WRITE, lambda uc, acc, a, sz, v, ud: writes.append(a),
               begin=0x10000000, end=0x46ffffff)
    u.hook_add(UC_HOOK_MEM_WRITE, lambda uc, acc, a, sz, v, ud: writes.append(a),
               begin=0x80000000, end=0x8000ffff)
    wrong = []
    for v, d, want in ((0, 1, 1), (3, 1, 4), (8, 1, 8), (8, 5, 8), (0, -1, 0), (2, -5, 0), (5, -2, 3),
                       (127, 1, 1), (127, -1, 0), (127, 3, 3), (9, 1, 1), (200, 2, 2), (-1, 1, 1), (-128, 20, 8)):
        writes.clear()
        got = call(u, key_step, (2, d, v), a1=0x47000400) & 0xffffffff
        if got != want or writes:
            wrong.append((v, d, got, [hex(w) for w in writes[:3]]))
    check('key_step, any other caller: a turn stays on 0..8, above 8 steps from OFF, nothing written', not wrong, str(wrong[:5]))

    u.mem_write(DBPTR, struct.pack('>I', BLOB))
    for fx, (ret, off, lane) in HANDLERS.items():
        for part_i, t in ((0, 0), (3, 7), (1, 4)):
            u.mem_write(CUR_TRACK, bytes([t]))
            for row, d, want, what in (
                    ([33, 1, 127, 0, 0, 0], 1, [33, 1, 1, 64, 0, 127], "stock row, +1: KEY T1, KGN 64, KWID OFF"),
                    ([33, 1, 127, 0, 0, 0], -1, [33, 1, 0, 64, 0, 127], "stock row, -1: KEY OFF, KGN 64, KWID OFF"),
                    ([33, 1, 127, 10, 0, 0], 2, [33, 1, 2, 10, 0, 127], "KGN turned: kept, KWID OFF"),
                    ([33, 1, 127, 0, 5, 40], 1, [33, 1, 1, 64, 5, 40], "KBAS/KWID turned: kept, KGN 64"),
                    ([33, 2, 4, 0, 0, 0], 1, [33, 2, 5, 0, 0, 0], "KEY T4 by hand, KGN -64 / KWID 0.5: untouched")):
                work = BLOB + part_i * 0x18b2 + t * 30 + off
                sram = work - BLOB + SRAM_BANK
                ln = lane + t * 72
                for base in (work, sram, ln):
                    u.mem_write(base, bytes(row))
                writes.clear()
                got = call(u, key_step, (2, d, row[2]), ret=ret, a1=work + 2) & 0xffffffff
                exp_bytes = want[:2] + [row[2]] + want[3:]      # the handler, not key_step, stores KEY
                res = [list(u.mem_read(b, 6)) for b in (work, sram, ln)]
                ok = got == want[2] and all(r == exp_bytes for r in res)
                allowed = {b + k for b in (work, sram, ln) for k in (3, 5)}
                stray = [hex(w) for w in writes if w not in allowed and not 0x47000000 <= w < 0x47010000]
                check(f'key_step from the FX{fx} handler, Part {part_i + 1} T{t + 1}: {what}', ok and not stray,
                      f'KEY {got}, working/SRAM/lane {res}' + (f', stray writes {stray[:3]}' if stray else ''))
    print('ALL GOOD' if not fails else '%d FAIL' % len(fails))
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
