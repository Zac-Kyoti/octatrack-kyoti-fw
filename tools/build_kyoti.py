#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
KYOTI V1.9 / V1.9C -- every FINAL feature in one image except BLACKPYRAMIDS_303 and VARISPEED_EMUS.
Two images (the author, 2026-11-15; the plain one renamed V1.9 on 2026-12-11):

  KYOTI V1.9   (default)  RELOAD_FROM_PROJECT + DIRECT JUMP V7.3, no Clyps       OS VERSION "KYOTI V1.9"
  KYOTI V1.9C  (--clyps)  CLYPS with DIRECT JUMP V7.3 built in, no RELOAD         OS VERSION "KYOTI 1.9C"

    MUTE MODE (OT / OTFX / OTFX-T / DT-T)      QUANTIZE LIVE REC toggle
    SIDE-CHAIN COMPRESSOR (cross-core)         TRIGLESS-LOCK AUTO-REMOVE
    RELOAD FROM PROJECT | CLYPS                DIRECT JUMP V7.3
    REC TRIG MUTE ([TRACK]+[REC], CC 80)       VARISPEED (TSTR VARI + QUAN)
    the bug fixes: MIDI_PLAYS_FREE_FIX, PATTERN LED, PART_CHANGE_CARRYOVER_FIX

V1.9 vs V1.8 (the author, 2026-12-11): the name only -- the same features, OS VERSION "KYOTI V1.9". The Clyps
forms took the 1.9 name the same day: V1.9C = V1.8C renamed (the same MAIN OS, 429093f2...); V1.9BC = V1.8BC
with BLACKPYRAMIDS_303's lite voice (BC_LITE9's MAIN OS, flashed and checked by the author 2026-12-11).
V1.8BC (the 4x voice) builds from tag ref/kyoti-v1.8bc-2026-12-05.

V1.8 vs V1.7 (FINAL 2026-11-15; V1.7 builds from tag ref/kyoti-v1.7-2026-11-09): RELOAD_FROM_PROJECT with
Clyps' landing rules (FINAL 2026-11-14) and DIRECT JUMP V7.3 (FINAL 2026-11-16: the last restart, PLAY or a
stock pattern switch, is a jump's time origin). Not flashed as this image; each feature is confirmed on its own,
RELOAD after a jump in the emulator.
V1.8C: CLYPS joins and RELOAD_FROM_PROJECT leaves (they share hook sites; Clyps' card reloads replace
it). Clyps owns the phase-D site 0x400a1f72 and chains dj_land (SUPERSEDE). Both live in DRAM; Clyps'
buffers follow its unit (about 10 MB of the sample/recorder pool). Flashed and checked by the author as
"KY+CL DJC9" (DIRECT JUMP V7.2.2) and, with V7.3, as "KY18C DJR1" (the same mainos as the FINAL, 9d1a29c9...).

--clyps-bp (alias --bc): KYOTI V1.8BC (the author, 2026-11-17; FINAL 2026-11-19): V1.8C + BLACKPYRAMIDS_303, with both
SPRING REVERB and PLATE REVERB given up. Their DSP P modules are 1,657 contiguous words on each core
(A P:$1000..$1679, B P:$0dc0..$1439): SIDE-CHAIN's DSP section from PLATE's first word, the voice right
after it (inside SPRING's module), DARK REV's helper at SPRING's last 35 words as in the voice's own build.
Both builders take the placement (sc_dsp_org_*, bp_dsp_org_*) and give up both effects with identical
bytes (SHARED_OK); PLATE's ColdFire descriptor record stays stock (only its chooser rows and id2e go).
The voice's ColdFire runtime is a unit of this image's one DRAM payload (before Clyps, which stays last),
not its own loader + reserve. ERASE_EMPTY_TRIGLESS_LOCKS skips BLKPYRAMD tracks (patch_triglock_bp: an
empty trigless lock is a tie there). One BLKPYRAMD per DSP core on every path (2026-11-17): Clyps is
assembled with the voice runtime's bp_refuse_load (BP_CLASH: a FULL load that would put a second one on a
core is refused whole) and bp_uitail (BP_UITAIL: the UI-tail net); Clyps owns the tail site 0x40062d1c and
calls the net first (SUPERSEDE), so the voice is built before Clyps here. out/KYOTI/, OS VERSION BC_VERSTR,
pinned in kyoti_status.FINAL (mainos_kyoti_v1.9bc.bin). Flashed and checked by the author (FLASHING §4).

--clyps-standalone: the standalone CLYPS image (out/CLYPS/, OS VERSION "CLYPS V1.0"), what
`python3 tools/build_clyps.py` builds. Clyps never ships without DIRECT JUMP (the author, 2026-11-15),
so it is V1.8C's composition cut down to CLYPS + DIRECT_JUMP_KYOTI + the three BATCH_BUGFIXES; its DRAM
payload is byte-identical to V1.8C's. build_clyps.py's own bare image (KYOTI_UNIT=1) is a test image
for the emulator harnesses, never promoted.

V1.7 vs V1.6 (WIP 2026-11-01; V1.6 builds from the commit before this one): the DELAY sounds as in stock
again. V1.1-V1.6 kept ~2 KB of code in midisc's "SAFE_CAVE" 0x400d24d0..0x400d2cdc, which is entries
508..1022 of the stock DELAY's filter-coefficient table (0x400d1ce0; stock 0 = filter open): every DELAY
with BASE+WDTH >= 127, the default included, low-passed its repeats with a code word as the pole. SAFE is
gone (no zone may touch the table; seal() refuses any image that changes it); DIRECT JUMP moves to DRAM
(beside RELOAD_FROM_PROJECT, the same 6 KB arena page) and the classic cave takes the eight SAFE pieces.
No feature changes; only addresses.

V1.6 vs V1.5 (FINAL 2026-10-22, flashed; V1.5 builds from tag ref/kyoti-v1.5-2026-10-22): SIDECHAIN_COMPRESSOR
is the base-width version (FINAL 2026-10-22: base-width key filter KBAS / KWID, MON on page 2's
slot 7; the previous one-knob KFLT version builds, WIP, as SIDECHAIN_COMPRESSOR light). Its
ColdFire unit is 600 B (338 before), still in SAFE; its DSP
section, 677 words, still in SPRING REVERB's P module. MUTE MODE's muted-KEY exemption follows
it (KEY stays in slot 8). A COMPRESSOR saved under V1.5 loads with a different page 2 (README).

V1.5 vs V1.4 (FINAL 2026-10-16; it replaces V1.4, which still builds from 19348d9):
- VARISPEED (tools/build_varispeed.py, the plain build: ColdFire only, the DSP stock) joins. Its
  one 2,388 B unit takes the start of the proven cave, 0x400d6500, its standalone address, so
  its builder runs unchanged.
- RELOAD_FROM_PROJECT moves to DRAM again (as in V1.2-V1.3, hardware-confirmed there): key-handler
  and sys-task code, carried by the loader (tools/dram/), one 6 KB arena page.
- SIDECHAIN_COMPRESSOR is the 2026-10-20 FINAL build (keybus Y:$7e00, one-pass sctap, MON and
  KEY declick).
SPRING REVERB is still given up by SIDE-CHAIN alone.

V1.4 vs V1.3: V1.2's earlier varispeed module is removed (2026-10-13; VARISPEED and
VARISPEED_EMUS replace it, reference/handoffs/VARISPEED_SPEC.md). The image is ROM-only again and SPRING REVERB is removed by SIDE-CHAIN
alone. RELOAD_FROM_PROJECT returns from DRAM to the proven cave; EMPTY_PATTERN_LED_FIX moves to
SAFE_CAVE to make room (V1.2's RELOAD and DIRECT JUMP fixes grew both, so V1.1's ROM plan no longer
fits as it was).

V1.3 vs V1.2: PLATE REVERB works again. V1.2 reclaimed SPRING REVERB's descriptor 0x38 bytes
early (from its entry start E, not from P = E+0x38), so that module's widget clone overwrote PLATE's
own tail: its 12 encoder-handler pointers (P+0x15a) and its enable nibbles (P+0x18a/P+0x18e).
The PLATE page showed random slots and its knobs did nothing (reference/kb/caves.md §0).

V1.2 vs V1.1: the earlier varispeed module (rev 17, FINAL 2026-10-08) joins; RELOAD_FROM_PROJECT's
displaced mvz.w replayed zero-extended; DIRECT JUMP guards every step-length lookup.

V1.1 vs V1.0 (withdrawn 2026-10-06). V1.0 used five midisc pads -- CAVE2, RELOAD_CAVE,
SEAM_CAVE, SCENE_PASTE_CAVE and FILT_PERSIST_LOAD_CAVE. All five lie inside the
parameter-page descriptor table 0x400d2e52..0x400d5f00. That table is live data: its zero
bytes are "use the default" pointers and enable nibbles. V1.0 crashed on an FX page set to
NONE and on T8's MASTER PLAYBACK/LFO page (reference/kb/caves.md §0). V1.1 drops those pads,
and refuses any placement inside the table except SPRING's own entry, which the image makes
unreachable.

RAM. A plan may put pieces in "DRAM": linked at an arena reserve and carried by octabam's
platform loader (vendored in tools/dram/, MIT), sized in whole 6 KB arena pages of the 85.5 MB
sample/recorder pool. V1.2-V1.3 used it for RELOAD_FROM_PROJECT, V1.4 was ROM-only, and V1.5-V1.6 use
it for RELOAD_FROM_PROJECT again (VARISPEED needs the proven cave's room).

Boot splash and SYSTEM STATUS -> OS VERSION read VERSTR below.

Method -- compose the finished builds, never re-implement them.
Each feature's own builder is run in a SANDBOX copy of the tree (so nothing it
writes lands in out/), with its caves moved to the addresses this build allocates
(tools/kyoti_place.py -- with no override every builder is byte-for-byte its
standalone self).  Its image is diffed against the base it was built from, and
the composite is that base plus the union of every delta.  Nothing about a
feature is re-derived here: SIDE-CHAIN's DSP payloads and descriptors, MUTE
MODE's menu surgery all come through untouched.

