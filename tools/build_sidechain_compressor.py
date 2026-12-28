#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
SIDECHAIN_COMPRESSOR -- the stock COMPRESSOR with a side-chain KEY from any track and a base-width
key filter (2026-10-22/23: it replaced the previous version's one-knob KFLT; that version
builds, WIP, from tools/build_sidechain_compressor_light.py).

Page 2: RMS (stock) . MON . KEY . KGN . KBAS . KWID
  MON   audition the processed key (slot 7, 0 = OFF, 1 = ON), with a 256-sample
        crossfade; a KEY change made while MON is audible waits for MON to fade out
  KEY   OFF (stock self-detect) or T1..T8, either core
  KGN   key gain, about -24..+24 dB
  KBAS  the key's HP, 18 dB/oct Butterworth: OFF, 20 Hz..19.6 kHz (readout in Hz)
  KWID  the key's LP, 12 dB/oct Butterworth, as a distance above KBAS: 1/2..9.9 octaves, OFF
        (readout in octaves); with KBAS OFF a plain LP counted from 20 Hz
The base-width filter isolates the key (e.g. a kick's fundamental without its sub-sonic
rumble), which reduces distortion and keeps the compression smooth at short attack and
release settings. tools/sc_keyfilt.py is the filters' bit-exact model.

Sources: tools/patch_sc_dsp3.asm (DSP: sctap, scdet + key filters + KEY declick, moncommit
MON crossfade, scinit on COMPRESSOR's init), tools/patch_sidechain.s (ColdFire: formatters,
key_step), tools/ui_switch.s (KEY's rotary switch, KWID's link clip; shared with VARISPEED). DSP space: SPRING REVERB's P module. Tests: tools/emu_sc_dsp3.py.
History: NOTES.md "sc-keyfilt", "sc-bw", "sc-replace" (2026-10-19..23).

Usage:   python3 tools/build_sidechain_compressor.py [VERSTR]      (default "140C_KYOTI")
Outputs: out/mainos_sidechain_compressor.bin, out/elek_sidechain_compressor.bin,
         out/OCTATRACK_OS1.40C_SIDECHAIN_COMPRESSOR.syx, out/OCTATRACK_SIDECHAIN_COMPRESSOR.bin
