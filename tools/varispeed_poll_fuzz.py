#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""vf_adopt vs rp_swap (the frame poll's fast path, PR #9): a randomized comparison in each built
unit, with instruction counts per path. Run after build_varispeed.py and build_varispeed_emus.py:

    python3 tools/varispeed_poll_fuzz.py [cases]

It randomizes the whole track record (both pages, the slot bytes, VM, both VPs, the old parks of
page 1 and page 2, machine signatures and BP's mark, drift in the SRAM copy), PART_B 0..3,
rp_pb / rp_pp mismatches, tracks 0..7 and each slot's sample TSMODE / BPM. Both entries must leave
the same registers d0 d2 d3 d4 d6 d7, the same Part bytes in both copies, the same live bytes and
the same unit state (every section of the unit). The panel track is never the polled track
(rp_swap would draw its captions; vf_adopt hands that case to rp_swap)."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from varispeed_unit_emu import Unit  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
UNITS = [("VARISPEED", ROOT / "out/vari_build/vem_5407.elf"),
         ("VARISPEED beside BLACKPYRAMIDS_303", ROOT / "out/vari_build_vem_bp/vem_5407.elf"),
         ("VARISPEED_EMUS", ROOT / "out/vem_build/vem2_5407.elf")]
DB = 0x400e21e0
VALS = [0, 0, 0, 0, 1, 4, 5, 19, 34, 49, 64, 79, 94, 124, 127, 0x50, 0x4f, 0x54, 0x43, 0x58]


def states(sym, n, seed):
    rng = random.Random(seed)
    OM, OP1, OP2, OS5 = sym["OFF_MACH"], sym["OFF_P1"], sym["OFF_P2"], sym["OFF_SLOT5"]
    lo, hi = OM, OS5 + 40
    for k in range(n):
        part, t = rng.randrange(4), rng.randrange(8)
        data = bytearray(hi - lo)
        mach = rng.choice([0, 1, 0, 1, 0, 1, 2, 3, 4])
        for j in range(8):
            data[j] = mach if j == t else rng.randrange(5)
        p1, p2 = OP1 - lo + 30 * t, OP2 - lo + 30 * t
        for j in range(30):
            data[p1 + j] = rng.choice(VALS) if rng.random() < 0.35 else 0
            data[p2 + j] = rng.choice(VALS) if rng.random() < 0.2 else 0
        for m in (0, 1):                                    # TSTR and the PTCH slot
            data[p2 + 6 * m + 4] = rng.choice([0, 1, 2, 3, 4, 4, 4])
            data[p1 + 6 * m] = rng.choice([0, 4, 19, 34, 64, 65, 94, 124])
        if rng.random() < 0.15:                             # a signature / BP's mark
            data[p1 + 18:p1 + 21] = rng.choice([b"CX\x01", b"OT\x01", b"P\x00\x00", b"WV\x01"])
        if rng.random() < 0.3:                              # NEIGHBOR holds VARISPEED's parks alone
            for j in (19, 20, 21, 22):
                data[p1 + j] = 0
            for j in (18, 19, 20, 22):
                data[p2 + j] = 0
            for j in (18, 23):
                data[p1 + j] = rng.choice([0, 0, 4, 64, 94])
            for j in (21, 23):
                data[p2 + j] = rng.choice([0, 0, 1, 64, 127])
        s5 = OS5 - lo + 5 * t
        for j in range(5):
            data[s5 + j] = rng.choice([0, 0, 1, 2, 0x11, 0x23, 0x05, 0x40])
        data[s5], data[s5 + 1] = rng.randrange(3), rng.randrange(3)
        copy = bytearray(data)
        if rng.random() < 0.2:
            for _ in range(rng.randrange(1, 4)):
                copy[rng.choice([p1 + 18, p1 + 23, p1 + 14, p1 + 17, p1, p1 + 6, p2 + 21, p2 + 23])] = \
                    rng.choice(VALS)
        yield dict(
            t=t, m=mach if mach < 2 and rng.random() < 0.85 else rng.randrange(2),
            cand=rng.randrange(2), part=part, ui=rng.choice([x for x in range(8) if x != t]),
            pp=part if rng.random() < 0.9 else rng.randrange(4),
            pb=DB if rng.random() < 0.93 else DB + 4,
            prev=rng.choice([0xffff] * 6 + [0x0100, 0x0001, 0, 0x0101, 0xfefe, 0xff00, 0x00ff,
                                            0x01ff, 0xff01, 0x0100, 0x0001]),
            data=data, copy=copy, lo=lo, hi=hi,
            sets=[(rng.choice([0, 4, 2]), rng.choice([2880, 2880, 500, 8000, 720, 7200]))
                  for _ in range(3)])


def run(u, entry, st):
    sym = u.sym
    blk = DB + st["part"] * sym["PART_STRIDE"] + st["lo"]
    sblk = sym["SHADOW_ADJ"] + st["part"] * sym["PART_STRIDE"] + st["lo"]
    n = st["hi"] - st["lo"]
    u.reset([(blk, n), (sblk, n), (0x80000000, 0x1000), (sym["SET_STATIC"], 3 * sym["SET_STRIDE"]),
             (sym["SET_FLEX"], 3 * sym["SET_STRIDE"]), (DB + sym["DIRTY_PARTS"], 4),
             (DB + sym["DIRTY_DB2"], 4), (sym["DIRTY_SRAM"], 4), (sym["DIRTY_GLOBAL"], 4)])
    u.put(sym["DB_PTR"], DB)
    for i in range(4):
        u.put(sym["rp_prev"] + 4 * i, 0xffffffff)
    u.put(sym["rp_prev"] + st["t"] * 2, st["prev"], 2)
    u.put(sym["rp_pb"], st["pb"])
    u.put(sym["rp_pp"], st["pp"], 1)
    u.put(sym["UI_TRACK"], st["ui"], 1)
    u.put(sym["PART_B"], st["part"], 1)
    u.cpu.mem_write(blk, bytes(st["data"]))
    u.cpu.mem_write(sblk, bytes(st["copy"]))
    for k, (tm, bpm) in enumerate(st["sets"]):
        for table in ("SET_STATIC", "SET_FLEX"):
            base = sym[table] + k * sym["SET_STRIDE"]
            u.put(base + 0x110, tm)
            u.put(base + 0x114, bpm)
    # rp_swap takes the track in d1, vf_adopt in d2 (d1 is scratch for it)
    d = (0, st["t"] if entry == "rp_swap" else 99, st["t"], st["m"], st["cand"], 9, 123, 456)
    cnt = u.call(sym[entry], dregs=d)
    regs = [u.dreg(i) for i in (0, 2, 3, 4, 6, 7)]
    mem = [u.get(blk, n), u.get(sblk, n), u.get(0x80000000, 0x1000),
           u.get(DB + sym["DIRTY_PARTS"], 4), u.get(DB + sym["DIRTY_DB2"], 4),
           u.get(sym["DIRTY_SRAM"], 4), u.get(sym["DIRTY_GLOBAL"], 4)]
    mem += [u.get(vma, len(data)) for _, vma, data in u.secs]
    return regs, mem, cnt


def apply_check(u, n, seed):
    """rp_apply2, the hook on the light Part apply 0x40009e00 (octabam #1509): rp_prev is forgotten
    exactly when the call's (bank, Part) differs from the published 0x80001828/29 (HOLD while a hold
    wrapper runs), and the stock prologue it replays gets the caller's registers: d0, d2-d7, a1-a6 as
    passed, sp lowered by its 76-byte frame. -> mismatches."""
    from varispeed_unit_emu import STOP
    rng = random.Random(seed)
    sym = u.sym
    fails = 0
    for _ in range(n):
        u.reset([(0x80000000, 0x2000)])
        u.cpu.mem_write(0x40009e08, bytes.fromhex("4ef9") + STOP.to_bytes(4, "big"))
        prev = bytes(rng.choice([0, 1, 0xfe]) for _ in range(16))
        u.cpu.mem_write(sym["rp_prev"], prev)
        depth = rng.choice([0, 0, 0, 1])
        u.put(sym["vem_depth"], depth, 1)
        pb, pp = rng.randrange(16), rng.randrange(4)
        u.put(0x80001828, pb, 1)
        u.put(0x80001829, pp, 1)
        bank = pb if rng.random() < 0.6 else rng.randrange(16)
        part = pp if rng.random() < 0.6 else rng.randrange(4)
        d = [rng.randrange(1 << 32) for _ in range(8)]
        a = [rng.randrange(1 << 32) for _ in range(7)]
        u.call(sym["rp_apply2"], dregs=d, aregs=a, stack=[bank, part])
        got = u.get(sym["rp_prev"], 16)
        changed = (bank, part) != (pb, pp)
        want = (bytes([0xfe] * 16) if depth else bytes([0xff] * 16)) if changed else prev
        regs_ok = (all(u.dreg(i) == d[i] for i in (0, 2, 3, 4, 5, 6, 7))
                   and all(u.areg(i) == a[i] for i in range(1, 7)))
        if got != want or not regs_ok or u.pc() != STOP:
            fails += 1
    return fails


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    bad = 0
    for name, elf in UNITS:
        u = Unit(elf)
        af = apply_check(u, 2000, 99)
        bad += af
        print(f"{name}: rp_apply2, 2000 light applies, {af} mismatches")
        stats, fails = {}, 0
        for k, st in enumerate(states(u.sym, n, 1729)):
            a, b = run(u, "rp_swap", st), run(u, "vf_adopt", st)
            if a[:2] != b[:2]:
                fails += 1
                if fails <= 3:
                    print("  MISMATCH", k, {x: st[x] for x in ("t", "m", "cand", "part", "pp", "prev")})
            key = (st["prev"] == 0xffff, st["cand"])
            s = stats.setdefault(key, [0, 0, 0])
            s[0] += 1
            s[1] += a[2]
            s[2] += b[2]
        bad += fails
        print(f"{name}: {n} cases, {fails} mismatches")
        for (first, cand), (c, x, y) in sorted(stats.items()):
            print(f"  {'first sight' if first else 'known      '} cand={cand}  n={c:5}  "
                  f"rp_swap {x / c:6.1f}  vf_adopt {y / c:6.1f} instructions (mean)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