Why the caves move, and where to (reference/MERGE.md, reference/kb/caves.md):
the finished caves need ~9.6 KB and the classic cave holds 5.9 KB.  Zones, by the
evidence behind them:

  proven   0x400d6500..0x400d7c3c  this project's cave, hardware-proven for months.
           NOT from 0x400d64da: that is a runtime record table (base 0x400d64ca,
           24-byte records, fields +0x10/+0x14 written by 0x40001732, empty-slot
           finder 0x4000176c) -- the word at 0x400d64e2 is its terminator.
  midisc   midisc 1.40MIDISC8.2 ships code in each of these (tools/midisc/
           memory_map.py).  Ends are trimmed below any word stock references.
           V1.1 keeps only the two OUTSIDE the descriptor table: SAFE_CAVE and
           ENC_UNLOCK_CAVE (both also on octabam's free-ROM list).
  reclaim  stock data this very image makes unreachable:
           SPRING REVERB's ColdFire descriptor -- SIDE-CHAIN removes SPRING, and
             the only references to it are the two id2e entries it redirects to NONE;
           the three stock PERSONALIZE pointer arrays -- MUTE MODE relocates
             them (17 entries) and repoints all five references.
           The builders see these zeroed (a PREPARED base); the composite is
           checked to hold no reference into them from anything but our caves.

REC_TRIG_MUTE needs no zone for its code: it overwrites three stock routines nothing can
reach (its builder proves that on the image it is given, and the composite is re-scanned
below).  Its one runtime-written byte is the CAVE piece "rtm_mask".

Code on the engine/frame/ISR paths stays in the proven zone and SAFE_CAVE;
the thinner zones carry key-handler / page-draw code.

Merge blockers (reference/MERGE.md), resolved here:
  B1  MUTE MODE widens the ANDY restore over 0x800000d8.  DIRECT JUMP is built
      with DJ_MODE_IN_CAVE: its on/off word lives in its cave, re-loaded from
      flash every boot -> OFF at power-on by construction.  Asserted.
  B2  DIRECT JUMP writes the [PTN]-overlay YES record; RELOAD_FROM_PROJECT's standalone
      builder asserts that record stock.  Asserted here instead: every record
      RELOAD_FROM_PROJECT depends on is stock, and DIRECT JUMP's write is the only overlay
      change.

Verification, every run: every builder reports success in its sandbox; every
piece lies inside its zone and no two pieces overlap; feature deltas are
pairwise DISJOINT (SHARED_OK lists any pair allowed to write identical bytes; none
now); every byte that differs from stock has an owner; each
feature's delta, outside its caves, equals its standalone delta (a relocation
may move caves and the pointers into them, nothing else); no branch lands
inside any displaced span; B1, B2 and the reclaim invariants.

Usage:  python3 tools/build_kyoti.py                       KYOTI V1.9
        python3 tools/build_kyoti.py --clyps               KYOTI V1.9C
        python3 tools/build_kyoti.py --clyps-bp            KYOTI V1.9BC
        python3 tools/build_kyoti.py --clyps-standalone    the standalone CLYPS image
