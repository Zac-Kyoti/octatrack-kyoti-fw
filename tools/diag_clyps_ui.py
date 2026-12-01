#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
CLYPS phase 2 -- the UI gate (emulator; logic only: route A has no real UI tick or DSP path).

Drives real key events through stock's per-key dispatcher set_key_state(code, event)
(0x40031734; event 1 = press, 0 = release) on the CLYPS image, with a real exported project
loaded and the transport stopped, and checks after every step:
  * Clyps' own state (cl_open / cl_bank / cl_sbank / cl_cur, from the build's symbols);
  * the keymap layer list (0x460d165c) and the LED layer list (0x460e7624) return to the baseline
    when Clyps closes -- the RELOAD2 failure class;
  * PTN_CONSUMED / BANK_SEL / the SHOW_WIN slot: no SELECT window on any chord path;
  * the playing pattern's track record after a load equals the source record;
  * stock controls: a lone [PTN] tap and a lone [BANK] tap still open their SELECT windows;
  * E: saved sequences ([FUNC]+[YES] / [FUNC]+[NO]) and originals (the bank as loaded: always
    there, the ORIG cursor entry, [PAGE] after a load AND after a grid edit, [FUNC]+[PAGE]),
    byte for byte;
  * G: the source label on your pattern's slot after a load / a saved load (screens);
  * R: naming ([FUNC]+[BANK] in Clyps): stock's editor; the name follows loads, temp saves, ORIG;
  * S: names on the card: SAVE PROJECT / CARD SYNC / RELOAD PROJECT / LOAD PROJECT round trips;
  * T: temp save / reload outside Clyps ([YES] / [NO] + TRACK), ARM / DISARM on a quick tap only;
  * N: a NORMAL pattern converted to PER TRACK by a load, and the restore that undoes it: the
    whole slab comes back byte for byte;
  * P: a project load drops the saved sequences and retakes the originals;
  * Y: [YES] with the chord held does nothing; [PTN]+[YES] in Clyps mode never loads.
Screens are written as PNGs (the firmware's 1-bpp plane at 0x46c7e0ea, octabam's lcd_view).

  python3 tools/diag_clyps_ui.py --project DIR --name NAME [--image out/mainos_clyps.bin]
