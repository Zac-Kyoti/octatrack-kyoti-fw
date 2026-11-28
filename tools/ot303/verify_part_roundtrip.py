#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""OCTABAM44 item 8 (2026-11-27): cued switches back and forth between a Part with an OT-303 on one track and a Part
with an OT-303 on another track of the same core. From the second switch on, the incoming track's pair still named
the Part from its last stint, so it ranked as having had its trig a step early, and the outgoing pattern's last step
was lost (forget_stale). ot_emu (no audio: the voice is not in this emulator's mix), BOTLI, the runtime's own trace
(ot_trace / ot_tracet, frames = ot_frames: kind 2 = a trig flag the renderer took as an OT-303, a = the step).
Layouts: every step, or the first trig on step 5, in both patterns; T3 -> T2 and T2 -> T3. Four switches each: at
every hand-over the outgoing track's last note is step 16 and the incoming track's first is its first trig.
    python3 tools/ot303/verify_part_roundtrip.py [image] [elf]   (default: the standalone unit)"""
import os, sys, tempfile, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import verify_ot303 as V
import verify_one_per_core as O
IMAGE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out/BLACKPYRAMIDS_303/mainos_blackpyramids_303.bin')
if len(sys.argv) > 2:
    V.ELF = sys.argv[2]
S = V.syms(); PART, STRIDE, B0 = O.PART, O.STRIDE, V.BANK0
def line(t, pat, steps):
    v = sum(1 << x for x in steps)
    return [f'{B0 + pat * 0x8ed8 + t * 0x91a + off + i:#x}={b:#x}' for off, val in ((0x04, v), (0x0c, 0), (0x14, 0), (0x4c, 0)) for i, b in enumerate(val.to_bytes(4, 'big'))]
def bp(t, p):
    o = p * STRIDE
    out = [f'{PART + o + 0x22 + t:#x}=1'] + [f'{PART + o + 60 + 30 * t + i:#x}={c:#x}' for i, c in enumerate(b'OT\x01')]
    out += [f'{PART + o + (0x2a if k < 6 else 0x1da) + 30 * t + 6 + k % 6:#x}={v:#x}' for k, v in enumerate(V.DEFAULTS)]
    if p == 0: out += [f'{0x80000810 + 72 * t + 0x20 + k - 6:#x}={v:#x}' for k, v in enumerate(V.DEFAULTS) if k >= 6]
    return out
lens = lambda t, pat: [f'{B0 + pat * 0x8ed8 + t * 0x91a + 0x50:#x}=0x10']
def sc(o, n, st):
    return (o, n, bp(o, 0) + line(o, 0, st) + lens(o, 0) + line(n, 0, []) + lens(n, 0)
            + bp(n, 1) + line(n, 1, st) + lens(n, 1) + line(o, 1, []) + lens(o, 1), min(st))
SC = {f'{d}{"".join(map(str, (o + 1, n + 1)))}{tag}': sc(o, n, st) for tag, st in (('all', range(16)), ('s5', range(4, 16)))
      for d, (o, n) in (('rt', (2, 1)), ('ft', (1, 2)))}
PAT = 16 * 441
CUES = [(9000, 1)] + [(14119 + i * PAT + 800, 0 if i % 2 == 0 else 1) for i in range(3)]
FRAMES = 14119 + 3 * PAT + 2600
w = lambda b, i: int.from_bytes(b[4 * i:4 * i + 4], 'big')
def run(k):
    with tempfile.TemporaryDirectory() as td:
        args = ['--sequencer', '--internal-clock', '--frames', str(FRAMES), '--step', '-:poke:' + ';'.join(SC[k][2])]
        for fr, p in CUES: args += ['--step', f'{fr}:call:{O.CUE:#x},0,{p}']
        DS = list(range(9000, FRAMES, 1500))
        for fr in DS:
            args += ['--step', f'{fr}:dump:{S["ot_trace"]:#x},512={td}/a{fr}.bin;{S["ot_tracet"]:#x},512={td}/b{fr}.bin;{S["ot_tracen"]:#x},4={td}/n{fr}.bin']
        p = V.emu(IMAGE, args, td)
        ev = set()
        for fr in DS:
            a, b = open(f'{td}/a{fr}.bin', 'rb').read(), open(f'{td}/b{fr}.bin', 'rb').read()
            n = w(open(f'{td}/n{fr}.bin', 'rb').read(), 0)
            ev |= {(w(b, j & 127), w(a, j & 127)) for j in range(max(0, n - 128), n)}
    return k, p.returncode, sorted(ev)
with cf.ThreadPoolExecutor(4) as ex:
    res = list(ex.map(run, SC))
ok = True
for k, rc, ev in res:
    o, n, first = SC[k][0], SC[k][1], SC[k][3]
    takes = [(f, x >> 24 & 15, x >> 16 & 255) for f, x in ev if x >> 28 == 2 and (x >> 16 & 255) < 64]
    hands = [(takes[i - 1], takes[i]) for i in range(1, len(takes)) if takes[i][1] != takes[i - 1][1]]
    good = rc == 0 and len(hands) == 4
    print(f'{k}: rc {rc}; {len(takes)} takes, {len(hands)} hand-overs')
    for a, b in hands:
        g = a[2] == 15 and b[2] == first and abs(b[0] - a[0] - (1 + first) * 441) <= 2
        good &= g
        print(f'   {"ok  " if g else "FAIL"} T{a[1] + 1} last step {a[2] + 1} at {a[0]} -> T{b[1] + 1} first step {b[2] + 1} at {b[0]} (gap {b[0] - a[0]}, want {(1 + first) * 441})')
    ok &= good
print('ALL GOOD' if ok else 'FAILED')
sys.exit(0 if ok else 1)