Outputs (out/KYOTI/, or out/CLYPS/): OCTATRACK_OS1.40C_<TAG>.syx (MIDI), OCTATRACK_<TAG>.bin
(CF card), mainos_<tag>.bin, <tag>_map.json (every placement + symbol).
"""
import hashlib, json, os, pathlib, shutil, struct, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from kyoti_status import gate, seal
import feature_exclusions                      # noqa: E402  pairs that never share an image
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "dram"))
import dram                                    # noqa: E402  (tools/dram/dram.py)

gate(__file__, note="""
KYOTI V1.9 (V1.9C with --clyps): every FINAL feature except BLACKPYRAMIDS_303 and VARISPEED_EMUS in
one image, nothing placed in the parameter-page descriptor table (V1.0, withdrawn 2026-10-06, crashed
because it did). RELOAD_FROM_PROJECT (or CLYPS) and DIRECT JUMP in DRAM.
""")

VERSTR = os.environ.get("KYOTI_VERSTR") or "KYOTI V1.9"   # a WIP image names itself (KYOTI_ALLOW_WIP builds)
TAG = "KYOTI_V1.9"
BASE = 0x40000400
ROOT = pathlib.Path(__file__).resolve().parent.parent
STOCK_SECT = ROOT / "out/raw/section_3_MAIN_OS.bin"
OUTDIR = ROOT / "out/KYOTI"
SANDBOX = OUTDIR / "_sandbox"
EFT = ROOT / "vendor/elektron-firmware-tool/elektron-firmware-tool"
STOCK_SYX = ROOT / "downloads/extracted/OCTATRACK_OS1.40C.syx"
ALIGN = 4

o = lambda a: a - BASE

# --- zones: name -> (lo, hi exclusive, class, why) -----------------------------------
ZONES = {
    "CAVE":  (0x400d6500, 0x400d7c3c, "proven",
              "this project's cave (from 0x400d6500 as every flashed build; 0xff from 0x400d7c3c)"),
    "ENC":   (0x400c45b0, 0x400c4700, "midisc", "ENC_UNLOCK_CAVE"),
    "SPRING": (0x400d5760, 0x400d58f0, "reclaim",
               "SPRING REVERB's CF descriptor record P 0x400d575e..; dead once SIDE-CHAIN removes SPRING"),
    "PERS1": (0x400b2a34, 0x400b2ab4, "reclaim",
              "stock PERSONALIZE labels+getters; dead once MUTE MODE relocates them"),
    "PERS2": (0x400b2ac0, 0x400b2b00, "reclaim",
              "stock PERSONALIZE setters; dead once MUTE MODE relocates them"),
}
# midisc's "SAFE_CAVE" 0x400d24d0..0x400d2cdc is NOT a zone any more (V1.7): it is entries 508..1022 of the
# stock DELAY's one-pole coefficient table at 0x400d1ce0 (stock 0 = filter open). V1.1-V1.6 kept ~2 KB of
# code there, and every DELAY with BASE+WDTH >= 127 (the default included) read a code word as its LP pole:
# darker repeats (NOTES 2026-11-01). No zone may overlap it (asserted), and seal() refuses any image that
# changes it (tools/kyoti_status.py STOCK_TABLES).
DELAY_TABLE = (0x400d1ce0, 0x400d2ce0)
# The parameter-page descriptor table: live data, zeros included (reference/kb/caves.md §0).
# No zone may overlap it except SPRING, whose entry this image makes unreachable (asserted).
# A record is the 0x192 bytes from P = E + 0x38 -- the pointer id2e holds and every reader
# indexes from (encoder handlers P+0x15a, enable nibbles P+0x18a/P+0x18e lie past E+0x192).
# V1.2 reclaimed SPRING from E and so overwrote PLATE's last 0x38 bytes: never use E bounds.
DESCRIPTOR_TABLE = (0x400d2e8a, 0x400d5f38)       # first P .. the machine table (last P + 0x192)
DESC_REC = 0x192
DESCRIPTOR_TABLE_OK = {"SPRING"}

# What each reclaim zone's deadness depends on, and the stock words that referenced it.
RECLAIM_WHOLE = {"SPRING": (0x400d575e, 0x400d58f0), "PERS1": (0x400b2a34, 0x400b2ab4),
                 "PERS2": (0x400b2ac0, 0x400b2b00)}

# --- the placement plan: zone -> pieces, packed in this order --------------------------
#   ROM: CAVE (the proven cave), ENC, and the reclaim zones. DRAM: pieces linked at the arena reserve,
#   carried by tools/dram/'s loader, which runs from the boot site 0x4000050c before any task or ISR:
#   RELOAD_FROM_PROJECT (V1.2-V1.3, V1.5-V1.6) and, from V1.7, DIRECT JUMP -- its phase-D hook ran from
#   DRAM on the unit in OBKYOTI6-12 (reference/kb/caves.md §5) -- so that the classic cave takes what sat
#   on DELAY's table (SAFE, above).
PLAN = {
    "DRAM":  ["patch_reload3",                     # RELOAD_FROM_PROJECT (V1.2-V1.3, V1.5-V1.8; not in V1.8C)
              "patch_directjump_v7",               # V1.7: out of CAVE (2,026 B), into the same arena page
              "bp_runtime",                        # V1.8BC: BLACKPYRAMIDS_303's runtime (before Clyps)
              "patch_varispeed_ui",                # VRG3: VARISPEED's UI-task code (the cave keeps its frame path)
              "patch_clyps_dram"],                 # V1.8C: LAST (its CL_BSS_SIZE buffers follow it)
    "CAVE":  ["patch_varispeed",                   # first: 0x400d6500, VARISPEED's own address (frame ISR)
              "patch_softmute", "patch_partreapply",
              # V1.7: everything that sat in SAFE (DELAY's table) until V1.6
              "personalize_getters", "personalize_setters", "personalize_labels",
              "patch_sidechain",                   # COMPRESSOR page formatters
              "ui_switch",                         # SIDE-CHAIN KEY's switch + KWID's clip (UI task)
              "patch_trigscale",                   # MIDI_PLAYS_FREE_FIX
              "patch_pattern_led",                 # EMPTY_PATTERN_LED_FIX
              "patch_mutemode",
              "rtm_mask"],                         # REC_TRIG_MUTE's state byte, written at runtime
    "ENC":   ["patch_triglock"],                   # LIVE-erase key path only (AUDIO + MIDI entries, 240 B)
    # SPRING REVERB's dead descriptor record (UI-path code ran there in V1.2-V1.3): [PLAY]/[REC]
    # key handlers, moved out of SAFE when SIDE-CHAIN's units grew (2026-10-25)
    "SPRING": ["patch_qlrec",
               "patch_triglock_bp"],               # V1.8BC: ERASE's LIVE-erase path (placed when ENC had 40 B left)
    "PERS1": [], "PERS2": [],
}

# --- the features: name -> (builder, image, base, placement keys, standalone blob files) --
#   base "stock": built on true stock (MUTE MODE reads the stock PERSONALIZE arrays it
#   relocates); "prep": built on the prepared base (reclaim zones zeroed).
FEATURES = {
    "MIDI_PLAYS_FREE_FIX": ("build_midi_plays_free_fix.py", "mainos_midi_plays_free_fix.bin", "prep",
                     {"patch_trigscale": "patch_trigscale.bin"}),
    "EMPTY_PATTERN_LED_FIX": ("build_empty_pattern_led_fix.py", "mainos_empty_pattern_led_fix.bin", "prep",
                   {"patch_pattern_led": "patch_pattern_led.bin"}),
    "PART_CHANGE_CARRYOVER_FIX": ("build_part_change_carryover_fix.py", "mainos_part_change_carryover_fix.bin", "prep",
                    {"patch_partreapply": "patch_partreapply.bin"}),
    "ERASE_EMPTY_TRIGLESS_LOCKS": ("build_erase_empty_trigless_locks.py", "mainos_erase_empty_trigless_locks.bin", "prep",
                 {"patch_triglock": "patch_triglock.bin"}),
    "QUANTIZE_LIVE_REC_TOGGLE": ("build_quantize_live_rec_toggle.py", "mainos_quantize_live_rec_toggle.bin", "prep", {"patch_qlrec": "patch_qlrec.bin"}),
    "MUTE_MODES": ("build_mute_modes.py", "mainos_mute_modes.bin", "stock",
                    {"patch_softmute": "patch_softmute_dt.bin",
                     "patch_mutemode": "patch_mutemode_dt.bin",
                     "personalize_labels": 68, "personalize_getters": 68,
                     "personalize_setters": 68}),
    "SIDECHAIN_COMPRESSOR": ("build_sidechain_compressor.py", "mainos_sidechain_compressor.bin", "prep",
                             {"patch_sidechain": "patch_sidechain.bin", "ui_switch": "ui_switch.bin"}),
    "RELOAD_FROM_PROJECT": ("build_reload_from_project.py", "mainos_reload_from_project.bin", "prep",
                {"patch_reload3": "patch_reload3.bin"}),
    "DIRECT_JUMP_KYOTI": ("build_direct_jump_kyoti.py", "mainos_direct_jump_kyoti.bin", "prep",
                      {"patch_directjump_v7": "patch_directjump_v7.bin"}),
    "REC_TRIG_MUTE": ("build_rec_trig_mute.py", "mainos_rec_trig_mute.bin", "prep",
                      {"rtm_mask": 4}),
    # FINAL 2026-10-15. Its builder takes no placement: the plan puts its unit at its own
    # address (asserted after the allocation).
    "VARISPEED": ("build_varispeed.py", "mainos_varispeed.bin", "prep",
                  {"patch_varispeed": "vari_build/vem_5407.bin",
                   "patch_varispeed_ui": "vari_build/vem_ui.bin"}),   # VRG3: its UI-task code, in DRAM
}
# --clyps (V1.8C, reference/handoffs/CLYPS_SCOPE.md §1.10): CLYPS replaces RELOAD_FROM_PROJECT (it carries
# the card reloads); one all-DRAM unit, tick hooks included (the loader runs from the boot site before any
# task or ISR; DIRECT JUMP's phase-D hook ran from DRAM on the unit, OBKYOTI6-12). It owns the phase-D
# site 0x400a1f72 and calls DIRECT JUMP's dj_land from there (SUPERSEDE below). Added LAST: the
# composition order V1.8C was flashed with.
CLYPS_FEATURE = {"CLYPS": ("build_clyps.py", "mainos_clyps.bin", "prep",
                           {"patch_clyps_dram": "patch_clyps_dram.bin"})}
# --clyps-bp (KYOTI V1.8BC; the author, 2026-11-17, FINAL 2026-11-19): V1.8C + BLACKPYRAMIDS_303. Not in V1.8 / V1.8C.
BP_FEATURE = {"BLACKPYRAMIDS_303": ("build_blackpyramids_303.py", "mainos_blackpyramids_303.bin", "prep",
                                    {"bp_runtime": "ot303/cf/ot303_runtime.bin"})}
BC_VERSTR = "KYOTI1.9BC"            # the 10-char OS VERSION field (the author's name "KYOTI 1.9BC" is 11)
BC_TAG = "KYOTI_V1.9BC"
# The DSP donors (both payloads; read off our image: X:$215[$14] / [$15] and the P module walk):
# PLATE REV's module ends where SPRING REV's begins, 594 + 1,063 = 1,657 contiguous words.
DSP_DONORS = {"A": dict(va=0x400e2324, ln=0x136cb, plate=0x01000, spring=0x01252, end=0x01679),
              "B": dict(va=0x400f59ef, ln=0x12d05, plate=0x00dc0, spring=0x01012, end=0x01439)}
PLATE_P, NONE_P = 0x400d5594 + 0x38, 0x400d45e0 + 0x38
PLATE_REC = (PLATE_P, PLATE_P + 0x192)   # PLATE's ColdFire descriptor record: stays stock
DARK_N = 35                              # DARK REV's helper, moved to SPRING's last words by the voice's build
# pass-1-only placements (sizing a piece that has no standalone address)
SIZING = {}
MM_KEYMASK_SIZING = 0x400d72a4      # a stand-in while sizing (an absolute byte read's size does not depend on it)

# Builders whose own standalone image is a test image, never promoted (build_clyps.py's bare Clyps: Clyps
# ships only with DIRECT JUMP). They run with the WIP opt-in inside this composition, whose own seal()
# pins the result.
UNIT_ONLY = {"CLYPS"}
# --clyps-standalone: the standalone CLYPS image -- V1.8C cut down to these (the author, 2026-11-15)
CLYPS_IMAGE = ["MIDI_PLAYS_FREE_FIX", "EMPTY_PATTERN_LED_FIX", "PART_CHANGE_CARRYOVER_FIX",
               "DIRECT_JUMP_KYOTI", "CLYPS"]
VARISPEED_AT = 0x400d6500           # tools/varispeed_buildlib.py CAVE
# Features that are WIP (not promoted, or demoted): only with --with NAME. None at present.
WIP_FEATURES = {}
# Detour sites one feature takes over from another that it calls itself: (owner, other, site, n).
# The other's bytes there must be exactly `jsr <its entry>`, and the owner must have been built
# with that entry (asserted before the composition; never a silent overwrite).
SUPERSEDE = [("CLYPS", "DIRECT_JUMP_KYOTI", 0x400a1f72, 6, "dj_land", "DJ_LAND"),
             # V1.8BC: the UI loop's tail is Clyps' (cl_uitail); it calls BLACKPYRAMIDS_303's net first
             ("CLYPS", "BLACKPYRAMIDS_303", 0x40062d1c, 6, "bp_uitail", "BP_UITAIL")]
# V1.8BC: BLACKPYRAMIDS_303's entries Clyps calls (FULL loads' one-per-core question, the UI-tail net): stand-ins
# while sizing (an absolute jsr's size does not depend on them); pass 2 gives the runtime's own
BP_SIZING = {"bp_refuse_load": 0x40a95000, "bp_uitail": 0x40a95004}
DJ_SIZING = {"dj_land": 0x400d6eda, "dj_toggle": 0x400d6e54, "dj_state": 0x400d7600, "dj_mode": 0x400d7606,
             "dj_selfvec": 0x400d7608}
# REC_TRIG_MUTE's code regions: three dead stock routines (build_rec_trig_mute.py REGIONS),
# and the only references allowed into them -- the base keymaps' [REC] records
RTM_REGIONS = [(0x40032bd4, 0x40032d08), (0x4005a0e0, 0x4005a14c), (0x4009e7dc, 0x4009e884)]
RTM_RECORD_FIELDS = (0x400c003c, 0x400c0040, 0x400c0620, 0x400c0624)
# builder flags that are not addresses
FLAGS = {"DIRECT_JUMP_KYOTI": {"dj_mode_in_cave": True,
                              "dj_trigscale": False}}   # MIDI_PLAYS_FREE_FIX is its own feature here


def flags_for(feat):
    """FLAGS, plus the ones that depend on what else is in the image.  MUTE MODE's SIDE-CHAIN
    KEY exemption (Session 116: a muted KEY track keeps feeding the key and MON, whatever
    MUTE MODE says) only exists when SIDE-CHAIN does -- a --without SIDECHAIN_COMPRESSOR image
    drops it too."""
    f = dict(FLAGS.get(feat, {}))
    if feat == "MUTE_MODES" and "SIDECHAIN_COMPRESSOR" in FEATURES:
        f["mutemode_sc_key"] = True
    if feat == "DIRECT_JUMP_KYOTI" and "CLYPS" in FEATURES:
        f["dj_selfhook"] = True                  # Clyps' ORIG PTN+PART as a jump (dj_selfvec)
    if feat == "CLYPS":
        f["clyps_kyoti"] = True
        if "DIRECT_JUMP_KYOTI" in FEATURES:      # pass 1 sizes with these; pass 2 gives DJ's real ones
            f.update(DJ_SIZING)
        if "BLACKPYRAMIDS_303" in FEATURES:      # V1.8BC: pass 1 sizes with these; pass 2 gives the runtime's
            f.update(BP_SIZING)
    if "BLACKPYRAMIDS_303" in FEATURES:          # V1.8BC: PLATE REV is given up as well
        if feat == "SIDECHAIN_COMPRESSOR":
            f["sc_donor_ids"] = [0x14, 0x15]
        if feat == "BLACKPYRAMIDS_303":
            f["bp_donor_ids"] = [0x14, 0x15]
            if "MUTE_MODES" in FEATURES:         # the voice drops a silenced track's notes as MUTE_MODES does
                f["bp_mm_keymask"] = MM_KEYMASK_SIZING   # pass 2: MUTE_MODES' own KEYMASK (built before it)
    if "BLACKPYRAMIDS_303" in FEATURES and "VARISPEED" in FEATURES:   # V1.8BC: the two meet in FLEX's bytes
        if feat == "VARISPEED":
            f["vem_bp"] = True                   # vh_bptake / vh_bpback, which the voice's ot_assign calls
        if feat == "BLACKPYRAMIDS_303":          # pass 1 sizes with these; pass 2 gives VARISPEED's (built before it)
            f.update(bp_vari_take=0x40a95008, bp_vari_back=0x40a9500c)
    if "SIDECHAIN_COMPRESSOR" in FEATURES and "MUTE_MODES" in FEATURES:
        # MUTED SC KEY (2026-12-09): SIDE-CHAIN's PERSONALIZE row rides MUTE MODE's relocated arrays
        # (and its 0x70 ANDY restore for the setting word 0x800000d4). Pass 1 sizes with stand-ins;
        # pass 2 gives SIDE-CHAIN's own label/getter/setter (apply_mutekey builds it first).
        if feat == "SIDECHAIN_COMPRESSOR":
            f["sc_mutekey"] = True
        if feat == "MUTE_MODES":
            f["pers_extra"] = [MK_SIZING]
    if feat == "VARISPEED" and "SIDECHAIN_COMPRESSOR" in FEATURES:
        # QUAN's rotary switch is SIDE-CHAIN's ui_switch unit (no copy in VARISPEED's unit:
        # the proven cave cannot hold it). A stand-in address while sizing (a jmp's size does
        # not depend on it); pass 2 gives the allocated sw9_draw.
        f["uis_sw9_at"] = UIS_SIZING_AT
    return f
UIS_SIZING_AT = 0x400d7300          # ui_switch's standalone address (build_sidechain_compressor.py)
MK_SIZING = [0x400d7000, 0x400d7004, 0x400d7008]   # MUTED SC KEY's label/getter/setter while sizing


def apply_mutekey():
    """MUTED SC KEY (2026-12-09): with SIDE-CHAIN and MUTE MODE both in the image, SIDE-CHAIN is built
    first (MUTE MODE's PERSONALIZE arrays take its row's addresses in pass 2) and the three arrays
    grow by one entry (68 -> 72 B)."""
    if not ("SIDECHAIN_COMPRESSOR" in FEATURES and "MUTE_MODES" in FEATURES):
        return
    mm = FEATURES.pop("MUTE_MODES")
    keys = dict(mm[3])
    for k in ("personalize_labels", "personalize_getters", "personalize_setters"):
        keys[k] = 72
    items = list(FEATURES.items())
    i = [k for k, _ in items].index("SIDECHAIN_COMPRESSOR") + 1
    items.insert(i, ("MUTE_MODES", (mm[0], mm[1], mm[2], keys)))
    FEATURES.clear()
    FEATURES.update(items)
# bytes two features may both write, with identical values (SPRING REVERB's removal)
SHARED_OK = set()

PROBLEMS = []


def flag(msg):
    PROBLEMS.append(msg)
    print(f"  !! {msg}")


# ------------------------------------------------------------------------------------
def make_sandbox(name, section):
    """A copy of the tree the builders can write into freely: sources copied, the
    large read-only inputs (refs/, vendor/, downloads/) linked, out/raw/ holding
    `section` as the stock MAIN OS."""
    sb = SANDBOX / name
    if sb.exists():
        shutil.rmtree(sb)
    sb.mkdir(parents=True)
    for p in ROOT.iterdir():
        if p.name in (".git", "out", "ghidra_project", "ghidra_project.bak_pre_fullanalysis_s70"):
            continue
        if p.name.endswith(".md"):
            continue
        if p.is_symlink():
            os.symlink(os.readlink(p), sb / p.name)
        elif p.is_dir():
            shutil.copytree(p, sb / p.name, symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(p, sb / p.name)
    (sb / "out/raw").mkdir(parents=True)
    (sb / "out/raw/section_3_MAIN_OS.bin").write_bytes(section)
    if "BLACKPYRAMIDS_303" in FEATURES:          # its private DSP toolchain (tools/ot303/hwprobe_image.py NEW)
        tc = ROOT / "out/ot303/dsp56300_new"
        if not (tc / "build/source/dsp_host/dsp_asm").exists():
            sys.exit(f"missing {tc}: BLACKPYRAMIDS_303 assembles its voice with octabam's 4 Oct 2026 dsp_asm "
                     f"(copy out/ot303/dsp56300_new from a checkout that has it)")
        (sb / "out/ot303").mkdir(parents=True)
        os.symlink(tc, sb / "out/ot303/dsp56300_new")
    return sb


def run_builder(sb, feat, place):
    builder = FEATURES[feat][0]
    env = dict(os.environ, KYOTI_PLACE=json.dumps(place))
    env.pop("KYOTI_ALLOW_WIP", None)
    # A WIP builder runs only when asked for by name (--with), or when this composite is itself a WIP
    # build the user allowed (KYOTI_ALLOW_WIP=1, e.g. a feature under test). The
    # composite's own seal() keeps such an image off the FINAL pin either way.
    if feat in WIP_FEATURES or feat in UNIT_ONLY or os.environ.get("KYOTI_ALLOW_WIP") == "1":
        env["KYOTI_ALLOW_WIP"] = "1"
    r = subprocess.run([sys.executable, f"tools/{builder}"], cwd=sb, env=env,
                       capture_output=True, text=True)
    (OUTDIR / "_logs").mkdir(parents=True, exist_ok=True)
    (OUTDIR / "_logs" / f"{feat}.log").write_text(r.stdout + r.stderr)
    if r.returncode != 0:
        sys.exit(f"{feat}: {builder} failed in the sandbox (log out/KYOTI/_logs/{feat}.log):\n"
                 + (r.stdout + r.stderr)[-2000:])
    return (sb / "out" / FEATURES[feat][1]).read_bytes()


def nm(elf):
    out = subprocess.run(["m68k-elf-nm", str(elf)], capture_output=True, text=True).stdout
    return {p[2]: int(p[0], 16) for p in (l.split() for l in out.splitlines()) if len(p) == 3}


def delta(a, b):
    return {i: b[i] for i in range(len(a)) if a[i] != b[i]}


def runs(offsets):
    """Sorted offsets -> [(start, end_exclusive)] of contiguous runs."""
    out = []
    for i in sorted(offsets):
        if out and i == out[-1][1]:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1])
    return [tuple(r) for r in out]


def is_branch_insn(src):
    """Is `src` really the start of a branch instruction in stock?  The byte scan below
    reads any 0x6xxx word as a branch, operands included (a `movea.l 0x800062a4` holds
    `62a4`), so each hit is confirmed by disassembling from two different points before
    it and requiring both sweeps to decode a branch AT `src`."""
    for back in (0x100, 0xc2):
        lst = subprocess.run(["m68k-elf-objdump", "-D", "-b", "binary", "-m", "m68k:cfv4e", "-EB",
                              f"--adjust-vma=0x{BASE:x}", f"--start-address=0x{src - back:x}",
                              f"--stop-address=0x{src + 8:x}", str(STOCK_SECT)],
                             capture_output=True, text=True).stdout
        hit = [l for l in lst.splitlines() if l.strip().startswith(f"{src:x}:")]
        if not hit or not hit[0].split("\t")[-1].strip().startswith("b"):
            return False
    return True


def assert_no_branch_into(img, site, n, window=0x600):
    """Refuse a patched span that a branch lands strictly inside (build_erase_empty_trigless_locks.py's guard,
    with each hit confirmed as a real instruction -- see is_branch_insn)."""
    lo, hi = o(site) - window, o(site) + window
    a = max(lo, 0)
    while a < min(hi, len(img) - 8):
        op = int.from_bytes(img[a:a + 2], "big")
        if 0x6000 <= op <= 0x6FFF:
            d8 = op & 0xFF
            if d8 == 0x00:
                disp = int.from_bytes(img[a + 2:a + 4], "big", signed=True)
            elif d8 == 0xFF:
                disp = int.from_bytes(img[a + 2:a + 6], "big", signed=True)
            else:
                disp = d8 - 0x100 if d8 & 0x80 else d8
            tgt = BASE + a + 2 + disp
            # a branch FROM inside the span is replaced with it (a whole dead routine reused)
            if site < tgt < site + n and not (site <= BASE + a < site + n) \
                    and is_branch_insn(BASE + a):
                return BASE + a, tgt
        a += 2
    return None


def pc_targets(img, a):
    """PC-relative targets of an instruction that might start at image offset a
    (Bcc/BRA/BSR, and jsr/jmp/pea/lea (d16,pc))."""
    op = int.from_bytes(img[a:a + 2], "big")
    pc = BASE + a + 2
    if 0x6000 <= op <= 0x6FFF:
        d8 = op & 0xFF
        if d8 == 0:
            d = int.from_bytes(img[a + 2:a + 4], "big", signed=True)
        elif d8 == 0xFF:
            d = int.from_bytes(img[a + 2:a + 6], "big", signed=True)
        else:
            d = d8 - 0x100 if d8 & 0x80 else d8
        return [pc + d]
    if op in (0x4EBA, 0x4EFA, 0x487A) or (op & 0xF1FF) == 0x41FA:
        return [pc + int.from_bytes(img[a + 2:a + 4], "big", signed=True)]
    return []


def refs_into(img, lo, hi):
    """Every byte-aligned 32-bit value in `img` that points into [lo, hi)."""
    out = []
    for i in range(len(img) - 3):
        v = (img[i] << 24) | (img[i + 1] << 16) | (img[i + 2] << 8) | img[i + 3]
        if lo <= v < hi:
            out.append((i + BASE, v))
    return out


# ------------------------------------------------------------------------------------
def wip_variant(flag):
    """--with / --without images are never the promoted one: refuse them up front without the
    opt-in, instead of after a full build at seal()."""
    if os.environ.get("KYOTI_ALLOW_WIP") != "1":
        sys.exit(f"\n  Refusing to build: {flag} makes a WIP image, not a promoted one.\n"
                 f"  If you meant it, set KYOTI_ALLOW_WIP=1:\n\n"
                 f"      KYOTI_ALLOW_WIP=1 python3 tools/build_kyoti.py {flag} ...\n")


def apply_with(argv):
    """--with NAME[,NAME]: add WIP features (not promoted). The image is WIP too: its own OS
    VERSION and directory (out/KYOTI_WIP/<tag>/), so it can never be taken for the FINAL one.
