#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
RELOAD FROM PROJECT -- scaled-down / SEQ-focused variant (NOTES.md "Session 43"
/ "44" / "47").

A trimmed sibling of build_reload.py.  build_reload.py (SEQ / ALL PARTS / WHOLE
PATTERN, patch_reload.s) still builds.  This one builds a SEPARATE image from
patch_reload3.s:

  stock 1.40C + the MIDI manual-trig fix + a stay-open 3-item picker window.

  UX (Session 44 -- OT-native):
    Hold [PTN] ~0.5 s  opens a sticky picker window (the OS's own hold event, as
                       used by [PAGE]-hold).  It opens with TRK SEQ highlighted
                       -> [PTN]-hold then [YES] is a complete gesture, no arrows.
                       A quick [PTN] tap is unchanged.
    arrows      UP/RIGHT prev / DOWN/LEFT next (wrapping):
                       TRK SEQ / PTN SEQ / PART + PTN SEQ.
    [YES]       execute the highlight, close the window.
    [NO]        close the window, execute nothing.
    No timeout -- like every stock menu, the window stays until you answer it.
    While it is open [YES]/[NO] act ONLY on the picker.

  TRK SEQ        -- reload the sequence data of the ONE currently-addressed track
                    (audio track if on the audio pages, MIDI track if on the MIDI
                    pages -- 0x80000000 / 0x80000012).  Everything for that track
                    (trigs, recorder trigs, trigless trigs/locks + p-lock values,
                    swing/slide, micro-timing, trig conditions, step count); the
                    other 7 tracks + pattern length/scale + the Part link untouched.
  PTN SEQ        -- reload the whole active pattern's sequence data from
                    bankNN.strd.  The Part ASSIGNMENT is preserved (masked out).
  PART + PTN SEQ -- faithful restore: PTN SEQ including the Part link, then apply
                    that saved Part to the engine (FUN_40009094).

  Dropped vs build_reload.py: "ALL PARTS" (the FUN_4004aab4(0..3) loop).

  Session ??: FIXED a bug Session 60 (NOTES.md) flagged but never addressed --
  rl_yes (the [YES] detour @ 0x4005e4c8) sits on the identical dead-hook mechanism
  that made DIRECTJUMP_V3 do nothing when flashed: [PTN] press unconditionally
  pushes a UI overlay keymap layer whose own YES record is NULL, so the runtime
  dispatch slot for YES goes to 0 -- and 0x4005e4c8 is never entered at all --
  for as long as [PTN] stays physically held.  A user who presses YES while
  still holding PTN (plausible: DIRECT JUMP trains exactly that gesture) would
  see nothing happen.  Fixed the same way DIRECT JUMP v4 was
  (build_directjump_v4.py, --defsym DJ_KEYMAP=1): write the real handler
  straight into the dead slot instead of relying on the detour to be reached.
  RELOAD2 needs it for BOTH keys it uses -- NO's slot in that same layer isn't
  NULL (it's 0x40056aa8), but that function is an unconditional no-op for every
  PTN_MODE this project's own [PTN]-hold gesture can produce, so it's shadowed
  too, falling back to it byte-for-byte otherwise.  The ORIGINAL 0x4005e4c8 /
  0x4005e25c detours are kept, unchanged -- they're what answers the picker
  once [PTN] has been released, the documented no-timeout common case.  Arrow
  keys have no record in that layer's table at all, so they were never affected.
  Full RE + design rationale: patch_reload3.s's own header comment; dynamic
  proof against the real stock layer-push code: emu_reload2_keymap.py.

  1. patch_reload3    -- six detours:
       rl_ptn   @0x4005a044  PTN key handler FUN_4005a044.  event 2 (HOLD) +
                             gates (playing, no arranger, no popup, no reload
                             queued) -> open the window (bare-text popup
                             FUN_4005a0e0), set PTN_USED so the [PTN] release
                             doesn't also open SELECT PATTERN.  Otherwise replay
                             the displaced prologue -> stock (quick tap = SELECT
                             PATTERN unchanged).
       rl_no    @0x4005e25c  NO handler.  [NO] with the window open -> close it,
                             execute nothing, swallow.  Otherwise -> stock.
       rl_yes   @0x4005e4c8  YES handler.  [YES] with the window open -> close
                             it, then arm the worker: TRK SEQ -> rl_arm_trk
                             {G_KIND=3, G_TRK/G_TMIDI from 0x80000000/0x12};
                             PTN SEQ -> G_KIND=1; PART + PTN SEQ -> G_KIND=2 --
                             all post FUN_40022778(1<<curbank).  Toast + swallow.
                             Window closed -> replay the stock prologue (DJ's
                             [PTN]+[YES] toggle is untouched -- rl_yes only acts
                             while G_MENU==1).
       rl_arr_a @0x4004b970  UP/RIGHT key handler (keycodes 0x34/0x21).  Window
                             open -> G_SEL prev, redraw, swallow.  Closed ->
                             replay the displaced prologue, fall through.
       rl_arr_b @0x400491a0  DOWN/LEFT key handler (keycodes 0x33/0x20).  Window
                             open -> G_SEL next, redraw, swallow.  Closed -> ditto.
       rl_job   @0x40085864  the storage task's type-0x14 case.  When G_KIND==1:
                             open bankNN.strd (28 KB of the loader's own 64 KB
                             buffer), read the 22-byte header, parse patterns
                             0..P sequentially with the firmware's own per-
                             pattern parser FUN_4008cebc (0..P-1 discarded to a
                             36 KB scratch, pattern P kept), then per G_KIND:
                             1 -> memcpy the whole 0x8ed8 slab, restore the live
                             Part-link byte (slab+0x8e57); 2 -> memcpy the whole
                             slab (Part link included) + FUN_40009094(bank,part);
                             3 -> memcpy only the selected track's region
                             (audio slab+t*0x91a len 0x91a / MIDI slab+0x48d0+
                             t*0x8b0 len 0x8b0).  Set 0x46c8028a, rejoin the
                             case's exit.  Open ENOENT -> exit d0=-12 -> the
                             stock "THIS BANK HAS NEVER BEEN SAVED!" dialog for
                             free.  Inert when G_KIND==0; a re-entrant real
                             RELOAD BANK is unaffected (worker latches + clears
                             G_KIND).

  No scratch BANK is used.  The worker writes nothing but pattern P's live slab
  (TRK SEQ: nothing but the one track's region within it).  No PERSONALIZE entry,
  no persistent state -> no 'ANDY' shadow / pea 0x64->0x70.

  STATUS: PTN SEQ emu-validated end to end (emu_reload2.py --combo + --patched).
  TRK SEQ + PART + PTN SEQ + the picker: static + assembly checked, --combo drives
  the arming.  Needs a hardware pass (FLASHING.md 4.7).

  HW-only from Session 42, plus (Session 44):
    - the OS hold-event threshold + feel for [PTN] (same mechanism as [PAGE]-hold);
    - whether an arrow press reaches rl_arr_a/b while the FUN_4005a0e0 popup is up
      (the base-view arrow routing) -- if not, the fallback is a hook in the event
      dispatcher FUN_40061b60;
    - that FUN_4005a044 is only the PTN key handler (all its globals are PTN's).

Usage:   python3 tools/build_reload_from_project.py [--diag] [VERSTR]   (default VERSTR = "140C_KYOTI")
Outputs: out/mainos_reload_from_project.bin, out/elek_reload_from_project.bin,
         out/OCTATRACK_OS1.40C_RELOAD_FROM_PROJECT.syx, out/OCTATRACK_RELOAD_FROM_PROJECT.bin

  --diag   Session 98 (reference/handoffs/RELOAD3_SEQFAIL_HANDOFF.md section 4): the
           SAME patch assembled with --defsym RL_DIAG=1, so every success message is
           replaced by four lines of the raw bytes and indices the worker used (see the
           RL_DIAG block in patch_reload3.s). Nothing under test moves. Written to
           SEPARATE files -- out/patch_reload3_diag.{o,elf,bin}, out/mainos_reload_from_project_diag.bin,
           out/OCTATRACK_OS1.40C_RELOAD_FROM_PROJECT_DIAG.syx, out/OCTATRACK_RELOAD_FROM_PROJECT_DIAG.bin -- so the
           shipping build and cave_syms' default ELF are never overwritten by a
           diagnostic (the trap build_qlrec_diag.py fell into). Default VERSTR
           "140C_RL3DG". Emulator gate: tools/diag_reload3_diagtoast.py.
"""
import os, pathlib, subprocess, sys
import kyoti_place                   # combined-image placement (build_kyoti.py); no-op standalone
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "dram"))
import dram                          # noqa: E402  (tools/dram/dram.py: the vendored platform loader)
from kyoti_status import gate, seal

gate(__file__)

BASE = 0x40000400
HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
STOCK_SECT = ROOT / "out/raw/section_3_MAIN_OS.bin"
STOCK_SYX = ROOT / "downloads/extracted/OCTATRACK_OS1.40C.syx"
EFT = ROOT / "vendor/elektron-firmware-tool/elektron-firmware-tool"
OUT = ROOT / "out/mainos_reload_from_project.bin"
ELEK = ROOT / "out/elek_reload_from_project.bin"
OUT_SYX = ROOT / "out/OCTATRACK_OS1.40C_RELOAD_FROM_PROJECT.syx"
OUT_BIN = ROOT / "out/OCTATRACK_RELOAD_FROM_PROJECT.bin"

DIAG = "--diag" in sys.argv
_args = [a for a in sys.argv[1:] if a != "--diag"]
VERSTR = _args[0] if _args else ("140C_RL3DG" if DIAG else "140C_KYOTI")
if DIAG:
    SFX = "_diag"
    OUT = ROOT / "out/mainos_reload_from_project_diag.bin"
    ELEK = ROOT / "out/elek_reload_from_project_diag.bin"
    OUT_SYX = ROOT / "out/OCTATRACK_OS1.40C_RELOAD_FROM_PROJECT_DIAG.syx"
    OUT_BIN = ROOT / "out/OCTATRACK_RELOAD_FROM_PROJECT_DIAG.bin"
else:
    SFX = ""

# Session 83: the cave base moved 0x400d7400 -> 0x400d6500. Session 82 reported
# patch_reload3 at 2036 B against a 2044 B ceiling and called cave space the
# binding constraint -- that was a FALSE constraint. The contiguous zero run
# containing this cave starts at 0x400d64da, i.e. 3878 B BELOW the old base, and
# build_merged.py (Session 48) had already lowered its own FREE_START to
# 0x400d6500 for exactly this reason ("the whole 0x400d64da..0x400d7c3c span is
# zero in stock"). Verified again here: stock is zero across 0x400d6500..0x400d73ff.
# Budget is now 0x400d7bfc - 0x400d6500 = 5884 B instead of 2044.
FREE_START = 0x400d6500

# (source, load addr, defsym, [(detour site, symbol, expected bytes, len, kind)])
PATCHES = [
    # MIDI_PLAYS_FREE_FIX (patch_trigscale) used to sit at the top of the free zone here
    # (0x400d7b00 -> 0x400d7bf0 in Session 80 continued (8), -> 0x400d7bfc in
    # Session 82 for the rl_draw redraw guard).  It is gone: it is its own octabam
    # module contribution, and every feature builder that carried a copy wrote the
    # same site 0x4009b6f2, which the remix ledger refuses.  patch_reload3's ceiling
    # is therefore FREE_END itself (measured: stock is zero from 0x400d7400 to
    # 0x400d7c3b and 0xff from 0x400d7c3c).
    # 2026-11-08 (3): in DRAM, standalone too -- the quantized landing stages up to a whole pattern and
    # its Part (~43 KB) until its tick; the ROM cave has ~1.8 KB left. KYOTI gives its own address.
    ("patch_reload3", kyoti_place.at("patch_reload3", dram.ARENA_BASE), "RL_DONE=1" + (",RL_DIAG=1" if DIAG else ""),
     # Session 85 redesign + Session 86's two [BANK]-deferral sites -- SIX
     # detours; RELOAD2 had ten. Neither chord site
     # pokes a keymap layer record, the mechanism behind the DIRECT JUMP slot
     # collision and several picker-era routing bugs. Both open with the same
     # 6-byte prologue, so a 6-byte jmp fits each with no padding.
     [(0x4007af42, "rl3_bank_show", "487a04c442a7", 6, "jmp"),
      # Session 86 item 2: SELECT BANK moves from the PRESS to the RELEASE.
      # This site is inside stock's SHARED show tail (0x4007af30), which is reached
      # from the [BANK] press handler's `bras` at 0x4007af98 and from NOTHING else
      # in the image. Displaces pea %pc@(0x4007b408) ; clr.l -(sp). The gate is a
      # one-shot: a press returns without showing, and the release handler below
      # opens it for exactly one pass and calls the same tail, so the window, its
      # duration and its teardown are all stock's own.
      (0x4007b3e0, "rl3_bank_rel", "7002b0b9460e73c6", 8, "jmp"),
      # [BANK] RELEASE handler: moveq #2,d0 ; cmp.l 0x460e73c6,d0 (8 B -> jmp+nop).
      # The cmp must be replayed, because the resume point 0x4007b3e8 is stock's
      # own beq on it.
      (0x40083dc4, "rl3_ptn_trk", "2f02242f0008", 6, "jmp"),
      # [PTN]-overlay TRACK handler: move.l d2,-(sp) ; move.l 8(sp),d2.
      # All 8 references to it are the 8 [PTN] overlay track slots
      # (0x400bf124..0x400bf1da), so arriving there IS [PTN]+[TRACK].
      (0x40040250, "rl3_bank_trk", "2f02222f0008", 6, "jmp"),
      # Base TRACK handler: move.l d2,-(sp) ; move.l 8(sp),d1.  [BANK] does NOT
      # override track keys, so [BANK]+[TRACK] lands here; the handler tests the
      # BANK held-flag and otherwise replays into stock's own track select.
      (0x40085864, "rl_job", "2d4afd762f2a0004", 8, "jmp"),    # 0x14 case -- worker, unchanged
      # Session 83, carried over: doneFn's SUCCESS path, 6 B, immediately before
      # the `bsr.w 0x40023b68` that re-reads all 16 patterns. This is the
      # suppression that cut a reload from 6852 card reads to 354.
      (0x40023c62, "rl_done", "71f9460bd910", 6, "jmp"),
      # 2026-11-08 (2): [PTN] + [BANK] + trig = the pattern reload from the card
      (0x4005a044, "rl3_ptn_key", "202f00087201", 6, "jmp"),      # [PTN] press with [BANK] held
      (0x4007b2fc, "rl3_bank_trig", "2f0a2f02242f000c", 8, "jmp"),  # [BANK]-layer trig press
      # 2026-11-08 (3): the landing -- phase D of the tick, the wrap body, the UI task's 1/60 s tick
      (0x400a2530, "rl_tick", "4ab946c8028a", 6, "jmp"),
      (0x400a43a0, "rl_wrap", "201274018082", 6, "jmp"),
      (0x40056c28, "rl_uitick", "2039460d1e6c", 6, "jmp"),
      # 2026-11-13 (Clyps' trig-condition rule): COND_RESET's entry -- a reset of every track notes its tick
      (0x400a539c, "rl_creset", "4feffff448d70c04", 8, "jmp")]),
]

# Session 80 continued (2): the [BANK]-held keymap overlay layer.
# [BANK] press (0x4007af80) pushes layer struct 0x400cff14 through the same
# FUN_40031494 push+rebuild [PTN] uses; [BANK] release (0x4007b3e0) pops it via
# 0x4003146c.  Its records live at 0x400cff34: trigs 0x00-0x0f, NO (0x32) ->
# 0x4007b25c, then YES (0x31) at record index 17 = 0x400d00ee with press = NULL
# -- structurally identical to the [PTN] layer's own dead YES slot.  We poke
# rl_bank_yes into that press field (record + 2).
#
# The two [PTN]-layer pokes this build used to make (rl_yes_ptnheld into
# 0x400bf0be+2, rl_no_ptnheld into 0x400bf0a4+2) are GONE: moving the gesture
# to [BANK]+[YES] frees the [PTN] layer's YES slot for DIRECT JUMP v4's
# dj_toggle exclusively, which removes the merged-build collision that
# reference/MERGE.md's [YES] trampoline was built to work around.
BANK_LAYER_YES = 0x400d00ee
BANK_LAYER_YES_STOCK = bytes([0x31, 0x00]) + bytes(24)

FREE_END = 0x400d7c3c

# build_kyoti.py may carry this cave in DRAM (tools/dram/: the vendored platform loader).
# Then it is linked at the DRAM address it is given and NOT written into this image -- only
# its detours are; the combined builder appends it behind the loader. Unset in every
# standalone run, so this image is byte-for-byte what it was.
DRAM = True                          # 2026-11-08 (3): always (KYOTI: its loader carries it, ours otherwise)
KYOTI = kyoti_place.active()


def jmp(t):
    return b"\x4e\xf9" + t.to_bytes(4, "big")


def jsr(t):
    return b"\x4e\xb9" + t.to_bytes(4, "big")


def octabam_oracle():
    """The unit linked alone at the manifest's REFERENCE address the way octabam checks a DRAM unit
    (as -mcpu=54455, ld -Ttext, objcopy -O binary): it must be the manifest's REFERENCE, or octabam's
    build refuses the pin (2026-11-28: the toast commits left it stale)."""
    import hashlib, re
    man = ROOT / "octabam-modules/reload-from-project/manifest.py"
    m = re.search(r'REFERENCE = \(0x([0-9a-f]+), "([0-9a-f]{64})"\)', man.read_text())
    if not m:
        sys.exit(f"octabam oracle: no REFERENCE in {man.relative_to(ROOT)}")
    at = int(m.group(1), 16)
    o, e, bn = (ROOT / f"out/rl3_oracle.{x}" for x in ("o", "elf", "bin"))
    src = ROOT / "octabam-modules/reload-from-project/patch_reload3.s"
    subprocess.run(["m68k-elf-as", "-mcpu=54455", "-o", str(o), str(src)], check=True, cwd=src.parent)
    subprocess.run(["m68k-elf-ld", f"-Ttext=0x{at:x}", "-o", str(e), str(o)], check=True, capture_output=True)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", str(e), str(bn)], check=True)
    sha = hashlib.sha256(bn.read_bytes()).hexdigest()
    if sha != m.group(2):
        sys.exit(f"octabam oracle: patch_reload3.s linked at 0x{at:08x} is {bn.stat().st_size} B sha256 {sha};\n"
                 f"  {man.relative_to(ROOT)} REFERENCE says {m.group(2)} -- update it")
    print(f"  octabam oracle 0x{at:08x}: {bn.stat().st_size} B sha256 {sha[:16]}... = manifest REFERENCE")


# Sources that have moved out of tools/ into their own octabam module directory
# (one self-contained folder per module: manifest.py + sources + README.md).
SRC_DIR = {"patch_reload3": "octabam-modules/reload-from-project"}


def assemble(name, at, defsym):
    # --diag: the reload patch's outputs get a _diag suffix so the shipping ELF (which
    # cave_syms.py reads by default) is never replaced by a diagnostic build.
    out = name + (SFX if name == "patch_reload3" else "")
    aso = ["m68k-elf-as", "-mcpu=5407"]
    for d in (defsym.split(",") if defsym else []):
        aso += ["--defsym", d]
    aso += ["-o", f"out/{out}.o", f"{SRC_DIR.get(name, 'tools')}/{name}.s"]
    subprocess.run(aso, check=True, cwd=ROOT)
    subprocess.run(["m68k-elf-ld", f"-Ttext=0x{at:x}", "-o", f"out/{out}.elf", f"out/{out}.o"],
                   check=True, cwd=ROOT, capture_output=True)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", f"out/{out}.elf", f"out/{out}.bin"],
                   check=True, cwd=ROOT)
    nm = subprocess.run(["m68k-elf-nm", f"out/{out}.elf"], capture_output=True, text=True).stdout
    syms = {p[2]: int(p[0], 16) for p in (l.split() for l in nm.splitlines()) if len(p) == 3}
    return (ROOT / f"out/{out}.bin").read_bytes(), syms


def main():
    if not STOCK_SECT.exists():
        sys.exit(f"missing {STOCK_SECT} -- run ./fetch-os.sh and ./analyze.sh first")
    img = bytearray(STOCK_SECT.read_bytes())
    stock = bytes(img)

    def o(a):
        return a - BASE

    syms, spans, placed = {}, [], {}
    print("=== assemble + detour ===")
    for name, at, defsym, detours in PATCHES:
        blob, s = assemble(name, at, defsym)
        syms[name] = s
        placed[name] = (at, blob)
        if DRAM and name == "patch_reload3":
            if 0x40000400 <= at < 0x40000400 + len(img):
                sys.exit(f"patch_reload3_dram: 0x{at:08x} is inside the OS image, not DRAM")
            print(f"  {name:16s} {len(blob):,} B linked at 0x{at:08x} (DRAM: "
                  + ("carried by the combined image's loader)" if KYOTI else "the loader is appended below)"))
        else:
            co = o(at)
            if any(img[co:co + len(blob)]):
                sys.exit(f"cave 0x{at:08x} ({name}) not free: {bytes(img[co:co+16]).hex()}")
            spans.append((at, at + len(blob), name))
            img[co:co + len(blob)] = blob
            print(f"  {name:16s} {len(blob):3d} B @ 0x{at:08x} .. 0x{at+len(blob)-1:08x}")
        for site, sym, exp, n, kind in detours:
            exp = bytes.fromhex(exp)
            do = o(site)
            if bytes(img[do:do + len(exp)]) != exp:
                sys.exit(f"detour 0x{site:08x} ({name}:{sym}) unexpected: "
                         f"{bytes(img[do:do+len(exp)]).hex()} != {exp.hex()}")
            branch = jsr(s[sym]) if kind == "jsr" else jmp(s[sym])
            img[do:do + n] = branch + b"\x4e\x71" * ((n - 6) // 2)
            print(f"    0x{site:08x} -> {name}:{sym} 0x{s[sym]:08x}  ({kind}, {n} B)")

    # Session 85: this build pokes NO keymap layer record at all. RELOAD2 poked
    # rl_bank_yes into the [BANK] overlay's NULL YES slot, and earlier builds poked
    # the [PTN] overlay -- that mechanism caused the DIRECT JUMP slot collision and
    # several routing bugs. The chord design reaches both gestures by detouring
    # ordinary key handlers instead, so assert every overlay record is untouched.
    print("\n=== keymap overlays must be byte-for-byte stock ===")
    # 2026-11-08 (2): the [PTN] key handler carries exactly our jmp (rl3_ptn_key), nothing else
    a = o(0x4005a044)
    if bytes(img[a:a + 6]) != jmp(syms["patch_reload3"]["rl3_ptn_key"]) or \
            bytes(img[a + 6:a + 8]) != bytes(stock[a + 6:a + 8]):
        sys.exit("[PTN] key handler 0x4005a044 holds something other than the jmp to rl3_ptn_key")
    for addr, what in ((0x400d00ee, "[BANK]-layer YES record"),
                       (0x400d00d4, "[BANK]-layer NO record"),
                       (0x400bf0be, "[PTN]-layer YES record"),
                       (0x400bf0a4, "[PTN]-layer NO record"),
                       (0x4007af80, "[BANK] key handler")):
        # Session 86: 0x4007b3e0 ([BANK] release) is DELIBERATELY detoured now
        # (rl3_bank_rel), so it is no longer in this list. 0x4007af80 STAYS: we
        # splice its shared show TAIL at 0x4007af42, never the handler entry, so
        # the dispatch table still points at stock code for the [BANK] press.
        a = o(addr)
        if bytes(img[a:a + 8]) != bytes(stock[a:a + 8]):
            sys.exit(f"{what} 0x{addr:08x} was modified -- this build must poke no layer records")
    print("  all [PTN]/[BANK] overlay records and the [BANK] handler untouched; [PTN] handler = our jmp only")
    # the 8 TRACK slots of [CUE]'s held sub-map (0x400bf2a0 -> 0x400bf122; Session 85
    # called them the [PTN] overlay's, wrongly) must still point at the handler we
    # detour, not at us -- we detour the handler, we do not repoint the records.
    for i in range(8):
        rec = 0x400bf122 + i * 26
        a = o(rec + 2)
        if int.from_bytes(bytes(img[a:a + 4]), "big") != 0x40083dc4:
            sys.exit(f"[CUE] sub-map TRACK slot {i} (0x{rec:08x}) no longer points at 0x40083dc4")
    print("  all 8 [CUE] sub-map TRACK slots still point at 0x40083dc4 (we detour it, not them)")

    # Session 98: the 0x80006a40..0x80006abf scratch block is overwritten on hardware
    # (QUANTIZE_LIVE_REC_TOGGLE Sessions 94-96; RELOAD_FROM_PROJECT's own request bytes, handoff section 10). The reload
    # patch must not reference it at all. Scan every even offset for an absolute longword
    # in that range (m68k operands are 2-byte aligned).
    at, blob = placed["patch_reload3"]
    hits = [at + i for i in range(0, len(blob) - 3, 2)
            if 0x80006a40 <= int.from_bytes(blob[i:i + 4], "big") < 0x80006ac0]
    if hits:
        sys.exit("patch_reload3 still references the 0x80006a40+ scratch block at "
                 + ", ".join(f"0x{h:08x}" for h in hits))
    print("  patch_reload3 references nothing in 0x80006a40..0x80006abf")

    spans.sort()
    if not spans:
        print("  no ROM caves (patch_reload3 is in DRAM)")
    for (a1, b1, n1), (a2, b2, n2) in zip(spans, spans[1:]):
        if b1 > a2:
            sys.exit(f"cave overlap: {n1} 0x{a1:x}..0x{b1:x} / {n2} 0x{a2:x}..0x{b2:x}")
    if spans and spans[0][0] < FREE_START:
        sys.exit(f"cave starts below the free zone (0x{spans[0][0]:x} < 0x{FREE_START:x})")
    if spans and spans[-1][1] > FREE_END:
        sys.exit(f"cave runs past the free zone end (0x{spans[-1][1]:x} > 0x{FREE_END:x})")
    print("  no overlaps; all within the free cave")

    if not KYOTI:
        # 2026-11-08 (3): the unit rides in DRAM -- tools/dram's loader + payload after the OS image
        at, blob = placed["patch_reload3"]
        if at != dram.ARENA_BASE:
            sys.exit(f"patch_reload3 is linked at 0x{at:08x}, not the arena base 0x{dram.ARENA_BASE:08x}")
        append, rep = dram.build(blob, ROOT / ("out/_dram_reload" + SFX), img)
        print(f"  DRAM: {rep['raw']:,} B at 0x{rep['base']:08x}; packed {rep['packed']:,} B; reserve "
              f"{rep['pages']:,} pages ({rep['reserve_bytes']:,} B), {rep['pages_left']:,} of {dram.PAGES:,} "
              f"left; loader + payload {rep['append']:,} B at 0x{dram.LOADER_AT:08x}")
        img += append
    OUT.write_bytes(bytes(img))

    seal(__file__, OUT)
    changed = sum(1 for a, b in zip(stock, img) if a != b)
    print(f"\n  {OUT.name}: {changed} bytes changed vs stock")
    octabam_oracle()

    # --- MIDI_PLAYS_FREE_FIX (patch_trigscale) is NOT in this image ----------------------
    # It is its own contribution as an octabam module.  Five KYOTI feature builders
    # each used to fold in a copy, and every copy wrote the same site 0x4009b6f2 --
    # which the remix ledger refuses, so no two of those features could ever be
    # selected into one remix.  feature_image.py adds it where a combined image
    # wants it; the batch-bugfixes module owns it for octabam.
    _PFF = 0x4009b6f2 - BASE
    if bytes(img[_PFF:_PFF + 18]) != bytes(stock[_PFF:_PFF + 18]):
        sys.exit("  0x4009b6f2 is not stock -- patch_trigscale crept back into this image")
    print("  MIDI_PLAYS_FREE_FIX not in this image (0x4009b6f2 left stock) -- it is its own module")

    if not EFT.exists() or not STOCK_SYX.exists():
        print("\n  (EFT tool or stock syx missing -- skipping the .syx/.bin wrap)")
        return
    print("\n=== wrap ===")
    env = dict(os.environ, EFT_EMIT_CONTAINER=str(ELEK))
    r = subprocess.run([str(EFT), "-i", str(STOCK_SYX), "-c", "3", str(OUT),
                        "-V", VERSTR, "-o", str(OUT_SYX)], capture_output=True, text=True, env=env, cwd=ROOT)
    print("  " + "\n  ".join(l for l in r.stdout.splitlines()
                             if "version" in l or "emitted" in l or "wrote" in l))
    if "too long" in r.stdout:
        sys.exit(f'  version string "{VERSTR}" ({len(VERSTR)}) does not fit the 10-char field')
    subprocess.run(["python3", "tools/make_bin.py", str(ELEK), "-o", str(OUT_BIN)], check=True, cwd=ROOT)

    print(f"\n  {OUT_SYX.name}  (MIDI DIN)  +  {OUT_BIN.name}  (CF card)")
    print(f"  version screen / SYSTEM STATUS -> OS VERSION will read:  {VERSTR}")
    if DIAG:
        print("  ** DIAGNOSTIC BUILD ** every reload message is replaced by four lines of hex:")
        print("     P <live before copy> S <snapshot>   |  L <live at doneFn> K <live cache>")
        print("     C bptm W bptm D bp (chord/worker/doneFn bank,pat,trk,midi)  |  Mn Vn Kn R rr")
        print("     Read it with reference/handoffs/RELOAD3_SEQFAIL_HANDOFF.md section 4.")
    print("  [PTN]  + [TRACK n]  ->  reload track n's CF-saved sequence. Part untouched.")
    print("                          toast: TRK SEQ / RELOADED FROM PROJ")
    print("  [BANK] + [TRACK n]  ->  the same, PLUS track n's slice of the Part as the project")
    print("                          was saved (machine, FX, pages, scene locks, LFO designer);")
    print("                          every other track and the rest of the Part untouched.")
    print("                          toast: TRK FULL / RELOADED FROM PROJ")
    print("  [PTN] + [BANK] + trig N  ->  pattern N of the playing bank from the card (the whole pattern")
    print("                          and its Part), then the OT goes to it. toast: PATTERN A05 / RELOADED FROM PROJ")
    print("  SELECT BANK now opens on the [BANK] RELEASE, not the press, so neither")
    print("    chord flashes a window. A plain [BANK] tap still toggles it as stock does.")
    print("  Reloads NEVER touch the transport: the playhead and the internal metronome")
    print("    keep their phase (RELOAD_NOW is not armed on any path).")
    print("  Deferred to later, by the user's own scoping: all-tracks and whole-bank reload.")
    print("  Revert = flash downloads/extracted/OCTATRACK_OS1.40C.syx")


if __name__ == "__main__":
    main()
