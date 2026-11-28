#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
CLYPS -- standalone build (reference/handoffs/CLYPS_SCOPE.md): stock 1.40C + Clyps. WIP until the
user promotes it.

  [PATTERN] + [BANK] (either order)   Clyps mode: the active track's sequence in each of the 16
                                      patterns of a bank, on screen (2 x 8) and on the trigs.
  held   (chord held)    trig = load, Clyps stays; releasing the chord after a load closes.
  latched (released, nothing loaded)  trig = load + close; [YES] = load the cursor entry + close;
                                      [NO] = close.
  UP/DOWN cursor 1..16 -> ORIG (wraps), LEFT/RIGHT the other column, [BANK] + trig picks the bank,
  TRACK keys change the track.
  Outside Clyps: hold [YES] + TRACK = temp save that track, hold [NO] + TRACK = reload it (next
  step, in step); a quick tap of [YES] / [NO] is stock's ARM / DISARM.
  [PAGE] the track's original (as loaded) back; [FUNC]+[PAGE] every changed track's, one landing.
  grid: full green = sample/note trigs, half green = other data only, off = empty, red = playing,
  yellow = cued. Stopped: loads at once; running: cued (master wrap / CHAIN AFTER, phase-continuous).

Detours (each asserts its stock bytes):
  0x4005a044  [PTN] key handler      move.l 8(sp),d0 ; moveq #1,d1          -> cl_ptn
  0x4007af80  [BANK] press handler   tst.l 0x460e73bc                        -> cl_bankp
  0x4007b3e0  [BANK] release handler moveq #2,d0 ; cmp.l 0x460e73c6,d0 (8 B) -> cl_bankr
  0x400a1f72  sequencer tick, phase D  move.b 0x80006687,d0               -> cl_land (cued landings)
  0x40062d1c  UI task loop tail        tst.l 0x46c7c72c                   -> cl_uitail (follow-up)
  0x40056c28  UI tick, 1/60 s           move.l 0x460d1e6c,d0               -> cl_uitick (load flash)
  0x40085864  type-0x14 storage case  move.l a2,-650(fp); move.l 4(a2),-(sp) -> cl_rljob (card reload)
  0x40023c62  doneFn success           mvz.w 0x460bd910,d0                -> cl_rldone (toast, no bank reload)
  0x400a43a0  wrap body entry (phase G) move.l (a2),d0 ; moveq #1,d2 ; or.l d2,d0 -> cl_wrap
  0x400905d4  masked bank loader entry lea -328(sp),sp ; movem.l ... (8 B)   -> cl_projload
              (its return snapshots the banks it read: the originals; 8+ banks = a project load:
              the saved sequences and cues go)
  0x40025808  power-on resume         jsr 0x4000fbb4 (SRAM -> RAM, current bank) -> jsr cl_sramrest
              (the same call, then that bank's snapshot)
  0x400d15e2 / 0x400d15fc  the TRACK-held sub-map's [YES] / [NO] records -> cl_tsy / cl_tsn (temp save / reload)
              (TRACK held + [YES] / [NO], inside and outside Clyps; stock ARM / DISARM while Recording Setup is open)
  0x4001fb1e, 0x4006bafe, 0x4007ec4c, 0x400909dc  jsr 0x4000fd34 (every bank to defaults)
              -> jsr cl_rstall (the same call, then every bank's snapshot once DRAM is in place)
  0x4003ff06, 0x4004008c  track sidebars (tab, upper half), 0x4004bd64, 0x4004be9c (lower half),
              0x4004482a (status mark), 0x40083ef4/f04/f24/f36  track LEDs (slot 6)
              mvzb 0x80000000,d0 -> jsr cl_act4 / cl_act5 (the [CUE] group's members, scope §1.9)
One source, two parts, linked together:
  ROM   `.text`  the sequencer-tick code (phase D, the wrap body, the copy) and the cue state it
                 touches, in the classic cave at 0x400d6500 (reference/kb/caves.md: stock-zero
                 0x400d64da..0x400d7c3c). ISR code stays out of DRAM (build_kyoti.py's policy).
  DRAM  `.dram`  everything else (UI-task handlers, the view, the grid, the keymap / LED layers),
                 linked at the arena reserve and carried by the boot loader (tools/dram/), plus
                 CL_BSS_SIZE bytes of uninitialised buffers after it (the saved sequences and the
                 originals, scope §1.5 / §1.6).

Not in this image: RELOAD_FROM_PROJECT / DIRECT_JUMP_KYOTI (KYOTI work), FULL loads, the page LEDs.

Usage:   KYOTI_ALLOW_WIP=1 python3 tools/build_clyps.py [VERSTR]   (default "140C_CLYPS")
Outputs: out/mainos_clyps.bin, out/OCTATRACK_OS1.40C_CLYPS.syx, out/OCTATRACK_CLYPS.bin

In the combined KYOTI image (build_kyoti.py --with CLYPS, scope §1.10; KYOTI_PLACE set): the whole
unit is DRAM (--defsym CLYPS_ALLDRAM: no ROM bytes, KYOTI's caves are full), linked at
`patch_clyps_dram` and NOT appended here -- build_kyoti.py carries it with its CL_BSS_SIZE buffers.
DIRECT JUMP's entries come in as `dj_land` / `dj_toggle` / `dj_state` / `dj_mode`: phase D chains
dj_land (the shared site 0x400a1f72 is ours there), [PTN]+[YES] tail-calls dj_toggle, DJ's landing
tick drops our cues, DJ on lands our cues at every master step. Outputs: out/mainos_clyps.bin
(detours only), out/patch_clyps_dram.bin + .elf.
"""
import os, pathlib, subprocess, sys
from kyoti_status import gate, seal
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "dram"))
import dram                                    # noqa: E402  (tools/dram/dram.py)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import kyoti_place                             # noqa: E402  combined-image placement; no-op standalone

gate(__file__)

BASE = 0x40000400
ROOT = pathlib.Path(__file__).resolve().parent.parent
STOCK_SECT = ROOT / "out/raw/section_3_MAIN_OS.bin"
STOCK_SYX = ROOT / "downloads/extracted/OCTATRACK_OS1.40C.syx"
EFT = ROOT / "vendor/elektron-firmware-tool/elektron-firmware-tool"
SRC = ROOT / "tools/clyps/patch_clyps.s"
OUT = ROOT / "out/mainos_clyps.bin"
ELEK = ROOT / "out/elek_clyps.bin"
OUT_SYX = ROOT / "out/OCTATRACK_OS1.40C_CLYPS.syx"
OUT_BIN = ROOT / "out/OCTATRACK_CLYPS.bin"
VERSTR = sys.argv[1] if len(sys.argv) > 1 else "140C_CLYPS"
# CLYPS_VARIANT=NAME: assemble with --defsym NAME=1 (a layout proposal, e.g. ROW17) into
# out/clyps_variant_NAME/ -- render-only: no seal, no .syx, the main outputs untouched
VARIANT = os.environ.get("CLYPS_VARIANT", "")
if VARIANT:
    _vd = ROOT / f"out/clyps_variant_{VARIANT}"
    _vd.mkdir(parents=True, exist_ok=True)
    OUT = _vd / "mainos_clyps.bin"

CAVE = 0x400d6500
KYOTI = kyoti_place.active()
DRAM_AT = kyoti_place.at("patch_clyps_dram", dram.ARENA_BASE) if KYOTI else dram.ARENA_BASE
DJ_SYMS = {"DJ_LAND": "dj_land", "DJ_TOGGLE": "dj_toggle", "DJ_STATE": "dj_state", "DJ_MODE": "dj_mode",
           "DJ_SELFVEC": "dj_selfvec"}
# KYOTI V1.8BC (build_kyoti.py --clyps-bp) only: BLACKPYRAMIDS_303's one-per-core question for FULL loads and its
# UI-tail net (Clyps owns the tail site there and calls it first; SUPERSEDE). Unset everywhere else: the source
# assembles byte for byte as without them.
BP_SYMS = {"BP_CLASH": "bp_refuse_load", "BP_UITAIL": "bp_uitail"}
FREE_END = 0x400d7c3c
DETOURS = [  # (site, symbol, stock bytes, length[, opcode: jmp unless given])
    (0x4005a044, "cl_ptn", "202f00087201", 6),
    (0x4007af80, "cl_bankp", "4ab9460e73bc", 6),
    (0x4007b3e0, "cl_bankr", "7002b0b9460e73c6", 8),
    (0x400a1f72, "cl_land", "103980006687", 6),   # seq tick phase D: move.b 0x80006687,d0
    (0x40062d1c, "cl_uitail", "4ab946c7c72c", 6),  # UI task loop tail: tst.l 0x46c7c72c
    (0x40056c28, "cl_uitick", "2039460d1e6c", 6),  # UI tick (1/60 s): move.l 0x460d1e6c,d0 (ROM stub)
    (0x40085864, "cl_rljob", "2d4afd762f2a0004", 8),  # type-0x14 storage case: the card reloads
    (0x40023c62, "cl_rldone", "71f9460bd910", 6),      # doneFn success: our toast, no bank reload
    (0x400a43a0, "cl_wrap", "201274018082", 6),    # wrap body entry: move.l (a2),d0; moveq #1,d2; or.l d2,d0
    # CL25: every all-track trig-condition reset (stock's switch 0x400a4850, PLAY 0x400a10ee / 0x400a12b8,
    # DIRECT JUMP's hand-off) -- its tick, for instant landings' conditions: lea -12(sp),sp; movem.l d2/a2-a3,(sp)
    (0x400a539c, "cl_creset", "4feffff448d70c04", 8),
    (0x4004a9c4, "cl_psv", "4cd70c1c4fef0014", 8),  # SAVE PART exit: the saved Part -> its originals (CL36),
    # ORIG PTN+PART playing = a pattern change to itself (the user, 2026-11-04): the switch gate's d6
    # and the commit, before ACT <- PEND (scope §1.13)
    (0x400a4352, "cl_sw6", "75f9800065b2", 6, "4eb9"),     # mvz.w 0x800065b2,%d2 (d6 just computed)
    (0x400a44a0, "cl_scommit", "41f9800065be", 6, "4eb9"),  # lea 0x800065be,%a0 (the commit)
    (0x400905d4, "cl_projload", "4feffeb848d77cfc", 8),  # masked bank loader entry (every LOAD PROJECT)
    (0x40025808, "cl_sramrest", "4eb94000fbb4", 6, "4eb9"),  # power-on resume: jsr 0x4000fbb4 (SRAM -> RAM)
    # names on the card (clypsNN.work / .strd), kept in step with stock's bank files:
    (0x400919d6, "cl_hwrite", "20024cee3cfc", 6),     # bank writer exit: + clypsNN.work
    (0x4008f0a2, "cl_hstorep", "20024cee3cfc", 6),    # SAVE PROJECT .work -> .strd: + ours
    (0x4008ee66, "cl_hstoreb", "20044cd77cfc", 6),    # SAVE BANK: + ours
    (0x4008f3ae, "cl_hrestp", "20024cee3cfc", 6),     # RELOAD PROJECT .strd -> .work: + ours
    (0x4008f172, "cl_hrestb", "20044cd77cfc", 6),     # RELOAD BANK: + ours
    (0x4008ed5e, "cl_hdel", "2f2f00182f2f0020", 8),   # DELETE PROJECT: + ours, before rmdir
    (0x400914de, "cl_hexp", "2f0648780001", 6),       # EXPORT TO SET: + ours (not required)
    (0x4001fb1e, "cl_rstall", "4eb94000fd34", 6, "4eb9"),    # the four jsr 0x4000fd34 (every bank
    (0x4006bafe, "cl_rstall", "4eb94000fd34", 6, "4eb9"),    # to defaults): the originals are retaken
    (0x4007ec4c, "cl_rstall", "4eb94000fd34", 6, "4eb9"),    # after it (cl_rstall is ROM: 0x4001fb1e
    (0x400909dc, "cl_rstall", "4eb94000fd34", 6, "4eb9"),    # may run before the DRAM part exists)
    # the [CUE] group (scope §1.9): the active-track test `mvzb 0x80000000,%d0` of the track
    # sidebars 0x4003fed8 (track in d4; MIDI loop, audio loop) and of the track LED painter
    # 0x40083eb0 (LED slot 6, track in d5) -> members (ROM stubs, cl_magic-guarded)
    (0x40052238, "cl_tabhook", "4eb940044804", 6, "4eb9"),  # the sidebars' status mark, every pass, the last
                                                            # painter: + the group's active track in its tab
    (0x4003ff06, "cl_act4", "71b980000000", 6, "4eb9"),
    (0x4004008c, "cl_act4", "71b980000000", 6, "4eb9"),
    # ... and of the tab's lower half (the play-status glyph), 0x4004bd48: MIDI loop (d4), audio (d3)
    (0x4004bd64, "cl_act4", "71b980000000", 6, "4eb9"),
    (0x4004be9c, "cl_act3", "71b980000000", 6, "4eb9"),
    # ... and the per-track status mark ("!"-shaped pixels beside the glyph, coloured to blend into the
    # tab or not) of 0x40044804, the third drawer 0x40052200 runs (audio side, track in d4)
    (0x4004482a, "cl_act4", "71b980000000", 6, "4eb9"),
    (0x40083ef4, "cl_act5", "71b980000000", 6, "4eb9"),
    (0x40083f04, "cl_act5", "71b980000000", 6, "4eb9"),
    (0x40083f24, "cl_act5", "71b980000000", 6, "4eb9"),
    (0x40083f36, "cl_act5", "71b980000000", 6, "4eb9"),
    # CL39c (the user, 2026-11-20): [PTN] in Clyps acts on the bank Clyps shows -- stock's [PTN] + trig
    # 0x40056b2c's bank, and its [PTN] LED painter 0x400353d4's bank / playing pattern (cl_ptnbank, scope §1.39)
    (0x40056b60, "cl_ptnpick", "71b9100b14ce", 6, "4eb9"),   # ... -> 0x400a1030(bank, N); CL40: its flash
    (0x40035522, "cl_ptnbank", "71b9100b14ce", 6, "4eb9"),   # ... -> PAT_HASDATA(N, bank): green
    (0x400354ae, "cl_ptnbank2", "71b980000002", 6, "4eb9"),  # mvzb 0x80000002,d0: a cue in it: yellow
    (0x40035432, "cl_ptnpat", "71b9100b14d0", 6, "4eb9"),    # mvzb 0x100b14d0,d0: the red one (16: none)
    # CL44 (the user, 2026-11-22): stock's [BANK] + bank trig + pattern trig inside Clyps -- the view pages to that bank
    (0x4007b37c, "cl_bkpick", "4eb9400a1030", 6, "4eb9"),    # jsr 0x400a1030(bank, pattern) in the [BANK] layer
    # CLYPS 2 (the author, 2026-11-25; scope §10.3): names follow stock's copy / paste / clear and their undo
    (0x4002994e, "cl_ncpt", "42b9460c80f4", 6, "4eb9"),      # COPY TRACK (audio): clr.l 0x460c80f4
    (0x40029742, "cl_ncpm", "42b9460c80f4", 6, "4eb9"),      # COPY MIDI TRACK
    (0x4002b9a8, "cl_npst", "70014fef000c4e75", 8),          # PASTE TRACK success: moveq #1,d0; lea 12(sp); rts
    (0x4002b64c, "cl_npsm", "70014fef000c4e75", 8),          # PASTE MIDI TRACK success
    (0x4002b96c, "cl_nunt", "42b9460c80f4", 6, "4eb9"),      # UNDO TRACK (a paste)
    (0x4002b610, "cl_nunm", "42b9460c80f4", 6, "4eb9"),      # UNDO MIDI TRACK
    (0x4005f128, "cl_nclt", "4eb940039df4", 6, "4eb9"),      # CLEAR TRACK TRIGS: jsr 0x40039df4(pat, trk, flags)
    (0x4005f0ac, "cl_nclm", "4eb940039b00", 6, "4eb9"),      # CLEAR MIDI TRACK TRIGS: jsr 0x40039b00
    (0x4002b450, "cl_nuct", "42b9460c80f4", 6, "4eb9"),      # UNDO TRACK TRIGS (a clear)
    (0x4002b392, "cl_nucm", "42b9460c80f4", 6, "4eb9"),      # UNDO MIDI TRACK TRIGS
    (0x40026edc, "cl_ncpp", "42b9460c80f4", 6, "4eb9"),      # COPY PATTERN
    (0x4002bab8, "cl_npsp", "7001508f4e75", 6),              # PASTE PATTERN success: moveq #1,d0; addq #8,sp; rts
    (0x4002ba82, "cl_nunp", "42b9460c80f4", 6, "4eb9"),      # UNDO PATTERN (a paste or a clear)
    (0x40060e52, "cl_nclp", "4eb94003a244", 6, "4eb9"),      # CLEAR PATTERN: jsr 0x4003a244(pat)
]


# TRACK held + [YES] / [NO] (the user, 2026-11-02): the TRACK-held sub-map 0x400d164a's records, press and
# release fields, stock ARM / DISARM REC TRK -> cl_tsy / cl_tsn (which call stock's while the Recording Setup
# menu is open). (record, field offsets, stock handler, symbol)
# C2-N (the author, 2026-11-27): [FUNC]'s sub-map record for [PTN] (stock: press = the arranger 0x40061010, no
# release) -> cl_fpk: Clyps' ORIG / PROJ pattern gestures from outside, the arranger on the release.
# (record, its key code, {field offset: stock handler}, symbol)
SUBMAP = [(0x400d15e2, 0x31, {2: 0x400834d8, 6: 0x400834d8}, "cl_tsy"),     # TRACK held + [YES]
          (0x400d15fc, 0x32, {2: 0x40083488, 6: 0x40083488}, "cl_tsn"),     # TRACK held + [NO]
          (0x400bf488, 0x2e, {2: 0x40061010, 6: 0x00000000}, "cl_fpk")]     # [FUNC] held + [PTN]


def assemble():
    """-> (ROM bytes at CAVE, DRAM bytes at dram.ARENA_BASE, symbols)"""
    o, elf = ROOT / "out/patch_clyps.o", ROOT / "out/patch_clyps.elf"
    rom, dr = ROOT / "out/patch_clyps.bin", ROOT / "out/patch_clyps_dram.bin"
    if VARIANT:
        o, elf = OUT.parent / "patch_clyps.o", OUT.parent / "patch_clyps.elf"
        rom, dr = OUT.parent / "patch_clyps.bin", OUT.parent / "patch_clyps_dram.bin"
    defs = ["--defsym", f"{VARIANT}=1"] if VARIANT else []
    if KYOTI:
        defs += ["--defsym", "CLYPS_ALLDRAM=1"]
        for sym, key in {**DJ_SYMS, **BP_SYMS}.items():   # DIRECT JUMP's / BLACKPYRAMIDS_303's entries, when in the image
            v = kyoti_place.at(key, None)
            if v is not None:
                defs += ["--defsym", f"{sym}=0x{int(v):x}"]
    subprocess.run(["m68k-elf-as", "-mcpu=5407", "-o", o, SRC] + defs, check=True, cwd=ROOT)
    r = subprocess.run(["m68k-elf-ld", f"-Ttext=0x{CAVE:x}", f"--section-start=.dram=0x{DRAM_AT:x}",
                        "-o", elf, o], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"link failed (a pc-relative branch between the ROM and DRAM parts?)\n{r.stderr}")
    hdr = subprocess.run(["m68k-elf-objdump", "-h", elf], capture_output=True, text=True, check=True).stdout
    lines = hdr.splitlines()
    for i, l in enumerate(lines):          # every allocated section with bytes must be one of the two
        f = l.split()
        if len(f) >= 7 and f[0].isdigit() and int(f[2], 16) and "ALLOC" in lines[i + 1] \
                and f[1] not in (".text", ".dram"):
            sys.exit(f"patch_clyps: unexpected section {f[1]} ({int(f[2], 16)} B)")
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", "-j", ".text", elf, rom], check=True, cwd=ROOT)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", "-j", ".dram", elf, dr], check=True, cwd=ROOT)
    nm = subprocess.run(["m68k-elf-nm", elf], capture_output=True, text=True, check=True).stdout
    syms = {p[2]: int(p[0], 16) for p in (l.split() for l in nm.splitlines()) if len(p) == 3}
    if syms.get("cl_bss") != DRAM_AT + dr.stat().st_size:
        sys.exit("cl_bss is not the DRAM part's end")
    if KYOTI:                                       # build_kyoti.py reads the symbols beside the blob
        (ROOT / "out/patch_clyps_dram.elf").write_bytes(pathlib.Path(elf).read_bytes())
    return rom.read_bytes(), dr.read_bytes(), syms


def main():
    if not STOCK_SECT.exists():
        sys.exit(f"missing {STOCK_SECT} -- run ./fetch-os.sh and ./analyze.sh first")
    img = bytearray(STOCK_SECT.read_bytes())
    stock = bytes(img)
    o = lambda a: a - BASE
    blob, dblob, syms = assemble()
    if KYOTI and blob:
        sys.exit(f"KYOTI: the all-DRAM layout left {len(blob)} B in .text")
    if CAVE + len(blob) > FREE_END:
        sys.exit(f"patch_clyps ({len(blob)} B) runs past the free zone end 0x{FREE_END:x}")
    if any(img[o(CAVE):o(CAVE) + len(blob)]):
        sys.exit(f"cave 0x{CAVE:08x} is not stock-zero")
    img[o(CAVE):o(CAVE) + len(blob)] = blob
    print(f"  patch_clyps {len(blob)} B @ 0x{CAVE:08x}..0x{CAVE + len(blob) - 1:08x} "
          f"({FREE_END - CAVE - len(blob)} B left)")
    detours = [d for d in DETOURS if not (VARIANT == "NOFILES" and d[1].startswith("cl_h"))]
    for site, sym, exp, n, *op in detours:
        exp = bytes.fromhex(exp)
        if bytes(img[o(site):o(site) + len(exp)]) != exp:
            sys.exit(f"detour 0x{site:08x} ({sym}): {bytes(img[o(site):o(site)+len(exp)]).hex()} "
                     f"is not stock {exp.hex()}")
        img[o(site):o(site) + n] = (bytes.fromhex(op[0]) if op else b"\x4e\xf9") + syms[sym].to_bytes(4, "big") \
            + b"\x4e\x71" * ((n - 6) // 2)
        print(f"    0x{site:08x} -> {sym} 0x{syms[sym]:08x}")
    for rec, code, fields, sym in SUBMAP:
        if img[o(rec)] != code:
            sys.exit(f"sub-map record 0x{rec:08x} is not stock")
        for f, stock_h in fields.items():
            if int.from_bytes(img[o(rec) + f:o(rec) + f + 4], "big") != stock_h:
                sys.exit(f"sub-map record 0x{rec:08x}+{f} is not stock 0x{stock_h:08x}")
            img[o(rec) + f:o(rec) + f + 4] = syms[sym].to_bytes(4, "big")
        print(f"    0x{rec:08x} (sub-map record, key 0x{code:02x}) -> {sym} 0x{syms[sym]:08x}")
    # the 0x80006a40..0x80006abf scratch block is not ours (CLAUDE.md)
    hits = [at + i for at, b in ((CAVE, blob), (dram.ARENA_BASE, dblob)) for i in range(0, len(b) - 3, 2)
            if 0x80006a40 <= int.from_bytes(b[i:i + 4], "big") < 0x80006ac0]
    if hits:
        sys.exit("patch_clyps references the 0x80006a40+ scratch block at " + ", ".join(map(hex, hits)))
    # stock keymap layers are never poked
    for rec in (0x400bf0be, 0x400bf0a4, 0x400d00ee, 0x400d00d4):
        if img[o(rec):o(rec) + 26] != stock[o(rec):o(rec) + 26]:
            sys.exit(f"stock layer record 0x{rec:08x} modified")
    bss = syms["CL_BSS_SIZE"]
    if KYOTI:
        # build_kyoti.py links this unit into its DRAM image (with these buffers) and appends the
        # loader; here only the detours and the blob
        OUT.write_bytes(bytes(img))
        (ROOT / "out/clyps_syms.txt").write_text("".join(f"{k} 0x{v:08x}\n" for k, v in sorted(syms.items())))
        print(f"  KYOTI: all DRAM, {len(dblob):,} B linked at 0x{DRAM_AT:08x} + {bss:,} B buffers; "
              f"DIRECT JUMP: " + (", ".join(f"{k} 0x{syms[k]:08x}" for k in DJ_SYMS if k in syms) or "none")
              + "; BLACKPYRAMIDS_303: " + (", ".join(f"{k} 0x{syms[k]:08x}" for k in BP_SYMS if k in syms) or "none"))
        return
    append, rep = dram.build(dblob, (OUT.parent / "_dram") if VARIANT else ROOT / "out/_dram_clyps", img, bss=bss)
    print(f"  DRAM: {rep['raw']:,} B linked at 0x{rep['base']:08x} + {bss:,} B buffers "
          f"(0x{syms['cl_bss']:08x}..0x{syms['cl_bss'] + bss:08x}); packed {rep['packed']:,} B, stage "
          f"0x{rep['stage']:08x}; reserve {rep['pages']:,} pages ({rep['reserve_bytes']:,} B), "
          f"{rep['pages_left']:,} of {dram.PAGES:,} left; loader + payload {rep['append']:,} B at "
          f"0x{dram.LOADER_AT:08x}")
    img += append
    OUT.write_bytes(bytes(img))
    if VARIANT:
        (OUT.parent / "clyps_syms.txt").write_text("".join(f"{k} 0x{v:08x}\n" for k, v in sorted(syms.items())))
        print(f"  variant {VARIANT}: {OUT} (render only, not sealed, no .syx)")
        return
    seal(__file__, OUT)
    print(f"  {OUT.name}: {sum(a != b for a, b in zip(stock, img))} bytes changed vs stock, "
          f"+{len(img) - len(stock):,} B appended")
    (ROOT / "out/clyps_syms.txt").write_text("".join(f"{k} 0x{v:08x}\n" for k, v in sorted(syms.items())))
    if not EFT.exists() or not STOCK_SYX.exists():
        print("  (EFT tool or stock syx missing -- no .syx/.bin wrap)")
        return
    env = dict(os.environ, EFT_EMIT_CONTAINER=str(ELEK))
    r = subprocess.run([str(EFT), "-i", str(STOCK_SYX), "-c", "3", str(OUT), "-V", VERSTR,
                        "-o", str(OUT_SYX)], capture_output=True, text=True, env=env, cwd=ROOT)
    if "too long" in r.stdout:
        sys.exit(f'version string "{VERSTR}" does not fit the 10-char field')
    subprocess.run(["python3", "tools/make_bin.py", str(ELEK), "-o", str(OUT_BIN)], check=True, cwd=ROOT)
    print(f"  {OUT_SYX.name} (MIDI) + {OUT_BIN.name} (CF card), OS VERSION {VERSTR}")


if __name__ == "__main__":
    main()
