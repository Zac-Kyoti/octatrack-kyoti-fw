"""SIDECHAIN_COMPRESSOR -- stock COMPRESSOR with a side-chain KEY from any track and a base-width
key filter.

    page 2  RMS (stock, slot 6), then
            MON   ON = hear the processed key instead of the track (audition); slot 7,
                  OFF (left) / ON (right); switching it, or changing KEY while it is on,
                  crossfades over 256 samples instead of clicking
            KEY   OFF / T1..T8: the track whose audio drives the detector
            KGN   the key's gain, about -24..+24 dB around 64
            KBAS  the key's high-pass, 18 dB/oct Butterworth: OFF, 20 Hz..19.6 kHz (in Hz)
            KWID  the key's low-pass, 12 dB/oct Butterworth, as a distance above KBAS:
                  0.5..9.9 octaves, OFF (in octaves); with KBAS OFF a plain low-pass
                  counted from 20 Hz

CHANGED 2026-10-22. The base-width filter replaced the previous version's one-knob KFLT: it
isolates the key better (a kick's fundamental without its sub-sonic rumble, say), which
reduces distortion and keeps the compression smooth at short attack and release settings. Page
2 was RMS KEY KFLT KGN MON; a COMPRESSOR saved with that version keeps its KEY, but its other
page-2 values now land on different knobs (KGN = the old KFLT, KBAS = the old KGN, KWID = the
old MON; MON comes up OFF), so it sounds different until KGN, KBAS, KWID and MON are set again.

Hardware-confirmed in the standalone image (the author's MKI, 2026-10-22, 140C_SCKF4: page 2,
the KBAS / KWID readouts and ranges, the kick-fundamental case at short attack and release,
MON and KEY declick, load with 1 + 7 and 4 + 4 COMPRESSOR / DJ EQ per core) and in the KYOTI
V1.6 combined image. The KEY switch and KWID's clip (2026-10-23): hardware-confirmed in the
standalone image. This octabam form: the key-filter table fix (ptable2) hardware-confirmed
(OCTABAM32, 2026-10-25); MON 2/3, KEY's step handler and the 256-sample fade (2026-10-25)
hardware-confirmed in the standalone image (140C_SCKD3), not yet in this form.

COLDFIRE. Two ROM units and a DRAM unit. sc_ui (tools/ui_switch.s, 616 B; shared with VARISPEED's QUAN): KEY's
widget, a 9-position rotary switch (stock CHORUS TAPS's switch, as Spectrum's LADR, in 22.5-degree
steps: stock's five glyphs and four of its own), and KWID's, the stock knob plus the link clip to
KBAS, which the FX SETUP window does not draw itself. sc_cf (tools/patch_sidechain.s, 758 B): MON's step handler, label and switch, KEY's step handler and
formatter, KBAS's Hz and KWID's octave formatters, and sc_norm, reached by a
`jsr` detour at the first instruction of both page-2 copiers (0x4000cae8, its twin
0x40003d1c). A COMPRESSOR saved on stock firmware holds stock's slot 8..11 defaults
0x7f/0/0/0, i.e. KEY 127; sc_norm resets any COMPRESSOR whose KEY is above 8 to MON OFF,
KEY OFF, KGN 64, KBAS OFF, KWID OFF, in the current part's working store and in the live lane,
each judged by its own FX id. Any KEY of 0..8 is never touched. A Part load would clamp stock's
KEY 127 to 8 first (stock's Part validator 0x40002318, every Part load), so sc_key127 takes the
validator's two "too high" stores for that slot (FX1 0x400028ea, FX2 0x4000295a, 10 bytes each,
`jsr` + nops): page-2 slot 2 of a track whose FX id is COMPRESSOR's gets the side-chain defaults,
every other slot and effect stock's clamp. It reads the validator's frame (sp@72 = Part + track,
sp@48 = the slot index), never the descriptor, so it holds with this build's cloned descriptor. MON: only 3 is ON (page, switch, step handler and DSP), so a
stray 0 or 1 never switches it on; mon_widget hands stock's switch FMT_ONOFF for its label.

MUTED SC KEY (sc_mk, tools/sc_mutekey.s, a DRAM unit; the setting MUTE STOPS): a `jmp` detour
over the frame builder's `jsr 0x40004bd4` (0x4000d0e4) replays the call, then, with the setting
on, writes KGN = 0x80 into this frame's voice record for every COMPRESSOR slot whose KEY track is
silenced (muted, or cut by another track's solo: stock's rule at 0x40004db8). scdet's KEY GAIN
index then lands on the zero word after the 16 gains and the key glides out (-40 dB in about
23 ms); the page, the Part and the lane keep the real KGN. The record walk is Sam's (sambanks,
octabam's SC MUTE KEY). The setting is read through remix.brain.read_macro: BRAIN's live long
when the remix carries BRAIN, else the remix's value as a constant (off = stock: a muted key
keeps ducking). KYOTI assembles the same source inside sc_cf with its own PERSONALIZE row.

DSP. MenuEntry(replaces="COMPRESSOR", stock_dsp=True): the effect IS stock COMPRESSOR, its
dispatch entry untouched. This module's code (tools/patch_sc_dsp3.asm; tools/sc_keyfilt.py is
the filters' bit-exact model) runs from four DspHooks:
    sctap      dispatcher, every track every block: publish the track's audio to this
               core's keybus (core-private Y) and to the cross-core window
    scdet      COMPRESSOR proc+0: the detector reads the KEY track's audio through KGN and
               the key filters (a TPT one-pole HP x a TPT SVF HP at KBAS, a TPT SVF LP KWID
               above it; coefficients from a 49-word table and `div`, recomputed only while
               a cutoff glides); a KEY change made while MON is audible waits for MON to fade
    moncommit  dispatcher, per-track commit: MON's crossfade to the stashed key; MON_ON is
               consumed every block. `scmonbody` uses a, b, x0, x1, y1, r1, n1, r3
    scinit     COMPRESSOR init: the key filters start over (another effect in the slot may
               have used their r7 words)
State at COMPRESSOR's r7+$1c..$2d (free while COMPRESSOR runs: an r7 canary, emulator and
hardware, 2026-10-19). The 17 KEY GAIN words (16 gains, then one zero for MUTED SC KEY's KGN byte 0x80) are the ptable and the 49 key-filter words the ptable2.

CLAIMS. Core-private Y on both cores: the keybus at $7e00-$7fff and MON at $be00-$be0f, the
tails of the two private FX2 slots above +$3DFD; and the last $202 words of each core's half of
the shared window (A $33dfe.., B $3bdfe..).

MEASURED. The ColdFire unit, linked at the standalone image's own address, is that image's
bytes. The DSP source is the standalone's, with the same per-core values; tools/emu_sc_dsp3.py
--layout octabam (these addresses) is ALL GOOD: the filters bit-exact against the model, the
crossfade, the KEY hold.
"""

