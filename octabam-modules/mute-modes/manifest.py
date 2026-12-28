"""MUTE_MODES -- what a muted (or soloed-out) audio track does, chosen per unit in
PERSONALIZE -> MUTE MODE:

    OT      stock: an instant post-FX cut
    OTFX    hard dry cut, the track's FX inserts ring their tails out, and the
            sequencer is left alone (trigs keep firing underneath)
    OTFX-T  as OTFX, and new trigs are suppressed
    DT-T    a Digitakt-style sequencer mute: the sounding voice rides its own amp
            envelope out, only new trigs are suppressed

Default OT, so a freshly flashed unit behaves as stock. The setting lives in the free
PERSONALIZE word 0x800000dc and survives power-off: the boot 'ANDY' battery restore is
widened from `pea 0x64` to `pea 0x70` at its three sites so it covers that word.

TWO UNITS. `mm_softmute` (patch_softmute.s) is the mute behaviour: six detours into the
frame builder, the trig dispatch, the fresh-voice bind and the per-trig flag word.
`mm_menu` (patch_mutemode.s) is the PERSONALIZE row: label, getter, setter.

THE MENU. MUTE MODE goes in at index 2, right after PREVIEW WITHOUT FX, as in
tools/build_mute_modes.py: TableGrow(count=16, insert_at=2) relocates each of the three
16-entry stock arrays with MUTE MODE spliced in, and the row count goes 15 -> 16 (MKI),
16 -> 17 (MKII). LED BRIGHTNESS stays the last row and stays MKII-only. Nothing in the
firmware keys off a PERSONALIZE row's position (every reference to the menu's
cursor/scroll/count/row state is inside 0x40068e00..0x40069074, NOTES.md Session 19).

SC_KEY. Beside SIDECHAIN_COMPRESSOR, a muted track that a COMPRESSOR uses as its KEY keeps
feeding it, the way stock mute does (Session 116): mm_softmute's remix.inc carries
`.set SC_KEY,1` when SIDECHAIN_COMPRESSOR is in the remix and is empty otherwise (the source
tests it with `.ifdef`). Its `reference` names the variant: with SC_KEY, the bytes of the
KYOTI V1.0 combined image (tools/build_kyoti.py, --defsym SC_KEY=1) at their address there.

MEASURED. Hardware-confirmed on the author's MKI (tools/build_mute_modes.py, the promoted
standalone image, and the KYOTI V1.0 combined image). Both units, assembled with no
symbols defined (DT_MODE defaults to 1 in the source), are byte-identical to that build
at its addresses -- the `reference` pairs below -- for -mcpu=5407 and 54455 alike; with
SC_KEY, mm_softmute is byte-identical to the KYOTI V1.0 image at 0x400d74e4, and ran on the
author's MKI in an octabam-built image with SIDECHAIN_COMPRESSOR (2026-10-04): a muted KEY
keeps ducking in every MUTE MODE.

2026-10-25: SHADOW moved from SRAM 0x80006c66 (the stock timestretch task's work area) into
mm_softmute itself, so both references changed: the seven SHADOW operands, plus SHADOW's byte
and pad on the plain unit (968 -> 970 B; with SC_KEY it takes KEYMASK's pad, 1086 B as before).
That build is WIP and not yet on hardware; the hardware lines above are for the 0x80006c66 form.

2026-11-01: KEYHOLD (SC_KEY only). A muted track that has been a KEY keeps stock's post-FX cut
until it is unmuted: in DT-T a voice started during its key time was heard to its end once KEY
moved away. The SC_KEY unit is 1100 B (was 1086); its reference is KYOTI V1.7's placement,
0x400d6e54; the plain unit is unchanged. Hardware: the octabam form (OCTABAM37,
octabam bc144523 + this change) on the author's MKI, 1 Nov 2026, DT-T: a muted KEY track stays
silent when KEY moves away, and the rest is nominal; KYOTI V1.7 (this placement) on the same
unit, 2 Nov 2026: the same checks pass. OTFX-T/OTFX's one-frame blip: port only.

2026-11-03: the hold, in every unit (Sam's question on octabam#1013). `pre` leaves before p1_key
in MUTE MODE OT, so a hold could outlive an unmute there; and stock plays a muted track's trigs
under its post-FX cut, so a track still muted when MUTE MODE left OT for DT-T was heard to the
end of the voice OT had started (a loop: for good), and OTFX-T/OTFX let one frame through. Now
OT holds every track: a track still muted when MUTE MODE leaves OT keeps OT's cut until it is
unmuted. The byte is inverted (UNHELD) and sits before SHADOW, so OT's `clr.b SHADOW` became one
`clr.w` over both (OT keeps its instruction count). The plain unit gets the hold too (p1_hold):
970 -> 996 B; the SC_KEY unit is 1106 B at 0x400d6e54. Hardware: the author's MKI, 3 Nov 2026,
KYOTI V1.7 (this placement), standalone MUTE_MODES, BUG_MUTEDT and the octabam form (OCTABAM39,
octabam bc144523 + this change): all checks pass.

2026-12-02, 0.2.5: NEIGHBOR chains (Modwerk #2002), THRU / PICKUP (#2537), a silenced step's locks
(#2502). `pre` reads the current Part's machine types (p1_nb): a track that feeds a NEIGHBOR keeps
stock's mute, a silenced chain end silences the chain's source voice; it publishes VSIL (the trig
hooks' silenced set, less SIDE-CHAIN keys), which every trig hook now tests, and CMASK (THRU /
PICKUP), which get OTFX's dry cut in OTFX-T and DT-T (dry_cut). Hook 16 (`lockflags`, 0x4000c42c)
sets a silenced track's trig to restore and apply no locks in OTFX-T and DT-T (0.2.5c: the first form
skipped the step handler 0x4009d1e8, which runs a step early, so a trig right after an unmute kept the
locks from before the mute). OT's
clear is one clr.l (UNHELD, SHADOW, VSIL, KEYMASK). The plain unit is 1134 B (mm_menu moves to
0x400d7880 in the standalone image); the SC_KEY unit is 1266 B, its reference KYOTI V1.8's
placement, 0x400d6d38. 0.2.5b (the author's MKI, same day): a SIDE-CHAIN KEY anywhere in a
NEIGHBOR chain keys the whole chain (p1_key spreads KEYMASK over NMASK), so a keyed chain mutes as
OT mutes: muting its end cut nothing before (the KEY rule handed the source back to stock). Emulator: tools/emu_mm_chains.py, tools/emu_mm_dtt_renders.py. Hardware: the author's MKI,
KYOTI V1.8BC (this placement): every check passes; the octabam and Modwerk forms not flashed.
SIDECHAIN_COMPRESSOR's KEY RANGE (its KEY keeps stock's 128 values, every KEY above 8 is OFF):
p1_key takes a KEY of 1..8 only, so 0 and any KEY above 8 key no track (`bset` takes the bit number
modulo 32, so a KEY of 33..40 used to name T1..T8). The SC_KEY unit is 1278 B, its reference KYOTI
V1.9's placement, 0x400d6d38; the plain unit is unchanged. Emulator: tools/emu_mm_chains.py case D.
"""