"""
    global VERSTR, TAG, OUTDIR, SANDBOX
    if "--with" not in argv:
        return
    wip_variant("--with")
    add = argv[argv.index("--with") + 1].upper().split(",")
    bad = [a for a in add if a not in WIP_FEATURES]
    if bad:
        sys.exit(f"--with: unknown or non-WIP feature(s) {bad}; choose from {sorted(WIP_FEATURES)}")
    for a in add:
        FEATURES[a] = WIP_FEATURES[a]
    VERSTR = os.environ.get("KYOTI_VERSTR") or ("KV19+" + "".join(a[:3] for a in add))[:10]
    TAG = "KYOTI_V1.9_WITH_" + "_".join(add)
    OUTDIR = ROOT / "out/KYOTI_WIP" / TAG
    SANDBOX = OUTDIR / "_sandbox"
    print(f"  WIP IMAGE: with {', '.join(add)}  ->  OS VERSION {VERSTR!r}, {OUTDIR.relative_to(ROOT)}\n")


def drop_features(drop):
    """Take `drop` out of FEATURES, and un-reclaim what nothing removes any more."""
    bad = [d for d in drop if d not in FEATURES]
    if bad:
        sys.exit(f"unknown feature(s) {bad}; choose from {sorted(FEATURES)}")
    for d in drop:
        del FEATURES[d]
    if "SIDECHAIN_COMPRESSOR" not in FEATURES:
        del RECLAIM_WHOLE["SPRING"]          # nothing removes SPRING any more: not dead
    if "MUTE_MODES" not in FEATURES:
        del RECLAIM_WHOLE["PERS1"], RECLAIM_WHOLE["PERS2"]


def apply_without(argv):
    """--without NAME[,NAME]: a BISECTION image -- KYOTI V1.9 minus those features, built
    by the same method.  It gets its own OS VERSION ("KV18-NO-" + a short code per removed
    feature, e.g. KV18-NO-SC) and its own directory out/KYOTI_BISECT/<tag>/, so it can never be
    mistaken for, or overwrite, the real image."""
    global VERSTR, TAG, OUTDIR, SANDBOX
    if "--without" not in argv:
        return
    wip_variant("--without")
    drop = argv[argv.index("--without") + 1].upper().split(",")
    drop_features(drop)
    short = {"MUTE_MODES": "MM", "QUANTIZE_LIVE_REC_TOGGLE": "QL", "SIDECHAIN_COMPRESSOR": "SC", "ERASE_EMPTY_TRIGLESS_LOCKS": "TL",
             "DIRECT_JUMP_KYOTI": "DJ",
             "MIDI_PLAYS_FREE_FIX": "PF", "EMPTY_PATTERN_LED_FIX": "PL", "PART_CHANGE_CARRYOVER_FIX": "PR",
             "REC_TRIG_MUTE": "RTM", "VARISPEED": "VS", "CLYPS": "CL"}
    VERSTR = ("KV19-NO-" + "".join(short[d] for d in drop))[:10]
    TAG = "KYOTI_V1.9_WITHOUT_" + "_".join(drop)
    OUTDIR = ROOT / "out/KYOTI_BISECT" / TAG
    SANDBOX = OUTDIR / "_sandbox"
    print(f"  BISECTION IMAGE: without {', '.join(drop)}  ->  OS VERSION {VERSTR!r}, "
          f"{OUTDIR.relative_to(ROOT)}\n")


def apply_clyps(argv):
    """--clyps: KYOTI V1.9C (CLYPS in RELOAD_FROM_PROJECT's place). --clyps-standalone: the standalone CLYPS
    image (CLYPS_IMAGE), out/CLYPS/, OS VERSION "CLYPS V1.0". Each is pinned on its own in
    kyoti_status.FINAL (mainos_kyoti_v1.9c.bin, mainos_clyps.bin)."""
    global VERSTR, TAG, OUTDIR, SANDBOX
    alone = "--clyps-standalone" in argv
    bc = "--clyps-bp" in argv or "--bc" in argv
    if not alone and not bc and "--clyps" not in argv:
        return
    if bc:
        apply_bp()
        return
    FEATURES.pop("RELOAD_FROM_PROJECT")
    FEATURES.update(CLYPS_FEATURE)
    if alone:
        drop_features([f for f in FEATURES if f not in CLYPS_IMAGE])
        VERSTR, TAG, OUTDIR = "CLYPS V1.0", "CLYPS", ROOT / "out/CLYPS"
    else:
        VERSTR, TAG = "KYOTI 1.9C", "KYOTI_V1.9C"
    from kyoti_status import FINAL
    if f"mainos_{TAG.lower()}.bin" not in FINAL.get("build_kyoti.py", {}):
        wip_variant("--clyps-standalone" if alone else "--clyps")
    SANDBOX = OUTDIR / "_sandbox"
    print(f"  {TAG}: {', '.join(FEATURES)}  ->  OS VERSION {VERSTR!r}, {OUTDIR.relative_to(ROOT)}\n")


def apply_bp():
    """--clyps-bp / --bc: KYOTI V1.9BC = V1.9C + BLACKPYRAMIDS_303, pinned on its own in kyoti_status.FINAL
    (mainos_kyoti_v1.9bc.bin), out/KYOTI/ beside V1.9 and V1.9C."""
    global VERSTR, TAG, OUTDIR, SANDBOX
    FEATURES.pop("RELOAD_FROM_PROJECT")
    FEATURES.update(BP_FEATURE)                  # before CLYPS: Clyps is built with the voice runtime's entries
    FEATURES.update(CLYPS_FEATURE)               # (bp_refuse_load, bp_uitail; SUPERSEDE at the UI tail)
    builder, img, base, keys = FEATURES["ERASE_EMPTY_TRIGLESS_LOCKS"]
    FEATURES["ERASE_EMPTY_TRIGLESS_LOCKS"] = (builder, img, base, dict(keys, patch_triglock_bp="patch_triglock_bp.bin"))
    SIZING["ERASE_EMPTY_TRIGLESS_LOCKS"] = {"patch_triglock_bp": 0x400d7400}   # zero in stock, past ERASE's own cave
    SHARED_OK.add(frozenset({"SIDECHAIN_COMPRESSOR", "BLACKPYRAMIDS_303"}))
    VERSTR, TAG = os.environ.get("KYOTI_VERSTR") or BC_VERSTR, BC_TAG   # a WIP image may name itself
    from kyoti_status import FINAL
    if f"mainos_{TAG.lower()}.bin" not in FINAL.get("build_kyoti.py", {}):
        wip_variant("--clyps-bp")
    SANDBOX = OUTDIR / "_sandbox"
    print(f"  {TAG}: {', '.join(FEATURES)}  ->  OS VERSION {VERSTR!r}, {OUTDIR.relative_to(ROOT)}\n")


def dsp_layout(sizes_dir):
    """V1.8BC's DSP plan from the two builders' pass-1 layouts: SIDE-CHAIN at PLATE's first word, the voice
    right after it, both before DARK REV's helper at SPRING's end. -> {placement key: value}."""
    sc = json.loads((sizes_dir / "sc_dsp_layout.json").read_text())
    bp = json.loads((sizes_dir / "bp_dsp_layout.json").read_text())
    out = {}
    print("  DSP (PLATE REV + SPRING REV's P modules, both given up):")
    for t, d in DSP_DONORS.items():
        sc_at, bp_at = d["plate"], d["plate"] + sc[t]["words"]
        helper = d["end"] - DARK_N
        if bp[t]["helper"] != helper or bp_at < d["spring"] or bp_at + bp[t]["words"] > helper:
            sys.exit(f"payload {t}: SIDE-CHAIN {sc[t]['words']} + voice {bp[t]['words']} words do not fit "
                     f"P:{d['plate']:05x}..{helper:05x} (the voice must lie in SPRING's module, before DARK REV's helper)")
        out.update({f"sc_dsp_org_{t}": sc_at, f"sc_dsp_end_{t}": bp_at, f"bp_dsp_org_{t}": bp_at})
        print(f"    payload {t}: SIDE-CHAIN P:{sc_at:05x}..{bp_at:05x} ({sc[t]['words']} w), voice "
              f"P:{bp_at:05x}..{bp_at + bp[t]['words']:05x} ({bp[t]['words']} w), {helper - bp_at - bp[t]['words']} w "
              f"spare, DARK REV's helper P:{helper:05x}..{d['end']:05x}")
    return out


def dsp_module_ranges():
    """{payload: [(file lo, file hi)]}: PLATE's and SPRING's P module data, as image offsets"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("mm", ROOT / "refs/octabam/tools/build/dsp_modmap.py")
    mm = importlib.util.module_from_spec(spec); spec.loader.exec_module(mm)
    stock = STOCK_SECT.read_bytes()
    out = {}
    for t, d in DSP_DONORS.items():
        mods, _ = mm.modules(stock, d["va"], d["ln"])
        got = {a: (c, data) for sp, a, c, data in mods if sp == 0 and a in (d["plate"], d["spring"])}
        if set(got) != {d["plate"], d["spring"]} or d["plate"] + got[d["plate"]][0] != d["spring"] \
                or d["spring"] + got[d["spring"]][0] != d["end"]:
            sys.exit(f"payload {t}: PLATE / SPRING P modules are not where V1.8BC expects them")
        out[t] = [(d["va"] - BASE + data, d["va"] - BASE + data + 3 * c) for c, data in got.values()]
    return out


def move_pattern_led():
    """EMPTY_PATTERN_LED_FIX's predicate grew from 158 to 318 B (2026-11-19: the [BANK] grid reads the
    trigless-lock steps). In an image carrying VARISPEED + SIDE-CHAIN + MUTE_MODES the classic cave had 92 B
    left, and SPRING's reclaim 204 B (V1.8 / V1.8C) or 80 B (V1.8BC): it fits no ROM zone. It runs on the
    UI task only (the pattern-LED painters and the [BANK] grid's bank_has_content), so it joins the DRAM
    payload, before Clyps (which stays last: its buffers follow it), as it already runs from DRAM in the
    VARISPEED_EMUS feature image (tools/feature_image.py). Any image with VARISPEED; the standalone CLYPS
    image keeps it in the cave (5 KB free there).
    After the merge with VRG3 (release-1119, 2026-11-19: VARISPEED's UI code is its own DRAM piece) the cave
    has 636 B left with the predicate in DRAM, so it would fit there again; it stays in DRAM -- the layout every
    RC1 gate ran on (moving it back would move Clyps' unit and every CAVE piece behind it once more)."""
    if "VARISPEED" in FEATURES and "patch_pattern_led" in PLAN["CAVE"]:
        PLAN["CAVE"].remove("patch_pattern_led")
        d = PLAN["DRAM"]
        d.insert(d.index("patch_clyps_dram") if "patch_clyps_dram" in d else len(d), "patch_pattern_led")


def move_ui_switch():
    """VARISPEED's frame poll grew by 284 B (2026-12-27: vf_adopt, the faster check after a Part apply,
    from octabam PR Zac-Kyoti/octatrack-kyoti-fw#9, made VARISPEED's only poll; less the dropped V1.8BC mark
    repair): the classic cave had 32 B left (24 B in V1.9BC) and VARISPEED's frame path must stay there.
    ui_switch (SIDE-CHAIN KEY's switch, KWID's clip and QUAN's switch, 616 B) runs on the UI task only (the
    page widgets' draw and step calls), so it joins the DRAM payload, before Clyps (which stays last: its
    buffers follow it), as patch_pattern_led did (move_pattern_led)."""
    if "VARISPEED" in FEATURES and "ui_switch" in PLAN["CAVE"]:
        PLAN["CAVE"].remove("ui_switch")
        d = PLAN["DRAM"]
        d.insert(d.index("patch_clyps_dram") if "patch_clyps_dram" in d else len(d), "ui_switch")


def main():
    global VERSTR
    if sum(f in sys.argv for f in ("--with", "--without", "--clyps", "--clyps-standalone", "--clyps-bp", "--bc")) > 1:
        sys.exit("--with, --without, --clyps, --clyps-standalone and --clyps-bp make different images: one at a time")
    apply_with(sys.argv)
    apply_without(sys.argv)
    apply_clyps(sys.argv)
    apply_mutekey()
    VERSTR = os.environ.get("KYOTI_VERSTR") or VERSTR   # a WIP test image's own OS VERSION (2026-11-13)
    move_pattern_led()
    move_ui_switch()
    # pairs that must never share an image (tools/feature_exclusions.py, the user 2026-11-07): Clyps
    # with RELOAD_FROM_PROJECT never; Clyps with DIRECT_JUMP_KYOTI only as the integrated pair, i.e.
    # while SUPERSEDE makes the shared site Clyps' and chains dj_land (asserted again after the build)
    feature_exclusions.check(FEATURES, integrated=[(own, other) for own, other, *_ in SUPERSEDE
                                                   if own in FEATURES and other in FEATURES],
                             who="build_kyoti: ")
    # a reclaim zone is zeroed only when this plan puts something in it
    for z in [z for z in RECLAIM_WHOLE if not PLAN.get(z)]:
        del RECLAIM_WHOLE[z]
    if not STOCK_SECT.exists():
        sys.exit(f"missing {STOCK_SECT} -- run ./fetch-os.sh and ./analyze.sh first")
    if len(VERSTR) > 10:
        sys.exit(f"VERSTR {VERSTR!r} is {len(VERSTR)} chars; the ELEK field holds 10")
    stock = STOCK_SECT.read_bytes()
    OUTDIR.mkdir(parents=True, exist_ok=True)

    # zone sanity against TRUE stock: midisc/proven zones must be zero, every zone's
    # bytes unreferenced by stock except where the reclaim reasoning covers it
    print("=== zones ===")
    for z, (lo, hi, cls, why) in ZONES.items():
        if lo % ALIGN:
            sys.exit(f"zone {z} starts unaligned")
        if cls != "reclaim" and any(stock[o(lo):o(hi)]):
            sys.exit(f"zone {z} 0x{lo:08x}..0x{hi:08x} is not all-zero in stock")
        if cls != "reclaim":
            r = refs_into(stock, lo, hi)
            if r:
                sys.exit(f"zone {z}: stock references into it: "
                         + ", ".join(f"0x{a:08x}->0x{v:08x}" for a, v in r[:6]))
        if lo < DELAY_TABLE[1] and DELAY_TABLE[0] < hi:
            sys.exit(f"zone {z} 0x{lo:08x}..0x{hi:08x} lies in DELAY's coefficient table "
                     f"0x{DELAY_TABLE[0]:08x}..0x{DELAY_TABLE[1]:08x} (live data, zeros included)")
        dlo, dhi = DESCRIPTOR_TABLE
        if lo < dhi and dlo < hi and z not in DESCRIPTOR_TABLE_OK:
            sys.exit(f"zone {z} 0x{lo:08x}..0x{hi:08x} lies in the parameter-page descriptor table "
                     f"0x{dlo:08x}..0x{dhi:08x}: live data, zeros included (reference/kb/caves.md §0)")
        print(f"  {z:7s} 0x{lo:08x}..0x{hi:08x} {hi-lo:5d} B  {cls:7s} {why}")

    # SPRING's reclaim must be exactly the record stock's id2e points at: [P, P + 0x192)
    if "SPRING" in RECLAIM_WHOLE:
        sp = int.from_bytes(stock[o(0x400d5fdc) + 0x15 * 4:o(0x400d5fdc) + 0x15 * 4 + 4], "big")
        if RECLAIM_WHOLE["SPRING"] != (sp, sp + DESC_REC) or \
                not (sp <= ZONES["SPRING"][0] and ZONES["SPRING"][1] <= sp + DESC_REC):
            sys.exit(f"SPRING reclaim {RECLAIM_WHOLE['SPRING']} / zone {ZONES['SPRING'][:2]} is not "
                     f"SPRING's record 0x{sp:08x}..0x{sp + DESC_REC:08x} (P = id2e[0x15])")

    # the prepared base: stock with the reclaim zones zeroed
    prep = bytearray(stock)
    for lo, hi in RECLAIM_WHOLE.values():
        prep[o(lo):o(hi)] = bytes(hi - lo)
    prep = bytes(prep)

    # --- pass 1: sizes, from each builder at its standalone placement ------------------
    print("\n=== pass 1: sizes (each builder at its standalone addresses) ===")
    sb1 = make_sandbox("sizes", stock)
    size = {}
    for feat, (builder, _img, _base, keys) in FEATURES.items():
        run_builder(sb1, feat, dict(flags_for(feat), **SIZING.get(feat, {})) or {"_sizing": True})
        for key, src in keys.items():
            size[key] = src if isinstance(src, int) else len((sb1 / "out" / src).read_bytes())
    for key in size:
        if not any(key in v for v in PLAN.values()):
            sys.exit(f"{key} has no zone in PLAN")

    # --- allocate ------------------------------------------------------------------------
    print("\n=== allocation ===")
    place, zone_of = {}, {}
    for z, keys in PLAN.items():
        if z == "DRAM":
            lo, hi, cls = dram.ARENA_BASE, dram.ARENA_BASE + 0x100000, "dram"
        else:
            lo, hi, cls, _ = ZONES[z]
        at = lo
        for key in keys:
            if key not in size:                  # its feature is left out (--without)
                continue
            at = (at + ALIGN - 1) & ~(ALIGN - 1)
            if at + size[key] > hi:
                sys.exit(f"zone {z}: {key} ({size[key]} B) does not fit at 0x{at:08x} "
                         f"(zone ends 0x{hi:08x})")
            place[key], zone_of[key] = at, z
            at += size[key]
        print(f"  {z:7s} {cls:7s} " + ", ".join(f"{k} {size[k]}@{place[k]:08x}" for k in keys if k in size)
              + (f"   [{hi - at} B left]" if z != "DRAM" else "   [linked at the arena reserve]"))
    if "patch_varispeed" in place and place["patch_varispeed"] != VARISPEED_AT:
        sys.exit(f"patch_varispeed allocated at 0x{place['patch_varispeed']:08x}; its builder links it at "
                 f"0x{VARISPEED_AT:08x} only (CAVE's first piece)")
    dlo, dhi = DESCRIPTOR_TABLE
    for k in place:
        if zone_of[k] not in DESCRIPTOR_TABLE_OK and place[k] < dhi and dlo < place[k] + size[k]:
            sys.exit(f"{k} at 0x{place[k]:08x} lies in the descriptor table -- refusing")
    spans = sorted((place[k], place[k] + size[k], k) for k in place)
    for (a1, e1, k1), (a2, e2, k2) in zip(spans, spans[1:]):
        if e1 > a2:
            sys.exit(f"pieces overlap: {k1} 0x{a1:08x}..0x{e1:08x} / {k2} 0x{a2:08x}")

    dsp_place = dsp_layout(sb1 / "out") if "BLACKPYRAMIDS_303" in FEATURES else {}

    # QUAN's switch (flags_for): sw9_draw's offset in the ui_switch unit, from pass 1
    uis_sw9 = None
    if "VARISPEED" in FEATURES and "SIDECHAIN_COMPRESSOR" in FEATURES:
        u = nm(sb1 / "out" / "ui_switch.elf")
        uis_sw9 = place["ui_switch"] + u["sw9_draw"] - u["sw9_widget"]

    # --- pass 2: every feature at its allocated addresses ---------------------------------
    print("\n=== pass 2: builders at the allocated addresses ===")
    sbs = {"stock": make_sandbox("stock", stock), "prep": make_sandbox("prep", prep)}
    base_of = {"stock": stock, "prep": prep}
    deltas, syms, dram_blob = {}, {}, {}
    for feat, (builder, _img, base, keys) in FEATURES.items():
        p = {k: place[k] for k in keys}
        p.update(flags_for(feat))
        if feat in ("SIDECHAIN_COMPRESSOR", "BLACKPYRAMIDS_303"):
            p.update({k: v for k, v in dsp_place.items() if k.startswith("sc_" if feat[0] == "S" else "bp_")})
        if "bp_mm_keymask" in p:                   # MUTE_MODES is built before it (FEATURES order)
            p["bp_mm_keymask"] = syms["patch_softmute_dt"]["KEYMASK"]
        if "bp_vari_take" in p:                    # VARISPEED is built before it (FEATURES order)
            p.update(bp_vari_take=syms["vari_build/vem_5407"]["vh_bptake"],
                     bp_vari_back=syms["vari_build/vem_5407"]["vh_bpback"])
        if "uis_sw9_at" in p:
            p["uis_sw9_at"] = uis_sw9
        if "pers_extra" in p:                      # SIDECHAIN_COMPRESSOR is built before it (apply_mutekey)
            sc = syms["patch_sidechain"]
            p["pers_extra"] = [[sc["lbl_sckey"], sc["get_sckey"], sc["set_sckey"]]]
        if feat == "CLYPS" and "DIRECT_JUMP_KYOTI" in FEATURES:     # built after DJ: its real entries
            dj = syms["patch_directjump_v7"]
            p.update(dj_land=dj["dj_land"], dj_toggle=dj["dj_toggle"], dj_state=dj["dj_state"],
                     dj_mode=dj["DJ_MODE"], dj_selfvec=dj["dj_selfvec"])
        if feat == "CLYPS" and "BLACKPYRAMIDS_303" in FEATURES:     # V1.8BC: built after it (apply_bp's order)
            bp = syms["ot303/cf/ot303_runtime"]
            p.update(bp_refuse_load=bp["bp_refuse_load"], bp_uitail=bp["bp_uitail"])
        for k in keys:
            if zone_of.get(k) == "DRAM":
                p[k + "_dram"] = True
        img = run_builder(sbs[base], feat, p)
        for k, src in keys.items():                # keep each DRAM piece's linked bytes
            if zone_of.get(k) == "DRAM":
                dram_blob[k] = (sbs[base] / "out" / src).read_bytes()
        deltas[feat] = delta(base_of[base], img)
        for src in keys.values():                    # each linked blob's .elf sits beside it
            if isinstance(src, str):
                stem = src[:-len(".bin")]
                syms[stem] = nm(sbs[base] / "out" / f"{stem}.elf")
        print(f"  {feat:17s} {builder:26s} base={base:5s} {len(deltas[feat]):5d} B changed")
        # a feature built on true stock must not touch a reclaim zone
        if base == "stock":
            for z, (lo, hi) in RECLAIM_WHOLE.items():
                if any(lo <= i + BASE < hi for i in deltas[feat]):
                    sys.exit(f"{feat} writes into reclaim zone {z}")

    if "BLACKPYRAMIDS_303" in FEATURES:          # the voice's runtime as linked here, for its emulator checks
        rt = OUTDIR / "bp_runtime"
        rt.mkdir(parents=True, exist_ok=True)
        for f in ("ot303_runtime.elf", "ot303_runtime.bin"):
            shutil.copy2(sbs["prep"] / "out/ot303/cf" / f, rt / f)
        (rt / "dsp_layout.json").write_text(json.dumps(dsp_place, indent=1))

    if uis_sw9 is not None and syms["ui_switch"]["sw9_draw"] != uis_sw9:
        sys.exit(f"VARISPEED jumps to 0x{uis_sw9:08x}; ui_switch's sw9_draw is at "
                 f"0x{syms['ui_switch']['sw9_draw']:08x}")

    # --- relocation changed only caves and pointers into them -------------------------
    print("\n=== each feature vs its standalone build ===")
    for feat, (builder, _img, base, keys) in FEATURES.items():
        alone = delta(stock, (sb1 / "out" / FEATURES[feat][1]).read_bytes())
        mine = deltas[feat]
        caves_now = [(place[k], place[k] + size[k]) for k in keys]
        caves_then = []                       # the standalone caves: any changed byte in
        for a, e in runs(alone):              # the free zones, plus zero gaps inside them
            if 0x400d6500 <= a + BASE < 0x400d7c3c:
                caves_then.append((a + BASE, e + BASE))
        if dsp_place and feat in ("SIDECHAIN_COMPRESSOR", "BLACKPYRAMIDS_303"):
            # V1.8BC: the DSP sections moved within PLATE + SPRING's P modules: those words are their caves
            donor = [(lo + BASE, hi + BASE) for rs in dsp_module_ranges().values() for lo, hi in rs]
            caves_now = caves_now + donor
            caves_then = caves_then + donor
        def in_caves(i, cs):
            return any(lo <= i + BASE < hi for lo, hi in cs)
        outside_now = {i: v for i, v in mine.items() if not in_caves(i, caves_now)}
        outside_then = {i: v for i, v in alone.items() if not in_caves(i, caves_then)}
        # Outside the caves the SAME sites must change; only a cave address written at a
        # site (jmp/jsr target, descriptor pointer) may differ.  A moved address can
        # happen to equal stock in a byte or two, so any difference must sit within a
        # longword of a site the standalone build writes.
        then_i = sorted(outside_then)
        def near_site(i):
            import bisect
            k = bisect.bisect_left(then_i, i - 3)
            return k < len(then_i) and then_i[k] <= i + 3
        diff = [i for i in set(outside_now) | set(outside_then)
                if outside_now.get(i, stock[i]) != outside_then.get(i, stock[i])]
        wild = sorted(i for i in diff if not near_site(i))
        if wild:
            flag(f"{feat}: {len(wild)} byte(s) outside its caves differ from its standalone "
                 f"build away from any site it writes, first 0x{wild[0] + BASE:08x}")
        moved = len(diff)
        print(f"  {feat:17s} {len(outside_now):5d} B outside its caves; {moved} B differ from "
              f"standalone, all within a pointer of its own sites")

    # --- compose -------------------------------------------------------------------------
    print("\n=== compose ===")
    for own, other, site, n, entry, defsym in SUPERSEDE:
        if own not in FEATURES or other not in FEATURES:
            continue
        stem = [s_ for s_ in FEATURES[other][3].values() if isinstance(s_, str)][0][:-len(".bin")]
        ent = syms[stem][entry]
        theirs = bytes(deltas[other].get(o(site) + k, prep[o(site) + k]) for k in range(n))
        mine_stem = [s_ for s_ in FEATURES[own][3].values() if isinstance(s_, str)][0][:-len(".bin")]
        if theirs != b"\x4e\xb9" + ent.to_bytes(4, "big") + bytes(n - 6):
            flag(f"SUPERSEDE: {other}'s 0x{site:08x} is {theirs.hex()}, not jsr {entry} 0x{ent:08x}")
        elif syms[mine_stem].get(defsym) != ent:
            flag(f"SUPERSEDE: {own} was not built calling {other}'s {entry} 0x{ent:08x} "
                 f"({defsym} = {syms[mine_stem].get(defsym)})")
        else:
            for k in range(n):
                deltas[other].pop(o(site) + k, None)
            print(f"  0x{site:08x}: {own} owns it and calls {other}'s {entry} 0x{ent:08x} first")
    comp = bytearray(prep)
    owner = {}
    names = list(FEATURES)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = set(deltas[a]) & set(deltas[b])
            if not both:
                continue
            same = all(deltas[a][k] == deltas[b][k] for k in both)
            if frozenset((a, b)) in SHARED_OK and same:
                print(f"  {a} and {b} share {len(both)} identical byte(s) "
                      f"(SPRING REVERB's removal: FX chooser, id2e, DSP dispatch stubs)")
            else:
                flag(f"{a} x {b}: {len(both)} byte(s) claimed by both "
                     f"({'identical' if same else 'DIFFERENT'} values), first 0x{min(both)+BASE:08x}")
    for feat in names:
        for i, v in deltas[feat].items():
            comp[i] = v
            owner.setdefault(i, []).append(feat)
    reclaimed = {i for lo, hi in RECLAIM_WHOLE.values() for i in range(o(lo), o(hi))}
    stray = [i for i in range(len(comp)) if comp[i] != stock[i] and i not in owner
             and i not in reclaimed]
    if stray:
        flag(f"{len(stray)} changed byte(s) with no owner, first 0x{stray[0]+BASE:08x}")
    for feat in names:                                      # every delta survived intact
        lost = [i for i, v in deltas[feat].items() if comp[i] != v]
        if lost:
            flag(f"{feat}: {len(lost)} of its bytes did not survive the composition")
    changed = sum(1 for a, b in zip(stock, comp) if a != b)
    print(f"  composite: {changed} B changed vs stock, "
          f"{sum(len(d) for d in deltas.values())} B of feature deltas, "
          f"{len(reclaimed)} B of reclaimed stock data")

    # --- invariants ------------------------------------------------------------------------
    print("\n=== invariants ===")
    # no branch into any patched span outside the zones (the detour sites)
    zone_ranges = [(lo, hi) for lo, hi, _, _ in ZONES.values()]
    code_runs = [(a + BASE, e - a) for a, e in runs(owner)
                 if a + BASE < 0x400b0000
                 and not any(lo <= a + BASE < hi for lo, hi in zone_ranges)]
    if "REC_TRIG_MUTE" in FEATURES:     # a reused dead routine is one replaced span: its own
        in_rtm = lambda a: any(lo <= a < hi for lo, hi in RTM_REGIONS)   # internal branches
        code_runs = [r for r in code_runs if not in_rtm(r[0])] + \
            [(lo, hi - lo) for lo, hi in RTM_REGIONS]                    # go with it
    bad = [(s, n, assert_no_branch_into(stock, s, n)) for s, n in code_runs]
    bad = [b for b in bad if b[2]]
    for s, n, (src, tgt) in bad:
        flag(f"branch 0x{src:08x} -> 0x{tgt:08x} lands inside the patched span 0x{s:08x}+{n}")
    print(f"  {len(code_runs)} patched code spans: no branch lands inside any" if not bad else "")

    if "DIRECT_JUMP_KYOTI" in FEATURES:
        # B1: DJ_MODE in the DJ cave; MUTE MODE's widened restore therefore cannot reach it
        dj = syms.get("patch_directjump_v7", {})
        djm, djlo, djhi = dj.get("DJ_MODE"), place["patch_directjump_v7"], \
            place["patch_directjump_v7"] + size["patch_directjump_v7"]
        widened = all(comp[o(s) + 3] == 0x70 for s in (0x4001f322, 0x4001f3be, 0x4001fb24))
        in_dram = zone_of["patch_directjump_v7"] == "DRAM"        # V1.7
        dj_blob = dram_blob["patch_directjump_v7"] if in_dram else bytes(comp[o(djlo):o(djhi)])
        raw_ref = any(struct.unpack(">I", dj_blob[i:i + 4])[0] == 0x800000D8
                      for i in range(0, len(dj_blob) - 3, 2))
        if djm is None or not (djlo <= djm < djhi) or raw_ref:
            flag(f"B1: DJ_MODE is not in DIRECT JUMP's cave (sym {djm}, raw ref {raw_ref})")
        elif dj_blob[djm - djlo:djm - djlo + 4] != b"\x00\x00\x00\x00":
            flag("B1: DJ_MODE's image word is not 0")
        else:
            print(f"  B1: DJ_MODE at 0x{djm:08x} in DIRECT JUMP's cave, image value 0 "
                  f"(ANDY restore widened by MUTE MODE: {widened}; 0x800000d8 unreferenced by DJ)")

        # B2: the keymap overlays -- DJ's YES press field is the only change
        ptn_yes = 0x400bf0be
        b2 = [(0x400d00ee, "[BANK]-layer YES record"), (0x400d00d4, "[BANK]-layer NO record"),
              (0x400bf0a4, "[PTN]-layer NO record")]
        if "CLYPS" in FEATURES:          # Clyps' own detours there: jmp into its DRAM unit (RELOAD is dropped)
            clo = place["patch_clyps_dram"]
            for addr, what in ((0x4005a044, "[PTN] key handler"), (0x4007af80, "[BANK] key handler")):
                tgt = int.from_bytes(comp[o(addr) + 2:o(addr) + 6], "big")
                if comp[o(addr):o(addr) + 2] != b"\x4e\xf9" or not clo <= tgt < clo + size["patch_clyps_dram"]:
                    flag(f"B2: {what} 0x{addr:08x} is not Clyps' jmp into its DRAM unit")
        else:
            b2 += [(0x4007af80, "[BANK] key handler")]
        for addr, what in b2:
            if comp[o(addr):o(addr) + 8] != stock[o(addr):o(addr) + 8]:
                flag(f"B2: {what} 0x{addr:08x} is not stock")
        # the [PTN] key handler: stock, or (RELOAD_FROM_PROJECT's pattern reload, 2026-11-08) exactly its
        # jmp to rl3_ptn_key with the rest of the handler stock
        k = o(0x4005a044)
        rl = syms.get("patch_reload3", {}).get("rl3_ptn_key") if "RELOAD_FROM_PROJECT" in FEATURES else None
        want = (b"\x4e\xf9" + rl.to_bytes(4, "big")) if rl else stock[k:k + 6]
        if "CLYPS" not in FEATURES and (comp[k:k + 6] != want or comp[k + 6:k + 8] != stock[k + 6:k + 8]):
            flag("B2: [PTN] key handler 0x4005a044 is neither stock nor RELOAD_FROM_PROJECT's jmp")
        for i in range(8):
            rec = 0x400bf122 + i * 26
            if int.from_bytes(comp[o(rec) + 2:o(rec) + 6], "big") != 0x40083dc4:
                flag(f"B2: [CUE] sub-map TRACK slot {i} no longer points at 0x40083dc4")
        ov = [i for i in range(o(0x400bf000), o(0x400bf300)) if comp[i] != stock[i]]
        if any(not (o(ptn_yes) + 2 <= i < o(ptn_yes) + 6) for i in ov):
            flag("B2: the [PTN] overlay changed outside the YES record's press field")
        press = int.from_bytes(comp[o(ptn_yes) + 2:o(ptn_yes) + 6], "big")
        if not (djlo <= press < djhi):
            flag(f"B2: [PTN]-overlay YES press field 0x{press:08x} is not in DIRECT JUMP's cave")
        else:
            print(f"  B2: [PTN]+[YES] -> 0x{press:08x} (DIRECT JUMP); the overlay records, the [BANK] handler and "
                  f"8 TRACK slots stock; [PTN] handler {'-> rl3_ptn_key' if rl else 'stock'}")

    # reclaim: nothing but our own pieces may point into a reclaimed zone
    ours = [(place[k], place[k] + size[k]) for k in place]
    for z, (lo, hi) in RECLAIM_WHOLE.items():
        # a reference is ours if we wrote it: inside a placed piece, or a longword
        # some feature changed (a descriptor poke aimed at a piece we placed)
        foreign = [(a, v) for a, v in refs_into(comp, lo, hi)
                   if not any(p <= a < e for p, e in ours)
                   and comp[o(a):o(a) + 4] == stock[o(a):o(a) + 4]]
        if foreign:
            flag(f"reclaim {z}: still referenced from outside our caves: "
                 + ", ".join(f"0x{a:08x}->0x{v:08x}" for a, v in foreign[:6]))
    fx = {"FX1": 0x400d5f58, "FX2": 0x400d5fdc} if "SPRING" in RECLAIM_WHOLE else {}
    for bus, id2e in fx.items():
        if int.from_bytes(comp[o(id2e) + 0x15 * 4:o(id2e) + 0x15 * 4 + 4], "big") != 0x400d45e0 + 0x38:
            flag(f"reclaim SPRING: {bus} id2e[0x15] does not point at NONE")
    if "BLACKPYRAMIDS_303" in FEATURES:
        # V1.8BC: PLATE REV given up as SPRING is -- off both choosers, id2e -> NONE, its DSP dispatch the
        # passthrough stub -- and its ColdFire descriptor record left exactly stock (not reclaimed)
        bad = []
        for bus, base_ in (("FX1", 0x400d6060), ("FX2", 0x400d6090)):
            rows, i = [], 0
            while (v := int.from_bytes(comp[o(base_) + 4 * i:o(base_) + 4 * i + 4], "big")):
                rows.append(v); i += 1
            if PLATE_P in rows or 0x400d5726 + 0x38 in rows:
                bad.append(f"{bus} still offers PLATE or SPRING")
        for bus, id2e in (("FX1", 0x400d5f58), ("FX2", 0x400d5fdc)):
            for fid in (0x14, 0x15):
                if int.from_bytes(comp[o(id2e) + 4 * fid:o(id2e) + 4 * fid + 4], "big") != NONE_P:
                    bad.append(f"{bus} id2e[0x{fid:02x}] is not NONE")
        if comp[o(PLATE_REC[0]):o(PLATE_REC[1])] != stock[o(PLATE_REC[0]):o(PLATE_REC[1])]:
            bad.append("PLATE's ColdFire descriptor record changed")
        import importlib.util
        spec = importlib.util.spec_from_file_location("mm", ROOT / "refs/octabam/tools/build/dsp_modmap.py")
        mm = importlib.util.module_from_spec(spec); spec.loader.exec_module(mm)
        stub = {"A": (0x007c8, 0x007c9), "B": (0x00588, 0x00589)}
        for t, d in DSP_DONORS.items():
            mods, _ = mm.modules(bytes(comp[:len(stock)]), d["va"], d["ln"])
            xt = [m for m in mods if m[0] == 1 and m[1] == 0x215][0]
            xo = d["va"] - BASE + xt[3]
            for fid in (0x14, 0x15):
                got = tuple(int.from_bytes(comp[xo + 3 * k:xo + 3 * k + 3], "little") for k in (fid, 0x20 + fid))
                if got != stub[t]:
                    bad.append(f"payload {t}: X:$215[0x{fid:02x}] is {got}, not the passthrough stub")
        for b_ in bad:
            flag(f"V1.8BC: {b_}")
        if not bad:
            print("  V1.8BC: PLATE + SPRING off both choosers, id2e -> NONE, DSP dispatch -> stub on both payloads; "
                  "PLATE's ColdFire record stock")
    if not RECLAIM_WHOLE:
        print("  reclaim: none in this plan -- SPRING's descriptor and the PERSONALIZE arrays stay stock")
    elif not any("reclaim" in p for p in PROBLEMS):
        print(f"  reclaim ({', '.join(RECLAIM_WHOLE)}): unreferenced except by our own caves"
              + ("; both id2e[SPRING] -> NONE" if "SPRING" in RECLAIM_WHOLE else ""))

    # descriptor table: outside a reclaimed record, change only what a standalone changes.
    # (The pointer check above cannot see readers that index from a neighbour's P -- V1.2
    # put a widget clone over PLATE's encoder handlers and enable nibbles that way.)
    dlo, dhi = DESCRIPTOR_TABLE
    alone_sites = sorted({i for feat in FEATURES
                          for i in delta(stock, (sb1 / "out" / FEATURES[feat][1]).read_bytes())
                          if o(dlo) <= i < o(dhi)})
    def near_alone(i):
        import bisect
        k = bisect.bisect_left(alone_sites, i - 3)
        return k < len(alone_sites) and alone_sites[k] <= i + 3
    dead = [RECLAIM_WHOLE["SPRING"]] if "SPRING" in RECLAIM_WHOLE else []
    rogue = [i for i in range(o(dlo), o(dhi)) if comp[i] != stock[i]
             and not any(lo <= i + BASE < hi for lo, hi in dead) and not near_alone(i)]
    if rogue:
        rec = lambda a: dlo + (a - dlo) // DESC_REC * DESC_REC
        flag(f"descriptor table: {len(rogue)} byte(s) changed that no standalone changes, first "
             f"0x{rogue[0] + BASE:08x} (record P 0x{rec(rogue[0] + BASE):08x})")
    else:
        print(f"  descriptor table: every change outside {'SPRING' if dead else 'no'} reclaimed "
              f"record is a standalone feature's own edit")

    # REC_TRIG_MUTE: its reused dead routines are still unreachable from everything else
    if "REC_TRIG_MUTE" in FEATURES:
        inside = lambda a: any(lo <= a < hi for lo, hi in RTM_REGIONS)
        mine = deltas["REC_TRIG_MUTE"]          # its own detours (jsr / jmp targets) are fine
        written = lambda a: any(o(a) + k in mine for k in range(4))
        reach = []
        for lo, hi in RTM_REGIONS:
            reach += [f"pointer 0x{a:08x}->0x{v:08x}" for a, v in refs_into(comp, lo, hi)
                      if not inside(a) and a not in RTM_RECORD_FIELDS and not written(a)]
            for i in range(0, len(comp) - 6, 2):
                if not inside(i + BASE) and not written(i + BASE):
                    reach += [f"pc-relative 0x{i + BASE:08x}->0x{t:08x}"
                              for t in pc_targets(comp, i) if lo <= t < hi]
        rm = place["rtm_mask"]
        if reach:
            flag("REC_TRIG_MUTE: a reused stock routine is reachable from outside: "
                 + ", ".join(reach[:6]))
        elif comp[o(rm):o(rm) + 4] != bytes(4):
            flag(f"REC_TRIG_MUTE: rtm_mask 0x{rm:08x} is not 0 in the image")
        else:
            print(f"  REC_TRIG_MUTE: its 3 reused stock routines are reachable only through the "
                  f"[REC] keymap records; rtm_mask at 0x{rm:08x}, image value 0")

    # the classic cave floor: the runtime record table below 0x400d6500 stays stock
    if comp[o(0x400d64ca):o(0x400d6500)] != stock[o(0x400d64ca):o(0x400d6500)]:
        flag("the runtime record table 0x400d64ca..0x400d6500 was modified")
    else:
        print("  0x400d64ca..0x400d6500 (runtime record table + terminator) untouched")

    # --- DRAM: the loader, the reserve, the boot redirect -------------------------------------
    print("\n=== RAM (the 85.5 MB sample/recorder pool) ===")
    dram_report = None
    dkeys = sorted((place[k], k) for k in place if zone_of[k] == "DRAM")
    if dkeys:
        raw = bytearray()
        for at, k in dkeys:
            off = at - dram.ARENA_BASE
            raw += bytes(off - len(raw))
            if len(dram_blob[k]) != size[k]:
                sys.exit(f"{k}: pass-2 blob is {len(dram_blob[k])} B, pass 1 sized {size[k]}")
            raw += dram_blob[k]
        bss = 0
        if any(k == "patch_clyps_dram" for _, k in dkeys):     # Clyps' buffers follow its unit
            if dkeys[-1][1] != "patch_clyps_dram":
                sys.exit("patch_clyps_dram must be the last DRAM unit: its buffers follow it")
            cs = syms["patch_clyps_dram"]
            bss = cs["CL_BSS_SIZE"]
            if cs["cl_bss"] != dram.ARENA_BASE + len(raw):
                sys.exit(f"Clyps' cl_bss 0x{cs['cl_bss']:08x} is not the DRAM image's end "
                         f"0x{dram.ARENA_BASE + len(raw):08x}")
            print(f"  Clyps: {bss:,} B of buffers after the DRAM image (0x{cs['cl_bss']:08x}..)")
        append, dram_report = dram.build(bytes(raw), OUTDIR / "_dram", comp, bss=bss)
        comp.extend(append)
        r = dram_report
        print(f"  DRAM: {', '.join(k for _, k in dkeys)} -- {r['raw']:,} B linked at 0x{r['base']:08x}, "
              f"packed {r['packed']:,} B, loader + payload {r['append']:,} B appended at "
              f"0x{dram.LOADER_AT:08x}")
        print(f"  RAM COST: {r['pages']} arena page(s) = {r['reserve_bytes']:,} B "
              f"({r['reserve_bytes'] / 1024:.0f} KB) taken from the sample/recorder pool; "
              f"{r['pages_left']:,} of {dram.PAGES:,} pages left. The MEMORY page still reads 85.5 MB.")
    else:
        print("  RAM COST: none -- this image is ROM-only, the sample/recorder pool is untouched.")

    # --- write + wrap -----------------------------------------------------------------------
    mainos = OUTDIR / f"mainos_{TAG.lower()}.bin"
    mainos.write_bytes(bytes(comp))
    seal(__file__, mainos)       # FINAL pins the promoted mainos_kyoti_v<N>.bin; --with/--without images are WIP
    cmap = {"verstr": VERSTR, "zones": {z: [hex(lo), hex(hi), cls] for z, (lo, hi, cls, _) in ZONES.items()},
            "pieces": {k: {"zone": zone_of[k], "at": hex(place[k]), "size": size[k]} for k in place},
            "dram": dram_report,
            "symbols": {e: {s: hex(a) for s, a in sorted(t.items())} for e, t in syms.items()}}
    (OUTDIR / f"{TAG.lower()}_map.json").write_text(json.dumps(cmap, indent=1))

    if PROBLEMS:
        print(f"\n{len(PROBLEMS)} problem(s) -- NOT wrapping:")
        for p in PROBLEMS:
            print(f"  - {p}")
        sys.exit(1)

    elek = OUTDIR / f"elek_{TAG.lower()}.bin"
    syx = OUTDIR / f"OCTATRACK_OS1.40C_{TAG}.syx"
    binf = OUTDIR / f"OCTATRACK_{TAG}.bin"
    env = dict(os.environ, EFT_EMIT_CONTAINER=str(elek))
    r = subprocess.run([str(EFT), "-i", str(STOCK_SYX), "-c", "3", str(mainos), "-V", VERSTR,
                        "-o", str(syx)], capture_output=True, text=True, env=env, cwd=ROOT)
    if r.returncode != 0 or "version               : set to" not in r.stdout:
        sys.exit(f"EFT wrap failed:\n{r.stdout}\n{r.stderr}")
    subprocess.run([sys.executable, "tools/make_bin.py", str(elek), "-o", str(binf)],
                   check=True, cwd=ROOT, capture_output=True)
    chk = subprocess.run([str(EFT), str(syx)], capture_output=True, text=True, cwd=ROOT)
    field = elek.read_bytes()[0x08:0x12]           # the 10-char ELEK version field
    if chk.returncode != 0 or "checksums : ok" not in chk.stdout or field != VERSTR.encode().ljust(10):
        sys.exit(f".syx does not re-parse, or its version field is {field!r}:\n{chk.stdout}\n{chk.stderr}")
    print("\n=== wrapped ===")
    for f in (mainos, syx, binf):
        print(f"  {f.relative_to(ROOT)}  sha256 {hashlib.sha256(f.read_bytes()).hexdigest()}")
    print(f"  OS VERSION / boot splash: {VERSTR!r}   (round-trip OK)")
    shutil.rmtree(SANDBOX, ignore_errors=True)


if __name__ == "__main__":
    main()