import dataclasses
import importlib.util
import os

from remix.schema import (Apply, Binary, Claims, Detour, DspHook, DspRange, DspSection, Kind, Linked,
                          MenuEntry, Module, Option, Param, Scope, Setting, Store, YBase)

# This module's own directory, relative to the build's cwd (octabam's repo root):
# "modules/sidechain-compressor" checked out directly, or
# "modules/sidechain-compressor/upstream/octabam-modules/sidechain-compressor" as
# octabam's submodule of Zac-Kyoti/octatrack-kyoti-fw. One manifest serves both layouts.
_HERE = os.path.relpath(os.path.dirname(os.path.realpath(__file__)))
_TOOLS = os.path.normpath(os.path.join(_HERE, "..", "..", "tools"))

# The standalone builder's tables and coefficients (tools/sc_tables.py, plain Python).
_spec = importlib.util.spec_from_file_location("kyoti_sc_tables", os.path.join(_TOOLS, "sc_tables.py"))
_sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sc)
# The key filters' table and constants (tools/sc_keyfilt.py, the DSP's bit-exact model).
_kspec = importlib.util.spec_from_file_location("kyoti_sc_keyfilt", os.path.join(_TOOLS, "sc_keyfilt.py"))
_kf = importlib.util.module_from_spec(_kspec)
_kspec.loader.exec_module(_kf)
# The shared form (tools/sc_shared.py), used only with FORM = SHARED.
_shspec = importlib.util.spec_from_file_location("kyoti_sc_shared", os.path.join(_TOOLS, "sc_shared.py"))
_sh = importlib.util.module_from_spec(_shspec)
_shspec.loader.exec_module(_sh)

