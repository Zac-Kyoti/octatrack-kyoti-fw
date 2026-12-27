#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""Lockstep comparison of the frame hook vem_frame in two linked units (an old and a new build of
the same form): random frames in, the same increment, lane, Part, live and unit state out.

    python3 tools/varispeed_frame_fuzz.py OLD.elf NEW.elf [cases] [--keep-bc]

Each case enters vem_frame after its two displaced instructions with d0 = the stock increment and
runs to RENDER_BACK. Compared: d0, d6, a3, a6, sp, the render state's increment, the lane record,
the Part bytes (both copies), the live bytes, the dirty flags and every data symbol the two units
share. Instruction counts are printed per path.

By default no case holds what the old rp_migrate's V1.8BC repair acted on (a STATIC park in
NEIGHBOR byte 0 beside BLACKPYRAMIDS_303's bytes, removed 2026-12): that repair is the one intended
difference. --keep-bc keeps those cases (and expects mismatches there).

The panel track is never the frame's track (a poll there draws captions through the UI path)."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from varispeed_unit_emu import Unit, STOP  # noqa: E402

DB = 0x400e21e0
RS, LANE, MACH = 0x80010100, 0x80010200, 0x80010000      # render state, lane record, machine byte
VALS = [0, 0, 0, 0, 1, 4, 5, 19, 34, 49, 64, 79, 94, 124, 127, 0x50, 0x4f, 0x54, 0x43, 0x58]
STATE_SYMS = ("rp_prev", "rp_pb", "rp_pp", "vf_eng", "vgx_ovr", "vgx_cl", "vgx_tgt", "vem_depth")


def bc_case(data, p1, p2):
    """The old rp_migrate's repair would act on this DB copy (STATIC's call)."""
    others = any(data[p1 + j] for j in (19, 20, 21, 22)) or any(data[p2 + j] for j in (18, 19, 20, 22))
    b0 = data[p1 + 18]
    sig = (65 <= data[p1 + 18] <= 90 and data[p1 + 18] != 0x50 and 65 <= data[p1 + 19] <= 90
           and data[p1 + 20] == 1)
    return others and b0 and b0 != 0x50 and not sig


