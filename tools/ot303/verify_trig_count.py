#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""Trig Count on a BLKPYRAMD track (backlog 30; the author, 2026-12-10: "BP303 does not respect the OT's retrig (trig
count)"). ot_emu, BOTLI, the runtime's own counters, trace and event log. T2 a BLKPYRAMD, notes on steps 1 and 9 of
pattern 0 (16 steps); step 1's trig word (TRAC + 0x89a + 2 s, bits 15-13 = count - 1) carries a Trig Count:
  c1   count 1: one note per trig
  c4   count 4: step 1 plays 4 hits (each GATE's share of a quarter step), step 9 one note; no stray flags
  c4n  count 4, and a note on step 2 too (queued a step ahead, during step 1's hits): the hits never take it
  c3t  count 3, trigless locks on steps 2-3 (a tie): 3 hits, the last one held through the tie
    python3 tools/ot303/verify_trig_count.py [image] [elf]   (default: the standalone unit)"""
import os, sys, tempfile, concurrent.futures as cf
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import verify_ot303 as V
import verify_one_per_core as O
IMAGE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out/BLACKPYRAMIDS_303/mainos_blackpyramids_303.bin')
if len(sys.argv) > 2:
    V.ELF = sys.argv[2]
S = V.syms()
PART, B0 = O.PART, V.BANK0
FRAMES = int(os.environ.get('TC_FRAMES', '9000'))
T = 1                                    # T2


def line(t, pat, notes, ties=()):
    out = []
    for off, val in ((0x04, sum(1 << x for x in notes)), (0x0c, 0), (0x14, sum(1 << x for x in ties)), (0x4c, 0)):
        out += [f'{B0 + pat * 0x8ed8 + t * 0x91a + off + i:#x}={b:#x}' for i, b in enumerate(val.to_bytes(4, 'big'))]
    return out


def tcount(t, pat, s, n):                # the trig word's high byte: count - 1 in bits 7-5, micro-timing 0
    return [f'{B0 + pat * 0x8ed8 + t * 0x91a + 0x89a + 2 * s:#x}={(n - 1) << 5:#x}']


def bp(t):
    out = [f'{PART + 0x22 + t:#x}=1'] + [f'{PART + 60 + 30 * t + i:#x}={c:#x}' for i, c in enumerate(b'OT\x01')]
    out += [f'{PART + (0x2a if k < 6 else 0x1da) + 30 * t + 6 + k % 6:#x}={v:#x}' for k, v in enumerate(V.DEFAULTS)]
    out += [f'{0x80000810 + 72 * t + 0x20 + k - 6:#x}={v:#x}' for k, v in enumerate(V.DEFAULTS) if k >= 6]
    return out


BASE = bp(T) + tcount(T, 0, 8, 1) + tcount(T, 0, 1, 1)
SC = {'c1': BASE + line(T, 0, [0, 8]) + tcount(T, 0, 0, 1), 'c4': BASE + line(T, 0, [0, 8]) + tcount(T, 0, 0, 4),
      'c4n': BASE + line(T, 0, [0, 1, 8]) + tcount(T, 0, 0, 4), 'c3t': BASE + line(T, 0, [0, 8], [1, 2]) + tcount(T, 0, 0, 3)}
WANT = {'c1': ['s1', 's9'], 'c4': ['s1', 'HIT', 'HIT', 'HIT', 's9'], 'c4n': ['s1', 'HIT', 'HIT', 'HIT', 's2', 's9'],
        'c3t': ['s1', 'HIT', 'HIT', 's9']}
DUMPS = ['ot_retrigs,4', 'ot_evlog,128', 'ot_evptch,32', 'ot_evn,4', 'ot_trigs,4', 'ot_strayflags,4', 'ot_trace,512', 'ot_tracet,512',
         'ot_tracen,4', 'ot_frames,4']


def run(pokes):
    with tempfile.TemporaryDirectory() as td:
        md = ';'.join(f'{S[d.split(",")[0]]:#x},{d.split(",")[1]}={td}/{d.split(",")[0]}.bin' for d in DUMPS)
        args = ['--sequencer', '--internal-clock', '--frames', str(FRAMES), '--step', '-:poke:' + ';'.join(pokes),
                '--mem-dump', md]
        p = V.emu(IMAGE, args, td)
        return p, {f[:-4]: open(os.path.join(td, f), 'rb').read() for f in os.listdir(td) if f.endswith('.bin')}


with cf.ThreadPoolExecutor(4) as ex:
    res = {k: f.result() for k, f in {k: ex.submit(run, v) for k, v in SC.items()}.items()}
w = lambda b, i: int.from_bytes(b[4 * i:4 * i + 4], 'big')
ok = True
for k, (p, g) in res.items():
    if p.returncode or 'ot_evn' not in g:
        print(f'{k}: rc {p.returncode}\n{p.stderr[-2000:]}'); ok = False; continue
    n, tn = w(g['ot_evn'], 0), w(g['ot_tracen'], 0)
    stray = w(g['ot_strayflags'], 0)
    print(f'{k}: frames {w(g["ot_frames"], 0)}, notes taken {w(g["ot_trigs"], 0)}, hits {w(g["ot_retrigs"], 0)}, '
          f'stray flags {stray}, events {n}')
    loop1 = []
    for i in range(max(0, tn - 128), tn):
        x, f = w(g['ot_trace'], i & 127), w(g['ot_tracet'], i & 127)
        if (x >> 24 & 15) != T or x >> 28 != 2:
            continue
        a, b = x >> 16 & 0xff, x & 0xffff
        name = 'stray' if a >= 0xfe else 'HIT' if a == 0xfd else f's{a + 1}'
        if f < 6600:
            loop1.append(name)
        print(f'   f{f:6d} flag {name:5s} flag {b >> 8:#04x} queued {b & 0xff}')
    evs = [w(g['ot_evlog'], i & 31) for i in range(0, min(n, 32))]
    print('   events (ev, gate): ' + ', '.join(f'{e >> 24 & 15}/{e & 0xffffff}' for e in evs))
    c = loop1 == WANT[k] and stray == 0
    print(f'   {"ok  " if c else "FAIL"} the first loop\'s flags {loop1} (want {WANT[k]}), no stray flags')
    gates = [e & 0xffffff for e in evs]
    if k != 'c1':   # the hits: GATE's share of 1/N step each; the last one held through a tie (c3t)
        hits = gates[:WANT[k].count('HIT') + 1]
        g = hits[0]
        cg = g > 0 and all(x == g for x in hits[:-1]) and (hits[-1] > 3 * g if k == 'c3t' else hits[-1] == g)
        print(f'   {"ok  " if cg else "FAIL"} the hits\' gates {hits}')
        c &= cg
    ok &= c
print('ALL GOOD' if ok else 'FAILED')
sys.exit(0 if ok else 1)
