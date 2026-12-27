#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
VARISPEED / VARISPEED_EMUS -- QUAN on entering VARI (VARIG2), through the REAL panel in ot_emu.

The author's rule (2026-11-19): QUAN is ALWAYS 1/1 when a track goes to VARI, unless that track
had QUAN set to something else, left VARI and came back (then it shows that value). PTCH comes
back unchanged when the track leaves VARI.

Every case boots a real hardware export (OTDEMO: T1-T7 FLEX, part 1; MMTESTDT: T1-T8 STATIC,
part 0), sets its starting bytes by runtime pokes after the load, then drives the panel with a
live script (SRC SETUP opened with [SRC] twice, TSTR turned with encoder E, QUAN with encoder
A, the page closed with [SRC]), and reads the Part block, the live bytes and the screen at the
end. Nothing is written to a project file but by the firmware itself (the SAVE / RELOAD case
saves through the PROJECT menu onto a copy of the card).

    python3 tools/varispeed_quan_entry_test.py IMAGE [--only a,b] [--jobs N] [--out DIR]

IMAGE: a VARISPEED or VARISPEED_EMUS unit / feature image, or a KYOTI image (rp_prev is found
from the unit's ratio table). The emulator: VEM_EMU, else out/emu/octabam/out/emu/ot_emu.

Cases (T1 unless said; PTCH raw 64 = 0, 76 = +12, 59 = -5; QUAN 64 = 1/1, 79 = 5/4, 109 = 3/2):
  ptch0       PTCH 0 -> VARI: QUAN 1/1; PTCH parked (64)
  p12         PTCH +12 -> VARI: QUAN 1/1, PTCH parked (76); back to BEAT: PTCH +12, QUAN 1/1
              remembered (0x80 | 64)
  m5          PTCH -5 -> VARI: QUAN 1/1; back to BEAT: PTCH -5
  mem32       PTCH +12 -> VARI -> QUAN 3/2 -> BEAT -> VARI: QUAN 3/2 again, PTCH +12 parked; the
              switch drawn on 3/2
  legacy      a park an older build left off VARI (76, no bit 7: the 5/4 the author saw) -> VARI:
              QUAN 1/1
  forgot      SRC SETUP open, rp_prev forgotten (as a Part apply / reload / another Part does)
              before TSTR goes to VARI: QUAN 1/1 (FINAL: the PTCH value read as QUAN, 5/4)
  stale       a track already on VARI (QUAN 1/1, PTCH +12 parked) whose rp_prev says off VARI
              (a poll missed): the rule holds, QUAN 1/1 (FINAL: 5/4)
  auto        TSTR AUTO, the sample's TIMESTRETCH set to VARI (the gate opens without a TSTR
              edit), rp_prev forgotten first: QUAN 1/1, PTCH parked
  partsw      Part 1 (the playing one) T1 not VARI (PTCH +12); Part 0 T1 TSTR VARI over PTCH +12
              (a Part whose bytes never entered VARI): pattern 1 (Part 0) brings T1 onto VARI:
              QUAN 1/1 there, PTCH +12 parked; back to pattern 5: PTCH +12, not VARI
  st_p12      STATIC (MMTESTDT, part 0): as p12
  st_mem32    STATIC: as mem32
  reload      mem32's end state, SAVE PROJECT, RELOAD PROJECT: QUAN 3/2, PTCH +12 parked
  power       mem32's end state, then a power cycle (CS1 kept): QUAN 3/2, PTCH +12 parked
  midi        p12 on T1, then the MIDI page and a MIDI track key: every Part byte but T1's four
              (PTCH slot, VP, VM, TSTR; VARISPEED_EMUS: + TSNS) as loaded -- the MIDI tracks' and the
              other tracks'