def gen(sym, n, seed, keep_bc):
    rng = random.Random(seed)
    OM, OP1, OP2, OS5 = sym["OFF_MACH"], sym["OFF_P1"], sym["OFF_P2"], sym["OFF_SLOT5"]
    lo, hi = OM, OS5 + 40
    made = 0
    while made < n:
        part, t = rng.randrange(4), rng.randrange(8)
        data = bytearray(hi - lo)
        mach = rng.choice([0, 1, 0, 1, 0, 1, 2])
        for j in range(8):
            data[j] = mach if j == t else rng.randrange(5)
        p1, p2 = OP1 - lo + 30 * t, OP2 - lo + 30 * t
        for j in range(30):
            data[p1 + j] = rng.choice(VALS) if rng.random() < 0.3 else 0
            data[p2 + j] = rng.choice(VALS) if rng.random() < 0.15 else 0
        for m in (0, 1):
            data[p2 + 6 * m + 4] = rng.choice([0, 1, 1, 2, 3, 4, 4, 4])
            data[p1 + 6 * m] = rng.choice([0, 4, 19, 34, 64, 65, 94, 124])
        if rng.random() < 0.15:
            data[p1 + 18:p1 + 21] = rng.choice([b"CX\x01", b"OT\x01", b"P\x00\x00", b"WV\x01"])
        if rng.random() < 0.3:
            for j in (19, 20, 21, 22):
                data[p1 + j] = 0
            for j in (18, 19, 20, 22):
                data[p2 + j] = 0
        s5 = OS5 - lo + 5 * t
        for j in range(5):
            data[s5 + j] = rng.choice([0, 0, 1, 2, 0x11, 0x23, 0x05, 0x40])
        data[s5], data[s5 + 1] = rng.randrange(3), rng.randrange(3)
        if bc_case(data, p1, p2) and not keep_bc:
            continue
        copy = bytearray(data)
        if rng.random() < 0.15:
            copy[rng.choice([p1 + 18, p1 + 23, p1 + 14, p1 + 17, p1, p1 + 6])] = rng.choice(VALS)
        made += 1
        yield dict(
            t=t, m=mach, part=part, ui=rng.choice([x for x in range(8) if x != t]),
            pp=part if rng.random() < 0.85 else rng.randrange(4),
            pb=DB if rng.random() < 0.9 else DB + 4, data=data, copy=copy, lo=lo, hi=hi,
            prev=[rng.choice([0, 0, 0, 1, 1, 0xff, 0xff, 0xfe]) for _ in range(16)],
            eng=[rng.randrange(2) for _ in range(8)],
            ovr=[rng.choice([0, 0, 0, 1, 2, 3]) for _ in range(8)],
            cl=[rng.choice([0, 0, 0, 1, 2, 3]) for _ in range(8)],
            tgt=rng.choice([0xffff, 0xffff, part, 0x100 | part]),
            applied=rng.choice([part, 0xffff, (part + 1) & 3]),
            livepb=(0 if rng.random() < 0.85 else 1, part if rng.random() < 0.8 else rng.randrange(4)),
            inc=rng.choice([0x04000000, 0x02000000, 0x05a82799, 0x03f00000, 0x07fffff0,
                            rng.randrange(0x08000000)]),
            rs36=rng.randrange(1 << 32),
            lane=dict(tstr=rng.choice([0, 1, 1, 2, 3, 4, 4]), tsns=rng.randrange(256),
                      rate=rng.choice([0x4000, 0x7f00, 0x7f01, 0x3000, 0x6000, rng.randrange(0x10000)]),
                      ratemode=rng.choice([0, 0, 1]), ptch=rng.choice([4, 19, 64, 94, 124]) << 8),
            voice=rng.choice([None, 0, 1, 2, 2]),
            sets=[(rng.choice([0, 4, 4, 2]), rng.choice([2880, 2880, 500, 8000, 720, 7200, 3456]))
                  for _ in range(3)],
            tempo=rng.choice([2880, 3000, 500, 8000, 720, 7200, 3600]),
            trig=rng.choice([0, 0x10]), live=[rng.randrange(256) for _ in range(2)])


