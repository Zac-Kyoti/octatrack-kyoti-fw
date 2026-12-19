#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
CLYPS' octabam form: loads with sound keep the machine lists' limits (tools/clyps/patch_clyps.s cl_mcgate, after
cl_bpgate). Route A (refs/octabam's emu_rtos, real key events through stock's set_key_state, transport stopped), a
real exported project (OT DEMO) loaded. A machine track is made in RAM as the lists leave it: the machine byte FLEX
and the machine's signature at Part + 0x3c + 30 * track (HOOKS MACHINE_SIGS: 'T' 'B' 1, 'W' 'V' 1, 'C' 'X' 1), in
the bank's Part and its SRAM copy; a pattern's Part link as the PART menu sets it (trailer +0x8e57). No file is
edited.

--mode all (remixes/test/clyps-machines: OCTA303 + WAVE CF + CX OSC):
  setup     the playing Part P: T1 OCTA303, T2 WAVE CF. Slot q (another pattern) linked to another Part Q: T3
            OCTA303, T4 CX OSC, T5 OCTA303.
  single    T3, [FUNC] + trig q: refused (P would hold three) -- T3's sequence and slice unchanged, nothing cued,
            no confirmation flash, ONE toast MACHINE LIMIT
  group     a [CUE] group T3 + T6 (T6 alone would land), [CUE] + [FUNC] + trig q: refused whole, ONE toast
  seq       T3, trig q (the sequence alone): lands, no toast
  cx        T4, [FUNC] + trig q: brings a CX OSC -- the lists allow it (CX OSC's list has its own limit): lands
  cxmax     CX OSC's limit lowered to 1 in RAM (ml_limits[0]); T8 a CX OSC in Q; T8, [FUNC] + trig q: refused, ONE
            toast MACHINE LIMIT (the lists' own message, octabam #1380); the limit put back
  under     T2 back to FLEX; T5, [FUNC] + trig q: T1 + T5 = two: lands, no toast
  temp      outside CLYPS: T6 a WAVE CF, TRACK 6 + [YES]; T6 FLEX again and T7 an OCTA303 (T1, T5, T7: the fixture
            already holds three, the gate only refuses a load that brings one); TRACK 6 + [NO] (the temp reload,
            FULL): refused -- T6 stays FLEX, no TEMP TRK RELOADED, ONE toast
  wait      the transport marked running (RUNNING = 1; route A runs no sequencer, so a load waits): P holds T1 only;
            T3, [FUNC] + trig q waits (no toast); T2 made a WAVE CF in RAM as the list's commit would; the next UI
            message (a [FUNC] tap): the waiting load goes (cl_mcwait), T3 unchanged, ONE toast, CLYPS' two lines
            "T3 LOAD CANCELLED" / "MACHINE LIMIT" (cl_toast2; the list's pick stays)
  after     (octabam #1364 item 4) while T3's load waits, before the pick: cl_mc_after(P, T3) = OCTA303's
            signature, -1 for T2 (nothing waits), for Q (not the Part they land in) and for a MIDI track, every
            other register kept; the machines' counts: o3_nsigned / wc_nsigned(P, T2) = 2 (T1 now + T3 once
            it lands: a pick on T2 is refused), (P, T3) = 1 (a load waits for T3 itself: the Part now decides)
  tick      T2 FLEX, T3's load waits again; T2 a WAVE CF; cl_wguard(1) called as the wrap calls it (before any UI
            message): the load goes, cl_wref = T3, no toast from the tick; the next UI message shows it, ONE toast
  card      stopped: T3 saved an OCTA303, now FLEX; [BANK] + [TRACK 3] (P T1 + T3 = two): nothing shown at the
            press, then the header, flash and "T3 FULL" / "RELOADED FROM PROJ"; with T2 a WAVE CF (three):
            MACHINE LIMIT alone
  off       running; T2 a WAVE CF, q's T2 plain FLEX; T2, [FUNC] + trig q waits (it takes the WAVE CF off):
            cl_mc_after(P, T2) = 0 (not a machine); o3_nsigned(P, T6) = 2 (the Part now: T1 + T2) although
            the Part once it lands holds one; [FUNC] + [NO] cancels it
--mode o3 (CLYPS + OCTA303 alone): single only, the toast MACHINE LIMIT.
--mode sw (remixes/test/clyps-sawww: CLYPS + SAWWW, which CLYPS has no rule of its own for: it asks HOOKS'
  mc_admit_track): single, the toast SAWWW's own (sw_maxmsg); under, one SAWWW in P: T3's load lands, no toast.
--mode none (remixes/test/clyps: no machine): single only, it LANDS with no toast (the weak references are 0).

    python3 tools/check_clyps_machines.py IMAGE RUNTIME_ELF --mode all|o3|sw|none [--loader-elf LOADER_ELF]

--loader-elf: route A's boot stops a loop that stays within 64 bytes for 4 bursts of 500,000 instructions with
almost no writes (emu_bringup.boot). octabam's loader hashing a large appended payload (hashloop) is such a loop;
with this option bursts inside hashloop count as progress, for this process only (refs/octabam is not edited).
"""
import argparse, collections, os, pathlib, shutil, subprocess, sys, types

ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
SET_KEY, NOTIFY = 0x40031734, 0x4005A2B8
UI_TAIL = 0x40062D1C                              # the UI task's message loop tail (cl_uitail)
RUNNING = 0x800065B8                              # long: 1 while the transport runs (patch_clyps.s RUNNING)
BLOB, BANKSTRIDE, PATSTRIDE, TRAC_A, PART_OFF, PARTSZ, SRAM_PART = 0x400E21E0, 0x9B340, 0x8ED8, 0x91A, 0x8ED80, 0x18B2, 0x100A4ECE
PTN, BANK, YES, NO, FUNC, CUE = 0x2E, 0x2F, 0x31, 0x32, 0x2D, 0x2A
SIG = {"TB": b"TB\x01", "WV": b"WV\x01", "CX": b"CX\x01", "SW": b"SW\x01"}
SLA = [(0x000, 1, 1, 1, 0), (0x008, 1, 1, 1, 0), (0x012, 2, 2, 1, 0), (0x022, 1, 1, 1, 0),
       (0x02A, 30, 30, 1, 0), (0x1DA, 30, 30, 1, 0), (0x11A, 24, 24, 1, 0), (0x2F2, 30, 30, 1, 0),
       (0x2CA, 5, 5, 1, 0), (0x602, 12, 12, 1, 0), (0x662, 32, 32, 16, 0x100), (0x1662, 1, 1, 16, 10),
       (0x1702, 16, 16, 1, 0), (0x1782, 2, 2, 1, 0)]


def syms(elf):
    out = {}
    for line in subprocess.run(["m68k-elf-nm", elf], capture_output=True, text=True, check=True).stdout.splitlines():
        f = line.split()
        if len(f) == 3:
            out[f[2]] = int(f[0], 16)
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("elf")
    ap.add_argument("--mode", choices=("all", "o3", "sw", "none"), default="all")
    ap.add_argument("--project", default="~/Desktop/OT Backup/KYOTI/OT DEMO")
    ap.add_argument("--name", default="OT DEMO")
    ap.add_argument("--loader-elf")
    a = ap.parse_args(argv)
    image = str(pathlib.Path(a.image).resolve())
    sy = syms(str(pathlib.Path(a.elf).resolve()))
    cl = {k: sy[k] for k in ("cl_bpno", "cl_cue", "cl_flk", "cl_grp", "cl_open", "cl_svalid", "cl_xc",
                             "cl_mc_after", "cl_cuef", "cl_wguard", "cl_wref", "cl_mcwait",
                             "cl_toast2", "cl_rqdef", "cl_hov", "cl_hovb", "cl_ctoast")}
    project = str(pathlib.Path(a.project).expanduser().resolve())
    loader = str(pathlib.Path(a.loader_elf).resolve()) if a.loader_elf else None

    os.chdir(OCTABAM)
    sys.path.insert(0, str(OCTABAM / "tools"))
    import toolpath  # noqa: F401
    sys.path.insert(0, str(OCTABAM / "tools" / "emu"))
    import emu_rtos as er
    if loader:
        lo = syms(loader)["hashloop"]

        class _Window(collections.deque):      # the boot's stall window, blind to the loader's hash loop
            def append(self, x):
                if not lo <= x[0] < lo + 64:
                    super().append(x)
        shim = types.ModuleType("collections")
        shim.__dict__.update(collections.__dict__)
        shim.deque = _Window
        er.eb.collections = shim
    tree = f"out/_emu_clyps_machines_{os.getpid()}"
    card, staged = er.stage_project(project, "OCTABAM", a.name, tree=tree)
    r, rt = er.attach(image, card, ips=3990.0, pit_clock_hz=264e6, quantum=4096, step_quantum=32, tick=True)
    if not rt.gate_m6a()[0]:
        rt.run(ms=1000, until=lambda x: x.gate_m6a()[0])
    bank = rt.load_project_live("OCTABAM", staged, run_ms=6000)[3]
    u = rt.uc
    rd = lambda ad, n: int.from_bytes(bytes(u.mem_read(ad, n)), "big")
    wr = lambda ad, v, n=1: u.mem_write(ad, v.to_bytes(n, "big"))
    notes = []

    def on_notify(uc, ad, sz, ud):                # NOTIFY(text, duration): every toast, its text
        notes.append(rd(u.reg_read(er.eb.UC_M68K_REG_A7) + 4, 4))
    u.hook_add(er.eb.UC_HOOK_CODE, on_notify, begin=NOTIFY, end=NOTIFY)
    toasts2 = []

    def cstr(ad):
        return bytes(u.mem_read(ad, 32)).split(b"\0")[0].decode("latin-1")

    def on_toast2(uc, ad, sz, ud):                # cl_toast2(lines[], n): CLYPS' block toast, its lines
        sp = u.reg_read(er.eb.UC_M68K_REG_A7)
        lines, n = rd(sp + 4, 4), rd(sp + 8, 4)
        toasts2.append([cstr(rd(lines + 4 * i, 4)) for i in range(n)])
    u.hook_add(er.eb.UC_HOOK_CODE, on_toast2, begin=cl["cl_toast2"], end=cl["cl_toast2"])
    tails = [0]

    def on_tail(uc, ad, sz, ud):                  # the UI loop's tail (cl_uitail's site): route A's key path?
        tails[0] += 1
    u.hook_add(er.eb.UC_HOOK_CODE, on_tail, begin=UI_TAIL, end=UI_TAIL)

    def ui_message():
        """a [FUNC] tap; route A's key events (set_key_state from main) may not pass the UI loop's tail: then
        cl_mcwait is called as that tail calls it"""
        t0 = tails[0]
        tap(FUNC)
        print(f"   (the UI loop's tail ran {tails[0] - t0}x for the tap)")
        if tails[0] == t0:
            rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
            main_call_r(cl["cl_mcwait"])

    def main_call_r(addr, args=(), budget=600000):
        sp0 = u.reg_read(er.eb.UC_M68K_REG_A7)
        r_ = rt.call_as_main(addr, args=args, budget=budget)
        u.reg_write(er.eb.UC_M68K_REG_A7, sp0)
        return r_

    R = er.eb
    REGS = [getattr(R, f"UC_M68K_REG_D{i}") for i in range(8)] + [getattr(R, f"UC_M68K_REG_A{i}") for i in range(7)]

    def reg_call(fn, a0, d0):
        """fn(a0, d0) -> d0 (a register routine), from main's idle slot: every other register marked before and
        checked after; main's own registers put back"""
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        saved = [u.reg_read(r_) for r_ in REGS]
        marks = {r_: 0x5A000000 + 0x100 * i for i, r_ in enumerate(REGS)}
        marks[R.UC_M68K_REG_A0], marks[R.UC_M68K_REG_D0] = a0, d0
        for r_, v in marks.items():
            u.reg_write(r_, v)
        out = main_call_r(fn) & 0xFFFFFFFF
        kept = all(u.reg_read(r_) & 0xFFFFFFFF == v for r_, v in marks.items() if r_ != R.UC_M68K_REG_D0)
        for r_, v in zip(REGS, saved):
            u.reg_write(r_, v)
        return out, kept

    def key(code, ev, settle=60):
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        if ev and 0x10 <= code <= 0x17:
            u.mem_write(0x460D5DE0, (100).to_bytes(4, "big"))   # diag_clyps_ui: route A's TRACK double-tap timer
        main_call_r(SET_KEY, args=(code, ev), budget=4_000_000)
        rt.run(ms=settle)

    def tap(code):
        key(code, 1)
        key(code, 0)

    act = rd(0x800065BE, 1)
    bankb = BLOB + bank * BANKSTRIDE
    partidx = lambda pat: rd(bankb + pat * PATSTRIDE + 0x8E57, 1) & 3
    partof = lambda pat: bankb + PART_OFF + partidx(pat) * PARTSZ
    rec = lambda pat, t: bytes(u.mem_read(bankb + pat * PATSTRIDE + t * TRAC_A, TRAC_A))

    def pslice(t, base):
        out = b""
        for off, stride, size, count, step in SLA:
            o = off + stride * t
            for _ in range(count):
                out += bytes(u.mem_read(base + o, size))
                o += step
        return out

    def sigof(base, t):
        if rd(base + 0x22 + t, 1) != 1:
            return None
        s = bytes(u.mem_read(base + 0x3C + 30 * t, 3))
        return next((k for k, v in SIG.items() if v == s), None)

    def make(pat, t, kind):
        """track t of pattern pat's Part a machine (kind 'TB' / 'WV' / 'CX') or a plain FLEX track (None)"""
        for base in (partof(pat), SRAM_PART + partidx(pat) * PARTSZ):
            wr(base + 0x22 + t, 1)
            u.mem_write(base + 0x3C + 30 * t, SIG[kind] if kind else bytes(3))
    toasts = lambda: list(notes)
    fails = []

    def check(cond, what):
        print(f"   {'ok  ' if cond else 'FAIL'} {what}")
        if not cond:
            fails.append(what)

    def one_toast(before, want, what):
        new = [cstr(x) for x in notes[len(before):]]
        check(new == [want], f"{what}: exactly one toast, {want!r} (NOTIFY texts {new})")

    rt.run(ms=300)
    tap(NO)                                       # the SET DATE/TIME dialog (diag_clyps_ui)
    rt.run(ms=200)
    print(f"mode {a.mode}; bank {bank}, playing pattern {act} (Part {partidx(act) + 1})")
    check(rd(0x46C82456, 4) == bankb, "the UI bank is the playing bank")
    q = next(x for x in range(16) if x != act and all(rec(x, t) != rec(act, t) for t in (2, 4, 5)))
    wr(bankb + q * PATSTRIDE + 0x8E57, (partidx(act) + 1) & 3)
    P, Q = partof(act), partof(q)
    print(f"slot q = pattern {q + 1} (Part {partidx(q) + 1}); the playing Part {partidx(act) + 1}")
    K = "SW" if a.mode == "sw" else "TB"          # --mode sw: SAWWW, a machine CLYPS has no rule of its own for
    make(act, 0, K)
    make(act, 1, "WV" if a.mode == "all" else K)
    make(q, 2, K)
    make(q, 3, "CX")
    make(q, 4, K)
    check(sigof(P, 0) == K and sigof(P, 1) in ("WV", K) and sigof(Q, 2) == K, "setup: P holds two, Q's T3 one")

    def opened():
        key(PTN, 1); key(BANK, 1); key(BANK, 0); key(PTN, 0)
        return rd(cl["cl_open"], 1) == 1

    # ---- single
    print("single: T3, [FUNC] + trig q")
    tap(0x12)
    check(opened() and rd(0x80000000, 1) == 2, "Clyps open on T3")
    r3, s3, n0 = rec(act, 2), pslice(2, P), toasts()
    key(FUNC, 1); tap(q); key(FUNC, 0)
    if a.mode == "none":
        check(rec(act, 2) == rec(q, 2) and sigof(P, 2) == K, "no machine in the remix: T3 landed with q's slice")
        check(len(notes) == len(n0), "no toast")
        shutil.rmtree(OCTABAM / tree, ignore_errors=True)
        print(f"{'ALL GOOD' if not fails else 'FAILED: ' + '; '.join(fails)}")
        return 1 if fails else 0
    # the refusing machine's own message (mc_admit_track): OCTA303 / WAVE CF / CX OSC say MACHINE LIMIT (#1380);
    # SAWWW its own sw_maxmsg, read from the image
    want = cstr(sy["sw_maxmsg"]) if a.mode == "sw" else "MACHINE LIMIT"
    check(rec(act, 2) == r3 and pslice(2, P) == s3 and sigof(P, 2) is None, "T3's sequence and Part slice unchanged")
    check(rd(cl["cl_cue"] + 4, 2) == 0xFFFF and rd(cl["cl_bpno"], 1) == 1, "nothing cued for T3; cl_bpno set")
    check(all(rd(cl["cl_xc"] + 4 * k, 4) == 0xFFFFFFFF for k in range(16)), "cl_exec's codes all cleared")
    check(rd(cl["cl_flk"], 1) == 0, "no load confirmation flash")
    one_toast(n0, want, "MACHINE LIMIT")
    if a.mode == "sw":
        print("under: T2 FLEX (P holds one SAWWW); T3, [FUNC] + trig q")
        make(act, 1, None)
        n0 = toasts()
        key(FUNC, 1); tap(q); key(FUNC, 0)
        check(rec(act, 2) == rec(q, 2) and sigof(P, 2) == "SW", "two SAWWW: T3 landed with q's slice")
        check(len(notes) == len(n0), "no toast")
    if a.mode in ("o3", "sw"):
        shutil.rmtree(OCTABAM / tree, ignore_errors=True)
        print(f"{'ALL GOOD' if not fails else 'FAILED: ' + '; '.join(fails)}")
        return 1 if fails else 0
    # ---- group
    print("group: [CUE] T3 + T6, [CUE] + [FUNC] + trig q")
    r6, s6 = rec(act, 5), pslice(5, P)
    key(CUE, 1); tap(0x12); tap(0x15); key(CUE, 0)
    check(rd(cl["cl_grp"], 2) == 0x24, f"the group T3 + T6 (0x{rd(cl['cl_grp'], 2):x})")
    n0 = toasts()
    key(CUE, 1); key(FUNC, 1); tap(q); key(FUNC, 0); key(CUE, 0)
    check(rec(act, 2) == r3 and pslice(2, P) == s3 and rec(act, 5) == r6 and pslice(5, P) == s6,
          "T3 AND T6 unchanged (T6 alone would land: refused whole)")
    check(rd(cl["cl_cue"] + 4, 2) == 0xFFFF and rd(cl["cl_cue"] + 10, 2) == 0xFFFF, "nothing cued")
    one_toast(n0, want, "the group")
    tap(CUE)                                      # a [CUE] tap hides the Multi, Clyps stays
    check(rd(cl["cl_grp"], 2) == 0 and rd(cl["cl_open"], 1) == 1, "[CUE] tap: the group hidden, Clyps open")
    # ---- seq
    print("seq: T3, trig q (sequence only)")
    tap(0x12)
    n0 = toasts()
    tap(q)
    check(rec(act, 2) == rec(q, 2) and pslice(2, P) == s3 and sigof(P, 2) is None, "T3 has q's sequence, its slice kept")
    check(len(notes) == len(n0), "no toast")
    # ---- cx
    print("cx: T4, [FUNC] + trig q (brings a CX OSC)")
    tap(0x13)
    n0 = toasts()
    key(FUNC, 1); tap(q); key(FUNC, 0)
    check(sigof(P, 3) == "CX" and rec(act, 3) == rec(q, 3), "T4 landed as a CX OSC with q's sequence")
    check(len(notes) == len(n0), "no toast")
    # ---- cxmax
    print("cxmax: ml_limits[0] = 1; T8 a CX OSC in Q; T8, [FUNC] + trig q")
    lim = rd(sy["ml_limits"], 1)
    wr(sy["ml_limits"], 1)
    make(q, 7, "CX")
    tap(0x17)
    r8, s8, n0 = rec(act, 7), pslice(7, P), toasts()
    key(FUNC, 1); tap(q); key(FUNC, 0)
    check(rec(act, 7) == r8 and pslice(7, P) == s8, "T8 unchanged")
    one_toast(n0, want, "CX OSC")
    wr(sy["ml_limits"], lim)
    # ---- under
    print("under: T2 FLEX; T5, [FUNC] + trig q (T1 + T5 = two)")
    make(act, 1, None)
    make(act, 3, None)
    tap(0x14)
    n0 = toasts()
    key(FUNC, 1); tap(q); key(FUNC, 0)
    check(sigof(P, 4) == "TB" and sigof(P, 0) == "TB" and rec(act, 4) == rec(q, 4), "T5 landed as an OCTA303")
    check(len(notes) == len(n0), "no toast")
    tap(NO)
    check(rd(cl["cl_open"], 1) == 0, "Clyps closed")
    # ---- temp
    print("temp: T6 a WAVE CF, TRACK 6 + [YES]; T6 FLEX, T7 an OCTA303; TRACK 6 + [NO]")
    make(act, 5, "WV")
    key(0x15, 1); tap(YES); key(0x15, 0)
    check(rd(cl["cl_svalid"] + 5, 1) == 1, "T6 temp-saved")
    make(act, 5, None)
    make(act, 6, "TB")
    r6, s6, n0 = rec(act, 5), pslice(5, P), toasts()
    key(0x15, 1); tap(NO); key(0x15, 0)
    check(rec(act, 5) == r6 and pslice(5, P) == s6 and sigof(P, 5) is None, "T6 unchanged (FLEX)")
    one_toast(n0, want, "the temp reload (no TEMP TRK RELOADED)")
    # ---- wait: a load with its sound waits; a machine chosen in the list meanwhile
    print("wait: running; T3, [FUNC] + trig q waits; T2 a WAVE CF (the list); the next UI message")
    for t in (1, 4, 6):
        make(act, t, None)                        # P: T1 only
    wr(RUNNING, 1, 4)
    check(opened(), "Clyps open")
    tap(0x12)
    r3, s3, n0 = rec(act, 2), pslice(2, P), toasts()
    key(FUNC, 1); tap(q); key(FUNC, 0)
    check(rd(cl["cl_cue"] + 4, 2) != 0xFFFF and rd(cl["cl_cuef"] + 2, 1) == 1 and rec(act, 2) == r3,
          "T3's load with its sound waits")
    check(len(notes) == len(n0), "no toast")
    # ---- after: the machines' counts ask CLYPS while T3's load waits (octabam #1364 item 4)
    print("after: cl_mc_after and the machines' counts while T3's load (an OCTA303 from q) waits")
    for (base, t, wantv, what) in ((P, 2, 0x54420100, "T3: OCTA303's signature, TB 1 then 0"),
                                   (P, 1, 0xFFFFFFFF, "T2: -1, nothing waits for it"),
                                   (Q, 2, 0xFFFFFFFF, "T3 of Q: -1, the loads land in P only"),
                                   (P, 9, 0xFFFFFFFF, "a MIDI track: -1")):
        got, kept = reg_call(cl["cl_mc_after"], base, t)
        check(got == wantv and kept, f"cl_mc_after {what} (0x{got:08x}, other registers kept: {kept})")
    for fn in ("o3_nsigned", "wc_nsigned"):
        got, _ = reg_call(sy[fn], P, 1)
        check(got == 2, f"{fn}(P, T2) = 2: T1 now + T3 once it lands, a pick on T2 refused ({got})")
        got, _ = reg_call(sy[fn], P, 2)
        check(got == 1, f"{fn}(P, T3) = 1: a load waits for T3 itself, the Part now decides ({got})")
    make(act, 1, "WV")
    n0, n2 = toasts(), len(toasts2)
    ui_message()
    check(rd(cl["cl_cue"] + 4, 2) == 0xFFFF, "the waiting load went")
    check(rec(act, 2) == r3 and pslice(2, P) == s3 and sigof(P, 2) is None, "T3 unchanged")
    WANT = ["T3 LOAD CANCELLED", want]
    check(len(notes) == len(n0) and toasts2[n2:] == [WANT],
          f"at once, exactly one toast, CLYPS' two lines ({toasts2[n2:]}, NOTIFY {len(notes) - len(n0)})")
    # ---- tick: the sequencer tick's net, a change no UI message has followed yet
    print("tick: T2 FLEX; T3's load waits; T2 a WAVE CF; cl_wguard(1)")
    make(act, 1, None)
    key(FUNC, 1); tap(q); key(FUNC, 0)
    check(rd(cl["cl_cue"] + 4, 2) != 0xFFFF, "T3's load waits again")
    make(act, 1, "WV")
    rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
    n0, n2 = toasts(), len(toasts2)
    u.reg_write(er.eb.UC_M68K_REG_D0, 1)
    main_call_r(cl["cl_wguard"])
    check(rd(cl["cl_cue"] + 4, 2) == 0xFFFF and rd(cl["cl_wref"], 2) == 0x04,
          f"the tick dropped it, cl_wref = T3 (0x{rd(cl['cl_wref'], 2):x})")
    check(len(notes) == len(n0) and len(toasts2) == n2, "no toast from the tick")
    ui_message()
    check(len(notes) == len(n0) and toasts2[n2:] == [WANT],
          f"its message at the next UI message: the same two lines ({toasts2[n2:]})")
    check(rd(cl["cl_wref"], 2) == 0 and rec(act, 2) == r3 and sigof(P, 2) is None, "cl_wref cleared, T3 unchanged")
    # ---- off: a waiting load that takes a machine off -- the Part now still counts
    print("off: T2 a WAVE CF, q's T2 plain FLEX; T2, [FUNC] + trig q waits")
    make(q, 1, None)
    tap(0x11)
    key(FUNC, 1); tap(q); key(FUNC, 0)
    check(rd(cl["cl_cue"] + 2, 2) != 0xFFFF and rd(cl["cl_cuef"] + 1, 1) == 1 and sigof(P, 1) == "WV",
          "T2's load with its sound waits, T2 still a WAVE CF")
    got, kept = reg_call(cl["cl_mc_after"], P, 1)
    check(got == 0 and kept, f"cl_mc_after(P, T2) = 0: it lands as no machine (0x{got:08x})")
    got, _ = reg_call(sy["o3_nsigned"], P, 5)
    check(got == 2, f"o3_nsigned(P, T6) = 2: the Part now (T1 + T2), though once it lands it holds one ({got})")
    key(FUNC, 1); tap(NO); key(FUNC, 0)
    check(rd(cl["cl_cue"] + 2, 2) == 0xFFFF and sigof(P, 1) == "WV", "[FUNC] + [NO]: cancelled, T2 a WAVE CF")
    wr(RUNNING, 0, 4)
    # ---- card: a FULL reload from the project (stopped) -- its flash, header and toast wait for the read and its
    # check (cl_rqdef); refused, the limit's message alone (the author, 2026-12-05). Route A presses keys from the
    # main task, so the job and its end would run INSIDE the press; on the unit the press is the UI task's own and
    # its end is handled after it: the job's post (RL_JOBPOST) is held back during the press and made after it.
    JOBPOST, held, hold = 0x40022778, [], [False]

    def on_post(uc, ad, sz, ud):
        if hold[0]:
            sp = u.reg_read(er.eb.UC_M68K_REG_A7)
            held.append(rd(sp + 4, 4))
            u.reg_write(er.eb.UC_M68K_REG_PC, rd(sp, 4))
            u.reg_write(er.eb.UC_M68K_REG_A7, sp + 4)
    u.hook_add(er.eb.UC_HOOK_CODE, on_post, begin=JOBPOST, end=JOBPOST)

    def card_press(code):
        hold[0] = True
        key(BANK, 1)
        key(code, 1, settle=0)
        hold[0] = False
        at = (rd(cl["cl_rqdef"], 1), rd(cl["cl_hov"], 1), rd(cl["cl_flk"], 1), rd(cl["cl_ctoast"], 1), len(held))
        while held:
            main_call_r(JOBPOST, args=(held.pop(0),))
        rt.run(ms=6000)
        key(code, 0)
        key(BANK, 0)
        return at

    def worker(fn, ms):
        rt.run(until=lambda x: x.pc == er.MAIN_SPIN)
        main_call_r(fn, budget=600000)
        rt.run(ms=ms)
    print("card ok: T3 an OCTA303 (P: T1 + T3); SAVE PROJECT; T3 FLEX; [BANK] + [TRACK 3]")
    make(act, 1, None)
    make(act, 2, "TB")
    worker(0x40022850, 8000)                      # SAVE PROJECT
    make(act, 2, None)
    if rd(cl["cl_open"], 1) != 1:
        opened()
    tap(0x12)
    n0, n2 = toasts(), len(toasts2)
    at = card_press(0x12)
    check(at == (1, 0, 0, 0, 1), f"at the press: no flash, header or toast; the read to come (cl_rqdef) {at}")
    check(sigof(P, 2) == "TB", "T3 an OCTA303 again, from the card")
    check(rd(cl["cl_rqdef"], 1) == 0 and rd(cl["cl_hov"], 1) == 4 and rd(cl["cl_flk"], 1) != 0,
          "read and passed: the PROJ TRK FULL header and the slot flash now")
    check(toasts2[n2:] == [["T3 FULL", "RELOADED FROM PROJ"]] and len(notes) == len(n0), f"... and its toast ({toasts2[n2:]})")
    print("card refused: T3 FLEX, T2 a WAVE CF (P: T1 + T2); [BANK] + [TRACK 3] (the card's T3 an OCTA303: three)")
    make(act, 2, None)
    make(act, 1, "WV")
    rt.run(ms=300)
    wr(cl["cl_hov"], 0, 1)                        # card ok's header ends on the UI tick (cl_hovtick), which route A
    wr(cl["cl_hovb"], 0, 1)                       # does not run: its time is up here
    n0, n2 = toasts(), len(toasts2)
    at = card_press(0x12)
    check(at[:4] == (1, 0, 0, 0), f"at the press: nothing shown {at}")
    check(sigof(P, 2) is None and sigof(P, 1) == "WV", "T3 still FLEX")
    one_toast(n0, want, "MACHINE LIMIT")
    check(rd(cl["cl_rqdef"], 1) == 0 and rd(cl["cl_hov"], 1) != 4 and rd(cl["cl_flk"], 1) == 0 and toasts2[n2:] == [],
          f"no flash, no PROJ TRK FULL header, no card toast ({toasts2[n2:]})")
    shutil.rmtree(OCTABAM / tree, ignore_errors=True)
    print(f"{'ALL GOOD' if not fails else 'FAILED: ' + '; '.join(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