VRG3 (2026-11-19: VARISPEED's bytes moved out of NEIGHBOR's into four of its own -- VP_m = THRU page 1
slot 2 / 5, VM_m = THRU's / NEIGHBOR's slot byte; "park" below is VP, the remembered QUAN is in VM):
  mem_reload  QUAN 3/2, BEAT, SAVE + RELOAD PROJECT (the bank load path and stock's Part validator, which
              zeroed VARIG2's bit-7 memory): off VARI VM still remembers 3/2; VARI again: 3/2, PTCH parked
  mem_power   the same across a power cycle (CS1 kept)
  final_vari  a project saved by the last NEIGHBOR-park build (VARISPEED / VARISPEED_EMUS FINAL 9b2e35a, 2026-10-23;
              KYOTI V1.6 / V1.7 carry it: tools/varispeed_old_final.py) on VARI, QUAN 3/2: loaded
              here its NEIGHBOR park moves into VP (NEIGHBOR cleared); BEAT: PTCH +12; VARI again: 3/2
  final_off   the same saved off VARI (that build leaves a value in its park): VARI enters at 1/1
octabam#1337 (2026-12-01: rp_migrate wrote 0x50 over every octabam machine's signature but BLACKPYRAMIDS_303's):
  sig_keep    T1 signed 'W','V',1 (WAVE's) in NEIGHBOR page 1, first sight: all six bytes kept
  bc_mark     bytes like a V1.8BC FINAL park over BLACKPYRAMIDS_303's mark (byte 0 20, parked knobs behind):
              all six bytes kept (the V1.8BC repair was dropped, the author 2026-12-02)
  sig_static  a STATIC track (MMTESTDT T1) carrying 'W','V',1 (a stock chooser or a SRC page paste changed the
              type and left the signature): all six bytes kept (rp_bpt keeps off FLEX tracks only)
  mc_trip     octabam's MACHINES byte writes, poked (machines.c sign_one: the signature + WAVE's 12 defaults over
              FLEX's knobs; unsigning clears the signature only): FLEX on VARI (PTCH +12) -> WAVE: VARISPEED writes
              nothing (WAVE's knobs, VP / VM as they were) -> FLEX again: the exit, PTCH +12 back, QUAN 1/1 remembered
  mc_trip4    the same with WAVE's COMP 4 left in FLEX's TSTR byte: FLEX comes back on VARI, PTCH +12 still parked
rp_bpm (2026-12-02, Sam's PR #7: VARI's gate keeps off only the machines the remix carries, octabam HOOKS'
mc_all_sigs). Our builds have no table, so these poke one (the cave's last bytes) and point rp_bpm's weak
reference at it. T1 (OTDEMO part 1) FLEX signed 'W','V',1 with WAVE's knobs, knob 1 (FLEX's PTCH byte) 90:
  orphan_keep   table TB only (WAVE absent), COMP 0: nothing written, the signature stays
  present_vari  table TB, WV, COMP 4 (= TSTR VARI): nothing written (WAVE is the remix's)
  orphan_vari   table TB only, COMP 4: VARI engages (plain FLEX, as intended): knob 1 -> QUAN 1/1 (64), 90 parked;
                then the table gains WV (the project back on a remix with WAVE): what stays (reported)
"""
import argparse, concurrent.futures as cf, json, os, pathlib, shutil, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EMU = pathlib.Path(os.environ.get("VEM_EMU", ROOT / "out/emu/octabam/out/emu/ot_emu"))
CARDS = ROOT / "out/vem/img"
sys.path.insert(0, str(ROOT / "out/emu/octabam/tools/emu"))
DB, PSTRIDE, SHADOW = 0x400e21e0, 0x18b2, 0x100a4ece
O_P1, O_P2, O_MACH, O_SLOT5 = 0x2a, 0x1da, 0x22, 0x2ca
LIVE_P1, BASE_W = 0x80000810, 0x80000a50
SET_STATIC, SET_FLEX, SET_STRIDE = 0x100d5b30, 0x100b14f0, 0x448
# VRG3: VARISPEED's own bytes -- VP_m (THRU page 1 slots 2 / 5: STATIC's / FLEX's PTCH park) and VM_m (THRU's /
# NEIGHBOR's slot byte: off VARI the remembered QUAN + 1, [EMUS: the EMUS stop + 1 << 4]; on VARI [EMUS: the TSNS])
VP = {0: 14, 1: 17}
VM = {0: 2, 1: 3}                   # + O_SLOT5 + 5t
OLDPK = {0: 18, 1: 23}              # the park VARISPEED kept until VRG2 (NEIGHBOR page 1 bytes 0 / 5)
PROJ = {"otdemo": ("otdemo.img", "KYOTI", "OTDEMO", 1, 1), "mmtestdt": ("mmtestdt.img", "MMTESTDT", "test", 0, 0)}
K = dict(DOWN=0x20, UP=0x33, YES=0x31, NO=0x32, SRC=0x22, FUNC=0x2d, MIX=0x30, RIGHT=0x21, PTN=0x2e,
         MIDI=0x35, T1=0x10, T2=0x11, TR1=0x00, TR5=0x04)
RAT = bytes([1, 2, 2, 3, 3, 4, 4, 5, 1, 1, 5, 4, 4, 3, 3, 2, 2, 1])
LAB = ["1/2", "2/3", "3/4", "4/5", "1/1", "5/4", "4/3", "3/2", "2/1"]


def bucket(v):
    return min(8, (v + 3) // 15)


def rp_prev_of(img):
    """rp_prev: behind the ratio table (VARISPEED_EMUS: and its two 3-byte tables), 4-aligned."""
    d = img.read_bytes()
    o = 0x400d6500 - 0x40000400
    i = d.find(RAT, o, o + 0x2000)
    if i < 0:
        sys.exit(f"{img}: no VARISPEED ratio table in the classic cave")
    vem = d.find(b"SP12\0", o, o + 0x2000) >= 0
    a = 0x40000400 + i + 18 + (6 if vem else 0)
    return (a + 3) & ~3, vem


def b(a, v):
    return f"{a:#x}={v & 0xff:#x}"


class Flow:
    def __init__(self):
        self.t, self.lines = 300, []
        self.tap("NO")                   # the SET DATE/TIME dialog the emulator boots with

    def tap(self, k, dt=200):
        self.lines += [f"{self.t} key {K[k]:#x} down", f"{self.t + 80} key {K[k]:#x} up"]
        self.t += dt

    def chord(self, a, k):
        self.lines += [f"{self.t} key {K[a]:#x} down", f"{self.t + 50} key {K[k]:#x} down",
                       f"{self.t + 130} key {K[k]:#x} up", f"{self.t + 180} key {K[a]:#x} up"]
        self.t += 400

    def enc(self, n, d, cnt):
        for _ in range(cnt):
            self.lines.append(f"{self.t} enc {n} {d}")
            self.t += 100
        self.t += 200

    def wait(self, ms):
        self.t += ms

    def poke(self, items):
        self.lines.append(f"{self.t} poke {';'.join(items)}")
        self.t += 50

    def text(self):
        return "\n".join(self.lines + [f"{self.t + 800} quit"]) + "\n"

    # the page moves: SRC SETUP opens with [SRC] tapped twice (as on the unit), a third tap closes it
    def setup(self, trk):
        self.tap(trk); self.wait(300); self.tap("SRC"); self.tap("SRC")

    def close(self):
        self.tap("SRC"); self.wait(400)

    def vari(self, trk="T1"):            # select, SRC SETUP, TSTR AUTO -> VARI (four stops), close
        self.setup(trk); self.enc(4, 1, 16); self.close()

    def beat(self, trk="T1"):            # SRC SETUP, TSTR VARI -> BEAT, close
        self.setup(trk); self.enc(4, -1, 6); self.close()       # 6 detents: one stop down after the turn up

    def quan(self, steps):               # three single detents per ratio
        self.enc(0, 1 if steps > 0 else -1, 3 * abs(steps)); self.wait(300)


def part_pokes(part, t, m, ptch=None, park=None, tstr=None, live=True, old=None):
    """park: VP_m (and VM_m 0); old: an older build's NEIGHBOR park"""
    pb, sh = DB + 0x8ed80 + part * PSTRIDE, SHADOW + part * PSTRIDE
    out = []
    for off, v in ((O_P1 + 30 * t + 6 * m, ptch), (O_P1 + 30 * t + VP[m], park),
                   (O_SLOT5 + 5 * t + VM[m], None if park is None else 0), (O_P2 + 30 * t + 6 * m + 4, tstr),
                   (O_P1 + 30 * t + OLDPK[m], old)):
        if v is not None:
            out += [b(pb + off, v), b(sh + off, v)]
    if live and ptch is not None:
        out += [b(LIVE_P1 + 72 * t, ptch), b(BASE_W + 64 * t, ptch), b(BASE_W + 64 * t + 1, 0)]
    return out


TBL = 0x400d7c1c                     # a mc_all_sigs stand-in: the classic cave's last 32 bytes (zero in our builds)


def table_pokes(img, sigs, live=False):
    """octabam HOOKS' mc_all_sigs (one long per signature, a 0 long ends it), and rp_bpm's weak reference
    (move.l #mc_all_sigs,%d0: 0 in our builds) pointed at it"""
    d, o = img.read_bytes(), 0x400d6500 - 0x40000400
    pat = b"\x20\x3c\x00\x00\x00\x00\x67"
    i = d.find(pat, o, o + 0x2000)
    if i < 0 or d.find(pat, i + 1, o + 0x2000) >= 0:
        sys.exit(f"{img}: rp_bpm's table reference not found once")
    if any(d[TBL - 0x40000400:TBL - 0x40000400 + 32]):
        sys.exit(f"{img}: the cave's last 32 bytes are not free")
    out = []
    for k, v in enumerate(list(sigs) + [0]):
        out += [b(TBL + 4 * k + j, v >> (24 - 8 * j)) for j in range(4)]
    if not live:
        out += [b(0x40000400 + i + 2 + j, TBL >> (24 - 8 * j)) for j in range(4)]
    return out


def run(case, img, rpp, d, proj, flow, pokes, extra=(), card=None, dump_parts=(1,), more_dump=""):
    cardf, st, pr, _, _ = PROJ[proj]
    d.mkdir(parents=True, exist_ok=True)
    (d / "panel.script").write_text(flow.text())
    dumps = ";".join(f"{DB + 0x8ed80 + p * PSTRIDE:#x},{PSTRIDE:#x}={d / f'p{p}.part'}" for p in dump_parts)
    cmd = [str(EMU), "--image", str(img), "--card", str(card or CARDS / cardf), "--set", st, "--project", pr,
           "--load-ms", "20000", "--live-script", str(d / "panel.script"), "--lcd", str(d / "lcd.bin"),
           "--mem-dump", f"{dumps};{LIVE_P1:#x},0x240={d / 'live.bin'};{rpp:#x},16={d / 'prev.bin'}{more_dump}"] + list(extra)
    if pokes:
        cmd += ["--poke", ";".join(pokes)]
    (d / "cmd.json").write_text(json.dumps(cmd, indent=1))
    with open(d / "log.txt", "w") as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=4 * 3600)
    import lcd_view as L
    rows = L.screen((d / "lcd.bin").read_bytes())
    L.png(rows, str(d / "end.png"))
    parts = {p: (d / f"p{p}.part").read_bytes() for p in dump_parts}
    return parts, (d / "live.bin").read_bytes(), (d / "prev.bin").read_bytes(), rows


def knob(rows):
    """the PTCH / QUAN dial's cell on the PLAYBACK page (screen x 62..92, y 12..34)"""
    return tuple(tuple(r[62:93]) for r in rows[12:35])


class Res:
    def __init__(self, name):
        self.name, self.fails, self.notes = name, [], []

    def eq(self, what, got, want):
        (self.notes if got == want else self.fails).append(f"{what}: got {got!r}" + ("" if got == want else f", want {want!r}"))


def t1(parts, part, t=0, m=1):
    p = parts[part]
    return dict(slot=p[O_P1 + 30 * t + 6 * m], park=p[O_P1 + 30 * t + VP[m]], vm=p[O_SLOT5 + 5 * t + VM[m]],
                tstr=p[O_P2 + 30 * t + 6 * m + 4], old=p[O_P1 + 30 * t + OLDPK[m]])


def mem(q):                          # VM off VARI: the remembered QUAN + 1 (VARISPEED_EMUS: + the EMUS stop + 1 << 4)
    return q + 1


def case_run(name, img, rpp, vem, outd):
    d = outd / name
    r = Res(name)
    if name in ("ptch0", "p12", "m5", "mem32", "legacy", "forgot", "stale", "auto", "midi"):
        proj, part, m = "otdemo", 1, 1
        ptch = {"ptch0": 64, "m5": 59, "legacy": 64}.get(name, 76)   # legacy: the PTCH such a swap lost
        f = Flow()
        pokes = part_pokes(part, 0, m, ptch=ptch, park=0, old=76 if name == "legacy" else None)
        if name == "auto":
            slot = 20                        # T1's FLEX slot in OTDEMO's part 1
            pokes += [b(SET_FLEX + SET_STRIDE * slot + 0x110 + 3, 4)]   # its TIMESTRETCH: VARI (TSTR stays AUTO)
            f.tap("T1"); f.tap("SRC"); f.wait(300)
            f.poke([b(rpp + 1, 0xff)])                                   # forgotten, as after a Part apply
            f.tap("T2"); f.tap("T1"); f.wait(500)
        elif name == "forgot":
            f.tap("T1"); f.tap("SRC"); f.tap("SRC"); f.wait(300)        # SETUP open: T1 polled (off VARI)
            f.poke([b(rpp + 1, 0xff)])                                   # then forgotten
            f.enc(4, 1, 16); f.tap("SRC"); f.wait(400)
        elif name == "stale":
            f.vari()                                                     # on VARI: QUAN 1/1, PTCH +12 parked
            f.poke([b(rpp + 1, 0)])                                      # a missed poll: rp_prev says off VARI
            f.tap("T2"); f.tap("T1"); f.wait(500)
        else:
            f.vari()
            if name in ("p12", "m5"):
                f.beat()
            if name == "mem32":
                f.quan(3); f.beat(); f.vari()
            if name == "midi":
                f.tap("MIDI"); f.tap("T2"); f.wait(300); f.tap("T1"); f.wait(300)
        parts, live, prev, rows = run(name, img, rpp, d, proj, f, pokes)
        x = t1(parts, part, 0, m)
        if name == "ptch0":
            r.eq("T1 TSTR / QUAN / park", (x["tstr"], x["slot"], x["park"]), (4, 64, 64))
        elif name in ("p12", "m5"):
            r.eq("after BEAT: TSTR / PTCH / VP / VM (QUAN 1/1 remembered)", (x["tstr"], x["slot"], x["park"], x["vm"] & 15),
                 (3, ptch, 0, mem(4)))
            r.eq("live PTCH byte", live[0], ptch)
        elif name == "mem32":
            r.eq("back on VARI: TSTR / QUAN / park (PTCH +12)", (x["tstr"], x["slot"], x["park"]), (4, 109, 76))
            r.eq("QUAN reads", LAB[bucket(x["slot"])], "3/2")
            r.eq("live QUAN byte", live[0], 109)
        elif name in ("legacy", "forgot", "auto"):
            r.eq("TSTR / QUAN / park", (x["tstr"], x["slot"], x["park"]), (1 if name == "auto" else 4, 64, 76 if name != "legacy" else 64))
            if name == "legacy":
                r.eq("the old NEIGHBOR park cleared (no memory: an older build's park off VARI)", x["old"], 0)
            r.eq("QUAN reads", LAB[bucket(x["slot"])], "1/1")
            r.eq("live QUAN byte", live[0], 64)
        elif name == "stale":
            r.eq("QUAN reads (the rule)", LAB[bucket(x["slot"])], "1/1")
            r.notes.append(f"stale: QUAN {x['slot']}, park {x['park']} (the parked PTCH a missed poll loses)")
        elif name == "midi":
            base = (outd / "_base_otdemo" / "p1.part")
            if not base.exists():
                g = Flow()
                run("_base_otdemo", img, rpp, outd / "_base_otdemo", proj, g, part_pokes(part, 0, m, ptch=76, park=0))
            b0 = base.read_bytes()
            own = {O_P1 + 6 * m, O_P1 + VP[m], O_SLOT5 + VM[m], O_P2 + 6 * m + 4}
            if vem:                          # VARISPEED_EMUS: the TSNS / EMUS pair swaps with it
                own |= {O_P2 + 6 * m + 5}
            diff = [hex(i) for i in range(PSTRIDE) if b0[i] != parts[part][i] and i not in own]
            r.eq("Part bytes changed besides T1's PTCH slot / VP / VM / TSTR", diff, [])
            r.eq("T1", (x["tstr"], x["slot"], x["park"]), (4, 64, 76))
        if name in ("ptch0", "legacy", "forgot", "mem32"):
            (d / "knob.json").write_text(json.dumps(knob(rows)))
    elif name == "partsw":
        f = Flow()
        pokes = part_pokes(1, 0, 1, ptch=76, park=0) + part_pokes(0, 0, 1, ptch=76, park=0, tstr=4, live=False)
        f.tap("T1"); f.tap("SRC"); f.wait(300)
        f.chord("PTN", "TR1"); f.wait(1500); f.tap("T2"); f.tap("T1"); f.wait(500)
        parts, live, prev, rows = run(name + "_a", img, rpp, d / "a", "otdemo", f, pokes, dump_parts=(0, 1))
        x0, x1 = t1(parts, 0), t1(parts, 1)
        r.eq("pattern 1 (Part 0): T1 TSTR / QUAN / park", (x0["tstr"], x0["slot"], x0["park"]), (4, 64, 76))
        r.eq("Part 1 untouched", (x1["tstr"], x1["slot"], x1["park"]), (1, 76, 0))
        f.chord("PTN", "TR5"); f.wait(1500); f.tap("T2"); f.tap("T1"); f.wait(500)
        parts, live, prev, rows = run(name + "_b", img, rpp, d / "b", "otdemo", f, pokes, dump_parts=(0, 1))
        x0, x1 = t1(parts, 0), t1(parts, 1)
        r.eq("back to pattern 5 (Part 1): T1 PTCH +12, off VARI; live PTCH", (x1["tstr"], x1["slot"], x1["park"], live[0]), (1, 76, 0, 76))
        r.eq("Part 0 keeps its entry", (x0["tstr"], x0["slot"], x0["park"]), (4, 64, 76))
    elif name in ("st_p12", "st_mem32"):
        f = Flow()
        f.vari()
        if name == "st_p12":
            f.beat()
        else:
            f.quan(3); f.beat(); f.vari()
        parts, live, prev, rows = run(name, img, rpp, d, "mmtestdt", f, part_pokes(0, 0, 0, ptch=76, park=0), dump_parts=(0,))
        x = t1(parts, 0, 0, 0)
        if name == "st_p12":
            r.eq("STATIC after BEAT: TSTR / PTCH / VP / VM", (x["tstr"], x["slot"], x["park"], x["vm"] & 15), (3, 76, 0, mem(4)))
        else:
            r.eq("STATIC back on VARI: TSTR / QUAN / park", (x["tstr"], x["slot"], x["park"]), (4, 109, 76))
    elif name in ("mem_reload", "mem_power"):
        # VRG3: QUAN 3/2, off VARI (BEAT), SAVE + RELOAD PROJECT (the bank load path, the Part validator) or a
        # power cycle, back to VARI: 3/2 (VARIG2 kept the memory in bit 7, which the validator zeroes on load)
        f = Flow()
        f.vari(); f.quan(3); f.beat()
        pokes = part_pokes(1, 0, 1, ptch=76, park=0)
        d.mkdir(parents=True, exist_ok=True)
        g = Flow()
        if name == "mem_reload":
            card = d / "card.img"
            shutil.copy(CARDS / PROJ["otdemo"][0], card)
            f.chord("FUNC", "MIX"); f.wait(500); f.tap("RIGHT"); f.tap("DOWN"); f.tap("YES"); f.wait(500); f.tap("YES")
            f.wait(20000)                                                # SAVE PROJECT
            f.chord("FUNC", "MIX"); f.wait(500); f.tap("RIGHT"); f.tap("DOWN"); f.tap("YES"); f.wait(500); f.tap("YES")
            f.wait(25000); f.tap("T1"); f.tap("SRC"); f.wait(500)        # RELOAD PROJECT
            parts, live, prev, rows = run(name + "_a", img, rpp, d / "a", "otdemo", f, pokes, extra=["--card-rw"], card=card)
            x = t1(parts, 1)
            r.eq("after SAVE + RELOAD, off VARI: TSTR / PTCH / VP / VM", (x["tstr"], x["slot"], x["park"], x["vm"] & 15), (3, 76, 0, mem(7)))
            g.vari()
            parts, live, prev, rows = run(name + "_b", img, rpp, d / "b", "otdemo", g, [], card=card)
        else:
            cs1 = d / "cs1.bin"
            run(name + "_a", img, rpp, d / "a", "otdemo", f, pokes, more_dump=f";0x10000000,0x100000={cs1}")
            g.wait(2000); g.vari()
            parts, live, prev, rows = run(name + "_b", img, rpp, d / "b", "otdemo", g, [],
                                          extra=["--cs1-in", str(cs1), "--no-post"])
        x = t1(parts, 1)
        r.eq("back on VARI: TSTR / QUAN / park", (x["tstr"], x["slot"], x["park"]), (4, 109, 76))
        r.eq("QUAN reads", LAB[bucket(x["slot"])], "3/2")
    elif name in ("final_vari", "final_off"):
        # VRG3 migration: a project saved by FINAL VARISPEED (its park in NEIGHBOR page 1). final_vari: saved on VARI
        # (QUAN 3/2, PTCH +12 parked in NEIGHBOR) -> loaded here: QUAN 3/2, the PTCH moved into VP, NEIGHBOR cleared;
        # BEAT gives PTCH +12 back, VARI again 3/2. final_off: saved off VARI (FINAL leaves a value in its park) ->
        # VARI enters at 1/1 (VARIG2's rule: an older build's park off VARI is no memory)
        varispeed_old_final.build()
        old = FINAL_IMG[vem]
        f = Flow()
        f.vari(); f.quan(3)
        if name == "final_off":
            f.beat()
        f.chord("FUNC", "MIX"); f.wait(500); f.tap("RIGHT"); f.tap("DOWN"); f.tap("YES"); f.wait(500); f.tap("YES")
        f.wait(20000)                                                    # SAVE PROJECT (FINAL)
        d.mkdir(parents=True, exist_ok=True)
        card = d / "card.img"
        shutil.copy(CARDS / PROJ["otdemo"][0], card)
        orpp, _ = rp_prev_of(old)
        parts, live, prev, rows = run(name + "_final", old, orpp, d / "final", "otdemo", f, part_pokes(1, 0, 1, ptch=76, park=0),
                                      extra=["--card-rw"], card=card)
        x = t1(parts, 1)
        r.notes.append(f"saved by FINAL: TSTR {x['tstr']} slot {x['slot']} NEIGHBOR park {x['old']}")
        g = Flow(); g.wait(1500); g.tap("T1"); g.tap("SRC"); g.wait(500)
        parts, live, prev, rows = run(name + "_load", img, rpp, d / "load", "otdemo", g, [], card=card)
        x = t1(parts, 1)
        if name == "final_vari":
            r.eq("loaded here: TSTR / QUAN / VP / VM (EMUS: the TSNS park) / old park", (x["tstr"], x["slot"], x["park"], x["vm"], x["old"]),
                 (4, 109, 76, 64 if vem else 0, 0))
            g.beat()
            parts, live, prev, rows = run(name + "_beat", img, rpp, d / "beat", "otdemo", g, [], card=card)
            x = t1(parts, 1)
            r.eq("BEAT: TSTR / PTCH / VP / VM", (x["tstr"], x["slot"], x["park"], x["vm"] & 15), (3, 76, 0, mem(7)))
            g.vari()
            parts, live, prev, rows = run(name + "_vari", img, rpp, d / "vari", "otdemo", g, [], card=card)
            x = t1(parts, 1)
            r.eq("VARI again: TSTR / QUAN / VP", (x["tstr"], x["slot"], x["park"]), (4, 109, 76))
        else:
            g.vari()
            parts, live, prev, rows = run(name + "_vari", img, rpp, d / "vari", "otdemo", g, [], card=card)
            x = t1(parts, 1)
            r.eq("VARI: TSTR / QUAN / VP / old park", (x["tstr"], x["slot"], x["park"], x["old"]), (4, 64, 76, 0))
            r.eq("QUAN reads", LAB[bucket(x["slot"])], "1/1")
    elif name in ("mc_trip", "mc_trip4"):
        nb, pb, sh = O_P1 + 18, DB + 0x8ed80 + PSTRIDE, SHADOW + PSTRIDE
        comp = 4 if name == "mc_trip4" else 0
        wave = {O_P1 + 6 + k: v for k, v in enumerate([64, 0, 3, 2, 0, 0])}
        wave.update({O_P2 + 6 + k: v for k, v in enumerate([0, 40, 1, 0, comp, 0])})
        sign = [b(base + o, v) for o, v in list(wave.items()) + [(nb, 0x57), (nb + 1, 0x56), (nb + 2, 1)] for base in (pb, sh)]
        unsign = [b(base + nb + i, 0) for i in range(3) for base in (pb, sh)]
        f = Flow()
        f.vari()                                                         # FLEX on VARI: QUAN 1/1, PTCH +12 parked
        f.poke(sign); f.wait(1500); f.tap("T2"); f.tap("T1"); f.wait(1500)
        parts, live, prev, rows = run(name + "_a", img, rpp, d / "a", "otdemo", f, part_pokes(1, 0, 1, ptch=76, park=0))
        x, pa = t1(parts, 1), parts[1]
        r.eq("as WAVE: FLEX's 12 bytes are WAVE's, untouched", {o: pa[o] for o in wave}, wave)
        r.eq("as WAVE: signature kept", list(pa[nb:nb + 3]), [0x57, 0x56, 1])
        # VM on VARI: 0 (VARISPEED); VARISPEED_EMUS keeps the TSNS there (OTDEMO T1's 64)
        r.eq("as WAVE: VP (PTCH +12 parked) / VM untouched", (x["park"], x["vm"]), (76, 64 if vem else 0))
        f.poke(unsign); f.wait(1500); f.tap("T2"); f.tap("T1"); f.wait(1500)
        parts, live, prev, rows = run(name + "_b", img, rpp, d / "b", "otdemo", f, part_pokes(1, 0, 1, ptch=76, park=0))
        x, pa = t1(parts, 1), parts[1]
        if comp == 0:
            r.eq("FLEX again: TSTR / PTCH / VP / VM (exit: PTCH +12 back, QUAN 1/1 remembered)",
                 (x["tstr"], x["slot"], x["park"], x["vm"] & 15), (0, 76, 0, mem(4)))
        else:
            r.eq("FLEX again (COMP 4 = TSTR VARI): TSTR / slot / VP (still parked)", (x["tstr"], x["slot"], x["park"]), (4, 64, 76))
        # VARISPEED_EMUS's exit puts FLEX's TSNS (64) back in page 2 slot 5 (WAVE's MODE byte while signed)
        r.eq("FLEX again: WAVE's other knob bytes left as WAVE left them",
             [pa[O_P1 + 6 + k] for k in range(1, 6)] + [pa[O_P2 + 6 + k] for k in (0, 1, 2, 3, 5)],
             [0, 3, 2, 0, 0, 0, 40, 1, 0, 64 if vem and comp == 0 else 0])
    elif name in ("orphan_keep", "present_vari", "orphan_vari"):
        nb, pb, sh = O_P1 + 18, DB + 0x8ed80 + PSTRIDE, SHADOW + PSTRIDE
        comp = 0 if name == "orphan_keep" else 4
        wave = {O_P1 + 6 + k: v for k, v in enumerate([90, 0, 3, 2, 0, 0])}
        wave.update({O_P2 + 6 + k: v for k, v in enumerate([0, 40, 1, 0, comp, 0])})
        wave.update({nb: 0x57, nb + 1: 0x56, nb + 2: 1, O_P1 + VP[1]: 0, O_SLOT5 + VM[1]: 0})
        pokes = [b(base + o, v) for o, v in wave.items() for base in (pb, sh)]
        tb, wv = 0x54420100, 0x57560100
        pokes += table_pokes(img, [tb, wv] if name == "present_vari" else [tb])
        f = Flow()
        f.wait(1000)
        f.poke([b(rpp, 0xff), b(rpp + 1, 0xff)])                         # T1 forgotten: first sight again
        f.tap("T2"); f.tap("T1"); f.tap("SRC"); f.wait(1500)
        parts, live, prev, rows = run(name + "_a", img, rpp, d / "a", "otdemo", f, pokes)
        x, pa = t1(parts, 1), parts[1]
        r.eq("signature", list(pa[nb:nb + 3]), [0x57, 0x56, 1])
        if name == "orphan_vari":
            r.eq("orphan, COMP 4: TSTR / knob 1 (PTCH slot) / VP (VARI engaged, 90 parked)", (x["tstr"], x["slot"], x["park"]), (4, 64, 90))
            f.poke(table_pokes(img, [tb, wv], live=True))
            f.poke([b(rpp, 0xff), b(rpp + 1, 0xff)])
            f.tap("T2"); f.tap("T1"); f.wait(1500)
            parts, live, prev, rows = run(name + "_b", img, rpp, d / "b", "otdemo", f, pokes)
            x, pa = t1(parts, 1), parts[1]
            r.notes.append(f"REPORT back with WAVE present: TSTR / knob 1 / VP / VM = {(x['tstr'], x['slot'], x['park'], x['vm'])}")
            r.eq("back with WAVE: signature", list(pa[nb:nb + 3]), [0x57, 0x56, 1])
        else:
            r.eq("TSTR / knob 1 / VP / VM untouched", (x["tstr"], x["slot"], x["park"], x["vm"]), (comp, 90, 0, 0))
        other = [pa[O_P1 + 6 + k] for k in range(1, 6)] + [pa[O_P2 + 6 + k] for k in (0, 1, 2, 3)]
        r.eq("WAVE's other knob bytes", other, [0, 3, 2, 0, 0, 0, 40, 1, 0])
        if vem and name == "orphan_vari":       # VARISPEED_EMUS on VARI: the EMUS stop in FLEX's TSNS byte (WAVE's MODE)
            r.notes.append(f"REPORT TSNS byte (WAVE's MODE) after VARI: {pa[O_P2 + 6 + 5]}")
        else:
            r.eq("TSNS byte (WAVE's MODE)", pa[O_P2 + 6 + 5], 0)
    elif name == "sig_static":
        nb = O_P1 + 18
        six = [0x57, 0x56, 1, 0, 0, 0]
        pb, sh = DB + 0x8ed80, SHADOW
        pokes = [b(base + nb + i, v) for i, v in enumerate(six) for base in (pb, sh)]
        f = Flow()
        f.wait(1000)
        f.poke([b(rpp, 0xff), b(rpp + 1, 0xff)])                         # T1 forgotten: first sight again
        f.tap("T2"); f.tap("T1"); f.tap("SRC"); f.wait(1500)
        parts, live, prev, rows = run(name, img, rpp, d, "mmtestdt", f, pokes, dump_parts=(0,))
        r.eq("T1 (STATIC) NEIGHBOR page-1 bytes 0..5", list(parts[0][nb:nb + 6]), six)
    elif name in ("sig_keep", "bc_mark"):
        # octabam#1337: every octabam machine signs a FLEX track in NEIGHBOR page 1 bytes 0..2 (WAVE 'W','V',1),
        # which rp_migrate's STATIC pass read as BLACKPYRAMIDS_303's bytes with a V1.8BC park in byte 0 and
        # overwrote with the voice's mark 0x50 (the track then FLEX). sig_keep: a signature stays, all six
        # bytes as poked. bc_mark: bytes like a V1.8BC park over the mark (byte 0 not printable, the parked
        # knobs behind it): kept as they are too (the V1.8BC repair was dropped, the author 2026-12-02).
        nb = O_P1 + 18
        six = [0x57, 0x56, 1, 0, 0, 0] if name == "sig_keep" else [20, 70, 40, 10, 5, 3]
        pb, sh = DB + 0x8ed80 + PSTRIDE, SHADOW + PSTRIDE
        pokes = [b(base + nb + i, v) for i, v in enumerate(six) for base in (pb, sh)]
        f = Flow()
        f.wait(1000)
        f.poke([b(rpp, 0xff), b(rpp + 1, 0xff)])                         # T1 forgotten: first sight again
        f.tap("T2"); f.tap("T1"); f.tap("SRC"); f.wait(1500)
        parts, live, prev, rows = run(name, img, rpp, d, "otdemo", f, pokes)
        got = list(parts[1][nb:nb + 6])
        want = six
        r.eq("T1 NEIGHBOR page-1 bytes 0..5", got, want)
    elif name in ("reload", "power"):
        f = Flow()
        f.vari(); f.quan(3); f.beat(); f.vari()
        pokes = part_pokes(1, 0, 1, ptch=76, park=0)
        d.mkdir(parents=True, exist_ok=True)
        if name == "reload":
            card = d / "card.img"
            shutil.copy(CARDS / PROJ["otdemo"][0], card)
            f.chord("FUNC", "MIX"); f.wait(500); f.tap("RIGHT"); f.tap("DOWN"); f.tap("YES"); f.wait(500); f.tap("YES")
            f.wait(20000)                                                # SAVE PROJECT
            f.chord("FUNC", "MIX"); f.wait(500); f.tap("RIGHT"); f.tap("DOWN"); f.tap("YES"); f.wait(500); f.tap("YES")
            f.wait(25000); f.tap("T1"); f.tap("SRC"); f.wait(500)        # RELOAD PROJECT
            parts, live, prev, rows = run(name, img, rpp, d, "otdemo", f, pokes, extra=["--card-rw"], card=card)
        else:
            cs1 = d / "cs1.bin"
            run(name + "_a", img, rpp, d / "a", "otdemo", f, pokes, more_dump=f";0x10000000,0x100000={cs1}")
            g = Flow(); g.wait(2000); g.tap("T1"); g.tap("SRC"); g.wait(800)
            parts, live, prev, rows = run(name + "_b", img, rpp, d / "b", "otdemo", g, [],
                                          extra=["--cs1-in", str(cs1), "--no-post"])
        x = t1(parts, 1)
        r.eq("after the " + ("RELOAD" if name == "reload" else "power cycle") + ": TSTR / QUAN / park", (x["tstr"], x["slot"], x["park"]), (4, 109, 76))
        r.eq("QUAN reads", LAB[bucket(x["slot"])], "3/2")
    return r


CASES = ["ptch0", "p12", "m5", "mem32", "legacy", "forgot", "stale", "auto", "partsw", "st_p12", "st_mem32",
         "reload", "power", "midi", "mem_reload", "mem_power", "final_vari", "final_off", "sig_keep", "bc_mark", "sig_static", "mc_trip", "mc_trip4",
         "orphan_keep", "present_vari", "orphan_vari"]
# the build a project of the migration cases is saved by: the last FINAL that parked in NEIGHBOR (9b2e35a), rebuilt
# from git by tools/varispeed_old_final.py. Until 2026-12-27 this read "the FINAL in the main checkout's out/": once
# VRG3 itself was promoted there (2026-11-20) the two cases no longer tested an old project at all (final_off then
# failed on VRG3's own -- correct -- QUAN memory, and final_vari passed by coincidence).
import varispeed_old_final                                       # noqa: E402
FINAL_IMG = varispeed_old_final.IMAGES


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--only", default="")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    img = pathlib.Path(a.image).resolve()
    rpp, vem = rp_prev_of(img)
    outd = pathlib.Path(a.out or ROOT / "out/quan_entry" / img.stem).resolve()
    outd.mkdir(parents=True, exist_ok=True)
    names = [c for c in CASES if not a.only or c in a.only.split(",")]
    print(f"{img}  rp_prev {rpp:#x}  ({'VARISPEED_EMUS' if vem else 'VARISPEED'})  -> {outd}", flush=True)
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        res = dict(zip(names, ex.map(lambda n: case_run(n, img, rpp, vem, outd), names)))
    # the switch: the same dial for the same stop on every page drawn (1/1: ptch0, legacy, forgot; 3/2: mem32)
    kn = {n: json.loads((outd / n / "knob.json").read_text()) for n in ("ptch0", "legacy", "forgot", "mem32")
          if (outd / n / "knob.json").exists()}
    ok = 0
    for n in names:
        r = res[n]
        print(("PASS  " if not r.fails else "FAIL  ") + n)
        for x in r.fails:
            print("      FAIL " + x)
        for x in r.notes:
            print("      ok   " + x)
        ok += not r.fails
    if "ptch0" in kn:
        same = all(kn[n] == kn["ptch0"] for n in ("legacy", "forgot") if n in kn)
        diff = "mem32" not in kn or kn["mem32"] != kn["ptch0"]
        print(("PASS  " if same and diff else "FAIL  ") + "switch: the 1/1 dial drawn the same in ptch0 / legacy / forgot, "
              "and another for 3/2 (mem32)")
        ok += same and diff
        names = names + ["switch"]
    print(f"\n{ok}/{len(names)} pass")
    return 0 if ok == len(names) else 1


if __name__ == "__main__":
    sys.exit(main())
