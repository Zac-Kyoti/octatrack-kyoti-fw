#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
MUTE_MODES 0.2.5: NEIGHBOR chains (Modwerk #2002) and THRU / PICKUP (Modwerk #2537), logic only.

octabam's full-firmware emulator (route A) on the factory OT DEMO, whose Parts 1-3 make T8 a
THRU machine (the project's own data). No saved project of the author's has a NEIGHBOR, so
case B makes T2 (and T3) one in RAM, the byte the stock machine chooser writes
([0x46c82456] + part*0x18b2 + 0x8eda2 + t). Each case reads, right after `pre` returns
(0x40004dcc): VSIL and CMASK (the unit's bytes), the dry words +6/+10 of every track's frame
record in both ping-pong halves (0 = OTFX's dry cut), and counts FUN_40008f84 note-offs.

  A  THRU T8: OTFX-T and DT-T cut its dry, never note it off; an unmute brings the dry back.
  B  T1 FLEX -> T2 NEIGHBOR: muting T2 acts on T1's voice (note-off / trig set / dry cut per
     mode); muting T1 alone does nothing soft; T1 -> T2 -> T3: muting the middle does nothing,
     muting T3 acts on T1; soloing T2 leaves T1 alone.
  C  (SC_KEY images: KYOTI) T5 -> T6 NEIGHBOR with a COMPRESSOR keyed from T5 (T1's FX1 record set
     to COMPRESSOR / KEY 5 right before `pre` reads it): the keyed chain mutes as OT mutes -- muting
     T6 gives T6 stock's cut (its D5 mute bit), T5's voice is left alone (no note-off, no dry cut)
     and no trig of the chain drops; KEY on T6 does the same; KEY off: the 0.2.5 rule again.
  D  (SC_KEY images) KEY 0 and KEY above 8 (SIDE-CHAIN's KEY RANGE: OFF) key no track.

    python3 tools/emu_mm_chains.py [--image out/mainos_mute_modes.bin] [--elf out/patch_softmute_dt.elf | --map out/KYOTI/kyoti_v1.9_map.json]
"""
import argparse, os, pathlib, struct, subprocess, sys
sys.stdout.reconfigure(line_buffering=True)
ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
DEMO = pathlib.Path.home() / "Desktop" / "OT Backup" / "KYOTI" / "OT DEMO"
os.chdir(OCTABAM)
sys.path.insert(0, str(OCTABAM / "tools"))
import toolpath  # noqa: E402,F401
import emu_rtos as er
import emu_bringup as eb

GATE, MUTE_STATE = 0x800000dc, 0x80000008
F_NOTEOFF, PRE_BACK = 0x40008f84, 0x40004dcc
REC0, REC1 = 0x80000110, 0x80000310
CUR_PART, DBPTR, MACH_OFF = 0x80000003, 0x46c82456, 0x8eda2
OTFXT, DTT, OTFX = 1, 2, 3
fails = []


def check(ok, what):
    print(f"  {'PASS' if ok else 'FAIL'}  {what}")
    if not ok:
        fails.append(what)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=str(ROOT / "out" / "mainos_mute_modes.bin"))
    ap.add_argument("--elf", default=str(ROOT / "out" / "patch_softmute_dt.elf"))
    ap.add_argument("--map", help="a KYOTI image's _map.json: patch_softmute_dt's symbols from it, not --elf")
    ap.add_argument("--comp", default="1:1", help="case C: the COMPRESSOR's track:FX slot (1-based), e.g. 4:1,7:2")
    a = ap.parse_args()
    image = pathlib.Path(a.image)
    image = image if image.is_absolute() else ROOT / image
    if a.map:
        import json
        mp = pathlib.Path(a.map)
        syms = {k: int(v, 16) for k, v in json.loads((mp if mp.is_absolute() else ROOT / mp).read_text())
                ["symbols"]["patch_softmute_dt"].items()}
    else:
        syms = {f[2]: int(f[0], 16) for f in (l.split() for l in subprocess.run(
            ["m68k-elf-nm", a.elf if os.path.isabs(a.elf) else str(ROOT / a.elf)],
            capture_output=True, text=True).stdout.splitlines()) if len(f) == 3}
    VSIL, CMASK = syms["VSIL"], syms["CMASK"]
    KEYMASK = syms.get("KEYMASK")

    tree = ROOT / "out" / f"_emu_tree_chains_{os.getpid()}"
    card, name = er.stage_project(str(DEMO), "OCTABAM", None, tree=str(tree))
    r, rt = er.attach(str(image), card, tick=True)
    mounted, *_ = rt.load_project_live("OCTABAM", name, run_ms=6000, mount_ms=3000)
    print(f"=== {image.name}: loaded={mounted}; VSIL {VSIL:#x} CMASK {CMASK:#x} ===")
    uc = rt.uc
    u8 = lambda adr: bytes(uc.mem_read(adr, 1))[0]
    u16 = lambda adr: struct.unpack(">H", bytes(uc.mem_read(adr, 2)))[0]
    u32 = lambda adr: struct.unpack(">I", bytes(uc.mem_read(adr, 4)))[0]
    w8 = lambda adr, v: uc.mem_write(adr, bytes([v & 0xff]))
    w32 = lambda adr, v: uc.mem_write(adr, struct.pack(">I", v & 0xffffffff))

    state = {}
    noteoffs = []

    keyed = {"t": None}                 # C: T1's record says COMPRESSOR, KEY = this track (1-based)

    comps = [tuple(int(v) for v in c.split(":")) for c in a.comp.split(",")]

    def on_pre(u, adr, size, x):
        if keyed["t"] is not None:
            for h in (REC0, REC1):
                for ct, slot in comps:      # FX1: id +55, KEY +38; FX2: id +57, KEY +50 (p1_key)
                    r = h + 64 * (ct - 1)
                    u.mem_write(r + (55 if slot == 1 else 57), bytes([0x18]))
                    u.mem_write(r + (38 if slot == 1 else 50), bytes([keyed["t"]]))

    def on_back(u, adr, size, x):
        state["vsil"], state["cmask"] = u8(VSIL), u8(CMASK)
        state["key"] = u8(KEYMASK) if KEYMASK else None
        state["d5"] = u.reg_read(eb.UC_M68K_REG_D5)
        state["dry0"] = [all(u16(h + 64 * t + o) == 0 for h in (REC0, REC1) for o in (6, 10))
                         for t in range(8)]

    def on_noteoff(u, adr, size, x):
        sp = u.reg_read(eb.UC_M68K_REG_A7)
        noteoffs.append(struct.unpack(">I", bytes(u.mem_read(sp + 4, 4)))[0])

    uc.hook_add(eb.UC_HOOK_CODE, on_back, begin=PRE_BACK, end=PRE_BACK)
    uc.hook_add(eb.UC_HOOK_CODE, on_pre, begin=syms["pre"], end=syms["pre"])
    uc.hook_add(eb.UC_HOOK_CODE, on_noteoff, begin=F_NOTEOFF, end=F_NOTEOFF)
    uc.ctl_flush_tb()
    rt.frame = True
    rt.next_frame = rt.sample + er.FRAME_PERIOD
    bank, pattern = rt.seq_select_live(0, 0)
    rt.internal_clock()
    rt.start_transport_live()

    def frames(n):
        target = rt.frame_count + n
        rt.run(ms=n * er.FRAME_PERIOD / er.SAMPLE_HZ * 1000.0 * 5 + 2000,
               until=lambda x: x.frame_count >= target)

    part = u8(CUR_PART)
    mach = u32(DBPTR) + part * 0x18b2 + MACH_OFF
    types = [u8(mach + t) for t in range(8)]
    print(f"Part {part + 1} machine types {types}  (0 ST 1 FL 2 THRU 3 NEIGHBOR 4 PU)")

    def mute(tracks, solo=()):
        m = sum(1 << (8 + t) for t in tracks) | sum(1 << t for t in solo)
        w32(MUTE_STATE, (u32(MUTE_STATE) & ~0xffff) | m)

    def phase(gate, tracks, solo=(), n=60):
        w32(GATE, gate)
        mute([])
        frames(30)
        noteoffs.clear()
        mute(tracks, solo)
        frames(n)
        return dict(state), sorted(set(noteoffs))

    bits = lambda v: [t + 1 for t in range(8) if v >> t & 1]
    dry = lambda st: [t + 1 for t in range(8) if st["dry0"][t]]
    frames(300)

    print("\nA. THRU on T8")
    check(types[7] == 2, f"T8 is THRU in this Part: {types[7]}")
    for gate, nm in ((OTFXT, "OTFX-T"), (DTT, "DT-T"), (OTFX, "OTFX")):
        st, no = phase(gate, [7])
        print(f"  {nm}: VSIL {bits(st['vsil'])} CMASK {bits(st['cmask'])} dry cut {dry(st)} note-offs {no}")
        check(8 in dry(st), f"{nm}: T8's dry is cut")
        check(7 not in no, f"{nm}: T8 is never noted off")
        check(8 in bits(st["vsil"]), f"{nm}: T8's trigs are in the hooks' set")
        mute([])
        frames(3)
        check(8 not in dry(dict(state)), f"{nm}: unmuted, T8's dry is back at once")

    print("\nB. T1 FLEX -> T2 NEIGHBOR (T2 made a NEIGHBOR in RAM)")
    orig = (u8(mach + 1), u8(mach + 2))
    w8(mach + 1, 3)
    frames(5)
    for gate, nm in ((OTFXT, "OTFX-T"), (DTT, "DT-T"), (OTFX, "OTFX")):
        st, no = phase(gate, [1])
        print(f"  {nm}, T2 muted: VSIL {bits(st['vsil'])} dry cut {dry(st)} note-offs {no}")
        check(bits(st["vsil"]) == [1, 2], f"{nm}: the hooks' set is T1 (the source) + T2")
        if gate == OTFXT:
            check(no == [0], f"{nm}: T1's voice is noted off, nothing else")
        if gate == OTFX:
            check(dry(st) == [1], f"{nm}: T1's dry is cut (T2's inserts ring)")
        st, no = phase(gate, [0])
        print(f"  {nm}, T1 muted: VSIL {bits(st['vsil'])} dry cut {dry(st)} note-offs {no}")
        check(st["vsil"] == 0 and not no and not dry(st), f"{nm}: muting the source alone does nothing soft")
    w8(mach + 2, 3)
    frames(5)
    st, no = phase(OTFXT, [1])
    print(f"  T1 -> T2 -> T3, OTFX-T, T2 muted: VSIL {bits(st['vsil'])} note-offs {no}")
    check(st["vsil"] == 0 and not no, "muting the middle of a chain does nothing")
    st, no = phase(OTFXT, [2])
    print(f"  T1 -> T2 -> T3, OTFX-T, T3 muted: VSIL {bits(st['vsil'])} note-offs {no}")
    check(bits(st["vsil"]) == [1, 3] and no == [0], "muting the chain's end acts on T1")
    w8(mach + 2, orig[1])
    frames(5)
    st, no = phase(DTT, [], solo=[1])
    print(f"  T1 -> T2, DT-T, T2 soloed: VSIL {bits(st['vsil'])}")
    check(not st["vsil"] & 0x03, "soloing the NEIGHBOR silences neither it nor its source")
    w8(mach + 1, orig[0])
    mute([])
    frames(5)

    if KEYMASK is not None:
        print("\nC. T5 -> T6 NEIGHBOR, a COMPRESSOR keyed from the chain")
        o5 = u8(mach + 5)
        w8(mach + 5, 3)
        for kt in (5, 6):
            keyed["t"] = kt
            for gate, nm in ((OTFXT, "OTFX-T"), (DTT, "DT-T"), (OTFX, "OTFX")):
                st, no = phase(gate, [5])
                cut = bool(st["d5"] >> (8 + 5) & 1)
                print(f"  KEY T{kt}, {nm}, T6 muted: KEYMASK {bits(st['key'])} VSIL {bits(st['vsil'])} "
                      f"T6 stock cut {cut} dry cut {dry(st)} note-offs {no}")
                check(bits(st["key"]) == [5, 6], f"KEY T{kt} {nm}: the key covers its chain (T5, T6)")
                check(cut, f"KEY T{kt} {nm}: T6 gets stock's cut (the chain is silent)")
                check(not st["vsil"] & 0x30 and 4 not in no and 5 not in dry(st),
                      f"KEY T{kt} {nm}: T5 plays on (no note-off, no dry cut, its trigs kept)")
        keyed["t"] = None
        st, no = phase(OTFXT, [5])
        print(f"  KEY off, OTFX-T, T6 muted: VSIL {bits(st['vsil'])} note-offs {no}")
        check(bits(st["vsil"]) == [5, 6] and no == [4], "KEY off: back to the 0.2.5 rule (T5 noted off)")
        w8(mach + 5, o5)
        # D. SIDE-CHAIN's KEY RANGE (2026-12-28): KEY's count is stock's 128 and a KEY above 8 is OFF.
        # Before the range check, `bset` took the bit number modulo 32: KEY 33..40 keyed T1..T8.
        print("\nD. KEY above 8 (and 0) keys nothing")
        bad = []
        for kt in (0, 9, 33, 38, 40, 66, 100, 127, 200):
            keyed["t"] = kt
            st, no = phase(OTFXT, [5])
            if st["key"]:
                bad.append((kt, bits(st["key"])))
        keyed["t"] = None
        check(not bad, f"KEY 0 / 9 / 33 / 38 / 40 / 66 / 100 / 127 / 200: KEYMASK empty {bad if bad else ''}")
    mute([])
    w32(GATE, 0)
    frames(5)
    print(f"\n{'ALL PASS' if not fails else f'{len(fails)} FAIL'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