E = 0x400d5a4a                  # stock COMPRESSOR's descriptor
FMT_BIPOLAR = 0x4003c7a0        # stock "-N" / "+N" about 64
FMT_ONOFF = 0x4003c14c          # stock "ON" / "OFF"
SWITCH_FN = 0x40046f10          # stock 2-position switch (FILTER's HOLD)

_SAME = {"@KGNA@": f"${_sc.kgn_smooth_a():x}",
         **_kf.asm_tokens(),
         # The keybus and MON words in the tails of the two core-private FX2 slots, above the
         # +$3DFD every FX2 buffer stops at (stock.SLOT_EXTENT's rule, which SC's own T3/T7
         # window claim makes the ledger enforce): the keybus at T1/T5's slot +$3E00 (the
         # standalone and KYOTI images' own address), MON at T2/T6's slot +$3E00. Until
         # 2026-12-14 they were Session 115's Y:$7f0..$9ff, inside BLACKPYRAMIDS_303's voice Y
         # ($7a5..$feb) and CHARACTER's y:$990/$991 (BusDelay's level, which the ledger's
         # y:>$09xx scan cannot tie to the keybus).
         "@KEYB@": "$7e00", "@KEYB1@": "$7e20", "@MONB@": "$be00"}

# At the standalone image's own address (tools/build_sidechain_compressor.py).
LINKED = (
    Linked("sc_cf", os.path.join(_TOOLS, "patch_sidechain.s"),
           reference=(0x400d7000,
                      "e0ae7684071861ddaef00ed796312aa3aaaf19bb54a291b2566f9d3409e6203f")),
    Linked("sc_ui", os.path.join(_TOOLS, "ui_switch.s"),
           reference=(0x400d7300,
                      "b2c45834b780a1e8b361c1104fca7a875ad25fdcc89a578b6d13d2ec9d2d6978")),
)

STORE_ID = "octabam.sidechain-compressor"


def _mk_inc(modules, remix):
    """sc_mk's remix.inc: `mk_word reg` reads MUTE STOPS (BRAIN.md section 5); COMP_ID is
    COMPRESSOR's FX id in this remix."""
    import pathlib
    import sys
    from remix import schema
    sys.path.insert(0, str(pathlib.Path(schema.__file__).resolve().parents[1]))
    from remix import brain
    mods = modules if isinstance(modules, dict) else {}
    get = brain.read_macro(remix, mods, STORE_ID, "MUTE STOPS", "mk_word").rstrip("\n")
    comp = mods["SIDECHAIN_COMPRESSOR"].menu.fx2_id if "SIDECHAIN_COMPRESSOR" in mods else 0x18
    return ("| remix.inc -- SIDECHAIN_COMPRESSOR's sc_mk (MUTED SC KEY)\n" + get + "\n"
            f"        .equ    COMP_ID, 0x{comp:02x}\n")


# MUTED SC KEY's frame hook: a DRAM unit in every placement (it reads BRAIN's value table).
MK = Linked("sc_mk", os.path.join(_TOOLS, "sc_mutekey.s"), dram=True, include=_mk_inc,
            defsyms=(("SC_MUTEKEY_UNIT", 1),))

# PLACE: where octabam links sc_cf and sc_ui. CAVE (the default) is the ColdFire free
# region, as the standalone image; DRAM puts them in octabam's platform runtime
# (as rl3 and dj7), still re-linked at 0x400d7000 / 0x400d7300 and compared with the
# bytes above. The store id is octabam.sidechain-compressor, the id octabam already files this effect's
# page defaults under (its module directory).
# tools/build_sidechain_compressor.py does not read this manifest.
PLACES = ("CAVE", "DRAM")
# FORM: PER_CORE (the default) is the source as every other build assembles it, one copy per
# payload. SHARED is tools/sc_shared.py's form, one copy for both cores with its key window and
# counters behind its tables, for octabam's demand loader (octabam docs/proposals/SC_DEMAND_LOAD.md).
# It needs octabam's window placement (the tables right behind the code), so it is not for a
# remix that places SIDECHAIN_COMPRESSOR in harvested P.
FORMS = ("PER_CORE", "SHARED")


def _variant(values):
    """PLACE -> sc_cf's and sc_ui's placement."""
    over = {}
    if values["PLACE"] == "DRAM":
        over["linked"] = tuple(dataclasses.replace(u, dram=True) for u in LINKED) + (MK,)
    if values.get("FORM", "PER_CORE") == "SHARED":
        over.update(_shared(MODULE))
    return over