import dataclasses
import os

from remix.schema import Apply, Detour, Kind, Linked, Module, Option, Poke, Setting, Store, TableGrow

# This module's own directory, relative to the build's cwd (octabam's repo root):
# "modules/mute-modes" checked out directly, or
# "modules/mute-modes/upstream/octabam-modules/mute-modes" as octabam's submodule of
# Zac-Kyoti/octatrack-kyoti-fw. One manifest serves both layouts.
_HERE = os.path.relpath(os.path.dirname(os.path.realpath(__file__)))

H = bytes.fromhex

SC = "SIDECHAIN_COMPRESSOR"


def _sc_key_inc(modules):
    """remix.inc for mm_softmute: SC_KEY only beside SIDECHAIN_COMPRESSOR."""
    return ".set SC_KEY,1\n" if SC in modules else "| no SIDECHAIN_COMPRESSOR: no SC_KEY\n"


def _softmute_ref(modules):
    """The variant the author ratified for this selection."""
    if SC in modules:       # tools/build_kyoti.py's placement in KYOTI V1.9 (0.2.5c + SC's KEY RANGE)
        return (0x400d6d38, "48adfd8680054ed8682c36156ad73d3eede8da80ff8fad73b51b936129da646a")
    return (0x400d7400, "a855615e18d75b6438161eea3b0f5998d64309e13afc3dbcb68af5dce462ae37")