def frame(u, st):
    s = u.sym
    blk = DB + st["part"] * s["PART_STRIDE"] + st["lo"]
    sblk = s["SHADOW_ADJ"] + st["part"] * s["PART_STRIDE"] + st["lo"]
    n = st["hi"] - st["lo"]
    u.reset([(blk, n), (sblk, n), (0x80000000, 0x8000), (0x80010000, 0x1000),
             (s["SET_STATIC"], 3 * s["SET_STRIDE"]), (s["SET_FLEX"], 3 * s["SET_STRIDE"]),
             (DB + s["DIRTY_PARTS"], 4), (DB + s["DIRTY_DB2"], 4), (s["DIRTY_SRAM"], 4),
             (s["DIRTY_GLOBAL"], 4), (s["TRIGB"], 8)])
    u.cpu.mem_write(s["RENDER_BACK"], bytes.fromhex("4ef9") + STOP.to_bytes(4, "big"))
    u.put(s["DB_PTR"], DB)
    u.put(s["UI_TRACK"], st["ui"], 1)
    u.put(s["PART_B"], st["part"], 1)
    u.cpu.mem_write(blk, bytes(st["data"]))
    u.cpu.mem_write(sblk, bytes(st["copy"]))
    u.cpu.mem_write(s["rp_prev"], bytes(st["prev"]))
    u.put(s["rp_pb"], st["pb"])
    u.put(s["rp_pp"], st["pp"], 1)
    u.cpu.mem_write(s["vf_eng"], bytes(st["eng"]))
    if "vgx_ovr" in s:
        u.cpu.mem_write(s["vgx_ovr"], bytes(st["ovr"]))
        u.cpu.mem_write(s["vgx_cl"], bytes(st["cl"]))
        u.put(s["vgx_tgt"], st["tgt"], 2)
    u.put(s["APPLIED_B"], st["applied"], 2)
    t = st["t"]
    u.put(s["LIVE_PB"] + t, st["livepb"][0], 1)
    u.put(s["LIVE_PB"] + 8 + t, st["livepb"][1], 1)
    for k, (tm, bpm) in enumerate(st["sets"]):
        for table in ("SET_STATIC", "SET_FLEX"):
            base = s[table] + k * s["SET_STRIDE"]
            u.put(base + 0x110, tm)
            u.put(base + 0x114, bpm)
    if st["voice"] is not None:
        table = "SET_FLEX" if st["m"] == 1 else "SET_STATIC"
        u.put(s["VOICE"] + 168 * t + 8, s[table] + st["voice"] * s["SET_STRIDE"])
    u.put(s["TEMPO24"], st["tempo"])
    u.put(s["TRIGB"] + t, st["trig"], 1)
    u.put(s["LIVE_P1"] + 72 * t, st["live"][0], 1)
    u.put(s["LIVE_P2"] + 72 * t + s["TSNS_SLOT2"], st["live"][1], 1)
    L = st["lane"]
    u.put(LANE, L["ptch"], 2)
    u.put(LANE + 6, L["rate"], 2)
    u.put(LANE + 27, L["ratemode"], 1)
    u.put(LANE + 28, L["tstr"], 1)
    u.put(LANE + 29, L["tsns"], 1)
    u.put(MACH, st["m"], 1)
    u.put(RS + 36, st["rs36"])
    stack = [0] * 12 + [t]                        # 52(sp) = the track
    regs_in = (st["inc"], 0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77)
    aregs_in = (0x101, 0x202, 0x303, RS, 0x505, MACH, LANE)
    cnt = u.call(s["vem_frame"] + 4, dregs=regs_in, aregs=aregs_in, stack=stack)
    assert u.pc() == STOP
    out = [u.dreg(0), u.dreg(6), u.areg(3), u.areg(6), u.cpu.reg_read(UC_A7)]
    mem = [u.get(blk, n), u.get(sblk, n), u.get(0x80000000, 0x8000), u.get(0x80010000, 0x1000),
           u.get(DB + s["DIRTY_PARTS"], 4), u.get(DB + s["DIRTY_DB2"], 4),
           u.get(s["DIRTY_SRAM"], 4), u.get(s["DIRTY_GLOBAL"], 4), u.get(s["TRIGB"], 8)]
    return out, mem, cnt


def unit_state(u, sizes):
    return [u.get(u.sym[name], size) for name, size in sizes]


from unicorn.m68k_const import UC_M68K_REG_A7 as UC_A7  # noqa: E402


def sizes_of(a, b):
    """Shared data symbols and the bytes to compare (up to the next symbol in either unit)."""
    out = []
    for name in STATE_SYMS:
        if name in a.sym and name in b.sym:
            gap = []
            for u in (a, b):
                later = sorted(v for v in u.sym.values() if v > u.sym[name])
                gap.append(later[0] - u.sym[name] if later else 16)
            out.append((name, min(min(gap), 16)))
    return out


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    keep_bc = "--keep-bc" in sys.argv
    old, new = Unit(args[0]), Unit(args[1])
    n = int(args[2]) if len(args) > 2 else 20000
    sizes = sizes_of(old, new)
    fails, co, cn = 0, 0, 0
    for k, st in enumerate(gen(new.sym, n, 4711, keep_bc)):
        a, b = frame(old, st), frame(new, st)
        sa, sb = unit_state(old, sizes), unit_state(new, sizes)
        co += a[2]
        cn += b[2]
        if a[:2] != b[:2] or sa != sb:
            fails += 1
            if fails <= 3:
                print("  MISMATCH", k, {x: st[x] for x in ("t", "m", "part", "pp")}, st["lane"])
    print(f"{Path(args[1]).parent.name}: {n} frames, {fails} mismatches; compared state "
          f"{', '.join(nm for nm, _ in sizes)}; mean instructions old {co / n:.1f}, new {cn / n:.1f}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