"""
import os, pathlib, subprocess, sys
from kyoti_status import gate, seal

gate(__file__)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import sc_tables
import sc_keyfilt
import dsp_asm_util
import kyoti_place                   # combined-image placement (build_kyoti.py); no-op standalone

BASE = 0x40000400
ROOT = pathlib.Path(__file__).resolve().parent.parent
STOCK_SECT = ROOT / "out/raw/section_3_MAIN_OS.bin"
STOCK_SYX = ROOT / "downloads/extracted/OCTATRACK_OS1.40C.syx"
EFT = ROOT / "vendor/elektron-firmware-tool/elektron-firmware-tool"
DSP_ASM = ROOT / "vendor/dsp56300/build/source/dsp_host/dsp_asm"
DIS = ROOT / "vendor/dsp56300/build/source/disassemble/dsp56kDisassemble"
OUT = ROOT / "out/mainos_sidechain_compressor.bin"
ELEK = ROOT / "out/elek_sidechain_compressor.bin"
OUT_SYX = ROOT / "out/OCTATRACK_OS1.40C_SIDECHAIN_COMPRESSOR.syx"
OUT_BIN = ROOT / "out/OCTATRACK_SIDECHAIN_COMPRESSOR.bin"
VERSTR = sys.argv[1] if len(sys.argv) > 1 else "140C_KYOTI"

# ======================= ColdFire =======================
# KEY RANGE (2026-12-28): KEY keeps stock's count 128 and every KEY above 8 is OFF (key_fmt,
# key_step, sw9_widget, the DSP). A COMPRESSOR saved before SIDE-CHAIN existed holds stock's
# slot-8..11 defaults 0x7f/0/0/0: it loads and plays KEY OFF, and key_step gives it the
# side-chain's KGN/KWID on the first turn of KEY. Nothing rewrites a stored KEY: the per-frame
# sc_norm scan (the page-2 copiers 0x4000cae8, 0x40003d1c) and sc_key127 (the Part validator's
# clamp) are gone; the validator and both copiers are stock.
# MUTED SC KEY (2026-12-09): KYOTI with MUTE_MODES only (build_kyoti.py's sc_mutekey flag; the
# PERSONALIZE row rides MUTE MODE's relocated arrays). patch_sidechain.s assembles it under
# --defsym SC_MUTEKEY=1; sc_mutekey is jmp-spliced over the frame builder's `jsr 0x40004bd4`.
MUTEKEY = bool(kyoti_place.at("sc_mutekey", False))
CF_PATCHES = [
    ("patch_sidechain", kyoti_place.at("patch_sidechain", 0x400d7000),
     [(0x4000d0e4, "sc_mutekey", "4eb940004bd4", 6, "jmp")] if MUTEKEY else []),
    # the panel drawings shared with VARISPEED: KEY's rotary switch, KWID's link clip. None =
    # 0x400d7300, or just after patch_sidechain if that has grown past it (MUTED SC KEY, sized
    # at the standalone addresses in build_kyoti.py's pass 1); a plain standalone build keeps 0x400d7300.
    ("ui_switch", kyoti_place.at("ui_switch", None), []),
]
CF_FREE_END = 0x400d7c3c
E = 0x400d5a4a
FMT_BIPOLAR = 0x4003c7a0        # stock "-N" / "+N" about centre 64
FMT_ONOFF = 0x4003c14c          # stock "ON" / "OFF"

# Stock generic bipolar-switch draw callback (descriptor field B, E+0x132+4*slot).
# Confirmed by cross-referencing 5 real stock 2-position switches across two
# unrelated page classes -- machine-page FLEX/STATIC page-2 SLIC (slot 7) /
# LEN (slot 8) / RATE (slot 9), and FX-page FILTER page-2 ENV (slot 8) / HOLD
# (slot 9) -- every one of them has count=2 and this exact B value, despite
# each pairing a *different* A-formatter (own label text), proving the
# function is generic/context-driven, not baked per-parameter. FILTER's HOLD
# is a byte-for-byte match of what we want for MON (A=FMT_ONOFF, count=2, B=
# this), so this is as close to a proven-on-hardware precedent as static RE
# gets short of flashing it. Disassembled (`m68k-elf-objdump`) alongside its
# two siblings 0x400477d4 (SPATIALIZER M/S / DELAY X,TAPE,SYNC,LOCK,PASS) and
# 0x400475f8 (KFLT's own B, PLATE REV's unnamed switch) -- three distinct,
# differently-coded functions, so the choice is NOT interchangeable; picked
# this one specifically because it's the one the user's own SLIC/LEN/RATE
# reference actually uses.
SWITCH_FN = 0x40046f10


# descriptor slot -> (name, count, default, A-formatter, current-bytes to assert)
#   A-formatter: "key_fmt"/"kfilt_fmt" resolved from patch_sidechain.elf, else a literal
#   bnew: descriptor field B to WRITE (0 = plain knob widget, unchanged from
#   before; SWITCH_FN = render as a stock bipolar switch instead)
SLOTS = [
    # major version (2026-10-19): page 2 = RMS (6, stock) MON KEY KGN KBAS KWID (the key
    # filters as a base-width pair since 2026-10-21; they were KFHP/KFLP).
    # MON in slot 7: 2 = OFF (left), 3 = ON (right), default 2; count 4 with min 0, mon_step
    # keeps a turn on 2..3; an older compressor's 0/1 reads and plays OFF (only 3 is ON).
    # Slot 7's stock B (0x400475f8) is replaced by the switch.
    (7,  b"MON\x00\x00\x00",  4,   2,  "mon_fmt",
     dict(name="000000000000", cnt="00000002", dflt="01", b="400475f8"), "mon_widget"),
    # KEY: OFF + T1..T8 (Session 77), a 9-position rotary switch (tools/ui_switch.s, 2026-10-23:
    # Spectrum's LADR knob in 22.5-degree steps; a scrolling list until then). Count 128, stock's
    # (KEY RANGE, 2026-12-28): above 8 is OFF, key_step keeps a turn on 0..8.
    (8,  b"KEY\x00\x00\x00", 128, 0,  "key_fmt",
     dict(name="000000000000", cnt="00000080", dflt="7f", b="00000000"), "sw9_widget"),
    (9,  b"KGN\x00\x00\x00",  128, 64, FMT_BIPOLAR,
     dict(name="000000000000", cnt="00000002", dflt="00", b="400475f8"), 0),
    (10, b"KBAS\x00\x00",     128, 0,  "hp_fmt",
     dict(name="000000000000", cnt="00000080", dflt="00", b="00000000"), 0),
    # KWID: the stock knob + the link clip to KBAS (tools/ui_switch.s clip_knob: the FX SETUP
    # window does not draw enable-nibble bit 1's clip itself)
    (11, b"KWID\x00\x00",     128, 127, "lp_fmt",
     dict(name="000000000000", cnt="00000080", dflt="00", b="00000000"), "clip_knob"),
]

# ======================= DSP (SPRING REVERB donor) ======================
# commit_hook: the dispatcher's per-track COMMIT step (`move x:>$206,r0`,
# reading this track's output-slot pointer immediately before the copy-to-
# output-slot call) -- confirmed identical in both payloads by disassembly
# (NOTES.md Session 58): same instruction, same 5-instruction tail after it
# (`move #$0,r1 / move #$1,n1 / move x:>$419,r3 / jsr <per-payload commit fn>`),
# just at each payload's own address. `moncommit` splices here instead of the
# old proc-end `sctail` site -- it runs after the WHOLE compressor module
# (including its own undocumented envelope/gain math) has already returned.
#
# cave_org = SPRING REVERB's own dispatch-table init address (id 0x15,
# X:0x215[0x15]) in each payload -- verified by `dsp_modmap.py`'s module walk
# to be the START of a standalone 1063-word P module (init to the next
# module's own start, no overlap either side, Session 76 continued). Unlike
# the old SPATIALIZER donor, SPRING REVERB's stock init/proc entries are NOT
# 0xa words apart (its own real init routine is ~0x6c/108 words long) -- that
# stock relationship is irrelevant here since X:0x215[0x15] gets fully
# retargeted at our own stub below, nothing stock ever reaches SPRING REVERB's
# real proc address again. `spring_proc` is that stock proc address, kept only
# for the pre-write sanity assert (so a future firmware revision that moved it
# fails loud instead of silently splicing over the wrong bytes).
# The keybus and MON words (patch_sc_dsp3.asm's header): this image's layout, the tail of
# the first internal FX2 slot (2026-10-15). octabam's manifest picks Session 115's
# $800/$820/$7f0 instead, beside effects that use the whole slot.
KEYBUS = dict(keyb="$7e00", keyb1="$7e20", monb="$7df0")

DSP = {
    # Cross-core tokens (Session 77, NOTES.md): @KADJ@ is retired now that KEY
    # is a flat 0..8 track picker (`sub #>1,a` in patch_sc_dsp3.asm itself,
    # identical on both payloads). corebase/fcorebase/sbase/fsbase/gcnt/gseed/
    # foreign_br are the new per-payload build tokens -- see the asm file's
    # own header for what each means; SBASE_A/GCNT_A/GSEED_A etc. below are
    # the literal addresses chosen for the shared-window buffer layout.
    # Session 115: the window is the LAST $200 words of bank track 3's FX2
    # slot on each core (A $30000+$3e00, B $38000+$3e00), not +$100 -- the old
    # place was inside DARK/PLATE REVERB's delay lines (patch_sc_dsp3.asm's
    # header and NOTES.md "Session 115" have the measurement).
    "A": dict(va=0x400e2324, ln=0x136cb, cave_org=0x01252, spring_proc=0x012be,
              corebase="4", fcorebase="0", sbase="$33e00", fsbase="$3be00",
              gcnt="$33dff", gseed="$33dfe", foreign_br="beq zz24",
              disp_hook=0x004a7, comp_proc=0x01ab1, commit_hook=0x0050e, comp_init=0x01aa4,
              stub_init=0x007c8, stub_proc=0x007c9),
    "B": dict(va=0x400f59ef, ln=0x12d05, cave_org=0x01012, spring_proc=0x0107e,
              corebase="0", fcorebase="4", sbase="$3be00", fsbase="$33e00",
              gcnt="$3bdff", gseed="$3bdfe", foreign_br="bne zz24",
              disp_hook=0x0029c, comp_proc=0x01871, commit_hook=0x00303, comp_init=0x01864,
              stub_init=0x00588, stub_proc=0x00589),
}
SC_SRC = ROOT / "tools/patch_sc_dsp3.asm"
# The idle gate (tools/sc_idle_gate.py, BP backlog item 31): the key tap and MON commit stop while no
# COMPRESSOR is keyed. Always on in this per-core layout (FINAL 2026-12-10, the author's word); the
# ungated form is in git history only.
sys.path.insert(0, str(ROOT / "tools"))
import sc_idle_gate
DONOR_WORDS = 1063
NOP = 0x000000

# A combined image with BLACKPYRAMIDS_303 (tools/build_kyoti.py --clyps-bp) gives up PLATE REVERB as
# well: PLATE's P module (594 words) ends where SPRING's begins, so the two are 1,657 contiguous words
# on each core, and this section moves to PLATE's first word, the voice after it. Placement only:
# with no KYOTI_PLACE every value below is the standalone one and the image is byte-identical.
#   sc_dsp_org_A/B  the section's first word (default: SPRING's init, cave_org)
#   sc_dsp_end_A/B  the first word it may not reach (default: SPRING's module end)
#   sc_donor_ids    the effects given up, off both choosers and the DSP dispatch (default SPRING only)
PLATE = dict(fx_id=0x14, p=0x400d5594 + 0x38, sig=[0x254000, 0x0a7785, 0x000044],
             A=dict(init=0x01000, proc=0x01055), B=dict(init=0x00dc0, proc=0x00e15))
DONORS = {0x15: dict(name="SPRING REVERB", p=0x400d5726 + 0x38),
          0x14: dict(name="PLATE REVERB", p=PLATE["p"])}
DONOR_IDS = list(kyoti_place.at("sc_donor_ids", [0x15]))
for _t, _d in DSP.items():
    _d["org"] = kyoti_place.at(f"sc_dsp_org_{_t}", _d["cave_org"])
    _d["end"] = kyoti_place.at(f"sc_dsp_end_{_t}", _d["cave_org"] + DONOR_WORDS)

# ---------------- the donated (removed) effect, in ONE place ---------------
# Retargeting this build at a different donor means changing only these two:
# the chooser rebuild and the "old projects see NONE" redirect below are both
# derived from them and handle either bus.
DONOR_ID = 0x15                     # SPRING REVERB
DONOR_P = 0x400d5726 + 0x38         # its descriptor pointer, as the tables store it
NONE_P = 0x400d45e0 + 0x38          # the NONE page's descriptor pointer

# Each FX bus has its OWN copy of all three tables. Rebuilding FX2's and
# leaving FX1's stale is the Session 56 chooser-highlight bug.
#   lst    -- chooser entries, NUL-terminated; absent = not offered
#   id2pos -- u32[id] -> cursor position (0 = NONE's row)
#   id2e   -- u32[id] -> parameter-page descriptor (NONE_P = the NONE page)
FX_BUSES = (
    dict(tag="FX1", lst=0x400d6060, id2pos=0x400d60d0, id2e=0x400d5f58),
    dict(tag="FX2", lst=0x400d6090, id2pos=0x400d6150, id2e=0x400d5fdc),
)


def w3(v):
    return v.to_bytes(3, "little")


def jsr_short(addr):
    # Kept only because tools/build_merged.py imports it (`sc3.jsr_short`) --
    # this build's own main() no longer calls it (see bsr_long() below).
    # NOTE: build_merged.py still assumes the OLD SPATIALIZER cave_org, which
    # this file no longer uses at all -- it needs the same donor-swap pass
    # before its next real build (Session 76 continued left this for later,
    # scope was build_sidechain_compressor.py/patch_sc_dsp3.asm only).
    assert addr <= 0xFFF, f"jsr target 0x{addr:x} too big for the short form"
    return 0x0D0000 | addr


def bsr_long(from_addr, to_addr):
    """2-word PC-relative call (opcode 0x0D1080 + signed displacement),
    replacing the old jsr_short()+NOP pair now that the SPRING REVERB donor's
    cave_org sits past 0xfff, past dsp_asm's short-jsr absolute-address range
    (Session 76 continued). Encoding verified empirically against dsp_asm
    itself (assembling `bsr $addr` at various origins, including negative and
    >0xfff displacements) -- opcode word is constant, only the displacement
    word varies. `rts` pops a `bsr`-pushed return address exactly like a
    `jsr`-pushed one; the two are interchangeable here, only the addressing
    mode (relative vs. absolute) differs."""
    disp = (to_addr - from_addr) & 0xFFFFFF
    return 0x0D1080, disp


def cf_jmp(t):
    return b"\x4e\xf9" + t.to_bytes(4, "big")


def cf_jsr(t):
    return b"\x4e\xb9" + t.to_bytes(4, "big")


def cf_assemble(name, at):
    # KYOTI: the hook, its PERSONALIZE row, and the setting word bound to 0x800000d4 (octabam binds
    # sc_mutekey_word to its BRAIN setting and assembles the hook without the row)
    defs = (["--defsym", "SC_MUTEKEY=1", "--defsym", "SC_MUTEKEY_ROW=1",
             "--defsym", "sc_mutekey_word=0x800000d4"] if (MUTEKEY and name == "patch_sidechain") else [])
    subprocess.run(["m68k-elf-as", "-mcpu=5407", "-I", "tools", *defs, "-o", f"out/{name}.o", f"tools/{name}.s"],
                   check=True, cwd=ROOT)
    subprocess.run(["m68k-elf-ld", f"-Ttext=0x{at:x}", "-o", f"out/{name}.elf", f"out/{name}.o"],
                   check=True, cwd=ROOT, capture_output=True)
    subprocess.run(["m68k-elf-objcopy", "-O", "binary", f"out/{name}.elf", f"out/{name}.bin"],
                   check=True, cwd=ROOT)
    nm = subprocess.run(["m68k-elf-nm", f"out/{name}.elf"], capture_output=True, text=True).stdout
    syms = {p[2]: int(p[0], 16) for p in (l.split() for l in nm.splitlines()) if len(p) == 3}
    return (ROOT / f"out/{name}.bin").read_bytes(), syms


def sc_assemble(tok, org, limit=DONOR_WORDS):
    """assemble patch_sc_dsp3.asm at `org`, append the gain/f tables.
    Two passes so the two `move #>table,r1` widths don't shift.
    `tok` is one payload's DSP dict entry (corebase/fcorebase/sbase/fsbase/
    gcnt/gseed/foreign_br -- the cross-core build tokens).
    Returns (words, sctap, scdet, moncommit, scinit). The `scmonbody` symbol is
    checked against the parsed `moncommit` entry so hook composition cannot
    silently drift when the wrapper changes."""
    def one(gt, ft):
        src = sc_idle_gate.gated_form(SC_SRC.read_text(), int(tok["sbase"][1:], 16), int(tok["fsbase"][1:], 16),
                                      int(KEYBUS["keyb"][1:], 16) + 0x40 * int(tok["corebase"]))
        src = (src
               .replace("@COREBASE@", tok["corebase"]).replace("@FCOREBASE@", tok["fcorebase"])
               .replace("@SBASE@", tok["sbase"]).replace("@FSBASE@", tok["fsbase"])
               .replace("@GCNT@", tok["gcnt"]).replace("@GSEED@", tok["gseed"])
               .replace("@FOREIGN_BR@", tok["foreign_br"])
               .replace("@KEYB@", KEYBUS["keyb"]).replace("@KEYB1@", KEYBUS["keyb1"])
               .replace("@MONB@", KEYBUS["monb"])
               .replace("$fab1e0", f"${gt:x}").replace("$fab2e0", f"${ft:x}")
               .replace("@LPEDGE@", f"${sc_tables.lp_edge():x}")
               .replace("@HPEDGE@", f"${sc_tables.hp_edge():x}")
               .replace("@KGNA@", f"${sc_tables.kgn_smooth_a():x}"))
        for k, v in sc_keyfilt.asm_tokens().items():
            src = src.replace(k, v)
        (ROOT / "out/patch_sc_dsp3.asm").write_text(src)
        # the gated form is assembled with one-word branches (sc_idle_gate.py's "Size")
        import dsp_xasm
        w, syms = dsp_xasm.assemble(src, org, short_branches=dsp_xasm.STOCK_SHORT)
        return list(w), dict(syms)

    code, _ = one(org, org)
    n = len(code)
    code, syms = one(org + n, org + n + sc_tables.KEY_GAIN_N)
    assert len(code) == n, "cave size shifted between the two sizing passes"
    words = code + sc_tables.key_gain_table() + sc_keyfilt.GT
    if len(words) > limit:
        sys.exit(f"cave {len(words)} words > the donor space's {limit}")
    # round-trip the code region; reject mpysu/macsu (dsp_asm's `mpy x0,y0` trap)
    (ROOT / "out/patch_sc_dsp3_code.bin").write_bytes(
        b"".join(w.to_bytes(3, "little") for w in code))
    d = subprocess.run([str(DIS), "-in", str(ROOT / "out/patch_sc_dsp3_code.bin"),
                        "-pc", f"{org:x}", "-le"], capture_output=True, text=True).stdout
    if " dc " in d or "InvalidInstruction" in d or "mpysu" in d or "macsu" in d:
        sys.exit(f"cave did not round-trip clean:\n{d}")
    # and tools/dsp_xasm.py's plain (long-branch) assembly must accept the source too
    import dsp_xasm
    try:
        dsp_xasm.assemble((ROOT / "out/patch_sc_dsp3.asm").read_text(), org)
    except dsp_xasm.AsmError as e:
        sys.exit(f"dsp_xasm refused the cave: {e}")
    bad = dsp_asm_util.mnemonic_mismatches((ROOT / "out/patch_sc_dsp3.asm").read_text(), d)
    if bad:
        sys.exit("dsp_asm encoded instructions as something else:\n" +
                 "\n".join(f"  #{i}: {s}  ->  {x}" for i, s, x in bad))
    # The routines by name (dsp_asm's .sym lists every label). Until 2026-10-19 they were
    # found by counting rts; the key filters' subroutines added rts inside scdet. The old
    # rule still holds for sctap: scdet starts right after sctap's own rts.
    rts = dsp_asm_util.find_rts(d, org)
    for name in ("sctap", "scdet", "moncommit", "scmonbody", "scinit"):
        if name not in syms:
            sys.exit(f"patch_sc_dsp3.asm has no `{name}` label")
    if syms["sctap"] != org or syms["scdet"] != org + rts[0] + 1:
        sys.exit("sctap must open the cave and scdet follow sctap's rts")
    moncommit = syms["moncommit"]
    if syms["scmonbody"] != moncommit + 2:
        sys.exit(f"scmonbody is at {syms['scmonbody']!r}, expected the first word after "
                 f"moncommit's two-word displaced load at 0x{moncommit + 2:x}")
    return words, org, syms["scdet"], moncommit, syms["scinit"]


def dsp_module_fileoff(img, va, ln, p_addr):
    import importlib.util
    spec = importlib.util.spec_from_file_location("mm", ROOT / "refs/octabam/tools/build/dsp_modmap.py")
    mm = importlib.util.module_from_spec(spec); spec.loader.exec_module(mm)
    mods, _ = mm.modules(bytes(img), va, ln)
    for sp, addr, cnt, data in mods:
        if sp == 0 and addr <= p_addr < addr + cnt:
            return (va - BASE) + data + (p_addr - addr) * 3
    sys.exit(f"P:0x{p_addr:05x} not in any P module of payload @0x{va:08x}")


def dsp_xtable_fileoff(img, va, ln, x_addr):
    import importlib.util
    spec = importlib.util.spec_from_file_location("mm", ROOT / "refs/octabam/tools/build/dsp_modmap.py")
    mm = importlib.util.module_from_spec(spec); spec.loader.exec_module(mm)
    mods, _ = mm.modules(bytes(img), va, ln)
    for sp, addr, cnt, data in mods:
        if sp == 1 and addr == x_addr:
            return (va - BASE) + data
    sys.exit(f"X:0x{x_addr:05x} module not found in payload @0x{va:08x}")


def rd3(img, off):
    return int.from_bytes(img[off:off + 3], "little")


def main():
    if not STOCK_SECT.exists():
        sys.exit(f"missing {STOCK_SECT}")
    for t in (DSP_ASM, DIS):
        if not pathlib.Path(t).exists():
            sys.exit(f"missing {t} -- build the DSP toolchain")
    img = bytearray(STOCK_SECT.read_bytes())
    stock = bytes(img)

    def o(a):
        return a - BASE

    # ---------------- ColdFire: caves + detours ----------------
    print("=== ColdFire: caves + detours ===")
    syms = {}
    spans = []
    for name, at, detours in CF_PATCHES:
        if at is None:                          # ui_switch: 0x400d7300, or after a grown patch_sidechain
            at = max(0x400d7300, (max(b for _, b in spans) + 3) & ~3)
        blob, s = cf_assemble(name, at)
        syms[name] = s
        # build_kyoti.py may carry a UI-task unit in DRAM (ui_switch, 2026-12-27): linked at the address it is
        # given and NOT written here -- the combined builder appends the linked blob behind its loader, which
        # runs at boot before any task. Unset standalone: as before.
        if kyoti_place.at(f"{name}_dram", False):
            if BASE <= at < BASE + len(img):
                sys.exit(f"{name}_dram: 0x{at:08x} is inside the OS image, not DRAM")
            print(f"  {name:16s} {len(blob):3d} B @ 0x{at:08x}  (DRAM: carried by the combined image's loader)")
        else:
            co = o(at)
            if any(img[co:co + len(blob)]):
                sys.exit(f"cave 0x{at:08x} ({name}) not free")
            spans.append((at, at + len(blob)))
            img[co:co + len(blob)] = blob
            print(f"  {name:16s} {len(blob):3d} B @ 0x{at:08x}")
        for site, sym, exp, n, kind in detours:
            exp = bytes.fromhex(exp)
            do = o(site)
            if bytes(img[do:do + len(exp)]) != exp:
                sys.exit(f"detour 0x{site:08x} unexpected: {bytes(img[do:do+len(exp)]).hex()}")
            br = cf_jsr(s[sym]) if kind == "jsr" else cf_jmp(s[sym])
            img[do:do + n] = br + b"\x4e\x71" * ((n - 6) // 2)
            print(f"    0x{site:08x} -> {name}:{sym} 0x{s[sym]:08x}")
    if max(b for _, b in spans) > CF_FREE_END:
        sys.exit("CF cave past free zone")
    # key_step (KEY RANGE) relies on the two page-2 encoder handlers: a1 = this slot's byte in
    # the working Part when they call the step handler (FX1 `adda.l #0x8f07e,a1`, FX2 #0x8f084),
    # the call's return address (0x4003ac68 / 0x4003aa60), the SRAM bank copy and the lane they
    # write after it. Stock's own words, asserted here.
    for site, exp in ((0x4003ac40, "d3fc0008f07e"), (0x4003ac66, "4e90"),
                      (0x4003acb4, "d3fc100a51cc"), (0x4003ad02, "41f980000842"),
                      (0x4003aa38, "d3fc0008f084"), (0x4003aa5e, "4e90"),
                      (0x4003aaac, "d3fc100a51d2"), (0x4003aafa, "41f980000848")):
        got = bytes(img[o(site):o(site) + len(exp) // 2]).hex()
        assert got == exp, f"encoder handler word 0x{site:08x} is {got}, not {exp}"
    fmt_sym = {**syms["patch_sidechain"], **syms["ui_switch"]}

    # ---------------- ColdFire: COMPRESSOR descriptor (KEY/KFLT/KGAIN/MON) ----
    print("\n=== ColdFire: COMPRESSOR descriptor slots 7..11 ===")
    for slot, name, cnt, dflt, fmt, cur, bnew in SLOTS:
        na, ca, da, aa, ba = (E + 0x4e + 6 * slot, E + 0xd2 + 4 * slot, E + 0x96 + slot,
                              E + 0x102 + 4 * slot, E + 0x132 + 4 * slot)
        assert bytes(img[o(na):o(na) + 6]).hex() == cur["name"], f"slot {slot} name"
        assert f"{int.from_bytes(img[o(ca):o(ca)+4],'big'):08x}" == cur["cnt"], f"slot {slot} count"
        assert f"{img[o(da)]:02x}" == cur["dflt"], f"slot {slot} default"
        assert f"{int.from_bytes(img[o(ba):o(ba)+4],'big'):08x}" == cur["b"], f"slot {slot} B"
        assert int.from_bytes(img[o(aa):o(aa) + 4], "big") == 0, f"slot {slot} A not zero"
        img[o(na):o(na) + 6] = name
        img[o(ca):o(ca) + 4] = cnt.to_bytes(4, "big")
        img[o(da)] = dflt
        b_val = fmt_sym[bnew] if isinstance(bnew, str) else bnew
        img[o(ba):o(ba) + 4] = b_val.to_bytes(4, "big")
        a_val = fmt_sym[fmt] if isinstance(fmt, str) else fmt
        img[o(aa):o(aa) + 4] = a_val.to_bytes(4, "big")
        label = name.rstrip(b"\x00").decode()
        print(f"  slot {slot:2d}  {label:5s}  count {cnt:3d}  "
              f"default {dflt:3d}  A 0x{a_val:08x}  B 0x{b_val:08x}")

    # Per-parameter ENABLE BITMAP -- NOT relative to E like the fields above.
    # refs/octabam/docs/firmware/PARAM_PAGES.md ("P+0x18a / P+0x18e"): the
    # struct base for this one field is P = E + 0x38; FUN_400a6994(P+0x18a,
    # P+0x18e, slot) gates whether the generic renderer stages OR DRAWS a
    # knob at all, independent of name/count/default being valid. Confirmed
    # against stock: slots 8-11's nibbles here all read 0 (RMS's slot 6, in
    # the neighbouring P+0x18e word, reads 1). Without this poke KEY/KFLT/
    # KGAIN/MON compile clean and never appear on screen.
    # Nibble per slot, slot 0 / 8 in the low nibble. Value 1 = drawn; value 3 adds bit 1, the
    # link bracket to the knob on the left (stock FILTER BASE/WDTH): WDTH is counted from BASE.
    # Stock draws that bracket only on main pages, not in the FX SETUP window page 2 sits in
    # (the drawer, FUN_4004d948, skips it while a window is open, and the SETUP window's knobs
    # come from its own loop, 0x400377f8): KWID's widget, clip_knob, draws it there.
    ea = E + 0x38 + 0x18a
    assert int.from_bytes(img[o(ea):o(ea) + 4], "big") == 0, "enable bitmap (slots 8-11) not 0"
    img[o(ea):o(ea) + 4] = (0x3111).to_bytes(4, "big")
    print(f"  enable bitmap 0x{ea:08x}  slots 8-11 -> 0x00003111 (KWID linked to KBAS)")
    eb = E + 0x38 + 0x18e
    assert int.from_bytes(img[o(eb):o(eb) + 4], "big") == 0x01111111, "enable bitmap (slots 0-7) not stock"
    img[o(eb):o(eb) + 4] = (0x11111111).to_bytes(4, "big")
    print(f"  enable bitmap 0x{eb:08x}  slots 0-7 -> 0x11111111 (slot 7 MON drawn)")
    # KEY's step handler (P+0x12a + 4*slot; 0 = stock's generic, which turns 7x while the
    # encoder is pressed): key_step, the unscaled tally, so a pressed turn steps one by one.
    # MON's (slot 7): mon_step, which also keeps the value on 2..3.
    for sl, fn in ((7, "mon_step"), (8, "key_step")):
        ka = E + 0x38 + 0x12a + 4 * sl
        assert int.from_bytes(img[o(ka):o(ka) + 4], "big") == 0, f"slot {sl} step handler not 0"
        img[o(ka):o(ka) + 4] = fmt_sym[fn].to_bytes(4, "big")
        print(f"  step handler 0x{ka:08x}  slot {sl} -> {fn} 0x{fmt_sym[fn]:08x}")

    # ---------------- DSP (both payloads) ----------------
    print("\n=== DSP: SPRING REVERB donor + sctap / scdet / moncommit ===")
    layout = {}
    for tag, d in DSP.items():
        words, sctap, scdet, moncommit, scinit = sc_assemble(d, d["org"], d["end"] - d["org"])
        layout[tag] = dict(org=d["org"], words=len(words))
        print(f"  payload {tag}: cave {len(words)}w @ P:0x{d['org']:05x}  "
              f"sctap=0x{sctap:x} scdet=0x{scdet:x} moncommit=0x{moncommit:x}")

        # SPRING REVERB's own real init routine's first 3 words -- a much more
        # distinctive canary than SPATIALIZER's single "move #0,x0" was, given
        # how much more this donor now carries. Read directly off stock
        # section_3_MAIN_OS.bin, identical in both payloads.
        donor_off = dsp_module_fileoff(img, d["va"], d["ln"], d["cave_org"])
        sig = [rd3(img, donor_off + 3 * i) for i in range(3)]
        assert sig == [0x22ee00, 0x0140c0, 0x000040], \
            f"payload {tag} SPRING REVERB init signature mismatch: {[hex(x) for x in sig]}"
        if d["org"] == d["cave_org"]:
            for i, wv in enumerate(words):
                img[donor_off + i * 3: donor_off + i * 3 + 3] = w3(wv)
            print(f"    cave -> file 0x{donor_off:x} ({len(words)}/{DONOR_WORDS} donor words)")
        else:
            # placed (build_kyoti.py --clyps-bp): from PLATE REVERB's first word, which may run on into
            # SPRING's module. The two are separate payload records (a record header between them),
            # so every word is mapped through its own module, and both modules must be the stock
            # donors: PLATE's init signature at its start, SPRING's (asserted above) after it.
            assert 0x14 in DONOR_IDS and 0x15 in DONOR_IDS, "a placed DSP section needs PLATE and SPRING given up"
            pl = PLATE[tag]
            po = dsp_module_fileoff(img, d["va"], d["ln"], pl["init"])
            assert [rd3(img, po + 3 * i) for i in range(3)] == PLATE["sig"], f"payload {tag}: PLATE REVERB init"
            assert pl["init"] + 594 == d["cave_org"], f"payload {tag}: PLATE's module does not end at SPRING's"
            assert pl["init"] <= d["org"] and d["org"] + len(words) <= d["end"] <= d["cave_org"] + DONOR_WORDS, \
                f"payload {tag}: P:{d['org']:x}+{len(words)} outside PLATE + SPRING (end {d['end']:x})"
            for i, wv in enumerate(words):
                wo = dsp_module_fileoff(img, d["va"], d["ln"], d["org"] + i)
                img[wo:wo + 3] = w3(wv)
            print(f"    cave -> P:0x{d['org']:05x}..0x{d['org'] + len(words):05x} over PLATE + SPRING "
                  f"({len(words)} words, {d['end'] - d['org'] - len(words)} spare before P:0x{d['end']:05x})")

        # Detour sites patch in a 2-word `bsr` (PC-relative call), not the old
        # jsr_short()+NOP pair -- the SPRING REVERB donor's cave_org is past
        # dsp_asm's short-jsr absolute-address range (Session 76 continued,
        # see bsr_long()'s own docstring). Each site was already exactly 2
        # stock words, so bsr's own 2 words fill it with no separate NOP.
        hk = dsp_module_fileoff(img, d["va"], d["ln"], d["disp_hook"])
        assert (rd3(img, hk), rd3(img, hk + 3)) == (0x66f000, 0x000208), \
            f"payload {tag} disp hook: {rd3(img,hk):06x} {rd3(img,hk+3):06x}"
        op, disp = bsr_long(d["disp_hook"], sctap)
        img[hk:hk + 3] = w3(op)
        img[hk + 3:hk + 6] = w3(disp)
        print(f"    dispatcher P:0x{d['disp_hook']:05x} -> bsr 0x{sctap:x}")

        cp = dsp_module_fileoff(img, d["va"], d["ln"], d["comp_proc"])
        assert (rd3(img, cp), rd3(img, cp + 3)) == (0x221e00, 0x346100), \
            f"payload {tag} comp proc+0: {rd3(img,cp):06x} {rd3(img,cp+3):06x}"
        op, disp = bsr_long(d["comp_proc"], scdet)
        img[cp:cp + 3] = w3(op)
        img[cp + 3:cp + 6] = w3(disp)
        print(f"    COMPRESSOR P:0x{d['comp_proc']:05x} -> bsr 0x{scdet:x}")

        # COMPRESSOR init (2026-10-19): `move #>$20c5,x0`, replayed by scinit, which also
        # restarts the key filters (another effect in the slot may have used their words)
        ci = dsp_module_fileoff(img, d["va"], d["ln"], d["comp_init"])
        assert (rd3(img, ci), rd3(img, ci + 3)) == (0x44f400, 0x0020c5), \
            f"payload {tag} comp init: {rd3(img,ci):06x} {rd3(img,ci+3):06x}"
        op, disp = bsr_long(d["comp_init"], scinit)
        img[ci:ci + 3] = w3(op)
        img[ci + 3:ci + 6] = w3(disp)
        print(f"    COMPRESSOR init P:0x{d['comp_init']:05x} -> bsr 0x{scinit:x}")

        # dispatcher-level commit hook (payload A P:0x50e / payload B P:0x303,
        # both `move x:>$206,r0` -- confirmed identical detour bytes in both
        # payloads by disassembly, NOTES.md Session 58)
        mc = dsp_module_fileoff(img, d["va"], d["ln"], d["commit_hook"])
        assert (rd3(img, mc), rd3(img, mc + 3)) == (0x60f000, 0x000206), \
            f"payload {tag} commit hook not `move x:>$206,r0`: {rd3(img,mc):06x} {rd3(img,mc+3):06x}"
        op, disp = bsr_long(d["commit_hook"], moncommit)
        img[mc:mc + 3] = w3(op)
        img[mc + 3:mc + 6] = w3(disp)
        print(f"    dispatcher P:0x{d['commit_hook']:05x} -> bsr 0x{moncommit:x}")

        # SPRING REVERB's dispatch id (0x15) -> the SAME generic empty-FX
        # stub SPATIALIZER used to be redirected to (stub_init/stub_proc are
        # not SPATIALIZER-specific -- confirmed by reading X:0x215 across all
        # 32 ids: this exact pair is already the init/proc target for 18
        # OTHER unused ids in stock firmware, i.e. it's the shared "no real
        # effect assigned here" passthrough). Any older project's pattern
        # that still references SPRING REVERB by id gets exactly the same
        # graceful silent-passthrough behaviour those already get.
        # (DONOR_ID here, not a second literal, so the id this nulls in the DSP
        # can never drift from the id the ColdFire tables hide below -- a drift
        # would silently null one effect's module while the UI hid another's.)
        xt = dsp_xtable_fileoff(img, d["va"], d["ln"], 0x215)
        for did in DONOR_IDS:
            want = (d["cave_org"], d["spring_proc"]) if did == 0x15 else (PLATE[tag]["init"], PLATE[tag]["proc"])
            ini_off, prc_off = xt + did * 3, xt + (0x20 + did) * 3
            assert (rd3(img, ini_off), rd3(img, prc_off)) == want, \
                f"payload {tag} disp entry 0x{did:02x}: {rd3(img,ini_off):06x} {rd3(img,prc_off):06x}"
            img[ini_off:ini_off + 3] = w3(d["stub_init"])
            img[prc_off:prc_off + 3] = w3(d["stub_proc"])
            print(f"    X:0x215[0x{did:02x}] -> null stub (donor -> passthrough)")

    if kyoti_place.active():                  # the composer (build_kyoti.py) reads the DSP layout back
        import json
        (ROOT / "out/sc_dsp_layout.json").write_text(json.dumps(layout))

    # -------- hide the donated effect from the choosers AND the UI ---------
    # Stock's own convention for "this effect is not available on this bus"
    # is all three tables, not just the list -- dumping stock shows DELAY and
    # the 3 reverbs (FX2-exclusive) carrying exactly this shape on FX1:
    # absent from the list, id2pos 0, id2e -> NONE_P.
    #
    # id2e is the one that decides what an OLD project sees. Every
    # id->descriptor resolution in the OS -- page render, the 12-char name
    # field at the bottom of FX page 1, chooser highlight staging, p-lock/CC
    # naming -- goes through these two tables via the same
    # `lea TBL,%a0; move %a0@(0,%d0:l:4)` idiom (all 14 sites checked; there
    # is no scan-the-descriptor-table-by-id fallback anywhere). So pointing
    # the donated id at NONE_P is what makes a project that still stores it
    # load the NONE page: no knobs, no labels, "NONE" in the name field,
    # matching the silent passthrough its DSP dispatch entry already got.
    print("\n=== ColdFire: remove the donated effect from the FX choosers ===")

    def u32(a):
        return int.from_bytes(img[o(a):o(a) + 4], "big")

    def wr32(a, v):
        img[o(a):o(a) + 4] = v.to_bytes(4, "big")

    def read_list(base):
        entries = []
        while (v := u32(base + len(entries) * 4)):
            entries.append(v)
            assert len(entries) < 0x20, f"no terminator in list at 0x{base:08x}"
        return entries

    for bus, DONOR_ID in [(b, i) for i in DONOR_IDS for b in FX_BUSES]:
        DONOR_P = DONORS[DONOR_ID]["p"]
        entries = read_list(bus["lst"])
        if DONOR_P in entries:
            pos = entries.index(DONOR_P)
            del entries[pos]
            for i, v in enumerate(entries):
                wr32(bus["lst"] + i * 4, v)
            wr32(bus["lst"] + len(entries) * 4, 0)
            wr32(bus["id2pos"] + DONOR_ID * 4, 0)
            for idv in range(0x20):
                p = u32(bus["id2pos"] + idv * 4)
                if idv != DONOR_ID and p > pos:
                    wr32(bus["id2pos"] + idv * 4, p - 1)
            print(f"  {bus['tag']}: dropped position {pos}, "
                  f"{len(entries) + 1} -> {len(entries)} entries; id2pos rebuilt")
        else:
            print(f"  {bus['tag']}: donor was never offered on this bus, list untouched")
        assert u32(bus["id2pos"] + DONOR_ID * 4) == 0, \
            f"{bus['tag']} id2pos[0x{DONOR_ID:02x}] should land on NONE's row"
        cur = u32(bus["id2e"] + DONOR_ID * 4)
        assert cur in (DONOR_P, NONE_P), \
            f"{bus['tag']} id2e[0x{DONOR_ID:02x}] = 0x{cur:08x}, expected the donor or NONE"
        wr32(bus["id2e"] + DONOR_ID * 4, NONE_P)
        print(f"    id2e[0x{DONOR_ID:02x}] -> NONE (old projects load the NONE page)")

    OUT.write_bytes(bytes(img))

    seal(__file__, OUT)
    changed = sum(1 for a, b in zip(stock, img) if a != b)
    print(f"\n  {OUT.name}: {changed} bytes changed vs stock")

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
        print("\n  (EFT / stock syx missing -- skipping wrap)")
        return
    print("\n=== wrap ===")
    env = dict(os.environ, EFT_EMIT_CONTAINER=str(ELEK))
    r = subprocess.run([str(EFT), "-i", str(STOCK_SYX), "-c", "3", str(OUT),
                        "-V", VERSTR, "-o", str(OUT_SYX)], capture_output=True, text=True, env=env, cwd=ROOT)
    print("  " + "\n  ".join(l for l in r.stdout.splitlines()
                             if any(k in l for k in ("version", "emitted", "wrote", "checksum", "round-trip"))))
    if "too long" in r.stdout:
        sys.exit(f'version "{VERSTR}" does not fit')
    subprocess.run(["python3", "tools/make_bin.py", str(ELEK), "-o", str(OUT_BIN)], check=True, cwd=ROOT)
    print(f"\n  {OUT_SYX.name}  +  {OUT_BIN.name}")
    print("  Test: COMPRESSOR on a track -> FX page 2: RMS MON KEY KGN KBAS KWID.")
    print("        Kick on T1, pad+COMPRESSOR on T2, KEY=T1 -> pad ducks. BASE = the key's")
    print("        high-pass (OFF, 20 Hz-19.6 kHz), KWID its low-pass as a distance above")
    print("        KBAS (0.5-9.9 octaves, OFF; a plain LP with KBAS OFF); KGN drives a")
    print("        quiet key; MON = ON auditions the filtered key. SPATIALIZER is back as a normal")
    print("        selectable effect; SPRING REVERB now passes through instead, and an")
    print("        old project that still uses it loads a NONE page (no knobs/labels).")
    print("  Revert = flash downloads/extracted/OCTATRACK_OS1.40C.syx")


if __name__ == "__main__":
    main()