def _shared(module):
    """FORM = SHARED: the dsp section and claims of the shared form."""
    src = open(module.dsp.asm).read()
    out = os.path.join("out", "sc_shared", "patch_sc_dsp3_shared.asm")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    text = _sh.shared_form(src)
    if not os.path.exists(out) or open(out).read() != text:
        with open(out, "w") as fh:
            fh.write(text)
    # one value per token for both payloads: the per-core tokens only land in comments
    tokens = {**module.dsp.subst["B"], **{t: "(shared form)" for t in _sh.UNUSED_TOKENS}}
    fields = {"asm": out, "ptable2": tuple(module.dsp.ptable2) + _sh.SHARED_PTABLE2_TAIL,
              "subst": {"A": dict(tokens), "B": dict(tokens)}}
    claims = Claims(dsp_ranges=tuple(r for r in module.claims.dsp_ranges if not r.half_relative))
    return {"dsp": dataclasses.replace(module.dsp, **fields), "claims": claims}


MODULE = Module(
    name="sidechain-compressor",
    key="SIDECHAIN_COMPRESSOR",
    kind=Kind.DSP_EFFECT,
    doc="Stock COMPRESSOR with a side-chain KEY from any of T1-T8, "
        "key gain, a base-width key filter (KBAS high-pass in Hz, KWID low-pass in octaves above "
        "it) and a key listen switch on page 2.",
    menu=MenuEntry(fx2_id=0x18, donor_desc=E, abbr=b"COMP", fullname=b"COMPRESSOR",
                   replaces="COMPRESSOR", stock_dsp=True),
    # Slots 0-6 are stock COMPRESSOR's, unchanged: on a stock_dsp clone a Param() keeps the
    # donor's enable nibble and every other field (octabam #571). Page 2 since the major
    # version: RMS MON KEY KGN KBAS KWID. MON sits in stock's hidden slot 7: 2 = OFF, 3 = ON; sc_norm
    # turns an older compressor's 0/1 into OFF.
    params=tuple(Param(doc=d) for d in (
        "stock: attack time",
        "stock: release time",
        "stock: threshold",
        "stock: ratio",
        "stock: make-up gain",
        "stock: dry/wet mix",
        "stock: the detector's RMS setting")) + (
        Param(b"MON", 2, count=4, active=True,
              formatter_word=("sc_cf", "mon_fmt"), widget_word=("sc_cf", "mon_widget"),
              word_12a=("sc_cf", "mon_step"),   # 2 = OFF, 3 = ON; 0/1 = saved before, OFF
              labels=("OFF", "ON", "OFF", "ON"),
              doc="ON: this track plays its processed key instead (audition)"),
        Param(b"KEY", 0, count=9, active=True,
              formatter_word=("sc_cf", "key_fmt"), widget_word=("sc_ui", "sw9_widget"),
              word_12a=("sc_cf", "key_step"),   # a pressed turn steps like a plain one
              labels=("OFF", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8"),
              doc="the track whose audio drives the detector; OFF = stock (self)"),
        Param(b"KGN", 64, count=128, active=True,
              formatter_word=FMT_BIPOLAR, widget_word=0,   # a plain knob, not the donor's widget
              doc="the key's gain, about -24..+24 dB; 64 = unity"),
        Param(b"KBAS", 0, count=128, active=True,
              formatter_word=("sc_cf", "hp_fmt"), widget_word=0,
              doc="the key's high-pass, 18 dB/oct: OFF, then 20 Hz to 19.6 kHz"),
        Param(b"KWID", 127, count=128, active=True, link=True,
              formatter_word=("sc_cf", "lp_fmt"), widget_word=("sc_ui", "clip_knob"),
              doc="the key's low-pass, 12 dB/oct: 0.5-9.9 octaves above KBAS (20 Hz if OFF), then OFF"),
    ),
    linked=LINKED + (MK,),
    # sc_norm: a COMPRESSOR saved before SIDE-CHAIN existed holds stock's slot 8..11 defaults
    # 0x7f/0/0/0 and comes up with its side-chain OFF. Both page-2 copiers; sc_norm replays
    # the displaced `lea 0x80000a50,%a3` and returns.
    detours=(
        Detour(0x4000cae8, bytes.fromhex("47f980000a50"), "sc_cf", "sc_norm",
               "frame builder's page-2 copier: a stale KEY (> 8) -> side-chain defaults",
               kind="jsr"),
        Detour(0x40003d1c, bytes.fromhex("47f980000a50"), "sc_cf", "sc_norm",
               "the copier's twin: the same check", kind="jsr"),
        Detour(0x400028ea, bytes.fromhex("200153801940000c5282"), "sc_cf", "sc_key127_fx1",
               "Part validator, FX1 page-2 'too high' store: a COMPRESSOR's KEY 127 -> side-chain defaults",
               kind="jsr", pad_to=10),
        Detour(0x4000295a, bytes.fromhex("20015380194000125282"), "sc_cf", "sc_key127_fx2",
               "Part validator, FX2 page-2 'too high' store: the same", kind="jsr", pad_to=10),
        Detour(0x4000d0e4, bytes.fromhex("4eb940004bd4"), "sc_mk", "sc_mutekey",
               "after the voice-record writer: a silenced KEY track's KGN -> 0x80 (MUTE STOPS on)"),
    ),
    dsp=DspSection(
        asm=os.path.join(_TOOLS, "patch_sc_dsp3.asm"),
        priority=30,
        ybase=YBase.NEVER,            # COMPRESSOR is on FX1; the bases come from subst
        ptable=tuple(_sc.key_gain_table()),
        ptable2=tuple(_kf.GT),
        hooks=(
            DspHook({"A": 0x004a7, "B": 0x0029c}, (0x66f000, 0x000208), "sctap",
                    "dispatcher: publish every track's audio"),
            DspHook({"A": 0x01ab1, "B": 0x01871}, (0x221e00, 0x346100), "scdet",
                    "COMPRESSOR proc+0: the detector reads the KEY track"),
            DspHook({"A": 0x0050e, "B": 0x00303}, (0x60f000, 0x000206), "moncommit",
                    "dispatcher, per-track commit: MON"),
            DspHook({"A": 0x01aa4, "B": 0x01864}, (0x44f400, 0x0020c5), "scinit",
                    "COMPRESSOR init: the key filters start over"),
        ),
        subst={
            "A": {"@COREBASE@": "4", "@FCOREBASE@": "0",
                  "@SBASE@": "$33e00", "@FSBASE@": "$3be00",
                  "@GCNT@": "$33dff", "@GSEED@": "$33dfe",
                  "@FOREIGN_BR@": "beq zz24", **_SAME},
            "B": {"@COREBASE@": "0", "@FCOREBASE@": "4",
                  "@SBASE@": "$3be00", "@FSBASE@": "$33e00",
                  "@GCNT@": "$3bdff", "@GSEED@": "$3bdfe",
                  "@FOREIGN_BR@": "bne zz24", **_SAME},
        },
    ),
    claims=Claims(dsp_ranges=(
        DspRange("y", 0x7e00, 0x200, "the keybus: T1/T5's private FX2 slot, +$3E00..+$3FFF"),
        DspRange("y", 0xbe00, 0x10, "MON words: T2/T6's private FX2 slot, +$3E00..+$3E0F"),
        DspRange("y", 0x3dfe, 0x202, "the cross-core key window: GSEED, GCNT, "
                                     "4 tracks x 4 generations x 32 words",
                 half_relative=True),
    )),
    store=Store(STORE_ID),
    settings=(Setting(1, "PLACE", Option(*PLACES), default="CAVE", apply=Apply.BUILD,
                      doc="CAVE: sc_cf in the ColdFire free region (the standalone image's "
                          "placement); DRAM: in octabam's platform runtime"),
              Setting(2, "FORM", Option(*FORMS), default="PER_CORE", apply=Apply.BUILD,
                      doc="PER_CORE: one copy of the DSP code per payload, as every other build; "
                          "SHARED: one copy for both cores, with its key window behind its tables "
                          "(octabam's demand loader, window placement only)"),
              Setting(3, "MUTE STOPS", Binary(), default=0, scope=Scope.CARD, apply=Apply.LIVE,
                      doc="on: a KEY track that is muted, or cut by another track's solo, stops keying "
                          "its compressors (the key fades out, -40 dB in about 25 ms); off: stock, a "
                          "muted key keeps ducking"),),
    variant=_variant,
)
