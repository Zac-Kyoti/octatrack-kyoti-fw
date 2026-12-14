"""SIDECHAIN_COMPRESSOR sc_key127 (2026-12-13): stock's Part validator (0x40002318, every Part load) on a built image.

A COMPRESSOR saved on stock firmware holds 127 where SIDE-CHAIN reads KEY; without sc_key127 the validator clamps it
to 8 (KEY T8), the setting sc_norm cannot tell from the user's own. With it, that COMPRESSOR's side-chain resets
(MON OFF, KEY OFF, KGN 64, KBAS OFF, KWID OFF; RMS kept) and every in-range setting, the hand-dialled KEY T8 / KGN -64 /
KBAS OFF / KWID 0.5 included, is kept. Any other effect's byte in that slot comes out as stock's validator leaves it.
The validator runs from 0x40002320 with its two displaced instructions done here, so an image whose entry is
spliced (BLACKPYRAMIDS_303's ot_validate, in DRAM) runs the same stock body.

Run: <octabam venv python> tools/emu_sc_key127.py <mainos image> [--expect-old] [--runtime FILE@ADDR]
--runtime maps an unpacked DRAM runtime (octabam: out/platform/runtime.raw @ its link address) for a form whose
sc_cf lives there. "Other effects" compare against the same image with both sites put back to stock's bytes.
"""
import random, struct, sys, pathlib
from unicorn import Uc, UC_ARCH_M68K, UC_MODE_BIG_ENDIAN
from unicorn.m68k_const import *
ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE, PART, SP, STOP = 0x40000400, 0x41000000, 0x47008000, 0x40000100
COMP, SPRING = 0x18, 0x15
fails = []
RUNTIME = None                                         # (bytes, address) of a DRAM runtime, --runtime
SITES = ((0x400028ea, bytes.fromhex('200153801940000c5282')), (0x4000295a, bytes.fromhex('20015380194000125282')))

def validate(img, part):
    u = Uc(UC_ARCH_M68K, UC_MODE_BIG_ENDIAN); u.ctl_set_cpu_model(UC_CPU_M68K_CFV4E)
    u.mem_map(0x40000000, ((len(img) + 0x400 + 0xfff) & ~0xfff) + 0x1000); u.mem_write(BASE, img)
    u.mem_map(PART, 0x10000); u.mem_map(0x47000000, 0x10000); u.mem_map(0x80000000, 0x10000)
    u.mem_write(STOP, b'\x4e\x71'); u.mem_write(PART, bytes(part))
    if RUNTIME:
        rb, ra = RUNTIME; lo = ra & ~0xfff
        u.mem_map(lo, ((ra + len(rb) - lo) + 0xfff) & ~0xfff); u.mem_write(ra, rb)
    sp = SP - 8 - 96                                   # the entry's lea -96(%sp) and movem, done here
    u.mem_write(SP - 8, struct.pack('>II', STOP, PART))
    u.mem_write(sp, bytes(40))                         # d2-d7/a2-a5 saved: zeros, restored the same
    u.reg_write(UC_M68K_REG_A7, sp)
    u.emu_start(0x40002320, STOP, count=2000000)
    return bytearray(u.mem_read(PART, 0x18b2))

def block(t, s): return 0x2f2 + t * 30 + 12 + 6 * s     # RMS MON KEY KGN KBAS KWID

def check(name, ok, info=''):
    print(('  ok   ' if ok else '  FAIL ') + name + (('  ' + info) if info else ''))
    if not ok: fails.append(name)

def main():
    global RUNTIME
    img = pathlib.Path(sys.argv[1]).read_bytes(); expect_old = '--expect-old' in sys.argv
    if '--runtime' in sys.argv:
        f, a = sys.argv[sys.argv.index('--runtime') + 1].rsplit('@', 1)
        RUNTIME = (pathlib.Path(f).read_bytes(), int(a, 0))
    ref = bytearray(img)                               # this image, both sites as stock
    for site, b in SITES: ref[site - BASE:site - BASE + len(b)] = b
    stock = bytes(ref)
    print('sc_key127 on', sys.argv[1], '(control: the image without it)' if expect_old else '')
    reset = lambda rms: [rms, 2, 0, 64, 0, 127]
    cases = [  # (track, slot, page 2 in, page 2 expected out, what)
        (0, 0, [37, 1, 127, 0, 0, 0], reset(37), "stock COMPRESSOR, FX1 (OT DEMO's 1/127/0/0/0)"),
        (3, 1, [90, 1, 127, 0, 0, 0], reset(90), "stock COMPRESSOR, FX2"),
        (5, 0, [0, 2, 127, 64, 0, 127], reset(0), "KEY 127 with SC-era MON/KGN/KWID"),
        (1, 0, [10, 2, 8, 0, 0, 0], [10, 2, 8, 0, 0, 0], "KEY T8 / KGN -64 / KBAS OFF / KWID 0.5 by hand: kept"),
        (2, 1, [10, 3, 8, 0, 0, 0], [10, 3, 8, 0, 0, 0], "the same on FX2 with MON ON: kept"),
        (4, 0, [64, 3, 5, 70, 12, 33], [64, 3, 5, 70, 12, 33], "an ordinary setting: kept"),
        (6, 1, [64, 2, 0, 64, 0, 127], [64, 2, 0, 64, 0, 127], "SC defaults: kept"),
        (7, 0, [20, 100, 5, 70, 12, 33], [20, 3, 5, 70, 12, 33], "MON 100 (not KEY) too high: stock's clamp to 3, no reset"),
        (7, 1, [20, 9, 4, 70, 12, 33], [20, 3, 4, 70, 12, 33], "the same on FX2, MON 9"),
    ]
    part = bytearray(0x18b2)
    for t, s, inp, _, _ in cases:
        part[8 * s + t] = COMP; part[block(t, s):block(t, s) + 6] = bytes(inp)
    out = validate(img, part)
    for t, s, inp, exp, what in cases:
        got = list(out[block(t, s):block(t, s) + 6])
        if expect_old and inp[2] == 127: exp = inp[:2] + [8] + inp[3:]
        check('T%d FX%d %s' % (t + 1, s + 1, what), got == exp, 'got %s, want %s' % (got, exp))
    # every other effect: the KEY-position byte as stock's validator leaves it (stock image, stock descriptors)
    rnd = random.Random(127); n = 0
    for rep in range(40):
        part = bytearray(0x18b2)
        for t in range(8):
            for s in range(2):
                fx = rnd.choice([i for i in range(32) if i not in (COMP, SPRING)])
                part[8 * s + t] = fx
                part[block(t, s):block(t, s) + 6] = bytes(rnd.choice((127, 126, 9, 8, 200, rnd.randrange(256))) if k == 2 else rnd.randrange(128) for k in range(6))
        a, b = validate(img, part), validate(stock, part)
        for t in range(8):
            for s in range(2):
                n += 1
                if a[block(t, s) + 2] != b[block(t, s) + 2]:
                    check('FX id %d T%d FX%d KEY-slot byte as stock' % (part[8 * s + t], t + 1, s + 1), False, '%d vs stock %d' % (a[block(t, s) + 2], b[block(t, s) + 2]))
    check('other effects: the KEY-slot byte as stock in %d slots' % n, not any(f.startswith('FX id') for f in fails))
    print('ALL GOOD' if not fails else '%d FAIL' % len(fails))
    sys.exit(1 if fails and not expect_old else 0)

if __name__ == '__main__':
    main()