# The PERSONALIZE pointer arrays (16 u32 each in 1.40C) and the code that names them.
LABELS, GETTERS, SETTERS = 0x400b2a34, 0x400b2a74, 0x400b2ac0
COUNT_AT = 0x40068fb2                    # moveq #15,%d1 in the count function
ANDY_RESTORE_SITES = (0x4001f322, 0x4001f3be, 0x4001fb24)

# Linked at the standalone image's own addresses by tools/build_mute_modes.py.
LINKED = (
    Linked("mm_softmute", os.path.join(_HERE, "patch_softmute.s"),
           include=_sc_key_inc, reference=_softmute_ref),
    Linked("mm_menu", os.path.join(_HERE, "patch_mutemode.s"),
           reference=(0x400d7880,
                      "0b11eb9bd2cb1fdfcaa678934c3ca438d0bf355406ee4e81dacd2c491a087a1d")),
)

# PLACE: where octabam links the two units. CAVE (the default) is the ColdFire
# free region, as the standalone image; DRAM puts them in octabam's platform
# runtime (as rl3 and dj7), each still re-linked at its reference address and
# compared with the bytes above. The PERSONALIZE tables are placed by the build
# either way. tools/build_mute_modes.py does not read this manifest.
PLACES = ("CAVE", "DRAM")


def _variant(values):
    """PLACE -> the units' placement."""
    if values["PLACE"] == "DRAM":
        return {"linked": tuple(dataclasses.replace(u, dram=True) for u in LINKED)}
    return {}


MODULE = Module(
    name="mute-modes",
    key="MUTE_MODES",
    kind=Kind.CF_PATCH,
    doc="PERSONALIZE -> MUTE MODE: OT (stock) / OTFX / OTFX-T / DT-T -- dry cut with FX "
        "tails, trig suppression, or a Digitakt-style sequencer mute.",
    linked=LINKED,
    detours=(
        Detour(0x40004dc6, H("2a3980000008"), "mm_softmute", "pre",
               "frame builder: per-frame silenced set, dry cut, release"),
        Detour(0x40006844, H("40c246fc2700"), "mm_softmute", "mt_trig",
               "drop a new trig on a silenced track"),
        Detour(0x4000f4dc, H("254d0004254c0008"), "mm_softmute", "mt_rebind",
               "voice rebind on a silenced track", pad_to=8),
        Detour(0x4000d498, H("2f002f034e90"), "mm_softmute", "dt_trig",
               "trig dispatch (per-machine-type handler call)"),
        Detour(0x40006820, H("2f0a2f02222f000c"), "mm_softmute", "fresh_bind",
               "fresh voice bind, gated at its single entry", pad_to=8),
        Detour(0x40004c72, H("7003c0816738"), "mm_softmute", "trigflag",
               "per-trig flag bits in the DSP frame word"),
        Detour(0x4000c42c, H("200c08000006"), "mm_softmute", "lockflags",
               "a trig's restore / apply flags: a silenced track's trig applies no locks"),
    ),
    tables=(
        TableGrow("PERSONALIZE labels", LABELS, 16, (("mm_menu", "lbl_mutemode"),),
                  ((0x40068efe, LABELS),), insert_at=2),
        TableGrow("PERSONALIZE getters", GETTERS, 16, (("mm_menu", "get_mutemode"),),
                  ((0x40068f0a, GETTERS),), insert_at=2),
        TableGrow("PERSONALIZE setters", SETTERS, 16, (("mm_menu", "set_mutemode"),),
                  ((0x40069022, SETTERS), (0x4006903e, SETTERS), (0x40069056, SETTERS)),
                  insert_at=2),
    ),
    pokes=(
        Poke(COUNT_AT, H("720f"), H("7210"),
             "PERSONALIZE rows 15 -> 16 (MKI), 16 -> 17 (MKII): + MUTE MODE"),
    ) + tuple(
        Poke(site, H("48780064"), H("48780070"),
             "ANDY restore pea 0x64 -> 0x70: MUTE MODE (0x800000dc) survives power-off")
        for site in ANDY_RESTORE_SITES
    ),
    store=Store("kyoti.mute-modes"),
    settings=(Setting(1, "PLACE", Option(*PLACES), default="CAVE", apply=Apply.BUILD,
                      doc="CAVE: the two units in the ColdFire free region (the standalone "
                          "image's placement); DRAM: in octabam's platform runtime"),),
    variant=_variant,
)
