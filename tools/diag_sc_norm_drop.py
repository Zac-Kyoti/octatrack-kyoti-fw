#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
SIDECHAIN_COMPRESSOR KEY RANGE on the load paths (emulator; 2026-12-27 sc_norm dropped, Modwerk #3216;
2026-12-28 KEY RANGE).

KEY keeps stock's count 128 and every KEY above 8 is OFF (key_fmt, key_step, the switch, the DSP).
Nothing rewrites a stored KEY any more: sc_norm (a per-frame scan) and sc_key127 (the Part
validator's clamp turned into a reset) are gone. A COMPRESSOR saved on stock firmware (page 2 =
RMS 0 / 1 / 127 / 0 / 0 / 0) must therefore come through every path exactly as saved -- KEY 127,
which plays OFF -- and never as a real key: the failure this run looks for is the old clamp of 127
to 8 = KEY T8 (count 9), or any other path that turns it into 1..8. An image that still carries
sc_norm gets both its copier sites put back to stock first.

On a real export (audio side):
  0. load the project from the card (route A, the real tasks);
  1. a stock COMPRESSOR poked into FX2 of T1 and FX1 of T2 in every Part of the bank, working AND
     SAVE PART copies, then SAVE PROJECT: the card now holds what stock firmware writes;
  2. RELOAD the project from the card       -> every poked slot = the stock row;
  3. stock's Part reload 0x4004aab4 (SAVE PART copy -> working) after an edit -> the stock row;
  4. PLAY 2 s, STOP, PLAY, STOP (the transport start's re-apply): the lane holds KEY 127;
  5. [BANK] + [TRACK 1] (RELOAD_FROM_PROJECT: T1's slice from the card's PART chunk, stock's parser
     0x4008be2c, which ends in the validator; CLYPS' card loads call the same parser) after an
     edit -> T1 FX2 = the stock row (needs an image with RELOAD_FROM_PROJECT: KYOTI V1.9);
  6. the battery-SRAM bank copy this load wrote (0x1001614e) holds the stock rows as saved;
  7. turning KEY through the real page-2 encoder handlers (FX2 0x4003a9dc on T1, FX1 0x4003abe4 on
     T2, the real step tally): KEY T1, and the stock row's KGN 0 / KWID 0 -> 64 / OFF in the working
     Part, the SRAM bank copy and the lane; a second turn T2 with KGN/KWID as they are; turned back
     past OFF it stays OFF; then SAVE PROJECT and a reload keep the turned rows.

POWER-UP after flashing over stock firmware, in two runs:
  --make-sram FILE (on the STOCK image, nothing patched): load, stock COMPRESSOR rows into every
     Part, SAVE PROJECT, load again (stock block-copies that bank, KEY 127 included, into SRAM),
     dump the SRAM window 0x10000000..0x10100000 to FILE;
  --power-up FILE (on the image under test): boot with that SRAM and no project load, run 8 s,
     transport PLAY / STOP. 0x40025770 validates the bank's 4 Parts, each twice (the working Part
     and its saved copy), and applies the copy only when no Part needs a correction. With KEY
     RANGE a stock KEY 127 is none, so the copy must be applied as stock would (EXIT 0, 8
     zero-correction calls) and the live bank must hold the stock rows with KEY 127, none in 1..8.

--control puts KEY's count back to 9 (the clamp the earlier builds had to defeat): step 2 must then
FAIL with KEY 8, which shows the run can tell.

  python3 tools/diag_sc_norm_drop.py --image out/KYOTI/mainos_kyoti_v1.9.bin \
      --project DIR --name NAME [--control] [--skip 5]
  python3 tools/diag_sc_norm_drop.py --image out/raw/section_3_MAIN_OS.bin --project DIR --name NAME \
      --make-sram out/sc_norm_drop/stock_sram.bin
  python3 tools/diag_sc_norm_drop.py --image out/KYOTI/mainos_kyoti_v1.9.bin --project DIR --name NAME \
      --power-up out/sc_norm_drop/stock_sram.bin
"""
import argparse, os, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
BASE = 0x40000400                       # file offset 0 of a mainos image
SET_KEY, SAVE_PROJECT, PART_RELOAD, PWR_CHECK = 0x40031734, 0x40022850, 0x4004AAB4, 0x40025770
DBPTR, CUR_PART, LANE, LIVE_IDS = 0x46C82456, 0x80000003, 0x80000810, 0x80000EC4
PART_OFF, PARTSZ, PSAVECPY, PG2 = 0x8ED80, 0x18B2, 0x9504A, 0x2F2
SRAM_BANK = 0x1001614E                  # 0x40025770's bank copy (patterns, then 4 + 4 Parts)
COMP = 0x18
PTN, BANK, PLAY, STOP = 0x2E, 0x2F, 0x1D, 0x1E
NORM_SITES = (0x4000CAE8, 0x40003D1C)
NORM_STOCK = bytes.fromhex("47f980000a50")
FX1_TAB, FX2_H, FX1_H = 0x400D5F58, 0x4003A9DC, 0x4003ABE4   # descriptors; the page-2 encoder handlers
STOCK_ROW = bytes([0, 1, 127, 0, 0, 0])          # page-2 slots 6..11 as stock saves a COMPRESSOR
POKES = ((0, 2), (1, 1))                          # (track, fx): T1 FX2, T2 FX1


SRAM_LO, SRAM_HI = 0x10000000, 0x10100000


def sram_over(u, rd):
    """The SRAM bank copy's 4 Parts, each twice: the working Part (SRAM_BANK + PART_OFF + p*0x18b2)
    and its saved copy (4 Parts further on, what RELOAD PART goes back to); 0x40025770 validates
    both. Every COMPRESSOR slot whose KEY is above 8."""
    out = []
    for i in range(8):
        sp = SRAM_BANK + PART_OFF + i * PARTSZ
        for t in range(8):
            for fx in (1, 2):
                if rd(sp + (0 if fx == 1 else 8) + t, 1) == COMP:
                    k = rd(sp + PG2 + 30 * t + (12 if fx == 1 else 18) + 2, 1)
                    if k > 8:
                        out.append(f"sram Part {i % 4 + 1} {'saved' if i >= 4 else 'working'} T{t + 1} FX{fx} KEY {k}")
    return out


def turned(rms, key):
    """a stock row after key_step's first turn: KGN 0 -> 64, KWID 0 -> 127, MON as saved"""
    return bytes([rms, STOCK_ROW[1], key, 64, 0, 127])


def patched_image(src, control):
    img = bytearray(pathlib.Path(src).read_bytes())
    for ad in NORM_SITES:
        o = ad - BASE
        if img[o:o + 6] == NORM_STOCK:
            continue                                  # a build without sc_norm: as it is
        if img[o:o + 2] != b"\x4e\xb9":
            sys.exit(f"{ad:#x} holds {img[o:o + 6].hex()}, neither stock nor sc_norm's jsr")
        img[o:o + 6] = NORM_STOCK
    if control:                                       # KEY's count back to 9: stock's validator clamps
        P = int.from_bytes(img[FX1_TAB + 4 * COMP - BASE:FX1_TAB + 4 * COMP - BASE + 4], "big")
        o = P + 0x9A + 4 * 8 - BASE
        if img[o:o + 4] != (128).to_bytes(4, "big"):
            sys.exit(f"KEY's count at {P + 0x9A + 32:#x} is {img[o:o + 4].hex()}, not 128 (not a KEY RANGE build)")
        img[o:o + 4] = (9).to_bytes(4, "big")
    out = ROOT / "out" / "sc_norm_drop" / (pathlib.Path(src).stem + ("_control" if control else "_nonorm") + ".bin")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(img)
    return str(out)


def emu():
    os.chdir(OCTABAM)
    sys.path.insert(0, str(OCTABAM / "tools"))
    import toolpath  # noqa: F401
    sys.path.insert(0, str(OCTABAM / "tools" / "emu"))
    import emu_rtos as er
    return er


def boot(er, image, card):
    r, rt = er.attach(image, card, ips=3990.0, pit_clock_hz=264e6, quantum=4096, step_quantum=32, tick=True)
    return rt


def make_sram(a):
    """Phase A, on stock firmware: the SRAM a stock owner's unit holds before flashing."""
    out = pathlib.Path(a.make_sram).resolve()
    er = emu()
    card, staged = er.stage_project(a.project, "OCTABAM", a.name, tree="out/_emu_sc_norm_drop_mksram")
    rt = boot(er, a.image, card)
    if not rt.gate_m6a()[0]:
        rt.run(ms=1000, until=lambda x: x.gate_m6a()[0])
    u = rt.uc
    rd = lambda ad, n: int.from_bytes(bytes(u.mem_read(ad, n)), "big")
    print("A. stock: LOAD PROJECT ...", flush=True)
    rt.load_project_live("OCTABAM", staged, run_ms=6000)
    rt.run(ms=300)
    bb = rd(DBPTR, 4)
    for part in [bb + PART_OFF + p * PARTSZ for p in range(4)] + [bb + PSAVECPY + p * PARTSZ for p in range(4)]:
        for t, fx in POKES:
            u.mem_write(part + (0 if fx == 1 else 8) + t, bytes([COMP]))
            u.mem_write(part + PG2 + 30 * t + (12 if fx == 1 else 18), STOCK_ROW)
    print("A. stock: SAVE PROJECT, LOAD PROJECT again (the load copies the bank into SRAM) ...", flush=True)
    rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
    rt.call_as_main(SAVE_PROJECT, budget=4_000_000)
    rt.run(ms=a.save_ms)
    rt.load_project_live("OCTABAM", staged, run_ms=6000)
    rt.run(ms=1000)
    over = sram_over(u, rd)
    print(f"A. the SRAM bank copy holds {len(over)} COMPRESSOR slots with KEY above 8: {over[:6]}", flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bytes(u.mem_read(SRAM_LO, SRAM_HI - SRAM_LO)))
    print(f"A. wrote {out} ({SRAM_HI - SRAM_LO} B)", flush=True)
    if not over:
        print("VERDICT: FAIL (the stock SRAM holds no KEY 127: nothing to test)")
        return 1
    print("VERDICT: SRAM READY")
    return 0


def power_up(a, image):
    """Phase B: the image under test boots with the stock SRAM; no project load."""
    sram = pathlib.Path(a.power_up).resolve().read_bytes()
    er = emu()
    card, staged = er.stage_project(a.project, "OCTABAM", a.name,
                                    tree=f"out/_emu_sc_norm_drop_pwr_{pathlib.Path(image).stem}")
    rt = boot(er, image, card)
    u = rt.uc
    rd = lambda ad, n: int.from_bytes(bytes(u.mem_read(ad, n)), "big")
    path, vcalls = [], [0]
    for ad, nm in ((0x4001FB24, "boot restore"), (0x40025770, "SRAM check 0x40025770"),
                   (0x40025848, "fresh 0x40025848"), (0x40009094, "Part apply")):
        u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, x, sz, ud, nm=nm: path.append(nm), begin=ad, end=ad)
    u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, x, sz, ud: vcalls.__setitem__(0, vcalls[0] + 1),
               begin=0x40002318, end=0x40002318)
    trail = []                                  # 0x40025770's own path: prechecks, each Part, the exit
    D0 = er.eb.UC_M68K_REG_D0

    def note(what):
        return lambda uc, x, sz, ud: trail.append((what, uc.reg_read(D0) & 0xFFFFFFFF))

    inside = [False]

    def vcall(uc, x, sz, ud):
        if inside[0]:
            trail.append(("validate Part @", rd(uc.reg_read(er.eb.UC_M68K_REG_A7) + 4, 4)))

    def edge(on, what):
        def f(uc, x, sz, ud):
            inside[0] = on
            trail.append((what, uc.reg_read(D0) & 0xFFFFFFFF))
        return f
    u.hook_add(er.eb.UC_HOOK_CODE, vcall, begin=0x40002318, end=0x40002318)
    u.hook_add(er.eb.UC_HOOK_CODE, edge(True, "ENTER"), begin=0x40025770, end=0x40025770)
    for ad, what in ((0x4002583E, "EXIT -1 (rejected)"), (0x40025836, "EXIT 0 (applied)")):
        u.hook_add(er.eb.UC_HOOK_CODE, edge(False, what), begin=ad, end=ad)
    for ad, what in ((0x4002577A, "precheck 0x4000fda8 ->"), (0x40025786, "precheck 0x4000fec8 ->"),
                     (0x40025792, "precheck 0x4001065c ->"), (0x400257AA, "validate ->"),
                     (0x400257B8, "validate ->")):
        u.hook_add(er.eb.UC_HOOK_CODE, note(what), begin=ad, end=ad)

    u.mem_write(SRAM_LO, sram)                  # attach stops at the RTOS handoff; the restore runs after
    print(f"B. SRAM written ({len(sram)} B, {len(sram_over(u, rd))} stock KEY-127 slots); booting on ...", flush=True)
    if not rt.gate_m6a()[0]:
        rt.run(ms=1000, until=lambda x: x.gate_m6a()[0])
    rt.run(ms=8000)
    for code in (PLAY, STOP):
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.call_as_main(SET_KEY, args=(code, 1), budget=600000)
        rt.call_as_main(SET_KEY, args=(code, 0), budget=600000)
        rt.run(ms=1500)
    bb = rd(DBPTR, 4)
    live = []
    if bb:
        for p in range(4):
            part = bb + PART_OFF + p * PARTSZ
            for t in range(8):
                for fx in (1, 2):
                    if rd(part + (0 if fx == 1 else 8) + t, 1) == COMP:
                        live.append((p + 1, t + 1, fx, bytes(u.mem_read(part + PG2 + 30 * t + 12 + 6 * (fx - 1), 6)).hex()))
    seen = list(dict.fromkeys(path))
    print(f"B. boot path {seen}; validator calls {vcalls[0]}")
    print("B. 0x40025770:", "; ".join(f"{w} {v:#x}" for w, v in trail[:40]))
    print(f"B. COMPRESSORs in the live bank (Part, track, fx, page 2): {live[:8]}")
    print(f"B. the SRAM bank copy now: {sram_over(u, rd)[:6] or 'no KEY above 8'}")
    if "boot restore" not in seen:
        print("VERDICT: INCONCLUSIVE (the boot restore 0x4001fb24 ran before the SRAM was written)")
        return 1
    exits = [w for w, _ in trail if w.startswith("EXIT")]
    fixes = [v for w, v in trail if w == "validate ->"]
    lane_over = [(t + 1, fx) for t in range(8) for fx in (1, 2)
                 if rd(LIVE_IDS + (0 if fx == 1 else 8) + t, 1) == COMP
                 and rd(LANE + 72 * t + (0x32 if fx == 1 else 0x38) + 2, 1) > 8]
    live_over = [x for x in live if int(x[3][4:6], 16) > 8]
    # the SRAM copy is applied only when every Part validates with no correction; with KEY RANGE a
    # stock KEY 127 is none, so it is applied as on stock firmware, and the stock rows keep KEY 127
    took = exits == ["EXIT 0 (applied)"] and len(fixes) == 8 and not any(fixes)
    keyed = [x for x in live if 1 <= int(x[3][4:6], 16) <= 8]
    stock_rows = [x for x in live if bytes.fromhex(x[3])[1:] == STOCK_ROW[1:]]
    print(f"B. SRAM copy {exits} with {len(fixes)} validator calls, corrections {fixes}; "
          f"live COMPRESSORs with KEY above 8 (OFF): {len(live_over)}, with KEY 1..8: {keyed or 'none'}; "
          f"lane KEY above 8: {lane_over or 'none'}")
    ok = bool(took) and not keyed and len(stock_rows) >= 2
    print("VERDICT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True, type=lambda p: str(pathlib.Path(p).resolve()))
    ap.add_argument("--project", required=True, type=lambda p: str(pathlib.Path(p).expanduser().resolve()))
    ap.add_argument("--name", required=True)
    ap.add_argument("--control", action="store_true")
    ap.add_argument("--skip", default="", help="steps to leave out, e.g. 5")
    ap.add_argument("--save-ms", type=int, default=8000)
    ap.add_argument("--make-sram", metavar="FILE", help="stock image: write the SRAM a power-up finds")
    ap.add_argument("--power-up", metavar="FILE", help="boot the image under test with this SRAM")
    a = ap.parse_args(argv)
    if a.make_sram:
        return make_sram(a)
    image = patched_image(a.image, a.control)
    print(f"image {image} ({'control: KEY count 9' if a.control else 'as built, sc_norm sites stock'})",
          flush=True)
    if a.power_up:
        return power_up(a, image)
    er = emu()
    card, staged = er.stage_project(a.project, "OCTABAM", a.name,
                                    tree=f"out/_emu_sc_norm_drop_{pathlib.Path(image).stem}")
    r, rt = er.attach(image, card, ips=3990.0, pit_clock_hz=264e6, quantum=4096, step_quantum=32, tick=True)
    if not rt.gate_m6a()[0]:
        rt.run(ms=1000, until=lambda x: x.gate_m6a()[0])
    u = rt.uc
    rd = lambda ad, n: int.from_bytes(bytes(u.mem_read(ad, n)), "big")
    wr = lambda ad, b: u.mem_write(ad, bytes(b))

    print("0. LOAD PROJECT from the card ...", flush=True)
    rt.load_project_live("OCTABAM", staged, run_ms=6000)
    rt.run(ms=300)
    if rd(0x80000012, 4):
        sys.exit("this project loads on the MIDI side; give an audio-side project")
    bb = rd(DBPTR, 4)
    working = lambda p: bb + PART_OFF + p * PARTSZ
    saved = lambda p: bb + PSAVECPY + p * PARTSZ
    parts = [("work", p, working(p)) for p in range(4)] + [("save", p, saved(p)) for p in range(4)]
    blk = lambda part, t, fx: part + PG2 + 30 * t + (12 if fx == 1 else 18)
    lane_blk = lambda t, fx: LANE + 72 * t + (0x32 if fx == 1 else 0x38)
    print(f"   bank blob {bb:#x}, current Part {rd(CUR_PART, 1) + 1}", flush=True)

    fails = []

    def check(ok, what):
        print(f"   {'ok  ' if ok else 'FAIL'} {what}", flush=True)
        if not ok:
            fails.append(what)

    # ---- the lane watch: what the DSP could be shipped ----
    # sc_norm ran at the copier's first instruction (0x4000cae8), every frame; the copy loop then ships
    # the live lane to the DSP. Route A never runs the frame builder (no real DSP path), so instead
    # every write to a live FX id (0x80000ec4, FX2 at +8) or a lane KEY byte is judged as it lands:
    # a slot holding COMPRESSOR's id with a KEY above 8 is a state a frame could ship. Each such
    # window is timed in instructions (emu counter) from the write that opens it to the one that
    # closes it.
    bad, windows, open_ = [], [], {}
    STEP = {"n": "0"}
    seen_pcs = {}
    have_ctr = er.emu_counter_available(u)
    ctr = (lambda: er.read_emu_counter(u)) if have_ctr else (lambda: 0)
    lane_key = {lane_blk(t, fx) + 2: (t, fx) for t in range(8) for fx in (1, 2)}
    live_id = {LIVE_IDS + (0 if fx == 1 else 8) + t: (t, fx) for t in range(8) for fx in (1, 2)}

    def judge(t, fx, idv, keyv, pc):
        k = (t, fx)
        is_bad = idv == COMP and keyv > 8
        if is_bad and k not in open_:
            open_[k] = (ctr(), STEP["n"], pc, keyv)
        elif not is_bad and k in open_:
            c0, st, pc0, kv = open_.pop(k)
            windows.append((st, f"lane T{t + 1} FX{fx}", hex(pc0), kv, ctr() - c0, hex(pc)))

    def on_lane(uc, acc, ad, size, val, ud):
        pc = uc.reg_read(er.eb.UC_M68K_REG_PC)
        seen_pcs[pc] = seen_pcs.get(pc, 0) + 1
        for i in range(size):
            byte, a_ = (val >> (8 * (size - 1 - i))) & 0xFF, ad + i
            if a_ in lane_key:
                t, fx = lane_key[a_]
                judge(t, fx, rd(LIVE_IDS + (0 if fx == 1 else 8) + t, 1), byte, pc)
            elif a_ in live_id:
                t, fx = live_id[a_]
                judge(t, fx, byte, rd(lane_blk(t, fx) + 2, 1), pc)
    u.hook_add(er.eb.UC_HOOK_MEM_WRITE, on_lane, begin=LANE, end=LANE + 8 * 72 - 1)
    u.hook_add(er.eb.UC_HOOK_MEM_WRITE, on_lane, begin=LIVE_IDS, end=LIVE_IDS + 15)

    def on_write(uc, acc, ad, size, val, ud):            # who writes page 2 / the lane (for the record)
        pc = uc.reg_read(er.eb.UC_M68K_REG_PC)
        seen_pcs[pc] = seen_pcs.get(pc, 0) + 1
    for _, _, part in parts:
        u.hook_add(er.eb.UC_HOOK_MEM_WRITE, on_write, begin=part + PG2, end=part + PG2 + 240 - 1)

    def key_slots():
        out = []
        for kind, p, part in parts:
            for t in range(8):
                for fx in (1, 2):
                    if rd(part + (0 if fx == 1 else 8) + t, 1) == COMP:
                        out.append((f"{kind}{p + 1} T{t + 1} FX{fx}", blk(part, t, fx) + 2))
        for t in range(8):
            for fx in (1, 2):
                if rd(LIVE_IDS + (0 if fx == 1 else 8) + t, 1) == COMP:
                    out.append((f"lane T{t + 1} FX{fx}", lane_blk(t, fx) + 2))
        return out

    def arm(step):
        STEP["n"] = step

    def sweep(what):
        """Every COMPRESSOR in the bank and the lane whose KEY is a real key (1..8) was saved with one:
        the poked slots must not be among them."""
        poked = {f"{kind}{p + 1} T{t + 1} FX{fx}" for kind, p, _ in parts for t, fx in POKES} | \
                {f"lane T{t + 1} FX{fx}" for t, fx in POKES}
        keyed = [(nm, rd(ad, 1)) for nm, ad in key_slots() if nm in poked and 1 <= rd(ad, 1) <= 8]
        check(not keyed, f"{what}: no stock row turned into a real key {keyed[:6] if keyed else ''}")

    def poked_are_stock(what, base_of, only=None):
        wrong = []
        for kind, p, part in parts:
            for t, fx in (only or POKES):
                b = bytes(u.mem_read(blk(base_of(kind, p, part), t, fx), 6))
                if b != STOCK_ROW:
                    wrong.append(f"{kind}{p + 1} T{t + 1} FX{fx}={b.hex()}")
        check(not wrong, f"{what}: poked slots = the stock row as saved, KEY 127 (OFF) {wrong[:4] if wrong else ''}")

    def main_call(fn, args=(), ms=500):
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.call_as_main(fn, args=args, budget=4_000_000)
        rt.run(ms=ms)

    def key(code, ev):
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.call_as_main(SET_KEY, args=(code, ev), budget=600000)
        rt.run(ms=60)

    arm("0")
    # (no sweep here: the export's own COMPRESSORs may hold a real key -- SIDECHAIN_TEST's T1 FX2 keys T2)

    # ---- 1. stock COMPRESSORs on the card ----
    print("1. stock COMPRESSOR rows into every Part (working + SAVE PART), SAVE PROJECT ...", flush=True)
    STEP["n"] = "1 (our pokes: the stock data itself)"
    for kind, p, part in parts:
        for t, fx in POKES:
            wr(part + (0 if fx == 1 else 8) + t, [COMP])
            wr(blk(part, t, fx), STOCK_ROW)
    main_call(SAVE_PROJECT, ms=a.save_ms)
    print(f"   card written; T1 FX2 in RAM now {bytes(u.mem_read(blk(working(0), 0, 2), 6)).hex()}", flush=True)

    # ---- 2. RELOAD the project from the card ----
    print("2. RELOAD PROJECT from the card ...", flush=True)
    for kind, p, part in parts:          # make RAM differ from the card, so the load must write
        for t, fx in POKES:
            wr(blk(part, t, fx), [0, 3, 5, 10, 20, 30])
    arm("2")
    rt.load_project_live("OCTABAM", staged, run_ms=6000)
    rt.run(ms=500)
    bb2 = rd(DBPTR, 4)
    check(bb2 == bb, f"same bank blob after the reload ({bb2:#x})")
    poked_are_stock("2. project reload", lambda k, p, part: part)
    sweep("2. project reload")

    # ---- 3. stock's Part reload ----
    print("3. Part reload (SAVE PART copy -> working) after an edit ...", flush=True)
    cp = rd(CUR_PART, 1)
    wr(blk(working(cp), 0, 2), [0, 3, 5, 10, 20, 30])
    arm("3")
    main_call(PART_RELOAD, args=(cp,), ms=600)
    b = bytes(u.mem_read(blk(working(cp), 0, 2), 6))
    check(b == STOCK_ROW, f"3. Part {cp + 1} T1 FX2 after the reload = the stock row ({b.hex()})")
    sweep("3. Part reload")

    # ---- 4. the transport ----
    print("4. PLAY 2 s, STOP, PLAY, STOP ...", flush=True)
    arm("4")
    key(PLAY, 1); key(PLAY, 0); rt.run(ms=2000)
    key(STOP, 1); key(STOP, 0); rt.run(ms=300)
    key(PLAY, 1); key(PLAY, 0); rt.run(ms=1000)
    lb = bytes(u.mem_read(lane_blk(0, 2), 6))
    live = rd(LIVE_IDS + 8, 1)
    print(f"   lane T1 FX2 id {live:#x} bytes {lb.hex()}", flush=True)
    check(live == COMP and lb[1:] == STOCK_ROW[1:], f"4. the lane's T1 FX2 = the stock row while playing, KEY 127 ({lb.hex()})")
    key(STOP, 1); key(STOP, 0); rt.run(ms=300)
    sweep("4. transport")

    # ---- 5. RELOAD_FROM_PROJECT: [BANK] + [TRACK 1] ----
    if "5" not in a.skip:
        print("5. [BANK] + [TRACK 1] (T1's slice from the card's PART chunk) after an edit ...", flush=True)
        cp = rd(CUR_PART, 1)
        wr(blk(working(cp), 0, 2), [0, 3, 5, 10, 20, 30])
        arm("5")
        key(BANK, 1); key(0x10, 1); rt.run(ms=4500); key(0x10, 0); key(BANK, 0)
        rt.run(ms=500)
        b = bytes(u.mem_read(blk(working(cp), 0, 2), 6))
        check(b == STOCK_ROW, f"5. T1 FX2 from the card = the stock row ({b.hex()}; 0003050a141e = the reload did not run)")
        sweep("5. [BANK] + [TRACK 1]")

    # the battery-SRAM bank copy after this load from a card with stock rows (stock fills it with a
    # block copy, 0x40020898, during the load): what a power-up would find, written by this firmware
    over = sram_over(u, rd)
    check(len(over) == 2 * len(POKES) * 4, f"6. the SRAM bank copy holds the stock rows as saved, KEY 127 "
                                           f"({len(over)} of {2 * len(POKES) * 4})")

    # ---- 7. turning KEY: the real page-2 encoder handlers and the real step tally ----
    print("7. turn KEY on T1 FX2 and T2 FX1 (the stock rows) ...", flush=True)
    cp = rd(CUR_PART, 1)
    arm("7")
    sram_blk = lambda t, fx: blk(working(cp), t, fx) - bb + SRAM_BANK

    def turn(t, fx, delta):
        wr(0x80000000, [t])                               # the edited track
        main_call(FX2_H if fx == 2 else FX1_H, args=(2, delta & 0xFFFFFFFF), ms=200)
        return [bytes(u.mem_read(x, 6)) for x in (blk(working(cp), t, fx), sram_blk(t, fx), lane_blk(t, fx))]
    ct0 = rd(0x80000000, 1)
    for t, fx in POKES:
        for b0 in (blk(working(cp), t, fx), sram_blk(t, fx), lane_blk(t, fx)):
            wr(b0, STOCK_ROW)
        got = turn(t, fx, 1)
        check(all(x == turned(0, 1) for x in got),
              f"7. T{t + 1} FX{fx} +1 from the stock row: KEY T1, KGN 64, KWID OFF in Part / SRAM / lane "
              f"({[x.hex() for x in got]})")
        wr(blk(working(cp), t, fx) + 3, [40])             # a hand-set KGN is kept from here on
        got = turn(t, fx, 1)
        check(got[0] == bytes([0, 1, 2, 40, 0, 127]), f"7. T{t + 1} FX{fx} +1 again: KEY T2, KGN as set ({got[0].hex()})")
        got = turn(t, fx, -5)
        check(got[0][2] == 0, f"7. T{t + 1} FX{fx} -5: KEY OFF, not below ({got[0].hex()})")
        got = turn(t, fx, 30)
        check(got[0][2] == 8, f"7. T{t + 1} FX{fx} +30: KEY T8, not above ({got[0].hex()})")
        got = turn(t, fx, -7)
        check(got[0][2] == 1, f"7. T{t + 1} FX{fx} -7: KEY T1 ({got[0].hex()})")
    wr(0x80000000, [ct0])
    want = {(t, fx): bytes(u.mem_read(blk(working(cp), t, fx), 6)) for t, fx in POKES}
    main_call(SAVE_PROJECT, ms=a.save_ms)
    for t, fx in POKES:
        wr(blk(working(cp), t, fx), [0, 3, 5, 10, 20, 30])
    rt.load_project_live("OCTABAM", staged, run_ms=6000)
    rt.run(ms=500)
    got = {k: bytes(u.mem_read(blk(working(cp), *k), 6)) for k in POKES}
    check(got == want, f"7. SAVE PROJECT + reload keeps the turned rows ({ {f'T{t + 1} FX{fx}': v.hex() for (t, fx), v in got.items()} })")

    for (t, fx), (c0, st, pc0, kv) in open_.items():
        windows.append((st, f"lane T{t + 1} FX{fx}", hex(pc0), kv, None, "still open"))
    real = [w for w in windows if not w[0].startswith("1")]
    # Known, accepted by the author 2026-12-27: stock's whole-Part apply 0x40009094 writes every track's
    # lane page 2 (0x40009272) before the live FX ids (0x4000938e), so a track going COMPRESSOR -> another
    # effect shows that effect's bytes under COMPRESSOR's id for ~170 instructions. A frame landing there
    # runs COMPRESSOR one block with a junk key on the effect being replaced (sc_norm, on the same hit,
    # wrote the side-chain defaults over the incoming effect's lane bytes instead).
    known = [w for w in real if w[2] == "0x40009272" and w[5] == "0x4000938e" and (w[4] or 0) < 400]
    other = [w for w in real if w not in known]
    print(f"\nlane watch (counter {'on' if have_ctr else 'OFF: lengths 0'}): windows with COMPRESSOR's id and "
          f"KEY above 8 (step, slot, opened at pc, KEY, instructions, closed at pc): {other[:12] if other else 'none'}"
          f"{f'  (known: Part apply writes page 2 before the FX id: {known[:4]})' if known else ''}"
          f"{f'  (step 1, our own stock pokes before SAVE: {len(windows) - len(real)}, expected)' if len(windows) > len(real) else ''}")
    # KEY RANGE: a KEY above 8 under COMPRESSOR's id plays OFF, so these windows are reported, not judged
    print(f"   (lane windows with KEY above 8 under COMPRESSOR's id, all OFF on the DSP: {len(real)})")
    top = sorted(seen_pcs.items(), key=lambda kv: -kv[1])[:16]
    print("writers of page 2 / the lane seen (pc: count):", ", ".join(f"{pc:#x}:{n}" for pc, n in top))
    print("VERDICT:", "PASS" if not fails else f"FAIL ({len(fails)})")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