"""
import argparse
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
SET_KEY = 0x40031734
LAYERS, LEDS = 0x460d165c, 0x460e7624
PTN_CONSUMED, BANK_SEL, WIN_SLOT = 0x460d173e, 0x460e73c6, 0x460d1e5c
PLANE = 0x46c7e0ea
BLOB, BANKSTRIDE, PATSTRIDE, TRAC_A = 0x400E21E0, 0x9B340, 0x8ED8, 0x91A
PTN, BANK, YES, NO, UP, DOWN, LEFT, RIGHT = 0x2E, 0x2F, 0x31, 0x32, 0x33, 0x20, 0x34, 0x21
FUNC, PAGE = 0x2D, 0x1B


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=str(ROOT / "out/mainos_clyps.bin"))
    ap.add_argument("--project", required=True, type=lambda p: str(pathlib.Path(p).expanduser().resolve()))
    ap.add_argument("--name", required=True)
    ap.add_argument("--shots", default=str(ROOT / "out/clyps/ui"))
    ap.add_argument("--only", default="ABCD", help="scenarios to run, e.g. B")
    ap.add_argument("--budget", type=int, default=4_000_000, help="steps per key call")
    a = ap.parse_args(argv)
    image = str(pathlib.Path(a.image).resolve())
    syms = {k: int(v, 16) for k, v in (l.split() for l in pathlib.Path(os.environ.get("CLYPS_SYMS", ROOT / "out/clyps_syms.txt")).read_text().splitlines())}
    shots = pathlib.Path(a.shots)
    shots.mkdir(parents=True, exist_ok=True)

    os.chdir(OCTABAM)
    sys.path.insert(0, str(OCTABAM / "tools"))
    import toolpath  # noqa: F401
    sys.path.insert(0, str(OCTABAM / "tools" / "emu"))
    import emu_rtos as er
    import lcd_view
    card, staged = er.stage_project(a.project, "OCTABAM", a.name, tree=f"out/_emu_clyps_ui_{a.name}")
    r, rt = er.attach(image, card, ips=3990.0, pit_clock_hz=264e6, quantum=4096, step_quantum=32, tick=True)
    if not rt.gate_m6a()[0]:
        rt.run(ms=1000, until=lambda x: x.gate_m6a()[0])
    bank = rt.load_project_live("OCTABAM", staged, run_ms=6000)[3]
    u = rt.uc
    rd = lambda ad, n: int.from_bytes(bytes(u.mem_read(ad, n)), "big")

    def chain(head):
        out, p = [], rd(head, 4)
        while p and len(out) < 32:
            out.append(p)
            p = rd(p, 4)
        return out

    CL44 = "cl_bkpick" in syms and "cl_hov" not in syms   # CL44 (CLB10 only): no load moves the arrows (cl_cur)
    def state():
        return dict(open=rd(syms["cl_open"], 1), sbank=rd(syms["cl_sbank"], 1),
                    bank=rd(syms["cl_bank"], 1), cur=rd(syms["cl_cur"], 1), win=rd(syms["cl_win"], 4),
                    flash=rd(syms["cl_flash"], 1) if "cl_flash" in syms else 0,
                    layers=chain(LAYERS), leds=chain(LEDS), consumed=rd(PTN_CONSUMED, 4),
                    banksel=rd(BANK_SEL, 4), showwin=rd(WIN_SLOT, 4))

    # The type-0 tail posts below are made only in the scenarios that test what Clyps does from the
    # UI tail (K, M). Emulator only: with them in every scenario, S faulted at its first key ('rte
    # ... not a 4-word frame' / an unmapped frame read) once enough had run before it (A..T+G..R;
    # every shorter prefix passes, and the full run passes without them).
    posttail = [False]

    def key(code, ev, settle=60):
        print(f"      key 0x{code:02x} {'down' if ev else 'up'}", flush=True)
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        if ev and 0x10 <= code <= 0x17:
            # stock's TRACK press (0x40040250) reads a second press of the same key as a DOUBLE TAP
            # while its timer 0x460d5de0 is <= 14; route A has no UI tick, so the timer never
            # advances and every repeat press would be one (it opens a window that evicts Clyps).
            # Age it, as the time between this gate's taps would on hardware.
            u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
        try:
            main_call_r(SET_KEY, args=(code, ev), budget=a.budget)
        except er.RtosFault as e:
            import collections
            pcs = collections.Counter()
            for _ in range(20000):
                rt.step()
                pcs[rt.pc] += 1
            print(f"      STALL: {e}; hottest PCs: " +
                  ", ".join(f"0x{pc:08x}x{n}" for pc, n in pcs.most_common(12)), flush=True)
            raise SystemExit(2)
        # on hardware every key event is a message of the SYS task's loop, and Clyps' UI tail
        # (0x40062d1c) runs after each one; here set_key_state is called directly. Post a type-0
        # message: the loop's range check sends it straight to that tail, nothing else runs.
        if posttail[0] and not os.environ.get("CLYPS_NOTAIL"):     # CLYPS_NOTAIL: the pre-CLYPG harness
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            u.mem_write(er.SYS_MSG_SCRATCH, bytes([0, 0]))
            rt.post_message(er.SYS_QUEUE, er.SYS_MSG_SCRATCH)
        rt.run(ms=settle)

    def tailmsg():
        # one type-0 SYS message: the UI tail runs (it follows held flags), as after a key on hardware
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        u.mem_write(er.SYS_MSG_SCRATCH, bytes([0, 0]))
        rt.post_message(er.SYS_QUEUE, er.SYS_MSG_SCRATCH)
        rt.run(ms=60)

    def tap(code):
        key(code, 1)
        key(code, 0)

    def shot(name):
        lcd_view.png(lcd_view.pixels(bytes(u.mem_read(PLANE, 1024))), str(shots / f"{name}.png"))

    def rec(pat, t=None, b=None):
        b = bank if b is None else b
        t = rd(0x80000000, 1) if t is None else t   # the active audio track
        return bytes(u.mem_read(BLOB + b * BANKSTRIDE + pat * PATSTRIDE + t * TRAC_A, TRAC_A))

    def main_call_r(addr, args=(), budget=600000):
        # call_as_main leaves its pushed arguments on main's stack (8 B per key event): over a full run the leak
        # reached main's TCB 0x46c7ae84 (~4 KB below the stack top 0x46c7becc) and the next switch jumped to
        # garbage (CL34 gate, 2026-11-13: the "[PTN] + trig" UcError). Restore main's SP after every call.
        sp0 = u.reg_read(er.eb.UC_M68K_REG_A7)
        r_ = rt.call_as_main(addr, args=args, budget=budget)
        u.reg_write(er.eb.UC_M68K_REG_A7, sp0)
        return r_

    fails = []
    # CLYPS 2 (the author, 2026-11-25): ORIG PTN = [FUNC]+[PTN] + the trig of the pattern you are on; the chord + that
    # trig = the pattern you are on from the card; [FUNC]+[PTN] + another pattern's trig = a jump to its original (gate 2);
    # the chord + [YES] and [FUNC]+[PTN]+[YES] do nothing (C2-8)
    C2 = "cl_origpat" in syms
    okey = lambda: rd(0x800065BE, 1) if C2 else YES      # ORIG PTN's last key
    C2Y = "kp_pat" in syms             # C2-J (the author, 2026-11-27): the [YES] forms back -- the PLAYING pattern
    QO = "cl_qopen" in syms and "cl_fpk" not in syms   # C2-O (the author, 2026-11-27): the opening chord held -- [YES] /
                                                        # trigs do nothing (C2-N had cl_qopen with its outside gestures)

    def open_first():
        # C2-O: a gesture that began with the opening chord now needs Clyps open first (the chord let go)
        if QO and not state()["open"]:
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
    # CLYPS 2 C2-9: the arrows always shown (cl_pmoved / cl_tuck / cl_ysup deleted); C2-A: one blink clock (cl_cblink)
    ARW = "cl_cblink" in syms and "cl_pmoved" not in syms
    pmv = lambda: rd(syms["cl_pmoved"], 1) if "cl_pmoved" in syms else 1

    def origptn(settle=60):
        # ORIG PTN, Clyps open: [FUNC]+[PTN] + its trig on a CLYPS 2 image, the chord + [YES] before
        ks = [FUNC, PTN] if C2 else [PTN, BANK]
        for k_ in ks:
            key(k_, 1, settle)
        k_ = okey()
        key(k_, 1, settle)
        key(k_, 0, settle)
        for k_ in reversed(ks):
            key(k_, 0, settle)
    def origptn_out():
        # ORIG PTN from outside Clyps: the old chord + [YES] (begun outside, it closed Clyps); CLYPS 2: open, [FUNC]+[PTN]
        # + its trig, [NO]
        if not C2:
            origptn()
            return
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        origptn()
        tap(NO)
    NOSER = {0x899 + k * TRAC_A for k in range(8)} | set(range(0x8E5C, PATSTRIDE))

    def seq_eq(x, y):
        # two slabs alike but for the bytes the bank file never holds (a card reload keeps them live)
        return all(x[i] == y[i] for i in range(PATSTRIDE) if i not in NOSER)

    def hasdata(sl):
        # stock's PAT_HASDATA (0x4009a464) on a slab: any trig mask set in the 8 audio + 8 MIDI records
        for k in range(8):
            a0, a1 = k * TRAC_A, 0x48D8 + k * 0x8B0
            if any(sl[a0 + o:a0 + o + 8] != bytes(8) for o in (0, 8, 24, 32, 40, 48)):
                return True
            if sl[a1 - 8:a1] != bytes(8) or sl[a1:a1 + 8] != bytes(8):
                return True
        return False
    # FULL loads (scope §1.7): a track's Part slice (as patch_clyps.s cl_slA / cl_slM)
    PART_OFF, PARTSZ = 0x8ED80, 0x18B2
    # one bank of the originals: CL8 and later 16 slabs + 4 Parts; CL7 and older images: CLYPS_SNAP_BANK=0x9b340
    SNAP_BANK = int(os.environ.get("CLYPS_SNAP_BANK", "0x95048"), 0)
    SLA = [(0x000, 1, 1, 1, 0), (0x008, 1, 1, 1, 0), (0x012, 2, 2, 1, 0), (0x022, 1, 1, 1, 0),
           (0x02A, 30, 30, 1, 0), (0x1DA, 30, 30, 1, 0), (0x11A, 24, 24, 1, 0), (0x2F2, 30, 30, 1, 0),
           (0x2CA, 5, 5, 1, 0), (0x602, 12, 12, 1, 0), (0x662, 32, 32, 16, 0x100), (0x1662, 1, 1, 16, 10),
           (0x1702, 16, 16, 1, 0), (0x1782, 2, 2, 1, 0)]
    SLM = [(0x3E2, 32, 32, 1, 0), (0x4E2, 36, 36, 1, 0), (0x1792, 16, 16, 1, 0), (0x1812, 2, 2, 1, 0)]

    def partbase(b, pat, img=None):
        img = BLOB if img is None else img
        st = SNAP_BANK if img == syms["cl_bss"] else BANKSTRIDE   # the originals' banks are shorter
        pi = rd(img + b * st + pat * PATSTRIDE + 0x8E57, 1) & 3
        return img + b * st + PART_OFF + pi * PARTSZ

    def pslice(t, base):
        segs, k = (SLA, t) if t < 8 else (SLM, t - 8)
        out = b""
        for off, stride, size, count, step in segs:
            o = off + stride * k
            for _ in range(count):
                out += bytes(u.mem_read(base + o, size))
                o += step
        return out
    slab = lambda pat, b=None: bytes(u.mem_read(BLOB + (bank if b is None else b) * BANKSTRIDE + pat * PATSTRIDE, PATSTRIDE))
    BANKSZ = SNAP_BANK
    snapok = lambda: rd(syms["cl_snapok"], 2)
    oslot = lambda pat, t, b=None: bytes(u.mem_read(syms["cl_bss"] + (bank if b is None else b) * BANKSZ
                                                    + pat * PATSTRIDE + t * TRAC_A, TRAC_A))
    oslab = lambda pat, b=None: bytes(u.mem_read(syms["cl_bss"] + (bank if b is None else b) * BANKSZ + pat * PATSTRIDE, PATSTRIDE))
    saved = lambda t: bytes(u.mem_read(syms["cl_bss"] + 16 * BANKSZ + t * TRAC_A, TRAC_A))
    led_tbl = [rd(0x400A74CE + 4 * n, 4) for n in range(16)]

    def led(n):
        leds = bytes(u.mem_read(0x460BA98C, 17))
        bit = lambda die: (leds[die // 8] >> (die % 8)) & 1
        return bit(led_tbl[n]), bit(led_tbl[n] + 1)       # (red, green)
    svalid = lambda: list(bytes(u.mem_read(syms["cl_svalid"], 16)))

    def check(cond, what):
        print(f"   {'ok  ' if cond else 'FAIL'} {what}")
        if not cond:
            fails.append(what)

    rt.run(ms=300)
    # the emulator boots with the SET DATE/TIME dialog up (its layer 0x400d0ed6): [NO] dismisses it
    # first, or the first stock [NO] of a scenario would, and the baseline would be wrong
    tap(NO)
    rt.run(ms=200)
    base = state()
    print(f"baseline: layers {[hex(x) for x in base['layers']]} leds {[hex(x) for x in base['leds']]}")
    act = rd(0x800065BE, 1)
    print(f"playing pattern {act}, bank {bank}, track {rd(0x80000000, 1)}; project loads seen by Clyps: "
          f"{rd(syms['cl_nproj'], 1)}; snapshots 0x{snapok():04x}")
    shot("00_base")

    def closed_ok(what):
        s_ = state()
        if s_["layers"] != base["layers"] or s_["leds"] != base["leds"]:
            print(f"      layers {[hex(x) for x in s_['layers']]} leds {[hex(x) for x in s_['leds']]} "
                  f"(cl_layer 0x{syms['cl_layer']:08x})", flush=True)
        check(s_["open"] == 0 and s_["layers"] == base["layers"] and s_["leds"] == base["leds"]
              and s_["showwin"] == 0, what + ": closed, layer lists at baseline, no SELECT window")

    if "A" in a.only:
        # --- A: open; the highlight / red = the pattern you are on; releases do not close; [NO] does
        print("A: PTN then BANK; opens on your pattern; release: stays; NO closes")
        key(PTN, 1)
        key(BANK, 1)
        s = state()
        shot("A1_open")
        check(s["open"] == 1, "Clyps open")
        check(s["layers"][-1] == syms["cl_layer"] and s["leds"][-1] == syms["cl_led"], "our keymap and LED layers are last")
        check(s["bank"] == bank and s["sbank"] == bank and s["cur"] == act, "the view and the box start on your pattern")
        check(led(act) == (1, 0), f"slot {act + 1} (your pattern) is red, red wins over the box")
        cls = list(bytes(u.mem_read(syms["cl_cls"], 16)))
        check(all(led(n)[0] == 0 and led(n)[1] == (1 if cls[n] else 0) for n in range(16) if n != act),
              "every other slot: green where there is data, no red")
        key(BANK, 0)
        key(PTN, 0)
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0, "releasing the chord: Clyps stays, no SELECT window")
        tap(NO)
        closed_ok("[NO]")

    if "B" in a.only:
        # --- B: BANK first; a trig selects AND loads; Clyps stays; the box LED is yellow
        print("B: BANK then PTN; trig 4 selects + loads; stays; NO")
        src = rec(3)
        key(BANK, 1)
        key(PTN, 1)
        check(state()["open"] == 1 and state()["showwin"] == 0, "Clyps open (BANK first), SELECT BANK closed again")
        key(PTN, 0)
        key(BANK, 0)
        key(3, 1)
        key(3, 0)
        s = state()
        check(s["open"] == 1 and (CL44 or ARW or s["cur"] == 3 and s["sbank"] == bank), "trig 4: the box on slot 4, Clyps stays"
              + (" (CL44: the arrows stay, the box's LED below)" if CL44 else "")
              + (" (CLYPS 2: no load moves the arrows)" if ARW else ""))
        check(rec(act) == src, "trig 4 loaded pattern 4's sequence")
        check(led(3) == (1, 0) and (not ARW or rd(0x400B9714 + led_tbl[3], 1) == 7),
              "slot 4 (the box) is red" + (" -- dim, level 7 (CLYPS 2)" if ARW else " (cl_blink flashes it on hardware)"))
        check(led(act) == (1, 0), "your pattern is still red")
        flk = lambda: (rd(syms["cl_flk"], 1), rd(syms["cl_fph"], 1))
        f0 = flk()
        check(f0[0] > 0, f"the load confirmation runs after the load (ticks left, phase) = {f0}")
        # route A runs no UI tick (task 0x40056c40's 1/60 s message): call the tick's patched site
        # (0x40056c28 -> cl_uitick -> stock's toast countdown) as one tick does
        seen, trace = set(), []
        for _ in range(35):
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(0x40056C28, budget=600000)
            seen.add(rd(syms["cl_fph"], 1))
            trace.append(rd(syms["cl_fph"], 1))
        flips = sum(1 for i in range(1, len(trace)) if trace[i] != trace[i - 1])
        print(f"      phases per tick: {''.join(map(str, trace))} ({flips} changes)", flush=True)
        # sampled after each tick: the first inverted span starts at the load (tick 0), so it shows 4
        check(trace[:30].count(1) == 14 and flips == 5, "... 3 inverted / normal cycles of 5 ticks each")
        check(flk() == (0, 0) and seen == {0, 1}, f"... flashes (phases seen {sorted(seen)}) and ends by "
              f"itself within 30 ticks = 0.5 s (now {flk()})")
        key(3, 1)
        key(3, 0)
        tap(DOWN)
        check(flk() == (0, 0), "an arrow during the confirmation stops it at once")
        tap(UP)
        shot("B1_loaded")
        tap(NO)
        closed_ok("[NO]")

    if "C" in a.only:
        # --- C: the box moves with the arrows; [BANK] held + arrows page the banks; TRACK keys
        print("C: arrows move the box; BANK+arrows page; highlight / box only in their bank; TRACK 3; NO")
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        s0 = state()
        tap(DOWN)
        tap(DOWN)
        s = state()
        check(s["cur"] == (s0["cur"] + 2) % 16 and s["bank"] == s0["bank"], "DOWN x2: the box moves, bank kept")
        c1 = s["cur"]
        out_, back_ = (RIGHT, LEFT) if c1 < 8 else (LEFT, RIGHT)
        tap(back_)
        check(state()["cur"] == c1, f"{'LEFT' if back_ == LEFT else 'RIGHT'} at the edge: nothing (no wrap, CL34)")
        tap(out_)
        check(state()["cur"] == c1 ^ 8, f"{'RIGHT' if out_ == RIGHT else 'LEFT'}: the other column")
        tap(back_)
        check(state()["cur"] == c1, "and back")
        check(led(c1) == (1, 1), "the box's slot (not the track's sequence) is solid yellow (the user, 2026-11-04)")
        shot("C1_box")
        key(BANK, 1)
        tap(RIGHT)
        check(state()["bank"] == (s0["bank"] + 1) % 16 and state()["cur"] == c1, "[BANK]+RIGHT: next bank, box kept")
        tap(DOWN)
        check(state()["bank"] == (s0["bank"] + 2) % 16, "[BANK]+DOWN: next bank")
        tap(UP)
        tap(LEFT)
        check(state()["bank"] == s0["bank"], "[BANK]+UP, [BANK]+LEFT: back")
        tap(LEFT)
        b2 = state()["bank"]
        check(b2 == (s0["bank"] + 15) % 16, "[BANK]+LEFT wraps A -> P")
        key(BANK, 0)
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0, "[BANK] released: still in Clyps, no SELECT BANK")
        check(all(led(n) != (1, 0) for n in range(16)) and state()["sbank"] == b2 and state()["cur"] == c1
              and led(c1) == (1, 1) and all(led(n) != (1, 1) for n in range(16) if n != c1),
              f"another bank: no red (your pattern); the arrows came along to slot {c1 + 1} -- its yellow only "
              f"(CL34 cl_pfollow, the user 2026-11-13)")
        shot("C2_otherbank")
        tap(DOWN)
        s = state()
        check(s["sbank"] == b2 and s["cur"] == (c1 + 1) % 16, "an arrow in another bank brings the box into it")
        key(BANK, 1)
        tap(RIGHT)
        key(BANK, 0)
        before = rec(act, 2)
        tap(0x12)
        check(rd(0x80000000, 1) == 2, "TRACK 3 selects track 3")
        check(rd(0x460FAB40, 4) == 0, "no track key left marked held (0x460fab40)")
        check(state()["open"] == 1 and rec(act, 2) == before, "Clyps stays, nothing loaded")
        # CL34 (the user, 2026-11-13): [FUNC]+[CUE] -- stock's Part reload 0x4005e038 -- does nothing in Clyps
        hits_pr = []
        h_pr = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: hits_pr.append(ad), begin=0x4005E038, end=0x4005E038)
        key(FUNC, 1)
        tap(0x2A)
        key(FUNC, 0)
        u.hook_del(h_pr)
        check(not hits_pr and state()["open"] == 1, "[FUNC]+[CUE] in Clyps: no Part reload (0x4005e038 not run), Clyps stays")
        # CL35 (the user, 2026-11-14): a page key held in Clyps = a peek at that page; the release brings Clyps back
        if "cl_pk" in syms:
            linked = lambda: rd(rd(syms["cl_win"], 4) + 32, 4) & 1     # CL36: the window's visible bit (compositor)
            enc0 = lambda: [rd(0x46C7DEDE + 20 * e, 4) for e in range(6)]
            e_before = enc0()
            key(0x23, 1)                       # AMP held
            pg_amp, l_peek, e_peek = rd(0x46C7D8D8, 1), linked(), enc0()
            key(0x24, 1)                       # LFO too: the page follows, still peeking
            pg_lfo = rd(0x46C7D8D8, 1)
            key(0x24, 0)
            l_mid = linked()
            key(0x23, 0)
            check(state()["open"] == 1 and l_peek == 0 and all(e_ not in (0, 0xFFFFFFFF) for e_ in e_peek[:6])
                  and all(e_ == 0 for e_ in e_before) and pg_lfo != pg_amp and l_mid == 0,
                  f"[AMP] held: the Clyps window off screen, the encoders reach the page ({[hex(x) for x in e_peek]}; "
                  f"Clyps': {[hex(x) for x in e_before]}), [LFO] too: the page follows ({pg_amp} -> {pg_lfo})")
            hid_ = linked() == 0 and rd(syms["cl_pkw"], 1) == 1        # CL36: released inside the double-tap window
            if "dp_post" in syms:   # CL39c: the tick posts once, and only past stock's double-tap window
                npost = [0]
                hp_ = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: npost.__setitem__(0, npost[0] + 1),
                                 begin=syms["dp_post"], end=syms["dp_post"])
                if ARW:     # CLYPS 2: the blink clock's own repaint posts (cl_lrq) left out: a phase held over 10 ticks
                    u.mem_write(syms["cl_bt"], b"\x05")
                    u.mem_write(syms["cl_rph"], b"\x00")
                    u.mem_write(syms["cl_cph"], b"\x01")
                u.mem_write(0x460D5DE0, (5).to_bytes(4, "big"))
                for _ in range(5):
                    main_call_r(0x40056C28)
                n_in = npost[0]
                u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
                for _ in range(5):
                    main_call_r(0x40056C28)                             # 5 ticks before the sys task runs: one post
                n_out = npost[0] - n_in
                u.hook_del(hp_)
                check(n_in == 0 and n_out == 1, f"... the peek's return: {n_in} posts inside the double-tap window, "
                      f"{n_out} for 5 UI ticks past it (one, until the tail runs)")
            u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
            main_call_r(0x40056C28)                                     # a UI tick past it: the view comes back
            rt.run(ms=100)      # CL39b: the tick only posts; the sys task's UI tail shows it (cl_pkt there)
            check(hid_ and linked() == 1 and enc0() == e_before and rd(syms["cl_pk"], 1) == 0 and state()["open"] == 1
                  and rd(0x460BABF4, 4) == rd(syms["cl_win"], 4),
                  "... released: Clyps waits out the double-tap window, then its window is back (on top), its encoders locked")
            # CL36: the Clyps view after every peek is the view before it, pixel for pixel; SETUP follows the user
            setup_open = lambda: rd(rd(0x400BCD14, 4) + 8, 4) != 0
            def screen():
                rt.run(ms=200)
                tailmsg()
                return bytes(u.mem_read(PLANE, 1024))
            def screen():
                u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))   # past stock's double-tap window (route A has no LED tick)
                main_call_r(0x40056C28)                             # one UI tick: a deferred return shows (cl_pkt)
                rt.run(ms=100)                                      # CL39b: ... in the sys task's UI tail
                rt.run(ms=200)
                tailmsg()
                # the screen AS COMPOSED (windows included): PLANE is stock's page layer only -- Clyps' window never
                # shows there (every earlier shot too); stock's composer 0x40013abc into its buffer [0x400b9710]
                buf_ = rd(0x400B9710, 4)
                main_call_r(0x40013ABC)
                return bytes(u.mem_read(buf_, 1024))
            v0, su0 = screen(), setup_open()
            u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
            key(0x23, 1); su_a = setup_open(); key(0x23, 0)
            v1 = screen()
            u.mem_write(0x460D5DE0, (0).to_bytes(4, "big"))      # a quick second press: stock's double tap
            key(0x23, 1); su_b = setup_open(); shot("C5_peek_setup"); key(0x23, 0)
            v2 = screen()
            u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
            key(0x23, 1); su_c = setup_open(); key(0x23, 0)
            v3 = screen()
            key(FUNC, 1); key(0x23, 1); su_d = setup_open(); key(0x23, 0); key(FUNC, 0)
            v4 = screen()
            check(su_a == su0 and su_b != su0 and su_c == su_b and su_d != su_c,
                  f"peek modes: held = as left ({su0} -> {su_a}); double tap flips SETUP ({su_b}); held again keeps it "
                  f"({su_c}); [FUNC] + AMP flips it back ({su_d})")
            P0 = lcd_view.pixels(v0)
            def wdiff(v):     # differing pixels inside Clyps' window (x 8..119); outside it the page underneath shows
                P = lcd_view.pixels(v)
                return [(x, y) for y in range(len(P0)) for x in range(len(P0[0])) if P[y][x] != P0[y][x]]
            dw = [wdiff(v) for v in (v1, v2, v3, v4)]
            inside = [[d for d in dd if 8 <= d[0] <= 119] for dd in dw]
            check(all(not d for d in dw),     # CL37: the edges too -- a SETUP under Clyps is hidden while it shows
                  f"the Clyps view after each peek = the view before it, pixel for pixel, edges included "
                  f"(inside: {[len(d) for d in inside]}; outside, the page underneath: {[len(d) - len(i) for d, i in zip(dw, inside)]}"
                  f"{'; first ' + str([d for d in inside if d][0][:8]) if any(inside) else ''})")
            lcd_view.png(P0, str(shots / "C6_before_peek.png"))
            lcd_view.png(lcd_view.pixels(v2), str(shots / "C6_after_dbltap.png"))
        # [FUNC]+TRACK: stock's FUNC sub-map mute 0x40083dfc (it toggles through 0x4007d6a4 /
        # 0x4007d7b0); our FUNC sub-map no longer shadows it. (0x40033970 is NOT a readable mute
        # state -- it did not change with a real mute: measured.)
        def mute_press():
            hits = []
            hs = [u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: hits.append(ad), begin=x, end=x)
                  for x in (0x40083DFC, 0x4007D6A4, 0x4007D7B0)]
            key(FUNC, 1)
            tap(0x11)
            key(FUNC, 0)
            for h_ in hs:
                u.hook_del(h_)
            return hits
        h1 = mute_press()
        check(0x40083DFC in h1 and (0x4007D6A4 in h1 or 0x4007D7B0 in h1) and state()["open"] == 1
              and rd(0x80000000, 1) == 2,
              f"[FUNC]+TRACK 2 in Clyps: stock's mute handler runs ({[hex(x) for x in h1]}); Clyps stays, track kept")
        h2 = mute_press()
        check(0x40083DFC in h2, f"... and again ({[hex(x) for x in h2]})")
        tap(NO)
        closed_ok("[NO]")
        tap(0x10)

    if "D" in a.only:
        # --- D: stock controls
        print("D: stock [PTN] tap and [BANK] tap")
        tap(PTN)
        s = state()
        check(s["showwin"] != 0, "[PTN] alone: SELECT PATTERN opens on release")
        shot("D1_selpat")
        tap(NO)
        rt.run(ms=200)
        key(BANK, 1)
        check(state()["showwin"] == 0, "[BANK] alone, pressed: no window yet (SELECT BANK on release)")
        key(BANK, 0)
        s = state()
        check(s["showwin"] != 0, "[BANK] alone, released: SELECT BANK opens")
        shot("D2_selbank")
        tap(NO)
        check(state()["showwin"] == 0 and state()["layers"] == base["layers"], "[NO]: closed, layers at baseline")

    if "M" in a.only:
        # --- M: the MIDI side (needs a project with MIDI trigs on pattern 1, e.g. JAM2)
        print("M: MIDI key; TRACK 2; chord; slots; trig 2 loads pattern 2's M2; [MIDI] in Clyps; NO")
        posttail[0] = True
        print(f"      MKI/MKII probe 0x46c8d18c = 0x{rd(0x46C8D18C, 4):08x}", flush=True)
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        if rd(0x80000012, 4) == 0:         # some projects load with the MIDI tracks showing
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(0x40055548, args=(0x35, 0), budget=600000)
            rt.run(ms=60)
        check(rd(0x80000012, 4) != 0, "stock's toggle switched to the MIDI tracks (0x80000012)")
        tap(0x11)
        check(rd(0x80000000, 1) == 1, "TRACK 2 selects M2")
        mrec = lambda pat, m: bytes(u.mem_read(BLOB + bank * BANKSTRIDE + pat * PATSTRIDE + 0x48D0 + m * 0x8B0, 0x8B0))
        key(PTN, 1)
        key(BANK, 1)
        cls = list(bytes(u.mem_read(syms["cl_cls"], 16)))
        trigs = [bin(int.from_bytes(mrec(p, 1)[:8], "big")).count("1") for p in range(16)]
        print(f"      M2 trigs per pattern {trigs}  classes {cls}", flush=True)
        check(all((cls[p] == 2) == (trigs[p] > 0) for p in range(16)), "slots classify the MIDI records")
        key(BANK, 0)
        key(PTN, 0)
        src = mrec(1, 1)
        msl = pslice(9, partbase(bank, 1))
        dsl = pslice(9, partbase(bank, act))
        msl_same = msl == dsl
        key(0x01, 1)
        key(0x01, 0)
        check(mrec(act, 1) == src, "trig 2 loaded pattern 2's M2 onto the playing pattern's M2")
        check(pslice(9, partbase(bank, act)) == dsl, "... the sequence only: M2's track settings stay (SEQ)")
        key(FUNC, 1)
        key(0x01, 1)
        key(0x01, 0)
        key(FUNC, 0)
        check(pslice(9, partbase(bank, act)) == msl, "[FUNC] + trig 2: with pattern 2's track settings (ALL)"
              + (" -- the two Parts' M2 slices were already equal" if msl_same else ""))
        # the [MIDI] key inside Clyps (not ours): the view and the grid follow the side
        lastt = lambda: rd(syms["cl_lastt"], 1)
        trk = lambda: (rd(0x80000000, 1) & 7) + (8 if rd(0x80000012, 4) else 0)
        for side in ("audio", "MIDI"):
            m0 = rd(0x80000012, 4)
            key(0x35, 1)
            key(0x35, 0)
            check(state()["open"] == 1 and (rd(0x80000012, 4) != 0) != (m0 != 0) and lastt() == trk(),
                  f"[MIDI] in Clyps: on the {side} side, the view and grid follow (track {trk()}, "
                  f"redrawn for {lastt()})")
            shot(f"M_side_{side}")
        tap(NO)
        closed_ok("[NO]")
        posttail[0] = False

    if "Y" in a.only:
        # --- Y: [YES] loads the box; the chord + [YES] and [PTN]+[YES] never load
        print("Y: chord + YES = ORIG PTN+PART (CLYPS 2: nothing, never closes) (closes if the chord opened Clyps); PTN+YES: nothing; "
              "YES loads the box; NO")
        tap(0x10)                          # T1 (run alone, the boot's active track may play one sequence everywhere)
        ad_ = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        if C2:
            u.mem_write(ad_, bytes([rd(ad_, 1) ^ 0x80]))      # an edit the card's copy undoes
        key(PTN, 1)
        key(BANK, 1)
        tap(YES)
        if QO:
            rt.run(ms=2000)
            check(state()["open"] == 1 and slab(act) != oslab(act),
                  "chord (begun outside, still held) + [YES]: nothing (C2-O), Clyps open")
        elif C2Y:
            rt.run(ms=2000)                                    # the card job (worker), then its landing (stopped: at once)
            qo_ = "cl_qopen" in syms                           # C2-N: begun outside, the [YES] closes Clyps again
            check(state()["open"] == (0 if qo_ else 1) and seq_eq(slab(act), oslab(act)),
                  "chord (begun outside) + [YES]: the playing pattern from the card (C2-J), Clyps "
                  + ("closes (C2-N)" if qo_ else "stays open"))
            u.mem_write(ad_, bytes([rd(ad_, 1) ^ 0x80]))      # edited again for the rest
        elif C2:
            rt.run(ms=2000)                                    # (a card job would have landed by now)
            check(state()["open"] == 1 and slab(act) != oslab(act),
                  "chord (begun outside) + [YES]: nothing (CLYPS 2 C2-8), Clyps stays open")
        else:
            check(state()["open"] == 0 and slab(act) == oslab(act),
                  "chord (begun outside) + [YES]: the pattern as loaded (ORIG PTN+PART), Clyps closes")
        key(BANK, 0)
        key(PTN, 0)
        if C2 and state()["open"]:
            tap(NO)
        closed_ok("... keys released" + (", [NO]" if C2 else ""))
        before = rec(act)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        tap(YES)
        check(state()["open"] == 1 and rec(act) == before, "[PTN]+[YES]: no load, Clyps stays")
        key(PTN, 0)
        if C2:
            # CLYPS 2 C2-8: the chord + [YES] and [FUNC]+[PTN]+[YES] (either order) do nothing, no DIRECT JUMP toggle;
            # the pattern you are on from the card = the chord + its trig, ORIG PTN = [FUNC]+[PTN] + its trig
            ed_ = slab(act)                                    # (still edited: the [YES] above loaded nothing)
            r0_ = rd(djm_y, 4) if (djm_y := syms.get("DJ_MODE")) else None
            key(PTN, 1)
            key(BANK, 1)
            tap(YES)
            key(BANK, 0)
            key(PTN, 0)
            rt.run(ms=2000)
            if C2Y:
                check(state()["open"] == 1 and seq_eq(slab(act), oslab(act)),
                      "the chord pressed inside + [YES]: the playing pattern from the card (C2-J), Clyps stays")
            else:
                check(state()["open"] == 1 and slab(act) == ed_, "the chord pressed inside + [YES]: nothing, Clyps stays")
            for ks_ in ((FUNC, PTN), (PTN, FUNC)):
                if C2Y:
                    u.mem_write(ad_, bytes([rd(ad_, 1) ^ 0x80]))
                    ed_ = slab(act)
                for k_ in ks_:
                    key(k_, 1)
                tap(YES)
                for k_ in reversed(ks_):
                    key(k_, 0)
                ok_ = slab(act) == oslab(act) if C2Y else slab(act) == ed_
                check(state()["open"] == 1 and ok_ and (r0_ is None or rd(djm_y, 4) == r0_)
                      and state()["showwin"] == 0,
                      f"{'[FUNC] then [PTN]' if ks_[0] == FUNC else '[PTN] then [FUNC]'} + [YES]: "
                      + ("ORIG PTN (C2-J)" if C2Y else "nothing") + ", no DIRECT JUMP toggle, no SELECT window")
            if C2Y:
                u.mem_write(ad_, bytes([rd(ad_, 1) ^ 0x80]))
            key(PTN, 1)
            key(BANK, 1)
            tap(act)
            key(BANK, 0)
            key(PTN, 0)
            rt.run(ms=2000)                                    # the card job (worker), then its landing (stopped: at once)
            check(state()["open"] == 1 and seq_eq(slab(act), oslab(act)),
                  f"the chord + trig {act + 1} (the pattern you are on): the card's copy, Clyps stays")
            u.mem_write(ad_, bytes([rd(ad_, 1) ^ 0x80]))
            origptn()
            check(state()["open"] == 1 and slab(act) == oslab(act) and (r0_ is None or rd(djm_y, 4) == r0_),
                  f"[FUNC]+[PTN] + trig {act + 1}: ORIG PTN (the pattern as loaded), no DIRECT JUMP toggle, Clyps stays")
        else:
            key(PTN, 1)
            key(BANK, 1)
            tap(YES)
            key(BANK, 0)
            key(PTN, 0)
            check(state()["open"] == 1 and slab(act) == oslab(act), "the chord pressed inside + [YES]: restore, Clyps stays")
        cur_r = rec(act)
        q = next(n for n in range(16) if n != act and rec(n) != cur_r)
        while state()["cur"] != q:
            tap(DOWN)
        tap(YES)
        check(state()["open"] == 1 and rec(act) == rec(q), f"[YES]: the box's slot {q + 1} loaded, Clyps stays")
        tap(NO)
        closed_ok("[NO]")

    if "E" in a.only:
        # --- E: originals (the bank as loaded) and saved sequences
        print("E: ORIG always there; [PAGE] undoes a load and a grid edit; [FUNC]+[YES] / [FUNC]+[NO]; restore-all")
        tap(0x10)
        act = rd(0x800065BE, 1)
        key(PTN, 1)                        # earlier scenarios loaded onto tracks: every track back first
        key(BANK, 1)                       # (chord + [YES] = ORIG PTN + PART since CL29; begun outside: closes)
        if C2:                             # CLYPS 2: ORIG PTN is [FUNC]+[PTN] + its trig, inside Clyps
            key(BANK, 0)
            key(PTN, 0)
            origptn()
            tap(NO)
        else:
            tap(YES)
            key(BANK, 0)
            key(PTN, 0)
        check(state()["open"] == 0, "chord + [YES], the chord begun outside: Clyps closes")
        pre = {t: rec(act, t) for t in range(3)}
        p = next(q for q in range(16) if q != act and all(rec(q, t) != pre[t] for t in range(3)))
        print(f"      playing {act}, source slot {p}, snapshots 0x{snapok():04x}", flush=True)
        check(snapok() == 0xFFFF, "every bank has its load snapshot")
        check(all(oslot(act, t) == pre[t] for t in range(3)), "T1-T3 equal their originals")
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        while state()["cur"] != 0:
            tap(UP)
        tap(UP)
        check(state()["cur"] == 15, "16 slots: UP from slot 1 wraps to slot 16 (no 17th ORIG entry, 2026-11-02)")
        while state()["cur"] != act:
            tap(UP)
        check(rd(syms["cl_hdrst"], 1) == 0 and state()["cur"] == act and state()["sbank"] == bank,
              "the box on your own pattern's slot = the ORIG entry")
        shot("E0_orig")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        check(state()["open"] == 1 and rec(act, 0) == pre[0], "[PAGE] on an original track: nothing")
        key(p, 1)
        key(p, 0)
        check(rec(act, 0) == rec(p, 0) and oslot(act, 0) == pre[0], f"trig {p + 1}: loaded; the original untouched")
        shot("E1_loaded")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        check(state()["open"] == 1 and rec(act, 0) == pre[0], "[PAGE]: the load undone, Clyps stays")
        tap(NO)
        ad = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        u.mem_write(ad, bytes([rd(ad, 1) ^ 0x80]))
        check(rec(act, 0) != pre[0], "edited (a trig bit flipped)")
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        check(rec(act, 0) == pre[0] and state()["open"] == 1, "[PAGE] undoes the edit; Clyps stays")
        for t in range(3):
            tap(0x10 + t)
            key(p, 1)
            key(p, 0)
        check(all(rec(act, t) == rec(p, t) for t in range(3)), "T1-T3 loaded")
        if C2:
            # CLYPS 2: [FUNC]+[PTN] held = the header "PTN LOAD: ORIG PTN" and the grid = the originals' pattern view;
            # a pattern with data emptied live (z) still lights green there, and dark in [PTN] alone's (live) view
            z = next(n for n in range(16) if n != act and hasdata(oslab(n)))
            zad = BLOB + bank * BANKSTRIDE + z * PATSTRIDE
            zsave = slab(z)
            for k in range(8):
                for o in (0, 8, 24, 32, 40, 48):
                    u.mem_write(zad + k * TRAC_A + o, bytes(8))
                u.mem_write(zad + 0x48D8 + k * 0x8B0 - 8, bytes(16))
            live_ok = not hasdata(slab(z))     # stock's test on the live slab: empty now
            tap(PTN)                           # a [PTN] tap latches stock's SELECT PATTERN (its layer above ours):
            key(FUNC, 1)                       # [FUNC]+[PTN] closes it, as a [PTN] press would (C2-1 fix)
            key(PTN, 1)
            tailmsg()
            check(rd(syms["cl_hdrst"], 1) == 8, "[FUNC]+[PTN] held: the header state ORIG PTN (8)")
            want = [(1, 0) if n == act else (0, 1 if hasdata(oslab(n)) else 0) for n in range(16)]
            got = [led(n) for n in range(16)]
            check(got == want and live_ok and got[z][1] == 1 and 0x400BF0F2 not in chain(LAYERS),
                  f"[FUNC]+[PTN] held (after a latched SELECT PATTERN): the grid = the originals' pattern view {want} "
                  f"({got}); pattern {z + 1} emptied live ({live_ok}) is green here; stock's [PTN] layer down")
            shot("E2_origview")
            tap(act)                           # ORIG PTN: [FUNC]+[PTN] + the trig of the pattern you are on
            key(PTN, 0)
            key(FUNC, 0)
            u.mem_write(zad, zsave)
            tailmsg()
            check(rd(syms["cl_hdrst"], 1) == 0, "[FUNC] and [PTN] let go: the usual header")
        else:
            key(PTN, 1)                        # the chord pressed inside Clyps
            key(BANK, 1)
            tailmsg()
            check(rd(syms["cl_hdrst"], 1) == 2, "chord held: the header shows ORIG PTN + PART")
            tap(YES)
            key(BANK, 0)
            key(PTN, 0)
        check(all(rec(act, t) == pre[t] for t in range(3)), "ORIG PTN" + ("" if C2 else " (chord + [YES])") + ": all three back")
        check(state()["open"] == 1, "begun inside Clyps: Clyps stays")
        tap(NO)
        closed_ok("[NO]")
        tap(0x10)

    if "G" in a.only:
        # --- G: the source label on your pattern's slot (screens; the label text is drawn there)
        print("G: temp save T1; load slot 3: your slot reads 'A3 n TRG'; T1+NO reload: 'SAVED TRK' (CLYPS 2: TEMP TRK); PAGE: plain")
        tap(0x10)
        key(0x10, 1)
        tap(YES)
        key(0x10, 0)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        key(2, 1)
        key(2, 0)
        shot("G1_source")
        tap(NO)
        key(0x10, 1)
        tap(NO)
        key(0x10, 0)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        shot("G2_saved")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        shot("G3_plain")
        tap(NO)
        closed_ok("[NO]")

    if "T" in a.only:
        # --- T: temp save / reload (the user, 2026-11-02): TRACK held + [YES] = save, + [NO] = reload, outside
        # and inside Clyps; stock ARM / DISARM REC TRK only while the Recording Setup menu is open
        print("T: T2+YES save; edit; T2+NO reload (stopped, then twice while playing); T3+NO nothing saved; "
              "T2+T4 together; inside Clyps; Recording Setup open: stock ARM")
        ARMA, ARMB = 0x46C7FF64, 0x46C803D4
        arm = lambda: (rd(ARMA, 2), rd(ARMB, 2))

        def chord(trk, k):                  # TRACK(s) held first, then [YES] / [NO]
            for t_ in trk:
                key(0x10 + t_, 1)
            tap(k)
            for t_ in trk:
                key(0x10 + t_, 0)
        tap(0x10)
        act = rd(0x800065BE, 1)
        pre2 = rec(act, 1)
        m0 = arm()
        chord([1], YES)
        check(svalid()[1] == 1 and saved(1) == pre2, "T2 + [YES]: T2 saved, byte for byte")
        check(arm() == m0, f"... and nothing armed (stock's ARM is off outside Recording Setup: {m0} -> {arm()})")
        check(rd(0x80000000, 1) == 0, f"... and T1 stays the active track: releasing T2 after the chord selects "
              f"nothing (now T{rd(0x80000000, 1) + 1}; the user, 2026-11-02)")
        ad = BLOB + bank * BANKSTRIDE + act * PATSTRIDE + TRAC_A
        edit = lambda: u.mem_write(ad, bytes([rd(ad, 1) ^ 0x80]))
        edit()
        check(rec(act, 1) != pre2, "T2 edited")
        tpart = partbase(bank, act)
        psl2 = pslice(1, tpart)
        mp = tpart + 0x2A + 30 * 1             # T2's machine page 1, first value
        u.mem_write(mp, bytes([rd(mp, 1) ^ 0x55]))
        chord([1], NO)
        check(rec(act, 1) == pre2, "T2 + [NO]: T2's temp save is back (stopped: at once)")
        check(pslice(1, tpart) == psl2, "... with its machine / FX / pages as saved (ALL)")
        check(arm() == m0, "... and nothing disarmed")
        pre3 = rec(act, 2)
        check(svalid()[2] == 1 and saved(2) == oslot(act, 2), "T3's temp save is preloaded with its original")
        a3 = BLOB + bank * BANKSTRIDE + act * PATSTRIDE + 2 * TRAC_A
        u.mem_write(a3, bytes([rd(a3, 1) ^ 0x80]))
        chord([2], NO)
        check(rec(act, 2) == pre3, "T3 edited, T3 + [NO] with no temp save made: its original back (preloaded)")
        pre4 = rec(act, 3)
        chord([1, 3], YES)
        check(svalid()[3] == 1 and saved(3) == pre4 and saved(1) == pre2, "T2 + T4 + [YES]: both saved")
        # playing: each reload is a cue landing at the track's next step -- twice, an edit before each
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.internal_clock()
        rt.frame = True
        rt.next_frame = rt.sample + er.FRAME_PERIOD
        rt.exact_clock()
        rt.start_transport_live()
        rt.run(ms=300)
        for n_ in (1, 2):
            edit()
            chord([1], NO)
            rt.run(ms=600)
            check(rec(act, 1) == pre2, f"playing: T2 + [NO] reload #{n_} lands the temp save "
                  f"(cue 0x{rd(syms['cl_cue'] + 2, 2):04x})")
        key(0x27, 1)
        key(0x27, 0)
        rt.run(ms=300)
        # inside Clyps: the same chords
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        edit()
        chord([1], NO)
        check(state()["open"] == 1 and rec(act, 1) == pre2, "inside Clyps: T2 + [NO] reloads, Clyps stays")
        edit()
        e2 = rec(act, 1)
        chord([1], YES)
        check(saved(1) == e2, "inside Clyps: T2 + [YES] saves")
        edit()
        chord([1], NO)
        check(rec(act, 1) == e2, "... and that save reloads")
        # the Recording Setup menu over Clyps: its keys are stock's, TRACK + [YES] / [NO] = ARM / DISARM
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        main_call_r(0x4002FEC4, budget=600000)
        rt.run(ms=100)
        rs = rd(0x460D10CC, 4)
        sv = saved(1)
        calls = {"arm": 0, "disarm": 0}       # stock's ARM / DISARM REC TRK reached (a code hook: the
        def on_arm(uc, ad, sz, ud):           # masks they write are per-frame state, cleared in between)
            calls["arm" if ad == 0x400834D8 else "disarm"] += 1
        hk = [u.hook_add(er.eb.UC_HOOK_CODE, on_arm, begin=x_, end=x_) for x_ in (0x400834D8, 0x40083488)]
        chord([1], YES)
        a1_ = dict(calls)
        chord([1], NO)
        for h_ in hk:
            u.hook_del(h_)
        check(rs != 0 and a1_["arm"] >= 1 and a1_["disarm"] == 0 and saved(1) == sv,
              f"Recording Setup open: T2 + [YES] reaches stock's ARM REC TRK ({a1_}), no temp save")
        check(calls["disarm"] >= 1, f"... T2 + [NO] reaches stock's DISARM ({calls})")
        c0, b0 = state()["cur"], state()["bank"]
        r0 = rec(act, 0)
        tap(DOWN)
        tap(4)
        check(state()["cur"] == c0 and state()["bank"] == b0 and rec(act, 0) == r0,
              f"... DOWN and a trig leave Clyps alone")
        tap(NO)                                # closes the menu (its layer's [NO])
        rt.run(ms=100)
        check(rd(0x460D10CC, 4) == 0 and state()["open"] == 1, "[NO] closes Recording Setup; Clyps still open")
        tap(DOWN)
        check(state()["cur"] == (c0 + 1) % 16, "... and Clyps has its keys back")
        tap(NO)
        closed_ok("[NO]")

    if "R" in a.only:
        # --- R: naming ([FUNC]+[BANK] = EDIT in Clyps): stock's editor on the box's sequence
        print("R: name slot 3 'BASS1'; YES stores, Clyps stays; NO keeps; the name follows a load, a temp save, ORIG")
        EDITOR = 0x460E7612
        nidx = lambda b, pt, t: (b * 16 + pt) * 16 + t
        name = lambda base_, i: bytes(u.mem_read(base_ + i * 10, 10)).split(b"\0")[0]
        NAMES = syms["cl_bss"] + 16 * BANKSZ + 16 * TRAC_A
        SNAMES = NAMES + 4096 * 10
        tap(0x10)
        act = rd(0x800065BE, 1)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        while state()["cur"] != 2:
            tap(DOWN)
        key(FUNC, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(FUNC, 0)
        check(rd(EDITOR, 4) != 0, "[FUNC]+[BANK]: the name editor is up")
        check(rd(0x400D0730, 4) == 9, f"its input limit is 9 characters (max-length word {rd(0x400D0730, 4)})")
        shot("R1_editor")
        # type into the editor's own working copy (space-padded, 0x460e743c; it copies it back on [YES])
        u.mem_write(0x460E743C, b"BASS1".ljust(9, b" "))
        tap(YES)
        s = state()
        check(rd(EDITOR, 4) == 0 and s["open"] == 1, "[YES]: the editor closed, Clyps still open")
        check(name(NAMES, nidx(bank, 2, 0)) == b"BASS1", f"slot 3 of T1 is named 'BASS1' ({name(NAMES, nidx(bank, 2, 0))})")
        key(FUNC, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(FUNC, 0)
        u.mem_write(0x460E743C, b"XXXX".ljust(9, b" "))
        tap(NO)
        s = state()
        check(rd(EDITOR, 4) == 0 and s["open"] == 1 and name(NAMES, nidx(bank, 2, 0)) == b"BASS1",
              "[NO] in the editor: the old name kept, Clyps still open")
        key(2, 1)
        key(2, 0)
        check(name(NAMES, nidx(bank, act, 0)) == b"BASS1", "loading slot 3: your slot now carries 'BASS1'")
        tap(NO)
        closed_ok("[NO]")
        key(0x10, 1)
        tap(YES)
        key(0x10, 0)
        check(name(SNAMES, 0) == b"BASS1", "a temp save of T1 carries the name")
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        check(name(NAMES, nidx(bank, act, 0)) == b"", "[PAGE]: back to the name it had when loaded (none)")
        tap(NO)
        closed_ok("[NO]")

    if "S" in a.only:
        # --- S: names on the card (clypsNN.work / .strd), round trips through stock's own operations
        print("S: name 'BASS1'; SAVE PROJECT; rename 'TEMP' + CARD SYNC; RELOAD PROJECT -> 'BASS1'; LOAD PROJECT -> 'BASS1'")
        NAMES = syms["cl_bss"] + 16 * BANKSZ + 16 * TRAC_A
        nm = lambda pt, t=0: bytes(u.mem_read(NAMES + ((bank * 16 + pt) * 16 + t) * 10, 10)).split(b"\0")[0]

        def name_slot3(text):
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
            while state()["cur"] != 2:
                tap(DOWN)
            key(FUNC, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(FUNC, 0)
            u.mem_write(0x460E743C, text.ljust(9, b" "))
            tap(YES)
            tap(NO)

        trace = []
        if os.environ.get("CLYPS_TRACE"):
            tnames = {syms[k]: k for k in ("cl_hwrite", "cl_nwrite", "cl_hstorep", "cl_ncopy", "cl_hrestp",
                                           "cl_hstoreb", "cl_hrestb", "cl_nread", "cl_ldexit", "cl_named")}
            tnames.update({0x40016864: "FOPEN", 0x400166b8: "FWRITE", 0x4001677c: "FCLOSE", 0x40016388: "FCOPY",
                           0x400919de: "writer.resume", 0x4008f0aa: "store.resume", 0x400005a6: "sched.rte"})

            def thk(uc, addr, size, user):
                sp_ = uc.reg_read(er.eb.UC_M68K_REG_A7)
                trace.append(f"{tnames[addr]:14} sp={sp_:08x} task={rt._name(rt._cur()) if hasattr(rt, '_cur') else '?'}")
                del trace[:-80]
            for ad_ in tnames:
                u.hook_add(er.eb.UC_HOOK_CODE, thk, begin=ad_, end=ad_)

        def dump_fault():
            # who was being switched to, and what each task's saved frame holds
            sp_ = u.reg_read(er.eb.UC_M68K_REG_A7)
            print(f"      fault: a7=0x{sp_:08x} pc=0x{rt.pc:08x} cur TCB 0x{rt._cur():08x} ({rt._name(rt._cur())})", flush=True)
            print("      bytes at a7-16: " + bytes(u.mem_read(sp_ - 16, 48)).hex(" ", 4), flush=True)
            for tcb, nm_ in ((0x460ddde4, "worker"), (0x460bcc2c, "storage"), (0x460d59d4, "UI"), (0x460d4f80, "keyrep"),
                             (0x46c7bed8, "sys"), (0x46c7ae84, "main"), (0x46c7fb0c, "midi"), (0x460fab80, "p2a"),
                             (0x460ffd44, "p2b"), (0x460e0e38, "p2c"), (0x46105508, "p1b")):
                a7_ = rd(tcb + 0x48, 4)
                try:
                    fr = bytes(u.mem_read(a7_, 8)).hex(" ", 2)
                except Exception:
                    fr = "unreadable"
                print(f"        {nm_:8} TCB 0x{tcb:08x}: saved a7 0x{a7_:08x} frame {fr}", flush=True)

        def worker(fn, ms, args=()):
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(fn, args=args, budget=600000)
            try:
                rt.run(ms=ms)
            except Exception:
                print("      trace:\n        " + "\n        ".join(trace[-60:]), flush=True)
                dump_fault()
                raise

        if os.environ.get("CLYPS_SETTLE"):
            rt.run(ms=int(os.environ["CLYPS_SETTLE"]))   # bisect: let the boot load's worker finish first
        tap(0x10)
        name_slot3(b"BASS1")
        check(nm(2) == b"BASS1", "slot 3 named 'BASS1'")
        ae = BLOB + bank * BANKSTRIDE + rd(0x800065BE, 1) * PATSTRIDE + TRAC_A
        u.mem_write(ae, bytes([rd(ae, 1) ^ 0x80]))      # an unsaved edit on T2 before the save
        worker(0x40022850, 8000)          # SAVE PROJECT (op 17): bank .work + .strd copies
        a_ = rd(0x800065BE, 1)
        check(oslot(a_, 1) == rec(a_, 1) and saved(1) == rec(a_, 1),
              "SAVE PROJECT: T2's original and temp save = T2 as saved (the user, 2026-11-02)")
        name_slot3(b"TEMP")
        # CARD SYNC (op 7): the current bank's .work -> clyps01.work = TEMP. Entered past its own
        # project-folder check (0x400255ec does card FAT lookups, which block the main task the
        # harness runs posters on -- emu_rtos.load_project_live's warning; it crashed this gate)
        worker(0x40022CFC, 8000, args=(0,))
        check(nm(2) == b"TEMP", "renamed 'TEMP' (and synced to clyps01.work)")
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        check(state()["open"] == 1, "Clyps open before LOAD PROJECT")
        rt.load_project_live("OCTABAM", staged, run_ms=6000)
        rt.run(ms=2000)
        tailmsg()
        closed_ok("LOAD PROJECT with Clyps open: Clyps closes (the user, 2026-11-07)")
        check(nm(2) == b"TEMP", f"LOAD PROJECT after the sync reads 'TEMP': clyps01.work was written ({nm(2)})")
        n0 = rd(syms["cl_nproj"], 1)
        worker(0x400227C8, 8000)          # RELOAD PROJECT (op 19: .strd -> .work), then its op-4 load
        for waited in range(1, 16):
            if rd(syms["cl_nproj"], 1) != n0 and snapok() == 0xFFFF:
                break
            rt.run(ms=1000)
        print(f"      reload: project loads {n0} -> {rd(syms['cl_nproj'], 1)} after {waited} s", flush=True)
        if rd(syms["cl_nproj"], 1) == n0:
            print("      (the reload's own load was not posted here: LOAD PROJECT instead)", flush=True)
            rt.load_project_live("OCTABAM", staged, run_ms=6000)
            rt.run(ms=2000)
        check(nm(2) == b"BASS1", f"after RELOAD PROJECT: 'BASS1' again, from clyps01.strd ({nm(2)})")
        rt.load_project_live("OCTABAM", staged, run_ms=6000)
        rt.run(ms=2000)
        check(nm(2) == b"BASS1", f"after LOAD PROJECT: 'BASS1' from clyps01.work ({nm(2)})")
        # the bank path: SAVE BANK (op 18: .work + clyps01.work -> .strd), RELOAD BANK (op 20 + op 6)
        name_slot3(b"BANKX")
        worker(0x40022808, 8000, args=(1,))      # SAVE BANK: its argument is the bank mask (1 << bank A)
        name_slot3(b"TEMP2")
        worker(0x40022CFC, 8000, args=(0,))      # CARD SYNC: clyps01.work = TEMP2
        n0 = rd(syms["cl_nproj"], 1)
        worker(0x40022778, 8000, args=(1,))      # RELOAD BANK A: .strd -> .work, then its op-6 load
        for waited in range(1, 16):
            if nm(2) == b"BANKX":
                break
            rt.run(ms=1000)
        check(nm(2) == b"BANKX", f"after SAVE BANK, a sync and RELOAD BANK: 'BANKX' from clyps01.strd ({nm(2)})")
        check(state()["open"] == 0, "Clyps closed")

    if "N" in a.only:
        # --- N: a NORMAL destination converted by a load, undone by the restore
        nrm = next((q for q in range(16) if slab(q)[0x8E55] == 0), None)
        src = next((q for q in range(16) if slab(q)[0x8E55] and slab(q)[0x50] != slab(nrm)[0x8E53]), None) if nrm is not None else None
        print(f"N: NORMAL pattern {nrm}; T1 from PER TRACK pattern {src} (length {slab(src)[0x50] if src is not None else '-'})")
        if nrm is None or src is None:
            check(False, "N: this project has no NORMAL pattern / no PER TRACK source of another length")
        else:
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            rt.seq_select_live(bank, nrm)
            rt.run(ms=300)
            check(rd(0x800065BE, 1) == nrm, f"playing pattern {nrm}")
            tap(0x10)
            before = slab(nrm)
            check(before == oslab(nrm), f"pattern {nrm} equals its original")
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
            key(src, 1)
            key(src, 0)
            tap(NO)
            s9 = slab(nrm)
            plen = before[0x8E53]
            check(s9[0x8E55] == 1 and int.from_bytes(s9[0x8E50:0x8E52], "big") == plen
                  and s9[0x50] == slab(src)[0x50]
                  and all(s9[t * TRAC_A + 0x50] == plen for t in range(1, 8))
                  and all(s9[0x48D0 + m * 0x8B0 + 0x28] == plen for m in range(8)),
                  f"converted: PER TRACK, master {plen}, T1 {s9[0x50]}, every other track {plen}")
            if rd(0x80000002, 1) == bank:
                mm = bytes(u.mem_read(0x1001614E + nrm * PATSTRIDE, PATSTRIDE))
                md = [hex(i) for i in range(PATSTRIDE) if mm[i] != s9[i]]
                check(not md, f"... the NVRAM mirror has the whole converted slab ({len(md)} bytes differ {md[:6]})")
            origptn_out()
            tap(NO)
            after = slab(nrm)
            diff = [i for i in range(PATSTRIDE) if after[i] != before[i]]
            check(not diff, f"[PAGE]: the whole slab is back, byte for byte ({len(diff)} bytes differ"
                  + (f", first at +0x{diff[0]:x})" if diff else ")"))
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            rt.seq_select_live(bank, act)
            rt.run(ms=300)

    if "P" in a.only:
        # --- P: a project load drops the saved sequences and retakes the originals. The edit before
        # the load is made in RAM, not through a Clyps load: a load marks the bank dirty, and a
        # reload with unsaved changes takes a path this harness does not drive to its end (measured:
        # the banks are reset to defaults by 0x4000fd34 and never read back).
        print("P: save, a RAM edit, then LOAD PROJECT again")
        tap(0x10)
        act = rd(0x800065BE, 1)
        key(0x10, 1)                        # temp save T1, outside Clyps
        tap(YES)
        key(0x10, 0)
        ad = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        u.mem_write(ad, bytes([rd(ad, 1) ^ 0x80]))
        n0 = rd(syms["cl_nproj"], 1)
        check(svalid()[0] == 1 and rec(act, 0) != oslot(act, 0), "a saved sequence is held; T1 differs from its original")
        trace = []
        def on_call(uc, addr, size, user):
            sp = uc.reg_read(er.eb.UC_M68K_REG_A7)
            trace.append(f"{names.get(addr, hex(addr))}({', '.join(hex(rd(sp + 4 * k, 4)) for k in range(1, 3))}) "
                         f"ret 0x{rd(sp, 4):08x} @{rt.sample}")
        names = {0x4000FD34: "reset_all_banks", 0x4000FC78: "init_bank", 0x400905D4: "masked_loader",
                 syms["cl_ldexit"]: "cl_ldexit(snapshot)", 0x4000FBB4: "sram_to_ram", 0x4000FAF0: "ram_to_sram",
                 0x4008DED0: "bank_reader"}
        hooks = [u.hook_add(er.eb.UC_HOOK_CODE, on_call, begin=ad_, end=ad_) for ad_ in names]
        rt.load_project_live("OCTABAM", staged, run_ms=6000)
        for waited in range(1, 16):
            rt.run(ms=1000)
            if snapok() == 0xFFFF and all(oslab(0, b) == slab(0, b) for b in range(16)):
                break
        print(f"      settled after {waited} s more; dialog up: 0x{rd(0x460E5CD0, 4):08x}", flush=True)
        for h_ in hooks:
            u.hook_del(h_)
        print("      calls during the load:\n        " + "\n        ".join(trace[:60]), flush=True)
        check(rd(syms["cl_nproj"], 1) >= n0 + 1, f"the project load went through cl_projload ({rd(syms['cl_nproj'], 1) - n0} pass(es))")
        a2 = rd(0x800065BE, 1)
        check(all(svalid()) and all(saved(t_) == rec(a2, t_) for t_ in range(8)),
              "after the load: every temp save = the track as loaded (its original; the user, 2026-11-02)")
        check(snapok() == 0xFFFF, f"every bank has its snapshot again (0x{snapok():04x})")
        same = [b for b in range(16) if oslab(0, b) == slab(0, b)]
        print(f"      banks whose pattern 1 equals its snapshot after the load: {same}", flush=True)
        for b in (0, 1):
            x, y = slab(0, b), oslab(0, b)
            d = [k for k in range(PATSTRIDE) if x[k] != y[k]]
            if d:
                print(f"      bank {b} pattern 1: {len(d)} bytes differ, first +0x{d[0]:x}: ram {x[d[0]:d[0]+8].hex()} "
                      f"snapshot {y[d[0]:d[0]+8].hex()}", flush=True)
        check(len(same) == 16, "the snapshot is the bank as it is after the load (all 16 banks)")
        check(rec(act, 0) == oslot(act, 0), "T1 equals its original after the load")
        check(state()["open"] == 0, "Clyps closed")


    if "L" in a.only:
        # --- L: reloads from the card (scope §1.8): SAVE PROJECT, edit in RAM, reload, compare
        print("L: [PTN]+TRACK = card SEQ; [BANK]+TRACK = card ALL (track slice); chord+TRACK nothing; chord+trig = pattern")
        ndl0 = rd(syms["rq_ndir"], 4) if "rq_ndir" in syms else None
        print(f"      side at start: {'MIDI' if rd(0x80000012, 4) else 'audio'}", flush=True)
        if rd(0x80000012, 4):              # L reloads audio T1: start on the audio side (as U)
            tap(0x35)
        def worker(fn, ms, args=()):
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(fn, args=args, budget=600000)
            rt.run(ms=ms)
        tap(0x10)
        act = rd(0x800065BE, 1)
        worker(0x40022850, int(os.environ.get("CLYPS_SAVE_MS", "8000")))   # SAVE PROJECT: the .strd = RAM now
        dst = partbase(bank, act)
        # bytes the bank file never holds (scope §10.1): an audio record's pad +0x899 and the slab tail
        # +0x8e5c..: a card reload legitimately differs there from RAM
        NOSER = {0x899 + k * TRAC_A for k in range(8)} | set(range(0x8E5C, PATSTRIDE))
        same_rec = lambda x, y: all(x[i] == y[i] for i in range(len(x)) if i != 0x899)
        same_slab = lambda x, y: all(x[i] == y[i] for i in range(len(x)) if i not in NOSER)
        pre0, pre1, preslab = rec(act, 0), rec(act, 1), slab(act)
        psl0, psl1 = pslice(0, dst), pslice(1, dst)
        prepart = bytes(u.mem_read(dst, PARTSZ))
        ad0 = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        def edit_rec(t):
            a_ = ad0 + t * TRAC_A
            u.mem_write(a_, bytes([rd(a_, 1) ^ 0x81]))
        def edit_slice(t):
            a_ = dst + 0x2A + 30 * t
            u.mem_write(a_, bytes([rd(a_, 1) ^ 0x55]))
        def settle():
            rt.run(ms=6000)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        s0 = state()
        edit_rec(0)
        edit_slice(0)
        hits = []
        def hk(name):
            ad_ = syms[name]
            return u.hook_add(er.eb.UC_HOOK_CODE,
                              lambda uc, ad, sz, ud: hits.append((name, uc.reg_read(er.eb.UC_M68K_REG_D0) & 0xFFFFFFFF)),
                              begin=ad_, end=ad_)
        hks = [hk(n) for n in ("cl_rlreq", "cl_rljob", "rj_ours", "rj_opened", "rj_parsed", "rj_fail", "rj_exit",
                               "rj_ok", "cl_rldone", "rd_ours") if n in syms]
        key(PTN, 1)
        key(0x10, 1)
        settle()
        key(0x10, 0)
        key(PTN, 0)
        for h_ in hks:
            u.hook_del(h_)
        print(f"      path: {[(n, hex(v)) for n, v in hits]}", flush=True)
        print(f"      toast 0x{rd(0x460D1E70, 4):08x} line1 {bytes(u.mem_read(syms['rq_line1'], 12))}", flush=True)
        dd = lambda x, y: [hex(i) for i in range(len(x)) if x[i] != y[i]][:12]
        print(f"      T1 record differs at {dd(rec(act, 0), pre0)}; slice differs at {dd(pslice(0, dst), psl0)}", flush=True)
        check(same_rec(rec(act, 0), pre0) and pslice(0, dst) != psl0 and state()["open"] == 1,
              "[PTN] + TRACK 1: T1's sequence from the card; its machine / FX stay; Clyps stays")
        edit_rec(0)
        edit_slice(1)
        key(BANK, 1)
        key(0x10, 1)
        settle()
        key(0x10, 0)
        key(BANK, 0)
        print(f"      ALL: T1 record differs at {dd(rec(act, 0), pre0)}; slice differs at {dd(pslice(0, dst), psl0)}", flush=True)
        check(same_rec(rec(act, 0), pre0) and pslice(0, dst) == psl0, "[BANK] + TRACK 1: T1's sequence AND its Part slice from the card")
        check(pslice(1, dst) != psl1, "... T2's slice untouched (not the whole Part)")
        check(state()["open"] == 1 and state()["showwin"] == 0, "... Clyps stays, no SELECT BANK")
        edit_rec(0)
        e0 = rec(act, 0)
        key(PTN, 1)
        key(BANK, 1)
        key(0x10, 1)
        settle()
        key(0x10, 0)
        key(BANK, 0)
        key(PTN, 0)
        check(rec(act, 0) == e0, "[PTN]+[BANK] + TRACK 1: no reload")
        edit_rec(2)
        key(PTN, 1)
        key(BANK, 1)
        key(act, 1)
        settle()
        key(act, 0)
        key(BANK, 0)
        key(PTN, 0)
        print(f"      toast 0x{rd(0x460D1E70, 4):08x} line1 {bytes(u.mem_read(syms['rq_line1'], 20))}", flush=True)
        print(f"      slab differs at {dd(slab(act), preslab)}; Part differs at {dd(bytes(u.mem_read(dst, PARTSZ)), prepart)}", flush=True)
        check(same_slab(slab(act), preslab) and bytes(u.mem_read(dst, PARTSZ)) == prepart,
              f"chord + trig {act + 1}: the whole pattern and its whole Part from the card")
        check(state()["open"] == 1, "... begun inside Clyps: Clyps stays")
        # another pattern, on a Part that is not sounding: that Part from the card, its edited mark follows
        # (equal to its SAVE PART copy -> cleared), and no other Part touched (the user, 2026-11-02)
        bb = BLOB + bank * BANKSTRIDE
        plink = lambda q_: rd(bb + q_ * PATSTRIDE + 0x8E57, 1) & 3
        q = next((x for x in range(16) if x != act and plink(x) != plink(act)), None)
        if q is None:
            check(False, "OT DEMO has a pattern on another Part than the playing one")
        else:
            pq = plink(q)
            pbase = bb + 0x8ED80 + pq * PARTSZ
            cardq = bytes(u.mem_read(pbase, PARTSZ))            # untouched since the SAVE PROJECT above
            u.mem_write(bb + 0x9504A + pq * PARTSZ, cardq)      # its SAVE PART copy = the card's Part
            u.mem_write(bb + 0x9B312 + pq, b"\x01")
            u.mem_write(pbase + 0x2A, bytes([rd(pbase + 0x2A, 1) ^ 0x55]))   # an edit, marked edited
            u.mem_write(bb + 0x95048, bytes([rd(bb + 0x95048, 1) | (1 << pq)]))
            others = {k: bytes(u.mem_read(bb + 0x8ED80 + k * PARTSZ, PARTSZ)) for k in range(4) if k != pq}
            key(PTN, 1)
            key(BANK, 1)
            key(q, 1)
            settle()
            key(q, 0)
            key(BANK, 0)
            key(PTN, 0)
            check(bytes(u.mem_read(pbase, PARTSZ)) == cardq and not rd(bb + 0x95048, 1) >> pq & 1,
                  f"chord + trig {q + 1} (Part {pq + 1}, not sounding): its Part from the card, edited mark cleared")
            check(all(bytes(u.mem_read(bb + 0x8ED80 + k * PARTSZ, PARTSZ)) == v for k, v in others.items()),
                  "... and no other Part touched")
            # the OT goes to the reloaded pattern (the user, 2026-11-06): stopped = at once
            s_ = state()
            print(f"      after: act {rd(0x800065BE, 1)} pend {rd(0x800065C0, 1)} open {s_['open']} box {s_['cur']}", flush=True)
            check(rd(0x800065BE, 1) == q and s_["open"] == 1 and (CL44 or ARW or s_["cur"] == q),
                  f"... stopped: the OT goes to pattern {q + 1} at once; Clyps stays, its box on it"
                  + (" (CLYPS 2: the arrows stay)" if ARW else ""))
        if ndl0 is not None:
            ndl = rd(syms["rq_ndir"], 4) - ndl0
            check(ndl >= 4, f"every card reload above read its chunks directly (the seek path: {ndl} direct reloads)")
        tap(NO)
        closed_ok("[NO]")
        if q is not None:
            # begun outside Clyps: the chord opens it, the trig reloads, Clyps closes, the OT goes back
            open_first()                   # (C2-O: the chord let go first)
            key(PTN, 1)
            key(BANK, 1)
            key(act, 1)
            settle()
            key(act, 0)
            key(BANK, 0)
            key(PTN, 0)
            check(rd(0x800065BE, 1) == act, f"chord (begun outside) + trig {act + 1}: the OT goes to pattern {act + 1}")
            if C2:                         # CLYPS 2 (the author, 2026-11-25): no close -- Clyps stays open
                check(state()["open"] == 1, "... and Clyps stays open (CLYPS 2: the quick gesture's close is gone)")
                tap(NO)
            closed_ok("... and Clyps closes" + (" with [NO]" if C2 else ""))
            # playing: the reload cues pattern q the stock way (DIRECT JUMP off), CHAIN AFTER = 1 step
            sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
            q0 = rd(sl + 0x8E56, 1)
            u.mem_write(sl + 0x8E56, bytes([1]))
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            rt.internal_clock()
            rt.frame = True
            rt.next_frame = rt.sample + er.FRAME_PERIOD
            rt.exact_clock()
            rt.start_transport_live()
            rt.run(ms=200)
            open_first()
            key(PTN, 1)
            key(BANK, 1)
            key(q, 1)
            key(q, 0)
            key(BANK, 0)
            key(PTN, 0)
            seen = set()
            for _ in range(80):
                rt.run(ms=50)
                seen.add((rd(0x800065BE, 1), rd(0x800065C0, 1)))
                if rd(0x800065BE, 1) == q:
                    break
            print(f"      playing: (act, pend) seen {sorted(seen)}; running {rd(0x800065B8, 4)}", flush=True)
            check(rd(0x800065B8, 4) == 1 and rd(0x800065BE, 1) == q,
                  f"playing: chord + trig {q + 1} reloads it and the OT switches to it (stock's cue)")
            if C2:
                check(state()["open"] == 1, "... Clyps stays open (CLYPS 2)")
                tap(NO)
            closed_ok("... Clyps closes" + (" with [NO]" if C2 else " (the chord began outside)"))
            key(0x27, 1)                   # STOP
            key(0x27, 0)
            rt.run(ms=300)
            u.mem_write(sl + 0x8E56, bytes([q0]))
            check(rd(0x800065B8, 4) == 0, "stopped again")
            # the playing pattern is now q: L runs on its own (gate set: L, then J separately)

    if "Q" in a.only:
        # --- Q: [FUNC]+[MIDI] (the Parts menu) inside Clyps
        print("Q: Parts menu from Clyps")
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        s0 = state()
        key(FUNC, 1)
        tap(0x35)
        key(FUNC, 0)
        s1 = state()
        print(f"      after [FUNC]+[MIDI]: open {s1['open']} win 0x{s1['win']:08x} layers {[hex(x) for x in s1['layers']]} "
              f"popup 0x{rd(0x460E5CD0, 4):08x}", flush=True)
        check(s1["layers"] != s0["layers"], "[FUNC]+[MIDI] in Clyps: stock's Parts menu takes the keys (a layer went up)")
        shot("Q1_parts")
        tap(NO)
        s2 = state()
        print(f"      after [NO]: open {s2['open']} layers {[hex(x) for x in s2['layers']]}", flush=True)
        check(s2["open"] == s1["open"], f"[NO] leaves the Parts menu (Clyps open: {s2['open']})")
        if s2["open"]:
            check(s2["layers"] == s0["layers"], "... back in Clyps, its layers on top again")
            tap(NO)
        closed_ok("closed")

    if "F" in a.only:
        # --- F: FULL loads ([FUNC] + trig; [FUNC]+[YES] on ORIG = ORIG SEQ+MCH/FX), stopped transport
        print("F: [FUNC]+trig loads the sequence + its Part slice; a plain trig does not; ORIG SEQ+MCH/FX")
        tap(0x10)
        act = rd(0x800065BE, 1)
        t = 0
        dst = partbase(bank, act)
        dsl0 = pslice(t, dst)
        others0 = [pslice(k, dst) for k in range(16) if k != t]
        cand = [(b, q) for b in range(16) for q in range(16)
                if (b, q) != (bank, act) and pslice(t, partbase(b, q)) != dsl0 and rec(q, 0, b) != rec(act, 0)]
        check(bool(cand), f"a source with another T1 slice exists ({len(cand)})")
        sb, sq = cand[0]
        ssl, srec = pslice(t, partbase(sb, sq)), rec(sq, 0, sb)
        print(f"      source bank {sb} pattern {sq + 1}; dest Part @0x{dst:08x}", flush=True)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        if (sb - bank) % 16:               # a [BANK] tap with no arrow would open SELECT BANK
            key(BANK, 1)
            for _ in range((sb - bank) % 16):
                tap(RIGHT)
            key(BANK, 0)
        # a plain trig first, on a slot with another slice: the Part stays
        plain = next((q for q in range(16) if q != sq and (sb, q) != (bank, act)
                      and pslice(t, partbase(sb, q)) != dsl0), None)
        if plain is not None:
            tap(plain)
            check(pslice(t, dst) == dsl0, f"plain trig {plain + 1}: the sequence only, the Part slice stays")
        key(FUNC, 1)
        print(f"      [FUNC] down: cl_fn {rd(syms['cl_fn'], 1)} layers {[hex(x) for x in state()['layers']]}", flush=True)
        r0 = rec(act, 0)
        key(sq, 1)
        print(f"      trig down: cur {state()['cur']} sbank {state()['sbank']} rec changed {rec(act, 0) != r0} "
              f"== src {rec(act, 0) == srec} slice == src {pslice(t, dst) == ssl} postf {list(bytes(u.mem_read(syms['cl_postf'], 16)))} "
              f"layers {[hex(x) for x in state()['layers']]}", flush=True)
        key(sq, 0)
        key(FUNC, 0)
        print(f"      [FUNC] up: cl_fn {rd(syms['cl_fn'], 1)} layers {[hex(x) for x in state()['layers']]}", flush=True)
        s = state()
        check(s["open"] == 1, "[FUNC]+trig: Clyps stays open")
        check(rec(act, 0) == srec, f"[FUNC]+trig {sq + 1}: the sequence")
        check(pslice(t, dst) == ssl, "... and T1's Part slice (machine, FX, pages, scene locks, designer)")
        check([pslice(k, dst) for k in range(16) if k != t] == others0, "... every other track's slice untouched")
        pi = rd(BLOB + bank * BANKSTRIDE + act * PATSTRIDE + 0x8E57, 1) & 3
        check(rd(BLOB + bank * BANKSTRIDE + 0x95048, 1) >> pi & 1, f"Part {pi + 1} marked edited")
        # back to ORIG with [FUNC]: the original sequence AND the original slice
        if (bank - sb) % 16:
            key(BANK, 1)
            for _ in range((bank - sb) % 16):
                tap(RIGHT)
            key(BANK, 0)
        n = 0
        while state()["cur"] != act and n < 20:
            tap(UP)
            n += 1
        check(state()["cur"] == act and state()["sbank"] == bank, "the box on ORIG (your own pattern's slot)")
        tap(YES)
        check(rec(act, 0) == oslot(act, 0) and pslice(t, dst) == ssl, "ORIG SEQ ([YES]): the sequence, not the slice")
        # make the Part's SAVE PART copy equal the Part as loaded, so the restore below makes the Part
        # equal to it: the edited mark must then clear (the user, 2026-10-30)
        bb0 = BLOB + bank * BANKSTRIDE
        pi0 = rd(bb0 + act * PATSTRIDE + 0x8E57, 1) & 3
        u.mem_write(bb0 + 0x9504A + pi0 * PARTSZ, bytes(u.mem_read(partbase(bank, act, syms["cl_bss"]), PARTSZ)))
        u.mem_write(bb0 + 0x9B312 + pi0, b"\x01")
        key(FUNC, 1)
        tap(YES)
        key(FUNC, 0)
        osl = pslice(t, partbase(bank, act, syms["cl_bss"]))
        check(rec(act, 0) == oslot(act, 0) and pslice(t, dst) == osl == dsl0,
              "ORIG SEQ+MCH/FX ([FUNC]+[YES]): the original sequence and slice")
        bb = BLOB + bank * BANKSTRIDE
        scopy = bytes(u.mem_read(bb + 0x9504A + pi * PARTSZ, PARTSZ))
        eq = bool(rd(bb + 0x9B312 + pi, 1)) and bytes(u.mem_read(dst, PARTSZ)) == scopy
        check(bool(rd(bb + 0x95048, 1) >> pi & 1) == (not eq),
              f"Part {pi + 1}'s edited flag follows its SAVE PART copy (equal now: {eq})")
        def ledbit(die):
            b_ = bytes(u.mem_read(0x460BA98C, 17))
            return (b_[die // 8] >> (die % 8)) & 1
        check("cl_pled" not in syms, "the page LEDs are stock's in Clyps (CL29, the user)")
        key(FUNC, 1)
        tap(sq)
        key(FUNC, 0)
        if "cl_hov" in syms and "cl_ysup" in syms:  # CL44b: hidden ones stay where they were hidden (the highlight there), no tuck
            check(pslice(t, dst) == ssl and state()["cur"] == act and rd(syms["cl_ysup"], 1),
                  f"[FUNC]+trig again: ALL; the hidden arrows stay under the highlight (CL44b; cur {state()['cur'] + 1})")
        elif "cl_phide" in syms:    # CL42 (the user's arrow rule): ORIG landed on the arrows' slot and hid them; hidden
            check(pslice(t, dst) == ssl and state()["cur"] == sq and rd(syms["cl_ysup"], 1),   # ones are as none:
                  f"[FUNC]+trig again: ALL; the hidden arrows go under its box (CL42; cur {state()['cur'] + 1})")  # CL22
        else:
            check(pslice(t, dst) == ssl and state()["cur"] == act and pmv(),
                  f"[FUNC]+trig again: ALL; the arrows stay on ORIG (the user, 2026-11-07 / 11-12: no load moves them; "
                  f"cur {state()['cur'] + 1})")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        check(rec(act, 0) == oslot(act, 0) and pslice(t, dst) == ssl, "[PAGE] = ORIG SEQ: the sequence only")
        key(FUNC, 1)
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        key(FUNC, 0)
        check(pslice(t, dst) == dsl0, "[FUNC]+[PAGE] = ORIG SEQ+MCH/FX: the slice too")
        key(FUNC, 1)                       # change T1 (FULL) and T2 (sequence), then chord + [PAGE]
        tap(sq)
        key(FUNC, 0)
        tap(0x11)
        tap(sq)
        tap(NO)
        key(PTN, 1)
        key(BANK, 1)
        tailmsg()
        check(state()["open"] == 1 and rd(syms["cl_hdrst"], 1) == 2,
              "the chord from outside: Clyps opens showing ORIG PTN + PART")
        if C2:
            key(BANK, 0)
            key(PTN, 0)
            origptn()
        else:
            tap(YES)
            key(BANK, 0)
            key(PTN, 0)
        opart = bytes(u.mem_read(partbase(bank, act, syms["cl_bss"]), PARTSZ))
        check(slab(act) == oslab(act) and bytes(u.mem_read(dst, PARTSZ)) == opart,
              "chord + [PAGE] = ORIG PTN + PART: the whole pattern and its whole Part as loaded")
        if C2:
            tap(NO)
        closed_ok("... and Clyps closes (the chord began outside)")
        tap(0x10)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        # while playing (the tick path): CHAIN AFTER = 1 step, so the cue lands at the next step
        sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        q0 = rd(sl + 0x8E56, 1)
        u.mem_write(sl + 0x8E56, bytes([1]))
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.internal_clock()                # the sequencer clock, as diag_clyps_landing.py drives it
        rt.frame = True
        rt.next_frame = rt.sample + er.FRAME_PERIOD
        rt.exact_clock()
        rt.start_transport_live()
        rt.run(ms=200)
        running = rd(0x800065B8, 4)
        key(FUNC, 1)
        tap(sq)
        key(FUNC, 0)
        cue = lambda: rd(syms["cl_cue"], 2)
        n = 0
        while cue() != 0xFFFF and n < 60:
            rt.run(ms=50)
            n += 1
            if n % 10 == 1:
                print(f"      t+{n * 50} ms: master step {rd(0x800065B2, 2)} tick {rd(0x800065B6, 1)} "
                      f"arm {rd(syms['cl_arm'], 1)} nq {rd(syms['cl_nq'], 1)} cuef {rd(syms['cl_cuef'], 1)} "
                      f"quant {rd(sl + 0x8E56, 1)} proj {rd(0x8000004E, 1)} act {rd(0x800065BE, 1)}", flush=True)
        # KYOTI: SIDE-CHAIN's sc_norm (tools/patch_sidechain.s) turns a playing COMPRESSOR's MON (FX page 2,
        # slot 2: Part +0x2f2 + 30t + 13 / + 19) from an older 0 / 1 into 2 = OFF -- not Clyps' doing
        def slice_ok(now_, src_):
            if now_ == src_:
                return True
            offs = []
            for off, stride, size_, count, step in SLA:
                o_ = off + stride * t
                for _ in range(count):
                    offs += [o_ + j for j in range(size_)]
                    o_ += step
            mon = {0x2F2 + 30 * t + 13: rd(dst + t, 1), 0x2F2 + 30 * t + 19: rd(dst + 8 + t, 1)}
            return all(offs[i] in mon and mon[offs[i]] == 0x18 and src_[i] in (0, 1) and now_[i] == 2
                       for i in range(len(now_)) if now_[i] != src_[i])
        check(running == 1 and cue() == 0xFFFF and rec(act, 0) == srec and slice_ok(pslice(t, dst), ssl),
              f"playing: [FUNC]+trig lands at the next step with its slice (running {running}, "
              f"cue 0x{cue():04x} after {n * 50} ms; record == source {rec(act, 0) == srec}, slice == "
              f"source {pslice(t, dst) == ssl}, record == original {rec(act, 0) == oslot(act, 0)}; "
              f"source {sb}/{sq + 1}, act {act + 1}, playing {rd(0x800065BE, 1) + 1})")
        if pslice(t, dst) != ssl:          # which slice bytes, by Part offset
            segs, offs = SLA, []
            for off, stride, size_, count, step in segs:
                o_ = off + stride * t
                for _ in range(count):
                    offs += [o_ + j for j in range(size_)]
                    o_ += step
            now_, src_ = pslice(t, dst), ssl
            bad = [(hex(offs[i]), src_[i], now_[i]) for i in range(len(now_)) if now_[i] != src_[i]]
            print(f"      slice differs at (Part offset, source, now): {bad[:12]} ({len(bad)} B)", flush=True)
        check([pslice(k, dst) for k in range(16) if k != t] == others0, "... every other track's slice untouched")
        check(state()["open"] == 1, "... Clyps stays open")
        key(0x27, 1)                       # STOP (not ours)
        key(0x27, 0)
        rt.run(ms=300)
        u.mem_write(sl + 0x8E56, bytes([q0]))
        check(rd(0x800065B8, 4) == 0, "stopped again")
        tap(NO)
        closed_ok("[NO]")

    if "J" in a.only:
        # --- J: DIRECT JUMP in KYOTI (scope §1.10): an image built with build_kyoti.py --with CLYPS
        print("J: DIRECT JUMP: [PTN]+[YES] in Clyps toggles it; DJ on: a cue lands at the next master "
              "step; a DJ jump drops the cues")
        if "DJ_MODE" not in syms:
            check(False, "this image has no DIRECT JUMP (build_kyoti.py --with CLYPS)")
        else:
            djm, djs = syms["DJ_MODE"], syms["DJ_STATE"]
            tap(0x10)
            act = rd(0x800065BE, 1)
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)                    # [PTN] still held: [PTN]+[YES] = DIRECT JUMP's toggle
            r0, m0 = rec(act, 0), rd(djm, 4)
            tap(YES)
            check(rd(djm, 4) == (m0 ^ 1) and rec(act, 0) == r0 and state()["open"] == 1,
                  f"[PTN]+[YES] in Clyps: DIRECT JUMP {m0} -> {rd(djm, 4)}, no load, Clyps stays")
            key(PTN, 0)
            check(state()["open"] == 1 and state()["showwin"] == 0, "... [PTN] released: Clyps stays, no SELECT")
            if rd(djm, 4) == 0:
                key(PTN, 1)
                tap(YES)
                key(PTN, 0)
            check(rd(djm, 4) == 1, "DIRECT JUMP on")
            # running, CHAIN AFTER at the project default (off: without DJ only the master wrap lands)
            sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
            q0 = rd(sl + 0x8E56, 1)
            u.mem_write(sl + 0x8E56, b"\xff")
            mlen = rd(sl + 0x8E50, 2)
            q = next(x for x in range(16) if x != act and rec(x, 0) != rec(act, 0))
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            rt.internal_clock()
            rt.frame = True
            rt.next_frame = rt.sample + er.FRAME_PERIOD
            rt.exact_clock()
            rt.start_transport_live()
            rt.run(ms=300)
            cue = lambda: rd(syms["cl_cue"], 2)
            s0 = rd(0x800065B2, 2)
            key(q, 1, 0)
            key(q, 0, 0)
            s1 = rd(0x800065B2, 2)
            steps, n = [s1], 0
            while cue() != 0xFFFF and n < 400:
                rt.run(ms=5)
                n += 1
                if rd(0x800065B2, 2) != steps[-1]:
                    steps.append(rd(0x800065B2, 2))
            print(f"      master length {mlen}, cue at master step {s0}->{s1}, landed after {n * 5} ms, "
                  f"steps seen {steps}", flush=True)
            check(rd(0x800065B8, 4) == 1 and cue() == 0xFFFF and rec(act, 0) == rec(q, 0) and len(steps) <= 3,
                  f"DJ on: the cue lands within a master step ({len(steps) - 1} step change(s), {n * 5} ms)")
            # a DIRECT JUMP pending: the Clyps cue is dropped, the jump lands the new pattern as it is.
            # The pattern cue is written as stock's [PTN]+trig writes it (a real pick closes Clyps).
            p2 = next(x for x in range(16) if x not in (act, q))
            q2 = next(x for x in range(16) if x not in (act, p2) and rec(x, 0) != rec(act, 0))
            tgt0, cur0 = rec(p2, 0), rec(act, 0)
            key(q2, 1, 0)
            key(q2, 0, 0)
            u.mem_write(0x800065C0, bytes([p2]))              # PEND_PAT: DIRECT JUMP arms on it
            c1 = cue()
            n = 0
            while rd(0x800065BE, 1) != p2 and n < 400:
                rt.run(ms=5)
                n += 1
            print(f"      jump to pattern {p2 + 1} after {n * 5} ms; Clyps cue was 0x{c1:04x}, now "
                  f"0x{cue():04x}; DJ state {rd(djs, 1)}", flush=True)
            check(rd(0x800065BE, 1) == p2 and cue() == 0xFFFF and rd(syms["cl_nq"], 1) == 0,
                  f"a DIRECT JUMP to pattern {p2 + 1} lands and drops the pending Clyps cue")
            check(rec(p2, 0) == tgt0 and rec(act, 0) == cur0,
                  "... the cue never landed: both patterns' T1 as they were")
            key(0x27, 1)                       # STOP
            key(0x27, 0)
            rt.run(ms=300)
            u.mem_write(sl + 0x8E56, bytes([q0]))
            check(rd(0x800065B8, 4) == 0, "stopped again")
            if state()["open"]:
                tap(NO)
            closed_ok("closed")

    if "W" in a.only:
        # --- W: the SRAM mirror (battery NVRAM: the live cache of the UI bank) after each kind of load
        # equals RAM where RAM changed, and what each load writes there (stock's memcpy, dst in NVRAM)
        # (the user, 2026-11-04: CL8 writes only what changed -- records + trailer, the touched Part)
        print("W: the NVRAM mirror after every kind of load, and the bytes each load writes into it")
        SRAM_PAT_, SRAM_PART_ = 0x1001614E, 0x100A4ECE
        def mdiff(pat):
            if rd(0x80000002, 1) != bank:
                return None
            m_ = bytes(u.mem_read(SRAM_PAT_ + pat * PATSTRIDE, PATSTRIDE))
            l_ = slab(pat)
            mp = bytes(u.mem_read(SRAM_PART_, 4 * PARTSZ))
            lp = bytes(u.mem_read(BLOB + bank * BANKSTRIDE + PART_OFF, 4 * PARTSZ))
            return ({i for i in range(PATSTRIDE) if m_[i] != l_[i]}, {i for i in range(4 * PARTSZ) if mp[i] != lp[i]})
        wr = []
        def on_mc(uc, ad, sz, ud):
            sp_ = uc.reg_read(er.eb.UC_M68K_REG_A7)
            dst_, n_ = rd(sp_ + 4, 4), rd(sp_ + 12, 4)
            if 0x10000000 <= dst_ < 0x10200000:
                wr.append(n_)
        hmc = u.hook_add(er.eb.UC_HOOK_CODE, on_mc, begin=0x40020898, end=0x40020898)
        tap(0x10)
        act = rd(0x800065BE, 1)
        base = mdiff(act)
        check(base is not None, f"the playing bank is the mirror's (UI bank {rd(0x80000002, 1)})")
        b_s, b_p = base if base else (set(), set())
        print(f"      baseline: mirror differs from RAM at {len(b_s)} slab / {len(b_p)} Part bytes", flush=True)
        def mcheck(what, pat=None):
            d_ = mdiff(act if pat is None else pat)
            n_ = sum(wr)
            wr.clear()
            if d_ is None:
                check(False, f"{what}: the playing bank is not the mirror's")
                return
            ns, np_ = d_[0] - b_s, d_[1] - b_p
            check(not ns and not np_, f"{what}: the mirror follows ({n_:,} B written into it; new differences: "
                  f"slab {sorted(hex(x) for x in ns)[:6]}, Part {sorted(hex(x) for x in np_)[:6]})")
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        wr.clear()
        q = next(x for x in range(16) if x != act and rec(x, 0) != rec(act, 0))
        tap(q)
        mcheck(f"trig {q + 1} (TRK SEQ)")
        key(FUNC, 1)
        tap(q)
        key(FUNC, 0)
        mcheck(f"[FUNC]+trig {q + 1} (TRK FULL)")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        mcheck("[PAGE] (ORIG TRK SEQ)")
        key(CUE := 0x2A, 1)
        tap(0x11)
        tap(0x12)
        key(CUE, 0)
        wr.clear()
        tap(q)
        mcheck(f"a group of T2 T3, trig {q + 1}")
        tap(NO)
        wr.clear()
        origptn_out()
        mcheck("[PTN]+[BANK]+[PAGE] (ORIG PTN+PART, 16 tracks + the Part)")
        key(PTN, 1)
        key(0x10, 1)
        rt.run(ms=6000)
        key(0x10, 0)
        key(PTN, 0)
        tailmsg()
        mcheck("[PTN]+TRACK 1 (card TRK SEQ)")
        key(BANK, 1)
        key(0x10, 1)
        rt.run(ms=6000)
        key(0x10, 0)
        key(BANK, 0)
        tailmsg()
        mcheck("[BANK]+TRACK 1 (card TRK FULL)")
        p2 = next(x for x in range(16) if x != act)
        key(PTN, 1)
        key(BANK, 1)
        key(p2, 1)
        rt.run(ms=6000)
        key(p2, 0)
        key(BANK, 0)
        key(PTN, 0)
        tailmsg()
        mcheck(f"[PTN]+[BANK]+trig {p2 + 1} (card pattern {p2 + 1}, not the playing one)", pat=p2)
        u.hook_del(hmc)
        tap(NO)

    if "H" in a.only:
        # --- H: the names as loaded (NAMESNAP) vs the names, then an ORIG restore's name (diagnostic)
        NAMES_ = syms["cl_bss"] + 16 * BANKSZ + 16 * TRAC_A
        SNAMES_ = NAMES_ + 4096 * 10
        NAMESNAP_ = SNAMES_ + 16 * 10
        print("H: the names as loaded (ORIG restores copy them) after a project load; an ORIG restore's name")
        nb = bytes(u.mem_read(NAMES_, 16 * 2560))
        ns = bytes(u.mem_read(NAMESNAP_, 16 * 2560))
        bad = sorted({i // 2560 + 1 for i in range(len(nb)) if nb[i] != ns[i]})
        check(rd(syms["cl_namesok"], 1) == 1 and not bad,
              f"after the load: every bank's names equal its names as loaded (banks differing: {bad})")
        tap(0x10)
        act = rd(0x800065BE, 1)
        idx = (bank * 16 + act) * 16
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        q = next(x for x in range(16) if x != act and rec(x, 0) != rec(act, 0))
        tap(q)
        print(f"      after loading slot {q + 1}: T1's name {bytes(u.mem_read(NAMES_ + idx * 10, 10)).hex()}", flush=True)
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        nmo = bytes(u.mem_read(NAMESNAP_ + idx * 10, 10))
        check(bytes(u.mem_read(NAMES_ + idx * 10, 10)) == nmo,
              f"[PAGE] (ORIG): T1's name as loaded ({nmo.hex()}), no garbage")
        key(FUNC, 1)
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        key(FUNC, 0)
        check(bytes(u.mem_read(NAMES_ + idx * 10, 10)) == nmo, "[FUNC]+[PAGE] (ORIG FULL): the same")
        tap(NO)

    if "I" in a.only:
        # --- I: card reloads of a fully saved project undo a Clyps load: no "x", the box / LEDs back on the
        # pattern's own slot (the user, 2026-11-05)
        print("I: SAVE PROJECT, a Clyps load, then the card reloads: no edited mark, the box home")
        def worker(fn, ms, args=()):
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(fn, args=args, budget=600000)
            rt.run(ms=ms)
        if rd(0x80000012, 4):
            tap(0x35)
        tap(0x10)
        act = rd(0x800065BE, 1)
        NAMES_ = syms["cl_bss"] + 16 * BANKSZ + 16 * TRAC_A
        nadr = lambda t: NAMES_ + ((bank * 16 + act) * 16 + t) * 10
        nm = lambda t: bytes(u.mem_read(nadr(t), 10)).split(b"\0")[0]
        u.mem_write(nadr(0), b"SAVEDNM\0\0\0")        # T1 named before the save, T2 not
        u.mem_write(nadr(1), b"\0" * 10)
        worker(0x40022850, int(os.environ.get("CLYPS_SAVE_MS", "8000")))
        sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        def edited(t=0):
            # cl_edited for the active track's slot of the playing pattern: the record (length / scale bytes
            # aside) or its effective length / scale differ from the original
            r_, o_ = rec(act, t), oslot(act, t)
            ls, os_ = slab(act), oslab(act)
            def eff(slab_, rec_):
                return (slab_[0x8E53], slab_[0x8E54]) if slab_[0x8E55] == 0 else (rec_[0x50], rec_[0x51])
            dr = [hex(i) for i in range(len(r_)) if r_[i] != o_[i] and i not in (0x50, 0x51)
                  and not (t < 8 and i == 0x899)]
            return dr[:6], eff(ls, r_), eff(os_, o_), ls[0x8E55], os_[0x8E55]
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        e0 = edited()
        print(f"      saved, T1: record diffs {e0[0]}, eff len/scale {e0[1]} vs {e0[2]}, mode {e0[3]} vs {e0[4]}", flush=True)
        for kind, keys_ in (("[PTN]+TRACK 1 (TRK SEQ)", (PTN,)), ("[BANK]+TRACK 1 (TRK FULL)", (BANK,)),
                            ("[PTN]+[BANK]+trig (the pattern)", None)):
            q = next(x for x in range(16) if x != act and (rec(x, 0) != rec(act, 0) or slab(x)[0x50] != slab(act)[0x8E53]))
            while state()["cur"] != q:
                tap(DOWN)
            tap(YES)
            u.mem_write(nadr(0), b"CHANGED\0\0\0")    # renamed since the save; T2 named, never saved
            u.mem_write(nadr(1), b"T2NAME\0\0\0\0")
            e1 = edited()
            print(f"      loaded {q + 1}: record diffs {e1[0][:3]}, eff {e1[1]} vs {e1[2]}, mode {e1[3]} vs {e1[4]}; box "
                  f"{state()['cur'] + 1}; home 0x{rd(syms['cl_home'], 2):04x}", flush=True)
            if keys_:
                key(keys_[0], 1)
                key(0x10, 1)
                rt.run(ms=6000)
                key(0x10, 0)
                key(keys_[0], 0)
            else:
                key(PTN, 1)
                key(BANK, 1)
                key(act, 1)
                rt.run(ms=6000)
                key(act, 0)
                key(BANK, 0)
                key(PTN, 0)
            tailmsg()
            e2 = edited()
            print(f"      {kind}: record diffs {e2[0]}, eff {e2[1]} vs {e2[2]}, mode {e2[3]} vs {e2[4]}; box "
                  f"{state()['cur'] + 1}; home 0x{rd(syms['cl_home'], 2):04x}", flush=True)
            check(not e2[0] and e2[1] == e2[2], f"{kind}: T1 equals its original (no edited mark)")
            check(state()["cur"] == q and pmv() and rd(syms["cl_home"], 2) == 0xFFFF,
                  f"... no Clyps source left; the arrows stay on {q + 1} (the user, 2026-11-07 / 11-12; cur "
                  f"{state()['cur'] + 1})")
            whole = keys_ is None
            check(nm(0) == b"SAVEDNM" and (nm(1) == (b"" if whole else b"T2NAME")),
                  f"... T1's name as saved ({nm(0)}); T2's {'gone (never saved)' if whole else 'untouched'} ({nm(1)})")
        # the "x" = the SEQUENCE differs from its original, never its Part (the user, 2026-11-05); audio +0x899
        # (never on the card) does not count
        pad = sl + 0x899
        u.mem_write(pad, bytes([rd(pad, 1) ^ 0x5A]))
        check(not edited()[0], "T1's +0x899 (never on the card) changed: T1 still equals its original")
        u.mem_write(pad, bytes([rd(pad, 1) ^ 0x5A]))
        tap(NO)
        # a NORMAL pattern: the load converts it to PER TRACK; the card's TRK SEQ undoes that (cl_back)
        nrm = next((x for x in range(16) if slab(x)[0x8E55] == 0), None)
        src = next((x for x in range(16) if slab(x)[0x8E55] and slab(x)[0x50] != slab(nrm)[0x8E53]), None) if nrm is not None else None
        if nrm is None or src is None:
            print("      (no NORMAL pattern / no PER TRACK source of another length: conversion case skipped)", flush=True)
        else:
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            rt.seq_select_live(bank, nrm)
            rt.run(ms=300)
            act = rd(0x800065BE, 1)
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
            key(src, 1)
            key(src, 0)
            e1 = edited()
            print(f"      NORMAL pattern {act + 1}, T1 from {src + 1}: mode {e1[3]} (saved {e1[4]}), eff {e1[1]} vs {e1[2]}", flush=True)
            cur0, pm0 = state()["cur"], pmv()
            key(PTN, 1)
            key(0x10, 1)
            rt.run(ms=6000)
            key(0x10, 0)
            key(PTN, 0)
            tailmsg()
            e2 = edited()
            mm = bytes(u.mem_read(0x1001614E + act * PATSTRIDE, PATSTRIDE)) if rd(0x80000002, 1) == bank else None
            md = [hex(i) for i in range(PATSTRIDE) if mm is not None and mm[i] != slab(act)[i]][:6]
            print(f"      [PTN]+TRACK 1: record diffs {e2[0]}, eff {e2[1]} vs {e2[2]}, mode {e2[3]} vs {e2[4]}; box "
                  f"{state()['cur'] + 1}; mirror diffs {md}", flush=True)
            check(not e2[0] and e2[1] == e2[2] and e2[3] == e2[4] and slab(act)[:0x8E5C] == oslab(act)[:0x8E5C],
                  "NORMAL pattern: the card's TRK SEQ undoes the conversion (no edited mark, the slab as loaded)")
            check(pmv() == pm0 and (state()["cur"] == cur0 if pm0 else True) and not md,
                  f"... the arrows as they were (shown {pm0}: a card reload neither shows nor moves them); the NVRAM "
                  f"mirror follows the whole slab")
            tap(NO)

    if "V" in a.only and ARW:
        # --- V (CLYPS 2, C2-9..C2-G; the author, 2026-11-26): the arrows always shown, per track; ONE blink clock
        # (cl_cblink, the UI tick) restarted by stock's LED tick (cl_blink: cl_bt = 0): on (cl_cph) its first 20 ticks,
        # the arrows' yellow flick (cl_rph) its first 3. The grid (cl_paint, first match): a cued slot yellow / off;
        # the arrows on the highlight or the select box red with the flick, elsewhere yellow; the highlight solid red
        # (it wins over the select box); the select box dim red (level 7, steady); data green.
        print("V: arrows per track, always shown; the blink clock; highlight / select box / arrows / cued LEDs")
        u.mem_write(syms["cl_pre"], bytes(32))      # a fresh start: no arrows left by the scenarios before
        led_tbl_ = [rd(0x400A74CE + 4 * k, 4) for k in range(16)]
        def lk(n):                     # Y yellow, R red 15, r dim red 7, G/g green 15/7, - off
            rr, gg = led(n)
            rb, gb = rd(0x400B9714 + led_tbl_[n], 1), rd(0x400B9714 + led_tbl_[n] + 1, 1)
            if rr and gg:
                return "Y"
            if rr:
                return "R" if rb == 15 else "r" if rb == 7 else f"r{rb}"
            if gg:
                return "G" if gb == 15 else "g" if gb == 7 else f"g{gb}"
            return "-"
        def paint(rph=None, cph=None):
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            if rph is not None:
                u.mem_write(syms["cl_rph"], bytes([rph]))
            if cph is not None:
                u.mem_write(syms["cl_cph"], bytes([cph]))
            main_call_r(0x4007E998, args=(0,), budget=600000)
        def uitick():
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(0x40056C28, budget=600000)
        tap(0x10)
        act = rd(0x800065BE, 1)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        check(state()["open"] == 1 and state()["cur"] == act, f"open on T1: the arrows on its sequence, your pattern {act + 1}")
        # the clock: cl_blink (stock's LED tick) restarts it; the phases follow the tick count
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        main_call_r(syms["cl_blink"], budget=600000)
        bt0 = rd(syms["cl_bt"], 1)
        tr = []
        for _ in range(30):
            uitick()
            tr.append((rd(syms["cl_bt"], 1), rd(syms["cl_rph"], 1), rd(syms["cl_cph"], 1)))
        rph_n, cph_n = sum(x[1] for x in tr), sum(x[2] for x in tr)
        print(f"      clock after cl_blink: bt {bt0}; ticks (bt, rph, cph) {tr}", flush=True)
        check(bt0 == 0 and all(b == k + 1 for k, (b, _, _) in enumerate(tr)), "cl_blink restarts the clock; each UI tick counts one")
        check(all(r_ == (b - 1 < 3) and c_ == (b - 1 < 20) for b, r_, c_ in tr),
              "the phases follow the count of UI ticks since the LED tick (0 first): the flick for 0-2, on for 0-19")
        check(rph_n == 3 and cph_n == 20, f"per 30-tick period (cl_blink every 30): a 3-tick yellow flick ({rph_n}), "
              f"20 ticks on ({cph_n}) -- the author's spec")
        tailmsg()
        q = next(x for x in range(16) if x != act and rec(x, 0) != rec(act, 0))
        r = next(x for x in range(16) if x not in (act, q))
        tap(q)
        check(state()["cur"] == act and rec(act, 0) == rec(q, 0),
              f"trig {q + 1}: loaded; no load moves the arrows (the user, 2026-11-07 / 11-12; cur {state()['cur'] + 1})")
        while state()["cur"] != r:
            tap(DOWN)
        g = []
        for ph in (0, 1):
            paint(rph=ph, cph=1)
            g.append((lk(r), lk(q), lk(act)))
        check(g == [("Y", "r", "R")] * 2, f"arrows on {r + 1}: solid yellow; the select box ({q + 1}) dim red, steady; "
              f"your pattern ({act + 1}) solid red -- in both phases of the flick ({g})")
        tap(0x11)
        tap(0x10)
        check(state()["cur"] == r, f"T2 and back: T1's arrows where they were ({r + 1}), per track (cur {state()['cur'] + 1})")
        tap(NO)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        check(state()["open"] == 1 and state()["cur"] == r,
              f"Clyps closed and opened again: T1's arrows still on {r + 1} (cur {state()['cur'] + 1})")
        while state()["cur"] != q:
            tap(DOWN)
        g = []
        for ph in (1, 0):
            paint(rph=ph, cph=1)
            g.append((lk(q), lk(act)))
        check(g == [("Y", "R"), ("R", "R")], f"the arrows on the select box ({q + 1}): yellow in the flick, red after it; "
              f"your pattern solid red ({g})")
        while state()["cur"] != act:
            tap(DOWN)
        g = []
        for ph in (1, 0):
            paint(rph=ph, cph=1)
            g.append((lk(act), lk(q)))
        check(g == [("Y", "r"), ("R", "r")], f"the arrows on the highlight ({act + 1}): yellow in the flick, red after it; "
              f"the select box dim red ({g})")
        while state()["cur"] != q:
            tap(DOWN)
        tap(0x11)
        check(state()["cur"] == act, f"T2: the arrows on T2's sequence (its original: your pattern {act + 1}; cur {state()['cur'] + 1})")
        tap(0x10)
        check(state()["cur"] == q, f"back to T1: its arrows where they were left ({q + 1}); cur {state()['cur'] + 1}")
        tap(rd(0x800065BE, 1))  # ORIG = the trig of the pattern you are on
        paint(rph=0, cph=1)
        check(state()["cur"] == q and ("cl_ftgt" not in syms or rd(syms["cl_ftgt"], 1) == 2) and rd(syms["cl_flk"], 1)
              and rd(syms["cl_fcode"] + 1, 1) == rd(0x800065BE, 1) and lk(act) == "R" and lk(q) == "Y",
              f"the trig of your own pattern (ORIG TRK SEQ): the arrows stay on {q + 1} (yellow: no select box there now), "
              f"its slot flashes; the highlight red (cur {state()['cur'] + 1}, flash {rd(syms['cl_ftgt'], 1)}/"
              f"{rd(syms['cl_flk'], 1)}, leds {lk(q)} {lk(act)})")
        tap(r)
        paint(rph=0, cph=1)
        check(state()["cur"] == q and lk(r) == "r" and lk(q) == "Y",
              f"trig {r + 1} (a load of another slot): the arrows stay on {q + 1}, yellow; {r + 1} the select box, dim red "
              f"(cur {state()['cur'] + 1}; leds {lk(q)} {lk(r)})")
        tap(YES)
        paint(rph=0, cph=1)
        check(rec(act, 0) == rec(q, 0) and state()["cur"] == q and lk(q) == "R" and lk(r) != "r",
              f"[YES] loads {q + 1} (the slot under the arrows): they stay; it is the select box now (red after the "
              f"flick; leds {lk(q)} {lk(r)})")
        key(PTN, 1)
        key(BANK, 1)
        tailmsg()                          # V's keys post no UI tail of their own (posttail off)
        hc = rd(syms["cl_hdrst"], 1) & 2
        cur_h = state()["cur"]
        key(BANK, 0)
        key(PTN, 0)
        check(hc and cur_h == q and state()["cur"] == q,
              f"the [PTN]+[BANK] chord (its header while held, {hc}) leaves the arrows on {q + 1} (cur {state()['cur'] + 1})")
        origptn()                          # a pattern load leaves them where they were (the user, 2026-11-07)
        tailmsg()
        check(state()["cur"] == q, f"ORIG PTN: the arrows stay on {q + 1} (cur {state()['cur'] + 1})")
        q = next(x for x in range(16) if x not in (act, q) and rec(x, 0) != rec(act, 0))   # a slot T1 does not play
        # running: a cue blinks yellow / off with the clock
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.internal_clock()
        rt.frame = True
        rt.next_frame = rt.sample + er.FRAME_PERIOD
        rt.exact_clock()
        rt.start_transport_live()
        rt.run(ms=300)
        key(q, 1, 0)
        key(q, 0, 0)
        cued = rd(syms["cl_cue"], 2)
        g = []
        for ph in (1, 0):
            paint(rph=0, cph=ph)
            g.append(lk(q))
        check(cued != 0xFFFF and g == ["Y", "-"], f"cued {q + 1}: yellow in the on phase, off in the off phase ({g}, cue 0x{cued:04x})")
        tap(0x11)                          # T2 (CL30: cl_paint read T1's cue for every track -- red / green on T2..)
        q2 = next(x for x in range(16) if x not in (act, q) and rec(x, 1) != rec(act, 1))
        key(q2, 1, 0)
        key(q2, 0, 0)
        cued2 = rd(syms["cl_cue"] + 2, 2)
        paint(rph=0, cph=1)
        check(cued2 != 0xFFFF and lk(q2) == "Y", f"T2: cued {q2 + 1} painted yellow ({lk(q2)}, cue 0x{cued2:04x})")
        tap(0x10)
        key(0x27, 1)
        key(0x27, 0)
        rt.run(ms=300)
        tap(NO)
        closed_ok("[NO]")

    if "V" in a.only and not ARW:
        # --- V: each track's box (the user, 2026-11-04): Clyps opens / a track change puts the box on that
        # track's sequence (where what it plays was loaded from; its own slot for an original); moving it is
        # free within a view; LEDs: the sequence red (+ a 3-tick green flash), the box elsewhere solid
        # yellow, a cued slot yellow flashing half the period (cl_blink's LED_FLASH calls)
        print("V: the box per track, the sequence / box / cued LEDs")
        led_tbl_ = [rd(0x400A74CE + 4 * k, 4) for k in range(16)]
        def flashes():
            got = []
            h = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: got.append(
                (rd(uc.reg_read(er.eb.UC_M68K_REG_A7) + 4, 4), rd(uc.reg_read(er.eb.UC_M68K_REG_A7) + 8, 4))),
                begin=0x40013784, end=0x40013784)
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(syms["cl_blink"], budget=600000)
            u.hook_del(h)
            return got
        def repaint():
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(0x4007E998, args=(0,), budget=600000)
        tap(0x10)
        act = rd(0x800065BE, 1)
        u.mem_write(syms["cl_pre"], bytes(32))      # a fresh start: no arrows left by the scenarios before
        u.mem_write(syms["cl_pmoved"], b"\x00")      # (they persist through loads since CL22)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        check(state()["open"] == 1 and state()["cur"] == act, f"open on T1: the box on its sequence, your pattern {act + 1}")
        q = next(x for x in range(16) if x != act and rec(x, 0) != rec(act, 0))
        r = next(x for x in range(16) if x not in (act, q))
        tap(q)
        cl44 = CL44                             # CL44 (CLB10 only; CL44b is CL43's here): no load moves the arrows -- they start on
        check(state()["cur"] == (act if cl44 else q) and rec(act, 0) == rec(q, 0),   # the highlight, hidden there
              f"trig {q + 1}: loaded, the box there (arrows on {state()['cur'] + 1})")
        while state()["cur"] != r:
            tap(DOWN)
        repaint()
        fl = flashes()
        check(led(r) == (1, 1) and led(q) == (1, 0) and led(act) == (1, 0),
              f"box on {r + 1}: solid yellow; the sequence ({q + 1}) red; your pattern red "
              f"(box {led(r)}, seq {led(q)}, yours {led(act)})")
        check((led_tbl_[q] + 1, 3) in fl and not any(d in (led_tbl_[r], led_tbl_[r] + 1) for d, _ in fl),
              f"... cl_blink: the sequence's green die 3 ticks; the box not flashed ({fl})")
        pm = lambda: pmv()
        tap(0x11)
        tap(0x10)
        check(state()["cur"] == r and pm() == 1, f"T2 and back: T1's pre-select arrows where they were ({r + 1}), "
              f"per track (the user, 2026-11-06; cur {state()['cur'] + 1}, shown {pm()})")
        tap(NO)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        check(state()["open"] == 1 and state()["cur"] == r and pm() == 1,
              f"Clyps closed and opened again: T1's arrows still on {r + 1} (cur {state()['cur'] + 1})")
        tap(UP)
        while state()["cur"] != q:
            tap(DOWN)
        repaint()
        fl = flashes()
        if cl44:                                # CL44: under the select box -- hidden, its LED the box's red / yellow
            check(led(q) == (1, 0) and (led_tbl_[q] + 1, 3) in fl,
                  f"the arrows moved onto the sequence's slot ({q + 1}): under its box, hidden -- its red / yellow "
                  f"flash (CL44; led {led(q)}, flashes {fl})")
        else:
            check(led(q) == (1, 1) and not any(d == led_tbl_[q] + 1 and n == 3 for d, n in fl),
                  f"the pre-select arrows on the sequence's slot ({q + 1}): solid yellow, no red / yellow flash "
                  f"(the user, 2026-11-06; led {led(q)}, flashes {fl})")
        tap(0x11)
        check(state()["cur"] == act, f"T2: the box on T2's sequence (its original: your pattern {act + 1}; cur {state()['cur'] + 1})")
        tap(0x10)
        check(state()["cur"] == q, f"back to T1: its arrows where they were left ({q + 1}); cur {state()['cur'] + 1}")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        check(state()["cur"] == q and pm() == 1 and ("cl_ftgt" not in syms or rd(syms["cl_ftgt"], 1) == 2) and rd(syms["cl_flk"], 1)
              and rd(syms["cl_fcode"] + 1, 1) == rd(0x800065BE, 1),
              f"the trig of your own pattern (ORIG TRK SEQ): the arrows stay on {q + 1}; its slot flashes, the header "
              f"reads ORIG without flashing (CL34, the user; cur {state()['cur'] + 1}, shown {pm()}, flash {rd(syms['cl_ftgt'], 1)}/"
              f"{rd(syms['cl_flk'], 1)})")
        tap(0x11)
        tap(0x10)
        check(state()["cur"] == q and pm() == 1, f"... T2, back: T1's arrows still on {q + 1} (cur {state()['cur'] + 1})")
        ys = (lambda: rd(syms["cl_ysup"], 1)) if "cl_ysup" in syms else (lambda: (rt.run(until=lambda x: x.pc == er.MAIN_SPIN), main_call_r(syms["cl_tuck"]))[1] & 0xFF)
        tap(r)
        repaint()
        check(state()["cur"] == q and pm() == 1 and led(q) == (1, 1) and led(r) == (1, 0) and not ys(),
              f"trig {r + 1} (a load of another slot): the arrows stay on {q + 1}, solid yellow; {r + 1} red (cur "
              f"{state()['cur'] + 1}, shown {pm()}, led q {led(q)} r {led(r)}, ysup {ys()})")
        tap(YES)
        repaint()
        fl = flashes()
        check(rec(act, 0) == rec(q, 0) and state()["cur"] == q and pm() == 1 and ys() == 1 and led(q) == (1, 0)
              and (led_tbl_[q] + 1, 3) in fl and not any(led(x) == (1, 1) for x in range(16)),
              f"[YES] loads {q + 1} (the slot under the arrows): they stay, its solid yellow goes -- red / yellow, "
              f"the sequence (CL32, the user; cur {state()['cur'] + 1}, ysup {ys()}, led {led(q)}, flashes {fl})")
        tap(DOWN)
        repaint()
        nx = (q + 1) % 16
        check(state()["cur"] == nx and led(nx) == (1, 1) and not ys(),
              f"an arrow: the solid yellow back, on {nx + 1} (led {led(nx)}, ysup {ys()})")
        tap(UP)
        repaint()
        check(state()["cur"] == q and led(q) == ((1, 0) if cl44 else (1, 1)),
              f"... and back onto {q + 1}: {'under the box, hidden (CL44)' if cl44 else 'solid yellow there'} (led {led(q)})")
        key(PTN, 1)
        key(BANK, 1)
        tailmsg()                          # V's keys post no UI tail of their own (posttail off)
        hid = rd(syms["cl_hdrst"], 1) & 2
        key(BANK, 0)
        key(PTN, 0)
        check(hid and state()["cur"] == q and pm() == 1,
              f"the [PTN]+[BANK] chord hides them while held; released: back on {q + 1} (header bits while held "
              f"{hid}, cur {state()['cur'] + 1}, shown {pm()})")
        origptn()                          # a pattern load leaves them where they were (the user, 2026-11-07)
        tailmsg()
        check(state()["cur"] == q and pm() == 1, f"ORIG PTN+PRT: the arrows stay on {q + 1} (cur {state()['cur'] + 1})")
        q = next(x for x in range(16) if x not in (act, q) and rec(x, 0) != rec(act, 0))   # a slot T1 does not play
        # running: a cue flashes yellow
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.internal_clock()
        rt.frame = True
        rt.next_frame = rt.sample + er.FRAME_PERIOD
        rt.exact_clock()
        rt.start_transport_live()
        rt.run(ms=300)
        key(q, 1, 0)
        key(q, 0, 0)
        cued = rd(syms["cl_cue"], 2)
        repaint()
        fl = flashes()
        half = max(n for _, n in fl) if fl else 0
        check(cued != 0xFFFF and led(q) == (1, 1) and (led_tbl_[q], half) in fl and (led_tbl_[q] + 1, half) in fl
              and half > 3, f"cued {q + 1}: yellow, both dies flashed {half} ticks ({fl}, cue 0x{cued:04x})")
        tap(0x11)                          # T2 (CL30: cl_paint read T1's cue for every track -- red / green on T2..)
        q2 = next(x for x in range(16) if x not in (act, q) and rec(x, 1) != rec(act, 1))
        key(q2, 1, 0)
        key(q2, 0, 0)
        cued2 = rd(syms["cl_cue"] + 2, 2)
        repaint()
        check(cued2 != 0xFFFF and led(q2) == (1, 1), f"T2: cued {q2 + 1} painted yellow (led {led(q2)}, cue 0x{cued2:04x})")
        tap(0x10)
        key(0x27, 1)
        key(0x27, 0)
        rt.run(ms=300)
        tap(NO)
        closed_ok("[NO]")

    if "Z" in a.only:
        # --- Z: ORIG PTN+PART while playing lands IN PLACE (the user, 2026-11-09, replacing 2026-11-04's
        # "pattern change to itself"): every changed track on the next step they share, in phase. Formerly: DIRECT JUMP off:
        # stock's switch (CHAIN AFTER point, d6 hand-off 0x400a45ba, COND_RESET -1); on: DJ's jump (next
        # landing point, its hand-off, no stock real switch). The originals come back at that point only.
        print("Z: [PTN]+[BANK]+[YES] playing: the pattern as loaded, in place (DJ off and on)")
        djm = syms.get("DJ_MODE")
        act = rd(0x800065BE, 1)
        sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        q0 = rd(sl + 0x8E56, 1)
        def edit():
            u.mem_write(sl, bytes([rd(sl, 1) ^ 0x81]))                       # T1's record
            pb = partbase(bank, act)
            u.mem_write(pb + 0x2A, bytes([rd(pb + 0x2A, 1) ^ 0x55]))           # its Part (T1's slice)
        def restored():
            pb, ob = partbase(bank, act), partbase(bank, act, syms["cl_bss"])
            ls, os_ = slab(act)[:0x8E5C], oslab(act)[:0x8E5C]
            lp, op = bytes(u.mem_read(pb, PARTSZ)), bytes(u.mem_read(ob, PARTSZ))
            # KYOTI: SIDE-CHAIN's sc_norm turns a COMPRESSOR's MON (Part +0x2f2 + 30t + 13 / + 19; FX1 / FX2
            # type at +t / +8 + t == 0x18) from an older 0 / 1 into 2 when the Part is applied (as gate F)
            def scnorm(i):
                for t_ in range(8):
                    for k_, fx in ((13, t_), (19, 8 + t_)):
                        if i == 0x2F2 + 30 * t_ + k_ and lp[fx] == 0x18 and op[i] in (0, 1) and lp[i] == 2:
                            return True
                return False
            return ([hex(i) for i in range(len(ls)) if ls[i] != os_[i]][:6],
                    [hex(i) for i in range(PARTSZ) if lp[i] != op[i] and not scnorm(i)][:6])
        d0_ = restored()
        print(f"      before: differences from the originals {d0_} (earlier scenarios may have loaded)", flush=True)
        # the NVRAM mirror (the UI bank's live cache) after the landing: equal to RAM wherever it was, and only
        # what differs written there (the user, 2026-11-07: CL8's lean rule for the self-switch too)
        def zmirror():
            if rd(0x80000002, 1) != bank:
                return None
            pi = rd(sl + 0x8E57, 1) & 3
            m_ = bytes(u.mem_read(0x1001614E + act * PATSTRIDE, 0x8E5C))
            mp = bytes(u.mem_read(0x100A4ECE + pi * PARTSZ, PARTSZ))
            return ({i for i, (x, y) in enumerate(zip(m_, slab(act)[:0x8E5C])) if x != y},
                    {i for i, (x, y) in enumerate(zip(mp, bytes(u.mem_read(partbase(bank, act), PARTSZ)))) if x != y})
        zwr = []
        def on_zmc(uc, ad, sz, ud):
            sp_ = uc.reg_read(er.eb.UC_M68K_REG_A7)
            if 0x10000000 <= rd(sp_ + 4, 4) < 0x10200000:
                zwr.append(rd(sp_ + 12, 4))
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        check(state()["open"] == 1, "Clyps open")
        for dj in ([0, 1] if djm is not None else [0]):
            if djm is not None and rd(djm, 4) != dj:
                key(PTN, 1)
                tap(YES)
                key(PTN, 0)
            u.mem_write(sl + 0x8E56, bytes([4 if not dj else 0xFF]))    # CHAIN AFTER 4 steps / the default
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            rt.internal_clock()
            rt.frame = True
            rt.next_frame = rt.sample + er.FRAME_PERIOD
            rt.exact_clock()
            rt.start_transport_live()
            rt.run(ms=300)
            zb = zmirror()
            edit()
            zwr.clear()
            hz = u.hook_add(er.eb.UC_HOOK_CODE, on_zmc, begin=0x40020898, end=0x40020898)
            hits = {"real": 0, "cond": [], "commit_ms": None}
            h1 = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: hits.__setitem__("real", hits["real"] + 1),
                            begin=0x400A45BA, end=0x400A45BA)
            h2 = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: hits["cond"].append(
                rd(uc.reg_read(er.eb.UC_M68K_REG_A7) + 4, 4)), begin=0x400A539C, end=0x400A539C)
            k1_, k2_ = (FUNC, PTN) if C2 else (PTN, BANK)   # ORIG PTN's keys
            k3_ = okey()
            key(k1_, 1, 0)
            key(k2_, 1, 0)
            key(k3_, 1, 0)
            s0 = rd(0x800065B2, 2)
            pend = rd(syms["cl_tog"], 2)
            still = restored() != ([], [])
            key(k3_, 0, 0)
            key(k2_, 0, 0)
            key(k1_, 0, 0)
            n = 0
            while (rd(syms["cl_tog"], 2) or rd(syms["cl_nq"], 1)) and n < 800:
                rt.run(ms=5)
                n += 1
            s1 = rd(0x800065B2, 2)
            rt.run(ms=50)
            tailmsg()
            u.hook_del(h1)
            u.hook_del(h2)
            u.hook_del(hz)
            za = zmirror()
            if zb is not None and za is not None:
                ns_, np_ = za[0] - zb[0], za[1] - zb[1]
                print(f"      DJ {dj}: {sum(zwr):,} B written into the mirror ({zwr[:8]}); new differences slab "
                      f"{sorted(hex(x) for x in ns_)[:6]} Part {sorted(hex(x) for x in np_)[:6]}", flush=True)
                check(not ns_ and not np_ and sum(zwr) <= TRAC_A + 136 + PARTSZ,
                      f"DJ {dj}: the mirror follows, {sum(zwr):,} B written (CL20: the whole slab + Part, ~43 KB)")
            d1_ = restored()
            print(f"      DJ {dj}: request {pend}, edited until the switch {still}; landed after {n * 5} ms (master step "
                  f"{s0} -> {s1}); stock real switch x{hits['real']}, COND_RESET {[hex(x) for x in hits['cond']]}; "
                  f"differences now {d1_}", flush=True)
            check(pend != 0 and still and d1_ == ([], []),
                  f"DJ {dj}: armed together, nothing restored before its landing, then the pattern + Part as loaded")
            # in place (the user, 2026-11-09: DIRECT JUMP or not): no pattern change, no counter reset
            check(hits["real"] == 0 and 0xFFFFFFFF not in hits["cond"] and ("cl_self" not in syms or rd(syms["cl_self"], 1) == 0),
                  f"... in place: no stock switch, no DJ jump, the conditional counters kept (switch x{hits['real']}, "
                  f"COND_RESET {[hex(x) for x in hits['cond']]})")
            key(0x27, 1)
            key(0x27, 0)
            rt.run(ms=300)
        u.mem_write(sl + 0x8E56, bytes([q0]))
        if djm is not None and rd(djm, 4):
            key(PTN, 1)
            tap(YES)
            key(PTN, 0)
        tap(NO)

    if "X" in a.only:
        # --- X: a card reload of a saved pattern marks nothing (the user, 2026-11-04: after a fully saved
        # project, [PTN]+[BANK] + the trig of pattern P put the "x" on slot P in the ACTIVE track's view).
        # Lists, per track, where the record differs from Clyps' original (cl_edited's comparison).
        print("X: SAVE PROJECT, then the card reload of the playing pattern: no record differs from its original")
        def worker(fn, ms, args=()):
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(fn, args=args, budget=600000)
            rt.run(ms=ms)
        TRAC_M_, MIDI_BASE_ = 0x8B0, 0x48D0
        def recoff(t):
            return (t * TRAC_A, TRAC_A) if t < 8 else (MIDI_BASE_ + (t - 8) * TRAC_M_, TRAC_M_)
        def diffs(pat):
            sl_, os_ = slab(pat), oslab(pat)
            out = {}
            for t in range(16):
                o_, n_ = recoff(t)
                d_ = [i for i in range(n_) if sl_[o_ + i] != os_[o_ + i]]
                if d_:
                    out[t + 1] = [(hex(i), sl_[o_ + i], os_[o_ + i]) for i in d_[:6]] + ([f"+{len(d_) - 6}"] if len(d_) > 6 else [])
            rest = [hex(i) for i in range(MIDI_BASE_ + 8 * TRAC_M_, PATSTRIDE) if sl_[i] != os_[i]]
            return out, rest[:12]
        act = rd(0x800065BE, 1)
        tap(0x12)                                  # T3 active
        worker(0x40022850, 8000)                   # SAVE PROJECT: the .strd = RAM, the originals retaken
        print(f"      active T{rd(0x80000000, 1) + 1}, pattern {act + 1}, snapshots 0x{snapok():04x}", flush=True)
        d0_, r0_ = diffs(act)
        print(f"      after SAVE PROJECT: records differing {d0_}; slab tail {r0_}", flush=True)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        check(state()["open"] == 1, "Clyps open")
        ndir = lambda: rd(syms["rq_ndir"], 4) if "rq_ndir" in syms else -1
        nd0 = ndir()
        trace_ = []
        R = er.eb
        def reg(uc, r): return uc.reg_read(r) & 0xFFFFFFFF
        def hk_(name, fn):
            if name in syms:
                return u.hook_add(R.UC_HOOK_CODE, fn, begin=syms[name], end=syms[name])
        hx = [h for h in (
            hk_("rj_st", lambda uc, ad, sz, ud: trace_.append(f"rj_st ver d6=0x{reg(uc, R.UC_M68K_REG_D6):x} P d5={reg(uc, R.UC_M68K_REG_D5)} st d4=0x{reg(uc, R.UC_M68K_REG_D4):x}")),
            hk_("rj_seq", lambda uc, ad, sz, ud: trace_.append(f"rj_seq d0=0x{reg(uc, R.UC_M68K_REG_D0):x}")),
            hk_("rj_dok", lambda uc, ad, sz, ud: trace_.append("rj_dok")),
            u.hook_add(R.UC_HOOK_CODE, lambda uc, ad, sz, ud: trace_.append(
                f"FSEEK(h=0x{rd(reg(uc, R.UC_M68K_REG_A7) + 4, 4):x}, off=0x{rd(reg(uc, R.UC_M68K_REG_A7) + 8, 4):x})"),
                begin=0x4001660C, end=0x4001660C),
        ) if h is not None]
        key(PTN, 1)
        key(BANK, 1)
        key(act, 1)
        rt.run(ms=6000)
        key(act, 0)
        key(BANK, 0)
        key(PTN, 0)
        print(f"      toast line1 {bytes(u.mem_read(syms['rq_line1'], 12))}", flush=True)
        for h_ in hx:
            u.hook_del(h_)
        print(f"      the card path: {trace_}", flush=True)
        d1_, r1_ = diffs(act)
        print(f"      after the card reload: records differing (offset, now, original) {d1_}; slab tail {r1_}", flush=True)
        check(not d1_, f"the card reload of a saved pattern: every record equals its original ({sorted(d1_)})")
        check(nd0 < 0 or ndir() == nd0 + 1, f"... read straight from pattern {act + 1}'s chunk and its Part's "
              f"(the seek path: {nd0} -> {ndir()} direct reloads)")
        tap(NO)

    if "O" in a.only:
        # --- O: ORIG PTN+PART's flash with DIRECT JUMP on, running (the user, 2026-11-04: on hardware
        # the flash is very slow with DJ on, right with it off). Route A runs no UI tick and no UI tail
        # by itself, so this measures what can starve them: how often the landing posts reach the UI
        # tail during the 0.5 s flash, and what each one costs in instructions.
        print("O: [PTN]+[BANK]+[PAGE] with DIRECT JUMP on, running: landings and UI-tail cost during the flash")
        if "DJ_MODE" not in syms:
            check(False, "this image has no DIRECT JUMP (build_kyoti.py --with CLYPS)")
        else:
            djm = syms["DJ_MODE"]
            posttail[0] = True
            act = rd(0x800065BE, 1)
            sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
            q0 = rd(sl + 0x8E56, 1)
            u.mem_write(sl + 0x8E56, b"\xff")
            want = int(os.environ.get("CLYPS_O_DJ", "1"))
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            if rd(djm, 4) != want:
                tap(YES)
            key(PTN, 0)
            check(state()["open"] == 1 and rd(djm, 4) == want, f"Clyps open, DIRECT JUMP {want}")
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            rt.internal_clock()
            rt.frame = True
            rt.next_frame = rt.sample + er.FRAME_PERIOD
            rt.exact_clock()
            rt.start_transport_live()
            rt.run(ms=300)
            cnt = {"post_ui": 0, "flhdr": 0, "flstop": 0, "refresh": 0}
            names = {syms["cl_post_ui"]: "post_ui", syms["cl_flstop"]: "flstop", syms["cl_refresh"]: "refresh"}
            if "cl_flhdr" in syms:                 # (C2-AE: the unreachable header flash removed)
                names[syms["cl_flhdr"]] = "flhdr"
            def on_call(uc, ad, sz, ud):
                cnt[names[ad]] += 1
            hk = [u.hook_add(er.eb.UC_HOOK_CODE, on_call, begin=ad_, end=ad_) for ad_ in names]
            ok1_, ok2_ = (FUNC, PTN) if C2 else (PTN, BANK)
            key(ok1_, 1)
            key(ok2_, 1)
            tap(okey())
            c0 = dict(cnt)
            print(f"      after [PAGE]: {c0}, cl_nq {rd(syms['cl_nq'], 1)}, cl_flk {rd(syms['cl_flk'], 1)}", flush=True)
            # 60 UI ticks (1 s): between ticks the system runs 16 ms; a pending landing post goes through
            # the UI tail (as the SYS loop would), its instructions counted
            trace, posts, costs = [], [], []
            ninstr, inside = [0], [False]
            u_in, u_out = syms["ut_post"], syms["ut_out"]
            def on_any(uc, ad, sz, ud):
                if ad == u_in:
                    inside[0] = True
                elif ad == u_out:
                    inside[0] = False
                if inside[0]:
                    ninstr[0] += 1
            for i in range(60):
                rt.run(ms=16)
                pend = rd(syms["cl_post"], 2)
                if pend:
                    posts.append((i, pend))
                    ninstr[0] = 0
                    ha = u.hook_add(er.eb.UC_HOOK_CODE, on_any)
                    rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
                    u.mem_write(er.SYS_MSG_SCRATCH, bytes([0, 0]))
                    rt.post_message(er.SYS_QUEUE, er.SYS_MSG_SCRATCH)
                    rt.run(ms=20)
                    u.hook_del(ha)
                    costs.append(ninstr[0])
                rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
                main_call_r(0x40056C28, budget=600000)
                trace.append(rd(syms["cl_fph"], 1))
            for h_ in hk:
                u.hook_del(h_)
            flips = sum(1 for i in range(1, len(trace)) if trace[i] != trace[i - 1])
            print(f"      phases: {''.join(map(str, trace))} ({flips} changes); calls {cnt}", flush=True)
            print(f"      landing posts reaching the UI tail (tick, mask): {[(i, hex(m)) for i, m in posts]}", flush=True)
            print(f"      instructions from ut_post to ut_out (the landing's UI pass): {costs}", flush=True)
            key(ok2_, 0)
            key(ok1_, 0)
            key(0x27, 1)
            key(0x27, 0)
            rt.run(ms=300)
            u.mem_write(sl + 0x8E56, bytes([q0]))
            check(len(posts) <= 1, f"one landing for one ORIG PTN+PART ({len(posts)} posts)")
            check(flips == 5, f"the flash: 3 cycles ({flips} changes)")
            posttail[0] = False

    if "U" in a.only:
        # --- U: the [CUE] group (scope §1.9), stopped transport
        print("U: [CUE] group: sidebar tabs, track LEDs, loads into every member, ORIG per member, [NO]")
        CUE, MIDIK = 0x2A, 0x35
        trk_die = [rd(0x400A9670 + 4 * k, 4) for k in range(8)]

        def ledbit(die):
            b_ = bytes(u.mem_read(0x460BA98C, 17))
            return (b_[die // 8] >> (die % 8)) & 1
        tled = lambda: [(ledbit(d), ledbit(d + 1)) for d in trk_die]

        def callm(addr, *args):
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(addr, args=args, budget=600000)

        def tabs():
            # stock's sidebars 0x4003fed8: 0x40052200 runs them on every pass on hardware, route A never
            # does. An inverted tab fills its 8 x 8 edge cell; a plain one holds only its glyph.
            # The group's members but the active track: a one-pixel outline (cl_tabhook, after all three
            # painters; the user, 2026-11-06) -- top / bottom rows x 1..7, the outer column x 0 (mirrored right).
            callm(0x4004BD48)
            callm(0x4003FED8)
            callm(syms["cl_tabhook"])
            px = lcd_view.pixels(bytes(u.mem_read(PLANE, 1024)))
            n, outl = [], []
            for k in range(8):
                xs = range(0, 8) if k < 4 else range(120, 128)
                y0 = 63 - (61 - 15 * (k & 3))
                n.append(sum(px[y][x] for y in range(y0, y0 + 8) for x in xs))
                mx = (lambda x: x) if k < 4 else (lambda x: 127 - x)
                edge = (all(px[y0][mx(x)] for x in range(1, 8)) and all(px[y0 + 14][mx(x)] for x in range(1, 8))
                        and all(px[y][mx(0)] for y in range(y0 + 1, y0 + 14)))
                if edge and n[k] < 32:
                    outl.append(k)
            return [k for k in range(8) if n[k] >= 32], n, outl
        grp = lambda: rd(syms["cl_grp"], 2)
        gmask = lambda: rd(syms["cl_gmask"], 4)
        if rd(0x80000012, 4):              # M leaves the MIDI side showing: U starts on the audio side
            tap(MIDIK)
        a0 = rd(0x80000000, 1)
        # stock's colours for each track when active and when not (the painter run with 0x80000000 set)
        lact, lnone = [], None
        for k in range(8):
            u.mem_write(0x80000000, bytes([k]))
            callm(0x4007E998, 6)
            lact.append(tled()[k])
        u.mem_write(0x80000000, b"\xff")
        callm(0x4007E998, 6)
        lnone = tled()
        u.mem_write(0x80000000, bytes([a0]))
        callm(0x4007E998, 6)
        m = [k for k in (1, 3, 5, 0, 2) if k != a0][:2]
        print(f"      active T{a0 + 1}, members T{m[0] + 1} T{m[1] + 1}; colours active {lact} none {lnone}", flush=True)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        act = rd(0x800065BE, 1)
        t0, n0, o0 = tabs()
        check(state()["open"] == 1 and gmask() == 0 and t0 == [a0] and o0 == [] and tled()[a0] == lact[a0],
              f"open, no group: the tab and the active colours on T{a0 + 1} (tabs {t0}, cells {n0})")
        q = next(q for q in range(16) if q != act and all(rec(q, k) != rec(act, k) for k in m))
        before = [rec(act, k) for k in range(8)]
        key(CUE, 1)
        t1, n1, o1 = tabs()
        check(rd(syms["cl_cuh"], 1) != 0 and gmask() == 0x10000 and t1 == [] and o1 == [] and tled() == lnone,
              f"[CUE] held: no tab, no active colours (tabs {t1}, cells {n1})")
        tap(q)
        check([rec(act, k) for k in range(8)] == before and rd(syms["cl_flk"], 1) == 0,
              f"[CUE] held, no member: trig {q + 1} loads nothing, and no load confirmation flashes (the user, 2026-11-06)")
        for k in m:
            tap(0x10 + k)
        bits = sum(1 << k for k in m)
        t2, n2, o2 = tabs()
        led2 = tled()
        R2 = "cl_gsave" in syms and "cl_gview" not in syms   # C2-R only: building a Multi left the active track
        T2 = "cl_cuact" in syms           # C2-T (the author, 2026-11-28): [CUE] toggles the Multi, [NO] does nothing in it,
                                          # [FUNC] + arrows = every member's arrows to one slot (was [CUE] + arrows)
        W2 = T2 and "ps3_g" not in syms   # C2-W (the author, 2026-11-28): [CUE] + arrows again, the Multi only; [NO]
                                          # closes Clyps with the Multi showing (hidden, remembered)
        if R2:
            check(grp() == bits and rd(0x80000000, 1) == a0 and sorted(o2) == sorted(m),
                  f"[CUE]+TRACK: members {m}: the active track stays T{a0 + 1} (C2-R; now T{rd(0x80000000, 1) + 1}), "
                  f"the members outlined (filled {t2}, outlined {o2}, cells {n2})")
            check(all(led2[k] == (lact[k] if k in m else lnone[k]) for k in range(8)),
                  f"... and the members' active colours, the others plain ({led2})")
            tap(0x10 + m[1])
            check(grp() == 1 << m[0] and rd(0x80000000, 1) == a0, f"[CUE]+TRACK {m[1] + 1} out: the active track stays")
            tap(0x10 + m[1])
            check(grp() == bits and rd(0x80000000, 1) == a0, "[CUE]+TRACK twice: out, then in again (the active track stays)")
            key(CUE, 0)
            check(gmask() == 0x10000 | bits and rd(0x80000000, 1) == a0, f"[CUE] released: the group stays, T{a0 + 1} active")
            q0 = [rec(act, k) for k in range(8)]
            tap(0x10 + a0)
            check(rd(0x80000000, 1) == a0 and [rec(act, k) for k in range(8)] == q0, f"TRACK {a0 + 1} (no member): nothing")
            tap(0x10 + m[1])               # a member's TRACK: the active track from here on (as before)
            t3, _, o3 = tabs()
            check(rd(0x80000000, 1) == m[1] and t3 == [m[1]] and o3 == [m[0]],
                  f"TRACK {m[1] + 1} (a member): the active track (filled {t3}, outlined {o3})")
        else:
            check(grp() == bits and t2 == [m[1]] and o2 == [m[0]],
                  f"[CUE]+TRACK: members {m}: the active (last added) T{m[1] + 1} the filled tab, T{m[0] + 1} an outline "
                  f"(filled {t2}, outlined {o2}, cells {n2})")
            check(rd(0x80000000, 1) == m[1], f"... and the view follows the last added, T{m[1] + 1} ({rd(0x80000000, 1)})")
            check(all(led2[k] == (lact[k] if k in m else lnone[k]) for k in range(8)),
                  f"... and the active colours, the others plain ({led2})")
            tap(0x10 + m[1])
            check(rd(0x80000000, 1) == m[0], f"[CUE]+TRACK {m[1] + 1} out: the view falls back to T{m[0] + 1}")
            tap(0x10 + m[1])
            check(grp() == bits and rd(0x80000000, 1) == m[1], "[CUE]+TRACK twice: out, then in again (the view with it)")
            key(CUE, 0)
            t3, _, o3 = tabs()
            check(gmask() == 0x10000 | bits and t3 == [m[1]] and o3 == [m[0]], f"[CUE] released: the group stays (filled {t3}, outlined {o3})")
        shot("U1_group")
        # executions (the user, 2026-11-06): the active member a trig's slot; every other member its own
        # arrows, else its select box, else its original; a load of what already plays does nothing
        actv = rd(0x80000000, 1)
        other = [k for k in m if k != actv][0]
        check(actv == m[1], f"[CUE] up: the active track is the last member added, T{m[1] + 1} (T{actv + 1})")
        tap(q)
        check(rec(act, actv) == rec(q, actv) and rec(act, other) == before[other] and rec(act, a0) == before[a0],
              f"trig {q + 1}: the active member T{actv + 1} takes slot {q + 1}; T{other + 1} (no arrows, its "
              f"original) stays; T{a0 + 1} untouched")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        check(all(rec(act, k) == oslot(act, k) for k in m), "[PAGE]: every member its own original")
        dst = partbase(bank, act)
        osrc = partbase(bank, act, syms["cl_bss"])
        sl_a0 = pslice(a0, dst)
        key(FUNC, 1)
        tap(q)
        key(FUNC, 0)
        check(rec(act, actv) == rec(q, actv) and pslice(actv, dst) == pslice(actv, partbase(bank, q))
              and rec(act, other) == oslot(act, other) and pslice(other, dst) == pslice(other, osrc)
              and pslice(a0, dst) == sl_a0,
              f"[FUNC]+trig: FULL slot {q + 1} into T{actv + 1}; T{other + 1} its original FULL; T{a0 + 1}'s slice untouched")
        key(FUNC, 1)
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        key(FUNC, 0)
        check(all(rec(act, k) == oslot(act, k) and pslice(k, dst) == pslice(k, osrc) for k in m),
              "[FUNC]+[PAGE]: every member its original sequence and slice")
        # each member its own pre-select arrows; [YES] loads each its own
        q3 = next(x for x in range(16) if x not in (act, q) and rec(x, other) != rec(act, other))
        q4 = next(x for x in range(16) if x not in (act, q3) and rec(x, actv) != rec(act, actv))
        tap(0x10 + other)
        check(rd(0x80000000, 1) == other and grp() == bits and state()["open"] == 1,
              f"TRACK {other + 1} (a member): the active track, the group stays")
        tap(DOWN)                          # CL42: always one arrow -- arrows a landing hid stay hidden (and aim no
        while state()["cur"] != q3:        # [YES]) until an arrow moves them, even when already on the slot
            tap(DOWN)
        tap(0x10 + actv)
        tap(DOWN)
        while state()["cur"] != q4:
            tap(DOWN)
        pre = list(bytes(u.mem_read(syms["cl_pre"], 32)))
        check(pre[2 * other] & 0x80 and pre[2 * other + 1] == q3 and rd(0x80000000, 1) == actv,
              f"each member its own arrows: T{other + 1} on {q3 + 1} (record {pre[2 * other:2 * other + 2]}), "
              f"T{actv + 1} on {q4 + 1} (the screen)")
        tap(0x10 + a0)
        check(rd(0x80000000, 1) == actv and state()["cur"] == q4,
              f"TRACK {a0 + 1} (no member): nothing -- the active track and the view stay")
        st_y = (state()["cur"], pmv(), rd(syms["cl_ysup"], 1) if "cl_ysup" in syms else -1, list(bytes(u.mem_read(syms["cl_pre"], 32))))
        tap(YES)
        check(rec(act, other) == rec(q3, other) and rec(act, actv) == rec(q4, actv),
              f"[YES]: T{other + 1} slot {q3 + 1}, T{actv + 1} slot {q4 + 1} -- each its own arrows "
              f"({rec(act, other) == rec(q3, other)}, {rec(act, actv) == rec(q4, actv)}; before: cur / pmoved / ysup / "
              f"records {st_y})")
        key(CUE, 1)                        # every member its original: [CUE] + the trig of your pattern (CL29:
        tap(rd(0x800065BE, 1))             # [PAGE] restored every member; it does nothing now)
        key(CUE, 0)
        ak_ = FUNC if T2 and not W2 else CUE   # held: the arrows move every member's to the same slot
        key(ak_, 1)
        tap(DOWN)
        cq = state()["cur"]
        key(ak_, 0)
        pre = list(bytes(u.mem_read(syms["cl_pre"], 32)))
        check(all(pre[2 * k] & 0x80 and pre[2 * k + 1] == cq for k in m),
              f"{'[FUNC]' if T2 and not W2 else '[CUE]'} held + DOWN: every member's arrows on slot {cq + 1} ({[pre[2 * k:2 * k + 2] for k in m]}; "
              f"the user, 2026-11-06)")
        key(CUE, 1)                        # CL34 (the user, 2026-11-13): [CUE] held, an arrow, [YES] -- the group loads
        tap(DOWN)
        cy = state()["cur"]
        tap(YES)
        key(CUE, 0)
        check(all(rec(act, k) == rec(cy, k) for k in m),
              f"[CUE] held + DOWN + [YES]: every member slot {cy + 1} (was: [CUE]+[YES] did nothing)")
        key(CUE, 1)                        # every member its original: [CUE] + the trig of your pattern (CL29:
        tap(rd(0x800065BE, 1))             # [PAGE] restored every member; it does nothing now)
        key(CUE, 0)
        q5 = next(x for x in range(16) if x != act and all(rec(x, k) != rec(act, k) for k in m))
        key(CUE, 1)                        # [CUE] held: a trig loads that slot into every member
        tap(q5)
        key(CUE, 0)
        check(all(rec(act, k) == rec(q5, k) for k in m) and rec(act, a0) == before[a0],
              f"[CUE] held + trig {q5 + 1}: every member slot {q5 + 1}; T{a0 + 1} untouched (the user, 2026-11-06)")
        key(CUE, 1)                        # every member its original: [CUE] + the trig of your pattern (CL29:
        tap(rd(0x800065BE, 1))             # [PAGE] restored every member; it does nothing now)
        key(CUE, 0)
        key(CUE, 1)
        tap(MIDIK)
        tap(0x10)
        check(rd(0x80000012, 4) != 0 and (R2 or rd(0x80000000, 1) == 0) and grp() & 0x100,
              "... MIDI track 1 joins, on the MIDI side" + ("" if R2 else ", the view on it"))
        tap(MIDIK)
        key(CUE, 0)
        check(grp() == bits | 0x100 and rd(0x80000012, 4) == 0 and (bits >> rd(0x80000000, 1)) & 1,
              f"[CUE]+[MIDI]+TRACK 1: MIDI track 1 joins; back on the audio side a member is active "
              f"(T{rd(0x80000000, 1) + 1})")
        if R2:                             # C2-R: [CUE]+[MIDI]+TRACK 1 made MIDI 1 active (a TRACK key on its own is a
            tap(0x10 + actv)               # track pick); a member on the audio side again for the rest
        aview = rd(0x80000000, 1)
        mrec = lambda pat: bytes(u.mem_read(BLOB + bank * BANKSTRIDE + pat * PATSTRIDE + 0x48D0, 0x8B0))
        morig = oslab(act)[0x48D0:0x48D0 + 0x8B0]
        q2 = next((x for x in range(16) if x != act and rec(x, aview) != rec(act, aview)), q)
        tap(q2)
        check(rec(act, aview) == rec(q2, aview) and mrec(act) == morig,
              f"trig {q2 + 1}: the active T{aview + 1} takes it; MIDI 1 (no arrows, its original) stays")
        tap(rd(0x800065BE, 1))  # CL29: ORIG = the trig of the pattern you are on ([PAGE] does nothing)
        if R2:                             # C2-R: membership changes leave the active track; [NO] hides the Multi and
            av_ = rd(0x80000000, 1)        # [CUE] brings it back, across closing Clyps too
            key(CUE, 1)
            tap(0x10 + m[1])
            tap(0x10 + m[0])
            tap(0x10 + m[0])
            key(CUE, 0)
            g_ = 0x100 | (1 << m[0])
            check(rd(0x80000000, 1) == av_ and grp() == g_, f"[CUE]+TRACK {m[1] + 1} / {m[0] + 1} out, {m[0] + 1} in: the "
                  f"active track stays T{av_ + 1} (members {grp():#06x})")
            tap(NO)
            check(state()["open"] == 1 and grp() == 0 and gmask() == 0 and rd(syms["cl_gsave"], 2) == g_,
                  f"[NO]: the Multi hidden, Clyps stays, its members remembered ({rd(syms['cl_gsave'], 2):#06x})")
            tap(CUE)
            check(grp() == g_ and gmask() == 0x10000 | g_, f"[CUE]: the Multi back with its members ({grp():#06x})")
            tap(NO)
            tap(NO)
            closed_ok("[NO] twice (the Multi hidden, Clyps closed)")
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
            check(state()["open"] == 1 and grp() == 0, "Clyps opened again: no Multi showing")
            tap(CUE)
            check(grp() == g_, f"... [CUE]: the remembered Multi back ({grp():#06x})")
            tap(NO)
            tap(NO)
            closed_ok("[NO] twice")
            check(gmask() == 0, "closed: no group")
        else:
            key(CUE, 1)
            tap(0x10 + m[1])
            check(rd(0x80000012, 4) == 0 and rd(0x80000000, 1) == m[0],
                  f"[CUE]+TRACK {m[1] + 1} out: the newest audio member T{m[0] + 1}, not MIDI 1 (was T{aview + 1})")
            tap(0x10 + m[0])
            check(rd(0x80000012, 4) == 0 and rd(0x80000000, 1) == a0 and grp() == 0x100,
                  f"... T{m[0] + 1} out too: no audio member, back to T{a0 + 1} (before the group)")
            tap(0x10 + m[0])
            key(CUE, 0)
            check(rd(0x80000000, 1) == m[0] and grp() == 0x100 | (1 << m[0]), f"... T{m[0] + 1} in again: the view on it")
            if W2:                         # C2-W: a [CUE] tap hides / brings it back; [NO] closes Clyps, the Multi hidden
                g_ = grp()
                key(FUNC, 1)
                tap(NO)
                key(FUNC, 0)
                check(state()["open"] == 1 and grp() == g_, "[FUNC]+[NO] with the Multi showing: Clyps' undo, the Multi stays")
                tap(CUE)
                check(state()["open"] == 1 and grp() == 0 and rd(syms["cl_gsave"], 2) == g_,
                      f"a [CUE] tap: the Multi hidden, its members remembered ({rd(syms['cl_gsave'], 2):#06x})")
                pre0 = list(bytes(u.mem_read(syms["cl_pre"], 32)))
                av = rd(0x80000000, 1)
                key(FUNC, 1)                   # [FUNC] + arrows: no Multi function any more (C2-T's gone)
                tap(DOWN)
                key(FUNC, 0)
                pre = list(bytes(u.mem_read(syms["cl_pre"], 32)))
                check(all(pre[2 * k:2 * k + 2] == pre0[2 * k:2 * k + 2] for k in range(16) if g_ >> k & 1 and k != av),
                      "the Multi hidden, [FUNC] + DOWN: the other members' arrows untouched")
                tap(CUE)
                check(grp() == g_ and gmask() == 0x10000 | g_, f"[CUE] again: the Multi back ({grp():#06x})")
                key(CUE, 1)
                tap(NO)
                key(CUE, 0)
                check(state()["open"] == 1, "[CUE] held + [NO]: nothing, Clyps stays")
                check(grp() == g_, f"... and the Multi stays ({grp():#06x})")
                tap(NO)
                closed_ok("[NO] with the Multi showing: Clyps closes")
                check(gmask() == 0 and rd(syms["cl_gsave"], 2) == g_, "closed: no group, its members remembered")
                key(PTN, 1)
                key(BANK, 1)
                key(BANK, 0)
                key(PTN, 0)
                check(state()["open"] == 1 and grp() == 0, f"Clyps opened again: no Multi up ({grp():#06x})")
                tap(CUE)
                check(grp() == g_, f"... [CUE]: the remembered Multi ({grp():#06x})")
                tap(NO)
                closed_ok("[NO]")
            elif T2:                       # C2-T: [NO] does nothing in the Multi; a [CUE] tap hides / brings it back
                g_ = grp()
                tap(NO)
                check(state()["open"] == 1 and grp() == g_, f"[NO] with the Multi showing: nothing ({grp():#06x})")
                key(FUNC, 1)
                tap(NO)
                key(FUNC, 0)
                check(state()["open"] == 1 and grp() == g_, "[FUNC]+[NO] with the Multi showing: Clyps' undo, the Multi stays")
                tap(CUE)
                t3, _, o3 = tabs()
                check(state()["open"] == 1 and grp() == 0 and gmask() == 0 and rd(syms["cl_gsave"], 2) == g_
                      and t3 == [rd(0x80000000, 1)] and o3 == [],
                      f"a [CUE] tap: the Multi hidden, its members remembered ({rd(syms['cl_gsave'], 2):#06x})")
                tap(CUE)
                check(grp() == g_ and gmask() == 0x10000 | g_, f"[CUE] again: the Multi back ({grp():#06x})")
                tap(CUE)
                q7 = next(x for x in range(16) if x != act)
                key(FUNC, 1)                   # [FUNC] + arrows with the Multi hidden: the remembered members' arrows
                tap(DOWN)
                cq7 = state()["cur"]
                key(FUNC, 0)
                pre = list(bytes(u.mem_read(syms["cl_pre"], 32)))
                check(all(pre[2 * k] & 0x80 and pre[2 * k + 1] == cq7 for k in range(16) if g_ >> k & 1),
                      f"the Multi hidden, [FUNC] + DOWN: the remembered members' arrows on slot {cq7 + 1}")
                tap(NO)
                closed_ok("[NO] (the Multi hidden): Clyps closes")
                key(PTN, 1)
                key(BANK, 1)
                key(BANK, 0)
                key(PTN, 0)
                tap(CUE)
                check(state()["open"] == 1 and grp() == g_, f"Clyps opened again, [CUE]: the remembered Multi ({grp():#06x})")
                tap(CUE)
                tap(NO)
                closed_ok("a [CUE] tap, [NO]")
                check(gmask() == 0, "closed: no group")
            else:
                tap(NO)
                t3, _, o3 = tabs()
                check(state()["open"] == 1 and grp() == 0 and gmask() == 0 and t3 == [m[0]] and o3 == []
                      and tled()[m[0]] == lact[m[0]] and rd(0x80000000, 1) == m[0],
                      "[NO]: the group is gone, Clyps stays, the view and the tab stay on the active track")
                tap(NO)
                closed_ok("[NO] again")
                check(gmask() == 0, "closed: no group")

    if "K" in a.only:
        # --- K: stock [PTN] / [BANK] inside Clyps (scope §1.0 step 2). Changes the playing pattern:
        # it runs last and puts the pattern back.
        posttail[0] = True
        print("K: [BANK] in Clyps: box while held, SELECT BANK on a tap's release, bank pick stays, "
              "bank + pattern stays (CL22); [PTN] tap / [PTN] + trig stays")
        BANK_LAYER, WIN_ONCLOSE = 0x400CFF14, 0x460D1E60
        tap(0x10)
        act = rd(0x800065BE, 1)
        pbank = rd(0x800065BD, 1)

        def enter():
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
            return state()
        s0 = enter()
        bkbox = lambda: rd(syms["cl_hdrst"], 1) & 1
        check(s0["open"] == 1 and bkbox() == 0, "Clyps open; [BANK] released: no BANK box")
        key(BANK, 1)
        s = state()
        shot("K1_bank_held")
        check(s["showwin"] == 0 and BANK_LAYER in s["layers"], "[BANK] pressed in Clyps: no SELECT BANK yet, "
              "its trig overlay is up")
        check(bkbox() != 0, "[BANK] held: the header boxes BANK A")
        key(BANK, 0)
        s = state()
        shot("K2_bank_tap")
        check(s["open"] == 1 and s["showwin"] != 0 and rd(WIN_ONCLOSE, 4) == 0x4007B408,
              "a [BANK] tap's release: SELECT BANK, over Clyps")
        check(bkbox() == 0, "[BANK] released: the box goes")
        tap(NO)
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0 and s["layers"] == s0["layers"] and s["leds"] == s0["leds"],
              "[NO] on SELECT BANK: it closes, Clyps stays, our layers on top again")
        key(BANK, 1)
        tap(RIGHT)
        key(BANK, 0)
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0 and s["layers"] == s0["layers"] and s["bank"] == (s0["bank"] + 1) % 16,
              "[BANK] + RIGHT: pages, no SELECT BANK on release, overlay gone")
        # [BANK] held + trig 2 (bank B) -> pending, Clyps stays; trig 3 -> bank B pattern 3, Clyps closes
        nb = (pbank + 1) % 16
        key(BANK, 1)
        tap(nb)
        s = state()
        shot("K3_bank_picked")
        check(s["open"] == 1 and s["banksel"] == 1 and rd(0x800065BD, 1) == pbank,
              f"[BANK] + trig {nb + 1}: bank pending (stock), Clyps stays, the bank has not changed")
        tap(2)
        rt.run(ms=300)
        check(state()["open"] == 1, "... then trig 3: a bank + pattern selection, Clyps stays (the user, 2026-11-07)")
        key(BANK, 0)
        rt.run(ms=300)
        tailmsg()
        s = state()
        check((rd(0x800065BD, 1), rd(0x800065BE, 1)) == (nb, 2) and s["open"] == 1 and s["showwin"] == 0
              and s["bank"] == nb and s["layers"] == s0["layers"],
              f"now on bank {nb}, pattern 3, Clyps on top showing bank {nb} (read {rd(0x800065BD, 1)}, "
              f"{rd(0x800065BE, 1)}; view bank {s['bank']})")
        tap(NO)
        closed_ok("[NO]")
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.seq_select_live(pbank, act)
        rt.run(ms=300)
        # a [BANK] tap (latched SELECT BANK), trig = bank, trig = pattern: closes
        s0 = enter()
        tap(BANK)
        tap(pbank)
        check(state()["open"] == 1 and state()["showwin"] != 0, "latched SELECT BANK, trig picks the bank: Clyps stays")
        tap((act + 1) % 16)
        rt.run(ms=300)
        tailmsg()
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0 and s["layers"] == s0["layers"],
              "... and a trig picks the pattern: SELECT BANK goes, Clyps stays on top")
        check(rd(0x800065BE, 1) == (act + 1) % 16, f"now on pattern {(act + 1) % 16 + 1}")
        tap(NO)
        closed_ok("[NO]")
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.seq_select_live(pbank, act)
        rt.run(ms=300)
        # [PTN] tap: SELECT PATTERN over Clyps; [NO] closes it; [PTN] + trig: a pattern change, closes
        s0 = enter()
        tap(PTN)
        s = state()
        shot("K4_ptn_tap")
        check(s["open"] == 1 and s["showwin"] != 0, "a [PTN] tap in Clyps: SELECT PATTERN, Clyps stays")
        tap(NO)
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0 and s["layers"] == s0["layers"],
              "[NO] on SELECT PATTERN: it closes, Clyps stays")
        key(PTN, 1)
        tap((act + 2) % 16)
        rt.run(ms=300)
        check(state()["open"] == 1, "[PTN] + trig: a pattern selection, Clyps stays")
        key(PTN, 0)
        tailmsg()
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0 and s["layers"] == s0["layers"],
              "[PTN] released: no SELECT PATTERN, Clyps on top")
        check(rd(0x800065BE, 1) == (act + 2) % 16, f"now on pattern {(act + 2) % 16 + 1}")
        tap(NO)
        closed_ok("[NO]")
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.seq_select_live(pbank, act)
        rt.run(ms=300)
        # the chord again inside Clyps: nothing
        s0 = enter()
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        s = state()
        check(s["open"] == 1 and s["showwin"] == 0 and s["layers"] == s0["layers"],
              "the chord pressed again in Clyps: nothing, no SELECT window")
        # the chord inside Clyps, either order: never the bank view; the pattern view (the user)
        PTNL = 0x400BF0F2
        act = rd(0x800065BE, 1)
        def pview_ok():
            return led(act) == (1, 0) and rd(syms["cl_hdrst"], 1) == 2
        key(BANK, 1)
        key(PTN, 1)
        s = state()
        check(BANK_LAYER not in s["layers"] and pview_ok(),
              "[BANK] then [PTN] in Clyps: the bank overlay off, the pattern view (your pattern red)")
        key(PTN, 0)
        key(BANK, 0)
        check(state()["layers"] == s0["layers"] and state()["showwin"] == 0, "... released: layers back, no window")
        key(PTN, 1)
        key(BANK, 1)
        s = state()
        check(PTNL not in s["layers"] and BANK_LAYER not in s["layers"] and pview_ok(),
              "[PTN] then [BANK] in Clyps: stock's pattern overlay off, the same pattern view")
        key(BANK, 0)
        check(PTNL in state()["layers"], "... [BANK] let go first: [PTN]'s overlay back")
        key(PTN, 0)
        check(state()["layers"] == s0["layers"] and state()["showwin"] == 0, "... [PTN] let go: layers back, no window")
        tap(NO)
        closed_ok("[NO]")

    if "2" in a.only and C2:
        # --- 2: CLYPS 2 (the author, 2026-11-25): [FUNC]+[PTN] + trig N = jump to pattern N as originally loaded, in one
        # gesture (stopped: the change is at once). Both key orders; the pattern you are on = ORIG PTN in place; another
        # bank (the view paged); the slab byte for byte (but the bytes the bank file never holds) and its Part = the originals
        print("2: [FUNC]+[PTN] + trig: jump to a pattern's original (both orders, own pattern, another bank)")
        ACT_, PB_ = 0x800065BE, 0x800065BD
        tap(0x10)
        act = rd(ACT_, 1)
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        q = next(n for n in range(16) if n != act and hasdata(oslab(n)))

        def spoil(b_, n_):
            # an edit of pattern n_ (its T1 trig mask) and of its Part (one byte) for the jump to undo
            ad = BLOB + b_ * BANKSTRIDE + n_ * PATSTRIDE
            u.mem_write(ad, bytes([rd(ad, 1) ^ 0x81]))
            pb = partbase(b_, n_)
            u.mem_write(pb + 0x2A, bytes([rd(pb + 0x2A, 1) ^ 0x10]))
            return pb

        def jumped(b_, n_, what, pb):
            rt.run(ms=400)
            tailmsg()
            s_ = state()
            opart = bytes(u.mem_read(partbase(b_, n_, syms["cl_bss"]), PARTSZ))
            check(rd(PB_, 1) == b_ and rd(ACT_, 1) == n_ and seq_eq(slab(n_, b_), oslab(n_, b_))
                  and bytes(u.mem_read(partbase(b_, n_), PARTSZ)) == opart and s_["open"] == 1 and s_["showwin"] == 0
                  and s_["layers"][-1] == syms["cl_layer"] and 0x400BF0F2 not in s_["layers"],
                  f"{what}: on {chr(65 + b_)}{n_ + 1:02d} (now {chr(65 + rd(PB_, 1))}{rd(ACT_, 1) + 1:02d}), its slab and "
                  f"Part as loaded, Clyps open, no SELECT window, no stock [PTN] layer left")

        def back(b_, n_):
            # a stock pick back ([PTN] + trig; the view paged there first when another bank)
            while state()["bank"] != b_:
                key(BANK, 1)
                tap(DOWN)
                key(BANK, 0)
            key(PTN, 1)
            tap(n_)
            key(PTN, 0)
            rt.run(ms=300)

        pb = spoil(bank, q)
        key(FUNC, 1)
        key(PTN, 1)
        tailmsg()
        check(rd(syms["cl_hdrst"], 1) == 8, "[FUNC] then [PTN] held: ORIG PTN's header state")
        tap(q)
        check(rd(syms["cl_fcode"], 2) == (bank << 8) | q, f"trig {q + 1}: its slot flashes")
        key(PTN, 0)
        key(FUNC, 0)
        jumped(bank, q, f"[FUNC] then [PTN] + trig {q + 1}", pb)
        back(bank, act)
        pb = spoil(bank, q)
        key(PTN, 1)                        # the other order: stock's [PTN] layer goes up first
        key(FUNC, 1)
        tailmsg()
        check(rd(syms["cl_hdrst"], 1) == 8 and 0x400BF0F2 not in chain(LAYERS),
              "[PTN] then [FUNC] held: ORIG PTN's header state, stock's [PTN] layer down")
        tap(q)
        key(FUNC, 0)
        key(PTN, 0)
        jumped(bank, q, f"[PTN] then [FUNC] + trig {q + 1}", pb)
        u.mem_write(BLOB + bank * BANKSTRIDE + q * PATSTRIDE, bytes([rd(BLOB + bank * BANKSTRIDE + q * PATSTRIDE, 1) ^ 0x81]))
        key(FUNC, 1)
        key(PTN, 1)
        tap(q)                             # the pattern you are on: ORIG PTN, in place
        key(PTN, 0)
        key(FUNC, 0)
        rt.run(ms=300)
        check(rd(ACT_, 1) == q and slab(q) == oslab(q), f"[FUNC]+[PTN] + the trig of the pattern you are on: ORIG PTN in place")
        back(bank, act)
        okb = [b for b in range(16) if b != bank and (snapok() >> b) & 1 and rd(BLOB + b * BANKSTRIDE + 0x9B336, 4) == 0]
        b2 = next((b for b in okb if any(hasdata(oslab(n, b)) for n in range(16))), okb[0])
        q2 = next((n for n in range(16) if hasdata(oslab(n, b2))), 0)    # (OT DEMO: only bank A has data)
        pb = spoil(b2, q2)
        while state()["bank"] != b2:
            key(BANK, 1)
            tap(DOWN)
            key(BANK, 0)
        key(FUNC, 1)
        key(PTN, 1)
        tap(q2)
        key(PTN, 0)
        key(FUNC, 0)
        jumped(b2, q2, f"another bank, paged: [FUNC]+[PTN] + trig {q2 + 1}", pb)
        back(bank, act)
        check(rd(PB_, 1) == bank and rd(ACT_, 1) == act, "back where it began")
        tap(NO)
        closed_ok("[NO]")

    if "3" in a.only and C2:              # (C2-3..C2-7 marked by cl_rqg, deleted in C2-8)
        # --- 3: CLYPS 2 (the author, 2026-11-25): every track-specific action on every Multi member; several TRACK keys
        # under one [PTN] / [BANK] hold; a card reload of a track the view does not show flashes nothing; the toasts name
        # the track ("T3 SEQ" / "RELOADED FROM PROJ", "T1 TEMP SAVED"), several: "TRK SEQS" / "TRKS FULL" / "TEMP TRKS ..."
        print("3: Multi temp save / reload / card reloads; several TRACKs per [PTN] hold; no flash off the viewed track")
        CUE = 0x2A
        tap(0x10)
        act = rd(0x800065BE, 1)
        cstr = lambda sym, n=24: bytes(u.mem_read(syms[sym], n)).split(b"\0")[0].decode(errors="replace")
        RA = {0x899}

        def rec_eq(x, y, t):
            return all(x[i] == y[i] for i in range(TRAC_A) if not (t < 8 and i in RA))

        def edit(t):
            ad = BLOB + bank * BANKSTRIDE + act * PATSTRIDE + t * TRAC_A
            u.mem_write(ad, bytes([rd(ad, 1) ^ 0x81]))

        def card_wait():
            for _ in range(60):
                rt.run(ms=100)
                if not rd(syms["rq_busy"], 1) and not rd(syms["rq_kind"], 1):
                    break
            rt.run(ms=600)
            tailmsg()
        key(PTN, 1)
        key(BANK, 1)
        key(BANK, 0)
        key(PTN, 0)
        key(CUE, 1)                        # a Multi of T1 + T2
        tap(0x10)
        tap(0x11)
        key(CUE, 0)
        check(rd(syms["cl_grp"], 2) == 0x3, f"a Multi of T1 T2 (members {rd(syms['cl_grp'], 2):#06x})")
        sv0 = svalid()
        key(0x10, 1)                       # T1 held + [YES]: both members' temp saves
        tap(YES)
        key(0x10, 0)
        check(svalid()[0] and svalid()[1] and saved(0) == rec(act, 0) and saved(1) == rec(act, 1),
              f"T1 (a member) held + [YES]: T1 and T2 temp-saved (valid {svalid()[:3]}, before {sv0[:3]})")
        edit(0)
        edit(1)
        key(0x11, 1)                       # T2 held + [NO]: both reloaded (stopped: at once)
        tap(NO)
        key(0x11, 0)
        rt.run(ms=300)
        check(rec(act, 0) == saved(0) and rec(act, 1) == saved(1), "T2 (a member) held + [NO]: T1 and T2 back to their temp saves")
        edit(0)
        edit(1)
        key(PTN, 1)                        # [PTN] + T1 (a member): both from the card
        tap(0x10)
        key(PTN, 0)
        card_wait()
        check(rec_eq(rec(act, 0), oslot(act, 0), 0) and rec_eq(rec(act, 1), oslot(act, 1), 1) and cstr("rq_line1") == "TRK SEQS",
              f"[PTN] + T1 (a member): T1 and T2 from the card; toast line 1 {cstr('rq_line1')!r} (want 'TRK SEQS')")
        if C2 and "cl_s_saved" not in syms:   # C2-I (the author, 2026-11-26): a non-member's card reload does
            edit(2)                        # nothing, as its temp save / reload
            r3_, g3_ = rec(act, 2), rd(syms["rq_gen"], 1)
            for k_ in (PTN, BANK):
                key(k_, 1)
                tap(0x12)
                key(k_, 0)
                card_wait()
            check(rec(act, 2) == r3_ and rd(syms["rq_gen"], 1) == g3_ and rd(syms["cl_grp"], 2) == 0x3,
                  f"[PTN] / [BANK] + T3 (not a member): nothing -- T3 as edited, no card job (gen {g3_} -> "
                  f"{rd(syms['rq_gen'], 1)}), the Multi stays")
        tap(CUE if "cl_cuact" in syms else NO)   # the Multi goes; Clyps stays (C2-T: a [CUE] tap; [NO] does nothing)
        check(rd(syms["cl_grp"], 2) == 0 and state()["open"] == 1,
              ("a [CUE] tap" if "cl_cuact" in syms else "[NO]") + ": the Multi dismissed, Clyps open")
        tap(0x10)                          # the view on T1
        edit(2)
        edit(3)
        key(PTN, 1)                        # [PTN] + T3, then + T4: both reloaded, each press its own toast (the author,
                                           # 2026-11-26: "T4 SEQ", not a plural); neither is the view's: no flash
        key(0x12, 1)
        fl1 = rd(syms["cl_flk"], 1)
        l1 = cstr("rq_line1")
        key(0x12, 0)
        tap(0x13)
        fl2 = rd(syms["cl_flk"], 1)
        key(PTN, 0)
        card_wait()
        check(l1 == "T3 SEQ" and fl1 == 0, f"[PTN] + T3 (the view on T1): toast line 1 {l1!r} (want 'T3 SEQ'), no flash ({fl1})")
        check(rec_eq(rec(act, 2), oslot(act, 2), 2) and rec_eq(rec(act, 3), oslot(act, 3), 3) and cstr("rq_line1") == "T4 SEQ"
              and fl2 == 0, f"... + T4 in the same hold: T3 and T4 from the card, line 1 {cstr('rq_line1')!r} (want 'T4 SEQ'), "
              f"no flash ({fl2})")
        edit(0)
        key(BANK, 1)                       # [BANK] + T1, the view's track: its flash, "T1 FULL"
        key(0x10, 1)
        fl3 = rd(syms["cl_flk"], 1)
        key(0x10, 0)
        key(BANK, 0)
        card_wait()
        check(fl3 > 0 and cstr("rq_line1") == "T1 FULL" and rec_eq(rec(act, 0), oslot(act, 0), 0),
              f"[BANK] + T1 (the view's track): flashes ({fl3}), line 1 {cstr('rq_line1')!r} (want 'T1 FULL'), from the card")
        key(0x12, 1)                       # one track's temp toast names it
        tap(YES)
        t1s = cstr("cl_tbuf")
        key(0x12, 0)
        key(0x12, 1)
        tap(NO)
        t1r = cstr("cl_tbuf")
        key(0x12, 0)
        check(t1s == "T3 TEMP SAVED" and t1r == "T3 TEMP RELOADED", f"T3 + [YES] / [NO]: toasts {t1s!r} / {t1r!r}")
        tap(NO)
        closed_ok("[NO]")

    if "4" in a.only and "cl_undo" in syms:
        # --- 4: CLYPS 2 (the author, 2026-11-25): [FUNC]+[NO] undoes the last load made since Clyps opened (stopped: at once)
        print("4: [FUNC]+[NO] = undo the last load (slot SEQ, FULL; a pattern switch resets it; one level; per opening)")
        ACT_, PB_ = 0x800065BE, 0x800065BD
        tap(0x10)
        act = rd(ACT_, 1)

        def undo():
            key(FUNC, 1)
            tap(NO)
            key(FUNC, 0)
            rt.run(ms=300)
            tailmsg()

        def opened():
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
        opened()
        s0, p0 = slab(act), bytes(u.mem_read(partbase(bank, act), PARTSZ))
        undo()
        check(slab(act) == s0 and state()["open"] == 1, "nothing loaded since the open: [FUNC]+[NO] does nothing, Clyps stays")
        q = next(n for n in range(16) if n != act and rec(n, 0) != rec(act, 0))
        src0 = bytes(u.mem_read(syms["cl_src"], 64))
        tap(q)
        tailmsg()                          # (the undo is committed at the UI tail)
        check(rec(act, 0) == rec(q, 0) and rd(syms["cl_uok"], 1) == 1, f"trig {q + 1}: T1 loaded, an undo there")
        tap(q)                             # the same slot again: nothing changes -- not an undo of its own
        tailmsg()
        undo()
        check(slab(act) == s0 and bytes(u.mem_read(syms["cl_src"], 64)) == src0
              and rd(syms["cl_uok"], 1) == (1 if "cl_uredo" in syms else 0),
              "[FUNC]+[NO] (after a load that changed nothing): the state before the real load, the slab byte for byte, "
              "the provenance too")
        tap(q)
        tailmsg()
        s_l = slab(act)
        undo()
        if "cl_uredo" in syms:             # CLYPS 2 C2-F: [FUNC]+[NO] toggles -- undo, redo, undo
            check(slab(act) == s0, "[FUNC]+[NO]: undone")
            undo()
            check(slab(act) == s_l, "[FUNC]+[NO] again: redone (the load back, byte for byte)")
            undo()
            check(slab(act) == s0, "... and again: undone")
        else:
            undo()
            check(slab(act) == s0, "one level: a second [FUNC]+[NO] does nothing more")
        qf = next((n for n in range(16) if n != act and pslice(0, partbase(bank, n)) != pslice(0, partbase(bank, act))), None)
        if qf is not None:
            key(FUNC, 1)
            tap(qf)
            key(FUNC, 0)
            rt.run(ms=300)
            tailmsg()
            changed = bytes(u.mem_read(partbase(bank, act), PARTSZ)) != p0
            undo()
            check(changed and slab(act) == s0 and bytes(u.mem_read(partbase(bank, act), PARTSZ)) == p0,
                  f"[FUNC] + trig {qf + 1} (FULL, its sound changed {changed}): undone, the slab and the whole Part as before")
        qd = next(n for n in range(16) if n != act and hasdata(oslab(n)))
        tap(q)                             # a load (an undo point), then a pattern switch
        tailmsg()
        sq0 = slab(qd)
        key(FUNC, 1)
        key(PTN, 1)
        tap(qd)                            # (a jump to qd's original)
        key(PTN, 0)
        key(FUNC, 0)
        rt.run(ms=400)
        tailmsg()
        on_ = rd(ACT_, 1) == qd
        if "cl_uswl" in syms:              # CLYPS 2 C2-AB: pattern loads of every kind are undo points
            undo()
            rt.run(ms=400)
            tailmsg()
            check(on_ and rd(ACT_, 1) == act and slab(qd) == sq0,
                  f"a load, then a jump to {qd + 1} (landed {on_}): [FUNC]+[NO] undoes the jump, back on {act + 1}, "
                  f"{qd + 1} as before")
            key(PTN, 1)                    # a stock pick of another pattern: an undo point too
            tap(qd)
            key(PTN, 0)
            rt.run(ms=400)
            tailmsg()
            on2 = rd(ACT_, 1) == qd
            undo()
            rt.run(ms=400)
            tailmsg()
            check(on2 and rd(ACT_, 1) == act, f"a stock pick of {qd + 1} (landed {on2}), [FUNC]+[NO]: back on {act + 1}")
        else:
            sq = slab(qd)
            undo()
            check(on_ and rd(ACT_, 1) == qd and slab(qd) == sq and rd(syms["cl_uok"], 1) == 0,
                  f"a load, then a jump to {qd + 1} (landed {on_}): [FUNC]+[NO] does nothing (NOTHING TO UNDO), still on {qd + 1}")
            key(PTN, 1)                    # back with a stock pick: no undo either
            tap(act)
            key(PTN, 0)
            rt.run(ms=300)
            tailmsg()
            s2 = slab(act)
            undo()
            check(rd(ACT_, 1) == act and slab(act) == s2, f"a stock pick back to {act + 1}: still nothing to undo")
        tap(act)                           # T1 back to its original (in place: an undo point again)
        tailmsg()
        tap(q)
        tailmsg()
        tap(NO)                            # close, open again: nothing to undo
        opened()
        s1 = slab(act)
        undo()
        check(slab(act) == s1, "closed and opened again: nothing to undo")
        tap(act)                           # T1 back to its original
        tailmsg()
        # the author (2026-11-27): a temp reload and a card track reload are loads -- [FUNC]+[NO] undoes / redoes them
        tad_ = BLOB + bank * BANKSTRIDE + act * PATSTRIDE   # T1's first trig-mask byte
        key(0x10, 1)
        tap(YES)                           # T1 temp-saved as it is now
        key(0x10, 0)
        tailmsg()
        if "cl_s_msave" in syms:           # C2-AE: the header reads "T1 SAVE: TEMP TRK" (the screen, for a look)
            main_call_r(syms["cl_draw"])
            shot("c2ae_tsave_header")
        u.mem_write(tad_, bytes([rd(tad_, 1) ^ 0x81]))      # an edit the temp reload undoes
        s_t = slab(act)
        key(0x10, 1)
        tap(NO)                            # temp reload T1
        key(0x10, 0)
        rt.run(ms=600)
        tailmsg()
        s_tl = slab(act)
        undo()
        rt.run(ms=600)
        tailmsg()
        check(s_tl != s_t and slab(act) == s_t, "a temp reload, then [FUNC]+[NO]: undone (T1 as before the reload)")
        undo()
        rt.run(ms=600)
        tailmsg()
        check(slab(act) == s_tl, "... [FUNC]+[NO] again: the temp reload redone")
        u.mem_write(tad_, bytes([rd(tad_, 1) ^ 0x81]))      # an edit the card reload undoes
        s_c = slab(act)
        key(PTN, 1)
        tap(0x10)                          # [PTN] + T1: T1 from the card
        key(PTN, 0)
        for _ in range(60):
            rt.run(ms=100)
            if not rd(syms["rq_busy"], 1) and not rd(syms["rq_kind"], 1):
                break
        rt.run(ms=600)
        tailmsg()
        s_cl = slab(act)
        undo()
        rt.run(ms=600)
        tailmsg()
        check(s_cl != s_c and slab(act) == s_c, "a card track reload ([PTN] + T1), then [FUNC]+[NO]: undone")
        undo()
        rt.run(ms=600)
        tailmsg()
        check(slab(act) == s_cl, "... [FUNC]+[NO] again: the card reload redone")
        tap(act)                           # T1 back to its original
        tap(NO)
        closed_ok("[NO]")

    if "5" in a.only and "cl_nclip" in syms:
        # --- 5: CLYPS 2 (the author, 2026-11-25; scope §10.3): names follow stock's COPY / PASTE / CLEAR ([FUNC] + REC /
        # STOP / PLAY; GRID REC: the track, else the pattern) and their UNDO (the second press), outside Clyps
        print("5: names follow stock's track / pattern copy, paste, clear and their undo")
        REC_, PLAY_, STOP_ = 0x29, 0x28, 0x27
        NAMES_ = syms["cl_bss"] + 16 * BANKSZ + 16 * TRAC_A
        act = rd(0x800065BE, 1)
        nad = lambda pat, t: NAMES_ + ((bank * 16 + pat) * 16 + t) * 10
        nget = lambda pat, t: bytes(u.mem_read(nad(pat, t), 10)).split(b"\0")[0].decode(errors="replace")
        nset = lambda pat, t, v: u.mem_write(nad(pat, t), v.encode().ljust(10, b"\0"))

        def fk(k):
            key(FUNC, 1)
            tap(k)
            key(FUNC, 0)
            rt.run(ms=200)
        ld0_ = []
        hl_ = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: ld0_.append(hex(rd(uc.reg_read(er.eb.UC_M68K_REG_A7), 4))),
                         begin=syms["cl_projload"], end=syms["cl_projload"])
        for _ in range(40):                # the project load's second command (every bank but the current one, from
            rt.run(ms=250)                 # 0x40084d60) may still be pending in the emulator: let it land first
            if ld0_:
                rt.run(ms=1500)
                break
        u.hook_del(hl_)
        print(f"      bank loads before the test: {ld0_}", flush=True)
        check(rd(syms["cl_namesok"], 1) == 1, "names are on (cl_namesok)")
        tap(0x10)
        tap(REC_)                          # GRID REC on
        check(rd(0x460D1736, 4) != 0, "GRID REC on")
        nset(act, 0, "ABC")
        nset(act, 1, "OLD")
        fk(REC_)                           # COPY TRACK (T1)
        tap(0x11)
        fk(STOP_)                          # PASTE TRACK onto T2
        check(nget(act, 1) == "ABC", f"T1 copied, pasted on T2: T2's name {nget(act, 1)!r}")
        fk(STOP_)                          # the second press: UNDO
        check(nget(act, 1) == "OLD", f"... paste undone: T2's name back {nget(act, 1)!r}")
        fk(STOP_)                          # a third: pasted again
        check(nget(act, 1) == "ABC", f"... pasted again: {nget(act, 1)!r}")
        fk(PLAY_)                          # CLEAR TRACK TRIGS (T2)
        check(nget(act, 1) == "", f"T2 cleared: no name ({nget(act, 1)!r})")
        fk(PLAY_)
        check(nget(act, 1) == "ABC", f"... clear undone: {nget(act, 1)!r}")
        tap(REC_)                          # GRID REC off: the pattern operations
        check(rd(0x460D1736, 4) == 0, "GRID REC off")
        q = next(n for n in range(16) if n != act)
        for t in range(16):
            nset(act, t, f"P{t:02d}")
            nset(q, t, "" if t % 2 else f"Q{t:02d}")
        qold = [nget(q, t) for t in range(16)]
        nclip = lambda: [bytes(u.mem_read(syms["cl_nclip"] + 10 * t, 10)).split(b"\0")[0].decode(errors="replace")
                         for t in range(4)]
        print(f"      before COPY PATTERN: q {[nget(q, t) for t in range(4)]} act {[nget(act, t) for t in range(4)]} "
              f"clip {nclip()} kind {rd(0x460D0FFA, 4)}", flush=True)
        fk(REC_)                           # COPY PATTERN (the one you are on)
        print(f"      after COPY: clip {nclip()} kind {rd(0x460D0FFA, 4)} undo op {rd(0x460C80F4, 4)}", flush=True)
        key(PTN, 1)
        tap(q)
        key(PTN, 0)
        rt.run(ms=300)
        print(f"      after the pick: q {[nget(q, t) for t in range(4)]} clip {nclip()}", flush=True)
        check(rd(0x800065BE, 1) == q, f"on pattern {q + 1}")
        hits_ = []
        hk_ = [u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud, n_=n_: hits_.append(
            (n_, hex(ad), [rd(uc.reg_read(er.eb.UC_M68K_REG_A7) + o, 4) for o in (0, 4, 8, 12)])),
            begin=syms[n_], end=syms[n_]) for n_ in ("cl_npsp", "cl_nunp", "cl_nclp", "cl_ncpp") if n_ in syms]
        hk_ += [u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: hits_.append(("stock", hex(ad), [])), begin=a_, end=a_)
                for a_ in (0x4002ba9c, 0x4002ba2c, 0x40026ef0, 0x4002b9b0)]
        wq_ = []
        hk_.append(u.hook_add(er.eb.UC_HOOK_MEM_WRITE, lambda uc, acc, ad, sz, val, ud: wq_.append(
            (hex(uc.reg_read(er.eb.UC_M68K_REG_PC)), hex(ad - nad(q, 0)), val, sz))
            if len(wq_) < 60 and uc.reg_read(er.eb.UC_M68K_REG_PC) != syms["nm_cp"] else None,
            begin=nad(q, 0), end=nad(q, 0) + 160 - 1))
        ldq_ = []
        hk_.append(u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: ldq_.append(
            [hex(rd(uc.reg_read(er.eb.UC_M68K_REG_A7) + o, 4)) for o in (0, 4, 8, 12)]),
            begin=syms["cl_projload"], end=syms["cl_projload"]))
        fk(STOP_)                          # PASTE PATTERN
        print(f"      the bank loader during the paste (ret, ctx, mask, ..): {ldq_}", flush=True)
        print(f"      writes into pattern {q + 1}'s names: {wq_[:3]}", flush=True)
        for h_ in hk_:
            u.hook_del(h_)
        print(f"      PASTE PATTERN calls: {hits_}; q now {[nget(q, t) for t in range(4)]}", flush=True)
        check([nget(q, t) for t in range(16)] == [f"P{t:02d}" for t in range(16)],
              f"pattern {act + 1} pasted on {q + 1}: its 16 names {[nget(q, t) for t in range(4)]}...")
        uh_ = []
        hku_ = [u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud, n_=n_: uh_.append(n_), begin=a_, end=a_)
                for n_, a_ in (("undo-wrapper", 0x4002ba2c), ("snapshot", 0x40026ef0), ("paste", 0x4002ba9c),
                               ("cl_nunp", syms["cl_nunp"]), ("cl_npsp", syms["cl_npsp"]), ("loader", syms["cl_projload"]))]
        print(f"      before the undo press: stock undo op {rd(0x460C80F4, 4):#x} kind {rd(0x460C80F0, 4)} pat "
              f"{rd(0x460C80F8, 4)}", flush=True)
        sl0_ = slab(q)
        fk(STOP_)
        for h_ in hku_:
            u.hook_del(h_)
        print(f"      the undo press ran: {uh_}; the slab {'changed' if slab(q) != sl0_ else 'unchanged'}", flush=True)
        # the names follow what stock DID with the second press: its undo (cl_nunp) -> the old names; its undo state
        # cleared meanwhile (kind 0: stock's job-5 bank load after a pattern paste, measured) -> a paste again
        want_ = qold if "cl_nunp" in uh_ else [f"P{t:02d}" for t in range(16)]
        check([nget(q, t) for t in range(16)] == want_,
              f"... the second press ({'stock undid' if 'cl_nunp' in uh_ else 'stock pasted again: its undo state was gone'}): "
              f"{q + 1}'s names {[nget(q, t) for t in range(4)]}... as stock's sequence data")
        pre_c = [nget(q, t) for t in range(16)]
        fk(PLAY_)                          # CLEAR PATTERN
        check(all(nget(q, t) == "" for t in range(16)), "CLEAR PATTERN: no names")
        uh_ = []
        h_ = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: uh_.append(1), begin=syms["cl_nunp"], end=syms["cl_nunp"])
        fk(PLAY_)
        u.hook_del(h_)
        check([nget(q, t) for t in range(16)] == (pre_c if uh_ else [""] * 16),
              f"... the second press ({'stock undid: the names back' if uh_ else 'stock cleared again'})")
        if "cl_stkrst" in syms:            # C2-K (the author's H3 / H4, 2026-11-27), Clyps open on pattern q
            key(PTN, 1)
            key(BANK, 1)
            key(BANK, 0)
            key(PTN, 0)
            tap(0x10)
            qq = rd(0x800065BE, 1)
            r_ = next(x for x in range(16) if x != qq and rec(x, 0) != rec(qq, 0))
            tap(r_)                        # a Clyps load: an undo point
            tailmsg()
            uok0 = rd(syms["cl_uok"], 1)
            fk(PLAY_)                      # CLEAR PATTERN (GRID REC off), Clyps open
            tailmsg()
            cls_ = list(bytes(u.mem_read(syms["cl_cls"], 16)))
            check(uok0 == 1 and rd(syms["cl_uok"], 1) == 0 and cls_[qq] == 0 and rd(0x460C80F0, 4) == 14,
                  f"a stock CLEAR PATTERN in Clyps: Clyps' undo ends (cl_uok {uok0} -> {rd(syms['cl_uok'], 1)}), the cleared "
                  f"slot's class refreshed at once ({cls_[qq]}: '---'), stock's undo armed (op {rd(0x460C80F0, 4)})")
            key(FUNC, 1)
            tap(NO)
            key(FUNC, 0)
            tailmsg()
            check(rec(qq, 0) == bytes(TRAC_A) or not any(rec(qq, 0)[0:8]),
                  "... [FUNC]+[NO] then: nothing undone (NOTHING TO UNDO) -- the pattern stays cleared")
            tap(DOWN)                      # a Clyps action between two CLEARs
            check(rd(0x460C80F4, 4) == 0 and rd(0x460C80F0, 4) == 0,
                  "a Clyps arrow press ends stock's CLEAR undo (0x460c80f4 / 0x460c80f0 cleared)")
            uh_ = []
            h_ = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: uh_.append(1), begin=syms["cl_nunp"], end=syms["cl_nunp"])
            fk(PLAY_)
            u.hook_del(h_)
            check(not uh_, "... the next [FUNC] + PLAY: CLEAR PATTERN again, not its undo")
            tap(NO)
        key(PTN, 1)
        tap(act)
        key(PTN, 0)
        rt.run(ms=300)

    if "8" in a.only:
        # --- 8 (CL38): SETUP set before entering Clyps -> the first peek at that page shows SETUP (rule b)
        posttail[0] = True
        print("8: AMP SETUP before Clyps; the chord; the first peek at AMP = SETUP")
        setup_obj = lambda: rd(0x400BCD14, 4)
        su = lambda: rd(setup_obj() + 8, 4)
        tap(0x10)
        u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
        tap(0x23)                                                   # AMP page
        u.mem_write(0x460D5DE0, (0).to_bytes(4, "big"))
        tap(0x23)                                                   # a double tap: AMP SETUP
        print(f"      AMP SETUP open before Clyps: {su():#x} (obj {setup_obj():#x})", flush=True)
        closes = []
        h8 = u.hook_add(er.eb.UC_HOOK_MEM_WRITE, lambda uc, acc, ad, sz, val, ud: closes.append(
            (uc.reg_read(er.eb.UC_M68K_REG_PC), val)), begin=setup_obj() + 8, end=setup_obj() + 11)
        for order in ("PTN first",):
            key(PTN, 1)
            print(f"      after [PTN] down: setup {su():#x}, Clyps open {state()['open']}", flush=True)
            key(BANK, 1)
            print(f"      after [BANK] down: setup {su():#x}, Clyps open {state()['open']}, wassu {rd(syms['cl_wassu'], 1)}", flush=True)
            key(BANK, 0); key(PTN, 0)
        u.hook_del(h8)
        print(f"      writes to the SETUP handle: {[(hex(pc), hex(v)) for pc, v in closes][:8]}", flush=True)
        u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
        key(0x23, 1)
        peek_su = su() != 0
        key(0x23, 0)
        check(peek_su, f"SETUP before Clyps: the first peek at AMP shows SETUP (handle {su():#x})")
        u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))
        main_call_r(0x40056C28)
        rt.run(ms=100)          # CL39b: the tick only posts; the sys task's UI tail returns from the peek
        lay_ = state()["layers"]
        check(lay_ and lay_[-1] == syms["cl_layer"], f"back from the peek: Clyps' key layer on top again ({[hex(x) for x in lay_]})")
        tap(NO)
        check(state()["open"] == 0 and su() != 0 and (rd(su() + 32, 4) & 1),
              f"[NO]: Clyps closed; AMP SETUP still open and drawn, as the user left it (handle {su():#x})")

    if "6" in a.only and QO:
        # --- 6: C2-O (the author, 2026-11-27): no gesture begun outside Clyps -- [FUNC]+[PTN] is stock's arranger (at the
        # press, Clyps stays closed); while the chord that opened Clyps is held, [YES] and the trigs do nothing; once it
        # is let go, the chord pressed inside + [YES] / a trig work
        print("6: [FUNC]+[PTN] outside = the arranger; the opening chord held: [YES] / trigs nothing; inside: they work")
        act = rd(0x800065BE, 1)
        ad6 = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        u.mem_write(ad6, bytes([rd(ad6, 1) ^ 0x80]))      # an edit a reload would undo
        e6 = slab(act)
        q6 = next(n for n in range(16) if n != act and hasdata(slab(n)))
        key(PTN, 1)
        key(BANK, 1)
        tap(YES)
        tap(q6)
        rt.run(ms=2000)
        tailmsg()
        check(state()["open"] == 1 and slab(act) == e6 and rd(0x800065BE, 1) == act and rd(syms["cl_qopen"], 1) == 1,
              f"the opening chord held: [YES] and trig {q6 + 1} do nothing (the pattern as edited, still on {act + 1}; "
              f"open {state()['open']}, edited {slab(act) == e6}, on {rd(0x800065BE, 1) + 1}, held mark "
              f"{rd(syms['cl_qopen'], 1)})")
        key(BANK, 0)
        tailmsg()
        check(rd(syms["cl_qopen"], 1) == 0, "... [BANK] let go (no chord any more): [YES] / trigs work again")
        key(PTN, 0)
        tailmsg()
        key(PTN, 1)
        key(BANK, 1)
        tap(YES)
        key(BANK, 0)
        key(PTN, 0)
        rt.run(ms=2000)
        tailmsg()
        check(state()["open"] == 1 and seq_eq(slab(act), oslab(act)),
              "the chord pressed inside + [YES]: the playing pattern from the card, Clyps stays")
        tap(NO)
        closed_ok("[NO]")
        arr_ = []
        ha_ = u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: arr_.append(1), begin=0x40061010, end=0x40061010)
        key(FUNC, 1)
        key(PTN, 1)
        a1_ = len(arr_)
        key(PTN, 0)
        key(FUNC, 0)
        u.hook_del(ha_)
        check(a1_ == 1 and state()["open"] == 0, f"[FUNC]+[PTN] outside: stock's arranger opener at the press ({a1_}), "
              f"Clyps closed")
        for _ in range(2):                 # whatever it opened: back to the pattern screen
            if rd(0x460D1AEC, 4) or rd(WIN_SLOT, 4):
                tap(NO)
                rt.run(ms=300)

    if "9" in a.only:
        # --- 9 (CL36, the user 2026-11-15): stock SAVE PART makes the saved Part that Part's original
        posttail[0] = True
        print("9: SAVE PART -> the originals' Part; ORIG FULL brings T1's slice back as saved")
        tap(0x10)                                                   # T1 the active track
        key(PTN, 1); key(BANK, 1); key(BANK, 0); key(PTN, 0)
        print(f"      open {state()['open']}, active T{rd(0x80000000, 1) + 1}, running {rd(0x800065B8, 4)}", flush=True)
        act = rd(0x800065BE, 1)
        pb = partbase(bank, act)
        pi = (pb - (BLOB + bank * BANKSTRIDE + PART_OFF)) // PARTSZ
        mark = rd(pb + 0x2A, 1) ^ 0x55
        u.mem_write(pb + 0x2A, bytes([mark]))                     # T1's slice, edited
        main_call_r(0x4004A908, args=(pi,))                         # stock SAVE PART (its Parts-menu call)
        settle_ = rt.run(ms=300)
        ob = partbase(bank, act, syms["cl_bss"])
        sh = rd(syms["cl_shok"] + (bank * 4 + pi) * 2, 2)
        check(bytes(u.mem_read(ob, PARTSZ)) == bytes(u.mem_read(pb, PARTSZ)) and sh == 0,
              f"SAVE PART {pi + 1}: the originals' Part = the saved Part (T1's edit in it), its shadow bits cleared ({sh:#x})")
        q = next((x for x in range(16) if partbase(bank, x) != pb and pslice(0, partbase(bank, x)) != pslice(0, pb)), None)
        if q is None:
            check(False, "a slot on another Part with a different T1 slice exists (test data)")
        else:
            saved_sl = pslice(0, ob)
            def wait_for(cond, ms=40000):                           # a running load lands at its cued point
                for _ in range(ms // 200):
                    if cond():
                        return True
                    rt.run(ms=200)
                return cond()
            key(FUNC, 1); tap(q); key(FUNC, 0)                      # FULL load of slot q onto T1
            landed = wait_for(lambda: pslice(0, pb) != saved_sl)
            loaded = rd(pb + 0x2A, 1)
            key(FUNC, 1); tap(act); key(FUNC, 0)                    # ORIG FULL (the trig of your own pattern)
            back = wait_for(lambda: pslice(0, pb) == saved_sl)
            check(landed and back and rd(pb + 0x2A, 1) == mark,
                  f"FULL slot {q + 1} then ORIG FULL: T1's slice back AS SAVED (landed {landed}, back {back}; "
                  f"{loaded:#x} -> {rd(pb + 0x2A, 1):#x}, saved {mark:#x})")
        tap(NO)
        closed_ok("[NO]")

    if "7" in a.only and "cl_uswl" in syms:
        # --- 7: C2-AB (the author, 2026-11-30): the opening chord's trigs work at once; [PTN]+[BANK] + arrows move the
        # box ([BANK] alone pages); [FUNC]+[NO] cancels a cue still waiting (never the undo then), a cancelled cue never
        # touches the undo; pattern loads (card / original / current) of another pattern are undo points once they
        # land, their cancel / undo put that pattern back as it was
        print("7: chord + trig at the open; arrows; [FUNC]+[NO] = cancel, else undo / redo; pattern switch undo")
        CUE = 0x2A
        toasts = []
        def on_toast(uc, ad, sz, ud):
            sp_ = uc.reg_read(er.eb.UC_M68K_REG_A7)
            tp_ = int.from_bytes(bytes(uc.mem_read(sp_ + 4, 4)), "big")
            toasts.append(bytes(uc.mem_read(tp_, 24)).split(b"\0")[0].decode(errors="replace"))
        ht_ = u.hook_add(er.eb.UC_HOOK_CODE, on_toast, begin=0x4005A2B8, end=0x4005A2B8)
        def fno():
            n0_ = len(toasts)
            key(FUNC, 1); tap(NO); key(FUNC, 0)
            return [t_ for t_ in toasts[n0_:] if t_ in ("CUE CANCELLED", "CUES CANCELLED", "UNDO LOAD", "REDO LOAD",
                                                         "NOTHING TO UNDO")]
        def card_wait():
            for _ in range(60):
                rt.run(ms=100)
                if not rd(syms["rq_busy"], 1) and not rd(syms["rq_kind"], 1):
                    break
            rt.run(ms=600)
            tailmsg()
        def wait_for(cond, ms=30000):
            for _ in range(ms // 100):
                if cond():
                    tailmsg()
                    return True
                rt.run(ms=100)
            return cond()
        slab = lambda pat: bytes(u.mem_read(BLOB + bank * BANKSTRIDE + pat * PATSTRIDE, PATSTRIDE))
        actp = lambda: rd(0x800065BE, 1)
        cues = lambda: [rd(syms["cl_cue"] + 2 * t_, 2) for t_ in range(16)]
        tap(0x10)
        act = actp()
        q = next(x for x in range(16) if x != act and rec(x, 0) != rec(act, 0))
        # (1) stopped: the opening chord + trig q = q from the card, at once (a switch); [FUNC]+[NO] undoes it
        key(PTN, 1); key(BANK, 1)
        check(state()["open"] == 1, "the chord opens Clyps")
        key(q, 1); key(q, 0)
        card_wait()
        key(BANK, 0); key(PTN, 0)
        tailmsg()
        check(actp() == q, f"chord held + trig {q + 1}: that card pattern loaded and switched to (on {actp() + 1})")
        tt = fno()
        tailmsg()
        check(tt == ["UNDO LOAD"] and actp() == act, f"[FUNC]+[NO]: the switch undone, back on {act + 1} ({actp() + 1}, {tt})")
        tt = fno()
        tailmsg()
        check(tt == ["REDO LOAD"] and actp() == q, f"[FUNC]+[NO] again: redone, on {q + 1} ({actp() + 1}, {tt})")
        tt = fno()
        tailmsg()
        check(tt == ["UNDO LOAD"] and actp() == act, f"... and undone again ({actp() + 1}, {tt})")
        # (2) arrows: [PTN]+[BANK] held move the box; [BANK] alone pages
        s0 = state()
        key(PTN, 1); key(BANK, 1); key(DOWN, 1); key(DOWN, 0)
        s1 = state()
        key(BANK, 0); key(PTN, 0)
        check(s1["cur"] == (s0["cur"] + 1) % 16 and s1["bank"] == s0["bank"],
              f"[PTN]+[BANK] + DOWN: the box {s0['cur'] + 1} -> {s1['cur'] + 1}, the bank stays ({s1['bank']})")
        key(BANK, 1); key(DOWN, 1); key(DOWN, 0)
        s2 = state()
        key(UP, 1); key(UP, 0); key(BANK, 0)
        check(s2["bank"] == (s0["bank"] + 1) % 16, f"[BANK] + DOWN pages ({s0['bank']} -> {s2['bank']})")
        # (3) running, DIRECT JUMP off: slot a lands, slot b cued and cancelled -- the undo goes back past a
        sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        q0 = rd(sl + 0x8E56, 1)
        u.mem_write(sl + 0x8E56, bytes([1]))
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.internal_clock(); rt.frame = True; rt.next_frame = rt.sample + er.FRAME_PERIOD; rt.exact_clock()
        rt.start_transport_live()
        rt.run(ms=200)
        r0 = rec(act, 0)
        a_ = next(x for x in range(16) if rec(x, 0) != r0)
        b_ = next(x for x in range(16) if rec(x, 0) not in (r0, rec(a_, 0)))
        tap(a_)
        okA = wait_for(lambda: cues()[0] == 0xFFFF and rec(act, 0) == rec(a_, 0))
        check(okA, f"running: slot {a_ + 1} lands on T1")
        u.mem_write(sl + 0x8E56, b"\xff")        # CHAIN AFTER off: the next cue waits for the master wrap
        tap(b_)
        cb = cues()[0]
        tt = fno()
        check(cb != 0xFFFF and cues()[0] == 0xFFFF and tt == ["CUE CANCELLED"] and rec(act, 0) == rec(a_, 0),
              f"slot {b_ + 1} cued ({cb:#x}), [FUNC]+[NO]: cancelled ({tt}), T1 still slot {a_ + 1}")
        u.mem_write(sl + 0x8E56, bytes([1]))
        tt = fno()
        okU = wait_for(lambda: rec(act, 0) == r0)
        check(tt == ["UNDO LOAD"] and okU, f"[FUNC]+[NO] again: the undo, T1 back to before slot {a_ + 1} ({tt}, {okU})")
        # Multi cancel counts per track
        key(CUE, 1); tap(0x10); tap(0x11); key(CUE, 0)
        u.mem_write(sl + 0x8E56, b"\xff")
        tap(b_)
        c2 = cues()
        tt = fno()
        check(c2[0] != 0xFFFF and c2[1] != 0xFFFF and tt == ["CUES CANCELLED"] and cues()[:2] == [0xFFFF, 0xFFFF],
              f"a Multi of T1 + T2 cued, [FUNC]+[NO]: {tt} (want CUES CANCELLED)")
        # the author on KY18BCC2AC (2026-11-30, N10): with a Multi, the cancel left T2.. landing their cues later
        recs = lambda: (rec(act, 0), rec(act, 1))
        r2 = recs()
        u.mem_write(sl + 0x8E56, bytes([1]))
        rt.run(ms=8000)
        tailmsg()
        check(recs() == r2 and cues()[:2] == [0xFFFF, 0xFFFF],
              f"... 8 s later: neither member landed (T1 {rec(act, 0) == r2[0]}, T2 {rec(act, 1) == r2[1]}, cues {cues()[:2]})")
        tap(a_)                            # both members on slot a
        okB = wait_for(lambda: cues()[:2] == [0xFFFF, 0xFFFF])
        ra = (rec(a_, 0), rec(a_, 1))
        check(okB and recs() == ra, f"the Multi: slot {a_ + 1} lands on T1 and T2 ({recs()[0] == ra[0]}, {recs()[1] == ra[1]})")
        # a trig gives the ACTIVE track its slot, every other member its own arrows (cl_exec): the other member's
        # arrows on b_ too, so the press cues both (on C2-AE the run left T1's arrows on a_, what it plays: no cue)
        oth_ = 1 - (rd(0x80000000, 1) & 7)
        pre_o = rd(syms["cl_pre"] + 2 * oth_, 2)
        arw = lambda s_: u.mem_write(syms["cl_pre"] + 2 * oth_, (0x8000 | rd(syms["cl_bank"], 1) << 8 | s_).to_bytes(2, "big"))
        arw(b_)
        u.mem_write(sl + 0x8E56, b"\xff")
        tap(b_)
        c3 = cues()[:2]
        n0_ = len(toasts)
        tap(a_)                            # the slot they play: the cue cancelled
        tt = [t_ for t_ in toasts[n0_:] if "CANCEL" in t_]
        c4 = cues()[:2]
        u.mem_write(sl + 0x8E56, bytes([1]))
        rt.run(ms=8000)
        tailmsg()
        check(0xFFFF not in c3 and c4 == [0xFFFF, 0xFFFF] and tt == ["CUES CANCELLED"] and recs() == ra,
              f"both on slot {a_ + 1}, slot {b_ + 1} cued ({c3}), trig {a_ + 1}: {tt} (want CUES CANCELLED), cues {c4}, "
              f"8 s later T1 {recs()[0] == ra[0]} T2 {recs()[1] == ra[1]} still slot {a_ + 1}")
        # ... and the unit's case: T2's own arrows on the cued slot (it had been the active track): the press of what
        # T1 plays re-cued T2 from its arrows (KY18BCC2AC: no toast, T2 landed) -- C2-AD: a cancel of both
        arw(b_)                            # the member that is not the active track: its arrows on b_
        u.mem_write(sl + 0x8E56, b"\xff")
        tap(b_)
        c3 = cues()[:2]
        n0_ = len(toasts)
        tap(a_)
        tt = [t_ for t_ in toasts[n0_:] if "CANCEL" in t_]
        c4 = cues()[:2]
        u.mem_write(sl + 0x8E56, bytes([1]))
        rt.run(ms=8000)
        tailmsg()
        check(0xFFFF not in c3 and c4 == [0xFFFF, 0xFFFF] and tt == ["CUES CANCELLED"] and recs() == ra,
              f"T2's arrows on slot {b_ + 1}, slot {b_ + 1} cued on both ({c3}), trig {a_ + 1}: {tt} (want CUES CANCELLED), "
              f"cues {c4}, 8 s later T1 {recs()[0] == ra[0]} T2 {recs()[1] == ra[1]} still slot {a_ + 1}")
        u.mem_write(syms["cl_pre"] + 2 * oth_, pre_o.to_bytes(2, "big"))
        u.mem_write(sl + 0x8E56, b"\xff")        # (4) needs its cue to wait, as before the Multi cases (C2-AD)
        tap(CUE)
        tailmsg()
        # (4) a card load of q, cued: cancelled -> q back as it was (an edit the card does not hold)
        qa = BLOB + bank * BANKSTRIDE + q * PATSTRIDE
        u.mem_write(qa + 0x10, bytes([rd(qa + 0x10, 1) ^ 0x5A]))
        qs0 = slab(q)
        key(PTN, 1); key(BANK, 1); key(q, 1); key(q, 0); key(BANK, 0); key(PTN, 0)
        card_wait()
        c1 = slab(q)
        pend = rd(0x800065C0, 1)
        tt = fno()
        tailmsg()
        check(not seq_eq(c1, qs0) and pend == q and rd(0x800065C0, 1) == act and tt == ["CUE CANCELLED"]
              and seq_eq(slab(q), qs0) and actp() == act,
              f"card load of {q + 1} cued (pend {pend + 1}), [FUNC]+[NO]: cancelled ({tt}), pattern {q + 1} as it was "
              f"({seq_eq(slab(q), qs0)}), still on {actp() + 1}")
        # (5) it lands: undo = back + q as it was, redo = q as loaded again
        u.mem_write(sl + 0x8E56, bytes([1]))
        key(PTN, 1); key(BANK, 1); key(q, 1); key(q, 0); key(BANK, 0); key(PTN, 0)
        card_wait()
        okS = wait_for(lambda: actp() == q)
        u.mem_write(qa + 0x8E56, bytes([1]))
        c1 = slab(q)                               # (as loaded, its CHAIN AFTER poked for the gate)
        check(okS and not seq_eq(c1, qs0), f"card load of {q + 1}: switched to it ({actp() + 1})")
        tt = fno()
        okB = wait_for(lambda: actp() == act)
        tailmsg()
        check(tt == ["UNDO LOAD"] and okB and seq_eq(slab(q), qs0),
              f"[FUNC]+[NO]: UNDO -- back on {actp() + 1}, pattern {q + 1} as before the load ({seq_eq(slab(q), qs0)}; {tt})")
        tt = fno()
        okR = wait_for(lambda: actp() == q)
        check(tt == ["REDO LOAD"] and okR and seq_eq(slab(q), c1),
              f"[FUNC]+[NO]: REDO -- on {actp() + 1}, pattern {q + 1} as loaded ({seq_eq(slab(q), c1)}; {tt})")
        u.mem_write(qa + 0x8E56, bytes([1]))
        tt = fno()
        okB2 = wait_for(lambda: actp() == act)
        tailmsg()
        check(tt == ["UNDO LOAD"] and okB2 and seq_eq(slab(q), qs0), f"... UNDO again ({actp() + 1}, {tt})")
        # (5b) the card's q links another Part than q in memory: that Part, which the load overwrites, comes back
        PBASE = lambda i_: BLOB + bank * BANKSTRIDE + PART_OFF + i_ * PARTSZ
        lc = rd(qa + 0x8E57, 1) & 3                # the card's link (memory = card here)
        u.mem_write(qa + 0x8E57, bytes([(rd(qa + 0x8E57, 1) & ~3) | ((lc + 1) & 3)]))
        u.mem_write(PBASE(lc) + 0x2A, bytes([rd(PBASE(lc) + 0x2A, 1) ^ 0x55]))
        pz0 = bytes(u.mem_read(PBASE(lc), PARTSZ))
        ln0 = rd(qa + 0x8E57, 1) & 3
        u.mem_write(sl + 0x8E56, b"\xff")
        key(PTN, 1); key(BANK, 1); key(q, 1); key(q, 0); key(BANK, 0); key(PTN, 0)
        card_wait()
        pz1 = bytes(u.mem_read(PBASE(lc), PARTSZ))
        tt = fno()
        tailmsg()
        check(pz1 != pz0 and tt == ["CUE CANCELLED"] and bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz0
              and rd(qa + 0x8E57, 1) & 3 == ln0,
              f"q linked to Part {ln0 + 1}, the card's to Part {lc + 1}: the load rewrote Part {lc + 1} ({pz1 != pz0}), "
              f"cancel ({tt}): Part {lc + 1} back ({bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz0}), q on Part "
              f"{(rd(qa + 0x8E57, 1) & 3) + 1}")
        u.mem_write(sl + 0x8E56, bytes([1]))
        key(PTN, 1); key(BANK, 1); key(q, 1); key(q, 0); key(BANK, 0); key(PTN, 0)
        card_wait()
        okS = wait_for(lambda: actp() == q)
        u.mem_write(qa + 0x8E56, bytes([1]))
        tt = fno()
        okB = wait_for(lambda: actp() == act)
        tailmsg()
        check(okS and tt == ["UNDO LOAD"] and okB and bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz0
              and rd(qa + 0x8E57, 1) & 3 == ln0,
              f"... landed, UNDO: back on {actp() + 1}, Part {lc + 1} back "
              f"({bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz0}), q on Part {(rd(qa + 0x8E57, 1) & 3) + 1}")
        tt = fno()
        okR = wait_for(lambda: actp() == q)
        check(tt == ["REDO LOAD"] and okR and bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz1,
              f"... REDO: on {actp() + 1}, Part {lc + 1} as the card has it ({bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz1})")
        u.mem_write(qa + 0x8E56, bytes([1]))
        tt = fno()
        okB = wait_for(lambda: actp() == act)
        tailmsg()
        check(tt == ["UNDO LOAD"] and okB and bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz0,
              f"... UNDO again: Part {lc + 1} back ({bytes(u.mem_read(PBASE(lc), PARTSZ)) == pz0})")
        # (6) a current pattern load ([PTN] + trig) of q: undone back
        key(PTN, 1); tap(q); key(PTN, 0)
        okC = wait_for(lambda: actp() == q)
        u.mem_write(qa + 0x8E56, bytes([1]))
        tt = fno()
        okC2 = wait_for(lambda: actp() == act)
        check(okC and tt == ["UNDO LOAD"] and okC2, f"[PTN] + trig {q + 1} landed ({okC}), [FUNC]+[NO]: back ({okC2}, {tt})")
        key(0x27, 1); key(0x27, 0)
        rt.run(ms=300)
        u.mem_write(sl + 0x8E56, bytes([q0]))
        u.hook_del(ht_)
        tap(NO)
        closed_ok("[NO]")

    if "1" in a.only and "cl_cxtoast" in syms:
        # --- 1: C2-AC (the author, 2026-11-30): a press of what plays already cancels a cued load -- with the toast
        print("1: a press of what plays already cancels the cue: CUE CANCELLED")
        toasts = []
        def on_toast(uc, ad, sz, ud):
            sp_ = uc.reg_read(er.eb.UC_M68K_REG_A7)
            tp_ = int.from_bytes(bytes(uc.mem_read(sp_ + 4, 4)), "big")
            toasts.append(bytes(uc.mem_read(tp_, 24)).split(b"\0")[0].decode(errors="replace"))
        ht_ = u.hook_add(er.eb.UC_HOOK_CODE, on_toast, begin=0x4005A2B8, end=0x4005A2B8)
        cx = lambda n0_: [t_ for t_ in toasts[n0_:] if "CANCELLED" in t_]
        cues = lambda: [rd(syms["cl_cue"] + 2 * t_, 2) for t_ in range(16)]
        def card_wait():
            for _ in range(60):
                rt.run(ms=100)
                if not rd(syms["rq_busy"], 1) and not rd(syms["rq_kind"], 1):
                    break
            rt.run(ms=600)
            tailmsg()
        tap(0x10)
        act = rd(0x800065BE, 1)
        key(PTN, 1); key(BANK, 1); key(BANK, 0); key(PTN, 0)
        sl = BLOB + bank * BANKSTRIDE + act * PATSTRIDE
        q0 = rd(sl + 0x8E56, 1)
        u.mem_write(sl + 0x8E56, b"\xff")
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        rt.internal_clock(); rt.frame = True; rt.next_frame = rt.sample + er.FRAME_PERIOD; rt.exact_clock()
        rt.start_transport_live()
        rt.run(ms=200)
        r0 = rec(act, 0)
        own = next(x for x in range(16) if rec(x, 0) == r0)        # a slot whose T1 is what T1 plays
        b_ = next(x for x in range(16) if rec(x, 0) != r0)
        tap(b_)
        c1 = cues()[0]
        n0 = len(toasts)
        tap(own)
        check(c1 != 0xFFFF and cues()[0] == 0xFFFF and cx(n0) == ["CUE CANCELLED"],
              f"slot {b_ + 1} cued ({c1:#x}), trig {own + 1} (what T1 plays): cancelled, toast {cx(n0)}")
        n0 = len(toasts)
        tap(own)
        check(cx(n0) == [], f"trig {own + 1} again, nothing cued: no toast ({cx(n0)})")
        q = next(x for x in range(16) if x != act and rec(x, 0) != r0)
        qa = BLOB + bank * BANKSTRIDE + q * PATSTRIDE
        u.mem_write(qa + 0x10, bytes([rd(qa + 0x10, 1) ^ 0x5A]))
        qs0 = bytes(u.mem_read(qa, PATSTRIDE))
        key(PTN, 1); key(BANK, 1); key(q, 1); key(q, 0); key(BANK, 0); key(PTN, 0)
        card_wait()
        pend = rd(0x800065C0, 1)
        n0 = len(toasts)
        key(PTN, 1); tap(act); key(PTN, 0)
        tailmsg()
        check(pend == q and rd(0x800065C0, 1) == act and cx(n0) == ["CUE CANCELLED"]
              and seq_eq(bytes(u.mem_read(qa, PATSTRIDE)), qs0),
              f"card load of {q + 1} cued, [PTN] + trig {act + 1} (yours): cancelled ({cx(n0)}), pattern {q + 1} as it was")
        key(0x27, 1); key(0x27, 0)
        rt.run(ms=300)
        u.mem_write(sl + 0x8E56, bytes([q0]))
        # C2-AE (the author, 2026-11-30): [PTN] / [BANK] + TRACK held long -- the reload's TRACK is never selected
        for mod_, nm_ in ((PTN, "[PTN]"), (BANK, "[BANK]")):
            t0_ = rd(0x80000000, 1)
            tk_ = 0x10 + (t0_ + 2) % 8
            key(mod_, 1)
            key(tk_, 1)
            for _ in range(3):             # stock's hold events (route A has no UI tick to make them)
                rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
                main_call_r(syms["cl_k_track"], args=(tk_, 2))
            key(tk_, 0)
            key(mod_, 0)
            rt.run(ms=600)
            tailmsg()
            check(rd(0x80000000, 1) == t0_,
                  f"{nm_} + TRACK {tk_ - 0x0F} held long, released: still T{t0_ + 1} (T{rd(0x80000000, 1) + 1})")
        u.hook_del(ht_)
        tap(NO)
        closed_ok("[NO]")

    if "k" in a.only:
        # --- k (2026-11-30): the MKII's keys. One image for both models; the boot flag 0x46c8d18c picks the base
        # keymap (MKI 0x400bfc10 / MKII 0x400c01f4, its 0x2d record carrying the MKII [FUNC] sub-map 0x400bfa32).
        # Route A boots as an MKI: the base layer's key list is pointed at the MKII's and the chain rebuilt (a pop
        # of a layer not in it), so every key dispatches as on an MKII. [ARR] = 0x1f.
        print("k: the MKII keymap: [ARR] / [FUNC]+[ARR] / [FUNC]+[PTN] / [FUNC]+[BANK] in and out of Clyps")
        ARR, ARRMENU, ARRTOG = 0x1F, 0x40058AB8, 0x40061010
        base_l = rd(LAYERS, 4)
        check(base_l == 0x400C090A, f"the base layer is the MKI's (0x{base_l:08x})")
        mki_ = bool(os.environ.get("CLYPS_K_MKI"))   # the control: the same keys on the MKI's keymap
        if not mki_:
            u.mem_write(base_l + 4, (0x400C01F4).to_bytes(4, "big"))
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        main_call_r(0x4003146C, args=(0,))
        rt.run(ms=60)
        hk = {ARRMENU: 0, ARRTOG: 0, 0x40083450: 0, 0x4007C0D0: 0}
        hs_ = [u.hook_add(er.eb.UC_HOOK_CODE, lambda uc, ad, sz, ud: hk.__setitem__(ad, hk[ad] + 1), begin=x_, end=x_)
               for x_ in hk]
        def reset_(): [hk.__setitem__(x_, 0) for x_ in hk]
        # control, Clyps closed: [FUNC]+[ARR] reaches stock's ARRANGEMENT toggle (the MKII table is live)
        reset_()
        key(FUNC, 1); tap(ARR); key(FUNC, 0)
        rt.run(ms=300)
        check(mki_ or hk[ARRTOG] == 1, f"closed: [FUNC]+[ARR] reaches stock's ARRANGEMENT toggle ({hk[ARRTOG]}): the MKII keymap is live")
        arr0 = rd(0x460D1AEC, 4)
        if arr0:                                 # it switched the arranger on: off again, as before
            key(FUNC, 1); tap(ARR); key(FUNC, 0)
            rt.run(ms=300)
        check(rd(0x460D1AEC, 4) == 0, f"closed: the arranger off again (0x460d1aec was {arr0})")
        if state()["showwin"]:
            tap(NO)
        # Clyps open: [ARR], [FUNC]+[ARR], [FUNC]+[PTN], [FUNC]+[BANK] reach none of stock's MKII handlers
        key(PTN, 1); key(BANK, 1); key(BANK, 0); key(PTN, 0)
        check(state()["open"] == 1, "Clyps open (on the MKII keymap)")
        reset_()
        tap(ARR)
        rt.run(ms=300)
        check(hk[ARRMENU] == 0 and state()["open"] == 1 and state()["showwin"] == 0,
              f"open: [ARR] does nothing (stock's ARRANGER menu entered {hk[ARRMENU]}x), Clyps stays")
        key(FUNC, 1); tap(ARR); key(FUNC, 0)
        rt.run(ms=300)
        check(hk[ARRTOG] == 0 and rd(0x460D1AEC, 4) == 0 and state()["open"] == 1,
              f"open: [FUNC]+[ARR] does nothing (stock's toggle entered {hk[ARRTOG]}x, arranger {rd(0x460D1AEC, 4)})")
        key(FUNC, 1); tap(PTN); tap(BANK); key(FUNC, 0)
        rt.run(ms=300)
        check(hk[0x40083450] == 0 and hk[0x4007C0D0] == 0 and state()["open"] == 1,
              f"open: [FUNC]+[PTN] / [FUNC]+[BANK] stay Clyps' (MKII PATTERN SETTINGS {hk[0x40083450]}x, "
              f"TRACK TRIG EDIT {hk[0x4007C0D0]}x)")
        for h_ in hs_:
            u.hook_del(h_)
        tap(NO)
        s_ = state()
        print(f"      after one [NO]: open {s_['open']} showwin 0x{s_['showwin']:x} hov {rd(syms['cl_hov'], 1)}", flush=True)
        if s_["open"]:
            tap(NO)
        closed_ok("[NO]")
        u.mem_write(base_l + 4, (0x400BFC10).to_bytes(4, "big"))    # back to the MKI's
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        main_call_r(0x4003146C, args=(0,))

    print(f"\nscreens: {shots}")
    print("VERDICT:", "PASS" if not fails else f"FAIL ({len(fails)}): " + "; ".join(fails))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
