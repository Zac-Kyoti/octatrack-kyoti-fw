# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""SIDECHAIN_COMPRESSOR (Modwerk form) -- stock COMPRESSOR with a side-chain KEY from any track and a base-width
key filter.

    page 2  RMS (stock, slot 6), then
            MON   ON = hear the processed key instead of the track (audition); slot 7,
                  OFF (left) / ON (right); switching it, or changing KEY while it is on,
                  crossfades over 256 samples instead of clicking
            KEY   OFF / T1..T8: the track whose audio drives the detector (stock's 128 values;
                  every value above 8 is OFF)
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
standalone image. MON 2/3, KEY's step handler and the 256-sample fade (2026-10-25):
hardware-confirmed in the standalone image (140C_SCKD3). Only-3 MON and the MON label fix
(2026-12-09/10, Modwerk #2789): hardware-confirmed in the KYOTI V1.8BC / V1.8C images (BC_SCMK5,
C_SCMK5) and the octabam form (OB_SCMK1). KEY RANGE (2026-12-28, Modwerk #3216):
hardware-confirmed in KYOTI V1.9BC and the octabam form (OCTABAM86); this form not yet.

MODWERK FORM. The same sources as octabam-modules/sidechain-compressor and the standalone
(tools/*), copied into this folder, which Modwerk imports as it is. Differences from the octabam
manifest: every stock expectation is an address/length/SHA-256 guard read from the builder's own
OS file (Modwerk ships no stock bytes); no PLACE setting or Store (Modwerk's remix schema has
neither, and links the units where its own builder puts them); author and category fields.

COLDFIRE. Two ROM units, no detours. sc_ui (ui_switch.s, 624 B; shared with VARISPEED's QUAN):
KEY's widget, a 9-position rotary switch (stock CHORUS TAPS's switch, as Spectrum's LADR, in
22.5-degree steps: stock's five glyphs and four of its own; a KEY above 8 draws the OFF position),
and KWID's, the stock knob plus the link clip to KBAS, which the FX SETUP window does not draw
itself. sc_cf (patch_sidechain.s, 590 B): MON's step handler, label and switch, KEY's step handler
and formatter, KBAS's Hz and KWID's octave formatters.

KEY RANGE. KEY keeps stock's count, 128, and every KEY above 8 is OFF: in key_fmt, the switch,
key_step and the DSP (scdet). Stock's Part validator (0x40002318) clamps nothing in KEY, and
nothing rewrites a stored KEY at load or in a frame (sc_norm is gone, and with it the base's
precheck). A COMPRESSOR saved on stock firmware holds stock's slot 8..11 defaults 0x7f/0/0/0,
i.e. KEY 127: it loads and plays KEY OFF. key_step keeps a turn on 0..8 and steps a KEY above 8
from OFF; on that turn it also gives such a row the side-chain's KGN 64 and KWID OFF where they
still hold stock's 0 (a key picked under KGN -64 and a low-pass half an octave above 20 Hz is
nearly silent). It writes them where the stock FX1 / FX2 page-2 encoder handler writes KEY (the
working Part, the battery-SRAM bank copy, the lane), found from the handler's a1 and only when
its return address is one of the two handlers' (0x4003ac68 / 0x4003aa60); the handler words it
relies on are kept (`keeps`). The base's sc_mute_keep reads KEY from the same voice record and
must key only 1..8 too (`bset` takes the bit number modulo 32). MON: only 3 is ON (page, switch,
step handler and DSP), so a stray 0 or 1 never switches it on; mon_widget hands stock's switch
FMT_ONOFF for its label.
MUTED SC KEY (tools/patch_sidechain.s under SC_MUTEKEY, tools/sc_mutekey.s) is left out of this
copy of patch_sidechain.s (Modwerk refuses `.include`), and the 16-word ptable has no zero word for it.

DSP. MenuEntry(replaces="COMPRESSOR", stock_dsp=True): the effect IS stock COMPRESSOR, its
dispatch entry untouched. This module's code (patch_sc_dsp3.asm; sc_keyfilt.py is
the filters' bit-exact model) runs from four DspHooks:
    sctap      dispatcher, every track every block: publish the track's audio to this
               core's keybus (core-private Y) and to the cross-core window
    scdet      COMPRESSOR proc+0: the detector reads the KEY track's audio through KGN and
               the key filters (a TPT one-pole HP x a TPT SVF HP at KBAS, a TPT SVF LP KWID
               above it; coefficients from a 49-word table and `div`, recomputed only while
               a cutoff glides); a KEY change made while MON is audible waits for MON to fade;
               a KEY above 8 is OFF
    moncommit  dispatcher, per-track commit: MON's crossfade to the stashed key; MON_ON is
               consumed every block. `scmonbody` uses a, b, x0, x1, y1, r1, n1, r3
    scinit     COMPRESSOR init: the key filters start over (another effect in the slot may
               have used their r7 words)
State at COMPRESSOR's r7+$1c..$2d (free while COMPRESSOR runs: an r7 canary, emulator and
hardware, 2026-10-19). The 16 KEY GAIN words are the ptable and the 49 key-filter words the ptable2.

CLAIMS. Core-private Y $7e00-$7fff (keybus, the first internal FX2 slot's tail) and $ff0-$fff
(MON words) on both cores, and the last $202 words of each core's half of the shared window
(A $33dfe.., B $3bdfe..).

MEASURED. The ColdFire unit, linked at the standalone image's own address, is that image's
bytes. The DSP source is the standalone's, with the same per-core values; tools/emu_sc_dsp3.py
(the author's repository) --layout octabam (these addresses) is ALL GOOD: the filters bit-exact against the model, the
crossfade, the KEY hold.
"""

import importlib.util
import os

from remix.stock_guard import stock_dsp_words, stock_guard

from remix.schema import (Category, Claims, DspHook, DspRange, DspSection, Keep, Kind, Linked,
                          MenuEntry, Module, Param, YBase)

# This module's own directory, relative to the build's cwd; its sources sit beside it.
_HERE = os.path.relpath(os.path.dirname(os.path.realpath(__file__)))
_TOOLS = _HERE

# The standalone builder's tables and coefficients (sc_tables.py, plain Python).
_spec = importlib.util.spec_from_file_location("kyoti_sc_tables", os.path.join(_TOOLS, "sc_tables.py"))
_sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_sc)
# The key filters' table and constants (sc_keyfilt.py, the DSP's bit-exact model).
_kspec = importlib.util.spec_from_file_location("kyoti_sc_keyfilt", os.path.join(_TOOLS, "sc_keyfilt.py"))
_kf = importlib.util.module_from_spec(_kspec)
_kspec.loader.exec_module(_kf)

E = 0x400d5a4a                  # stock COMPRESSOR's descriptor
FMT_BIPOLAR = 0x4003c7a0        # stock "-N" / "+N" about 64
FMT_ONOFF = 0x4003c14c          # stock "ON" / "OFF"
SWITCH_FN = 0x40046f10          # stock 2-position switch (FILTER's HOLD)

_SAME = {"@KGNA@": f"${_sc.kgn_smooth_a():x}",
         **_kf.asm_tokens(),
         # The keybus in the first internal FX2 slot's tail (Y:$7e00..$7fff, +$3E00, past every
         # +$3DFD ring), as the standalone builder's KEYBUS puts it; the MON words at Y:$ff0..$fff,
         # which no stock effect writes (emulator, every stock effect on both cores, 30 Oct 2026).
         # Y:$7f0..$9ff, where both sat before, is the voice of a DSP machine.
         "@KEYB@": "$7e00", "@KEYB1@": "$7e20", "@MONB@": "$ff0"}

# At the standalone image's own address (tools/build_sidechain_compressor.py).
LINKED = (
    Linked("sc_cf", os.path.join(_TOOLS, "patch_sidechain.s"),
           reference=(0x400d7000,
                      "9fcf31562b76ac552e73b9a4741635763066efcd9140462498d1c0a4e2e1f363")),
    Linked("sc_ui", os.path.join(_TOOLS, "ui_switch.s"),
           reference=(0x400d7300,
                      "b207104a9f61d82c633d68f4a1db204e2ff858710235929fee8df19eff336329")),
)

MODULE = Module(
    name="sidechain-compressor",
    key="SIDECHAIN_COMPRESSOR",
    kind=Kind.DSP_EFFECT,
    author="Zac-Kyoti",
    author_url="https://github.com/Zac-Kyoti",
    category=Category.TRACK,
    doc="Stock COMPRESSOR with a side-chain KEY from any of T1-T8, "
        "key gain, a base-width key filter (KBAS high-pass in Hz, KWID low-pass in octaves above "
        "it) and a key listen switch on page 2.",
    menu=MenuEntry(fx2_id=0x18, donor_desc=E, abbr=b"COMP", fullname=b"COMPRESSOR",
                   replaces="COMPRESSOR", stock_dsp=True),
    # Slots 0-6 are stock COMPRESSOR's, unchanged: on a stock_dsp clone a Param() keeps the
    # donor's enable nibble and every other field (octabam #571). Page 2 since the major
    # version: RMS MON KEY KGN KBAS KWID. MON sits in stock's hidden slot 7: 2 = OFF, 3 = ON; an
    # older compressor's 0/1 reads and plays OFF.
    params=tuple(Param(active=None, doc=d) for d in (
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
        # count 128, stock's: every KEY above 8 is OFF (KEY RANGE), so nothing clamps a stock 127
        Param(b"KEY", 0, count=128, active=True,
              formatter_word=("sc_cf", "key_fmt"), widget_word=("sc_ui", "sw9_widget"),
              word_12a=("sc_cf", "key_step"),   # a turn stays on 0..8; a pressed one steps like a plain one
              labels=("OFF", "T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8") + ("OFF",) * 119,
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
    linked=LINKED,
    # key_step relies on the two stock page-2 encoder handlers: a1 = this slot's byte in the
    # working Part when they call the step handler (FX1 `adda.l #0x8f07e,a1`, FX2 #0x8f084), the
    # call's return address (`jsr (a0)` at 0x4003ac66 / 0x4003aa5e), the SRAM bank copy and the
    # lane they write after it (tools/build_sidechain_compressor.py asserts the same words).
    keeps=(
        Keep(0x4003ac40, stock_guard(0x4003ac40, 6, "06434d8897f691a413bb4d90533ed38dc38da5541b95f8531f67d77e9079d826"), "FX1 page-2 handler: a1 = KEY's byte in the working Part"),
        Keep(0x4003ac66, stock_guard(0x4003ac66, 2, "6394179f6a118c5882b3d75c31a9fe011a2e8fd637e95802e25d3d782704e068"), "FX1 page-2 handler: the step handler's call (returns to 0x4003ac68)"),
        Keep(0x4003acb4, stock_guard(0x4003acb4, 6, "149a601e1cf22dab8480ce946e26da37e855c8a2d19df55add2f8a17ad706bd7"), "FX1 page-2 handler: the SRAM bank copy"),
        Keep(0x4003ad02, stock_guard(0x4003ad02, 6, "f2ab3e6e06fc9b4c71b461a0d2b7533603205b4551401080e2ad2365cc9e1996"), "FX1 page-2 handler: the lane"),
        Keep(0x4003aa38, stock_guard(0x4003aa38, 6, "4ed4d1bb7a1ab6eb3ba4f89f80fa5da3ee3a4a17dc63e2484d7f706c016b6e38"), "FX2 page-2 handler: a1 = KEY's byte in the working Part"),
        Keep(0x4003aa5e, stock_guard(0x4003aa5e, 2, "6394179f6a118c5882b3d75c31a9fe011a2e8fd637e95802e25d3d782704e068"), "FX2 page-2 handler: the step handler's call (returns to 0x4003aa60)"),
        Keep(0x4003aaac, stock_guard(0x4003aaac, 6, "23054d7d80e94893d6019df5b150ae7c12be1bd0a9ea414ebfea072570bec218"), "FX2 page-2 handler: the SRAM bank copy"),
        Keep(0x4003aafa, stock_guard(0x4003aafa, 6, "701231c00a47b764fa8b9079e46f9e7caba78f8708d2fced83c2d1e5cfc20145"), "FX2 page-2 handler: the lane"),
    ),
    dsp=DspSection(
        asm=os.path.join(_TOOLS, "patch_sc_dsp3.asm"),
        priority=30,
        ybase=YBase.NEVER,            # COMPRESSOR is on FX1; the bases come from subst
        ptable=tuple(_sc.gain_table()),
        ptable2=tuple(_kf.GT),
        hooks=(
            DspHook({"A": 0x004a7, "B": 0x0029c}, stock_dsp_words("A", 0x004a7, 2, "92441a8fc9f1dd20359d87c8342e3d5653d8c853a274358df0cfc0451c57115b"), "sctap",
                    "dispatcher: publish every track's audio"),
            DspHook({"A": 0x01ab1, "B": 0x01871}, stock_dsp_words("A", 0x01ab1, 2, "114aacb95ee45437fff14f2dcd91b67e26d8bc42ef3ba2e9f6ae0cb8be1574fa"), "scdet",
                    "COMPRESSOR proc+0: the detector reads the KEY track"),
            DspHook({"A": 0x0050e, "B": 0x00303}, stock_dsp_words("A", 0x0050e, 2, "9dad4262559be3a41c85136d50f7d017f161cff9a609d17d21da895cd2137118"), "moncommit",
                    "dispatcher, per-track commit: MON"),
            DspHook({"A": 0x01aa4, "B": 0x01864}, stock_dsp_words("A", 0x01aa4, 2, "9eb96aa9abbf3d522e54911d6fa634dbcfc8820ad32d593e405bacc87193f305"), "scinit",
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
        DspRange("y", 0xff0, 0x10, "MON words ($ff0..$fff)"),
        DspRange("y", 0x7e00, 0x200, "the keybus ($7e00..$7fff, the first internal FX2 slot's tail)"),
        DspRange("y", 0x3dfe, 0x202, "the cross-core key window: GSEED, GCNT, "
                                     "4 tracks x 4 generations x 32 words",
                 half_relative=True),
    )),
)
