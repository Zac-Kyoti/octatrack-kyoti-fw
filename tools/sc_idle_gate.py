# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
SIDECHAIN_COMPRESSOR's idle gate (2026-12-08, BP backlog item 31): tools/patch_sc_dsp3.asm rewritten so
the key tap (`sctap`) and the MON commit (`moncommit`) stop copying while no COMPRESSOR anywhere is
keyed. Their per-track work is SIDECHAIN's whole always-on DSP cost, about 45 modelled cycles a sample
on each core, paid in KYOTI and the standalone even in a project with no COMPRESSOR.

Opt-in, like tools/sc_shared.py: tools/patch_sc_dsp3.asm is not edited, so octabam's and Modwerk's
copies (and their pins of its text) are untouched. Only the per-core standalone/KYOTI layout uses it
(build_sidechain_compressor.py IDLE_GATE); the words it needs are free there only.

The design (Jannik's lost-update objection on Modwerk, docs/OCTATRACK_PACKAGE_DSP_HOOKS.md, does not
apply: every word has one writing core):

  WANT_X   this core's want: every keyed COMPRESSOR on core X (scdet's keyed path, not the split
           block's second call) sets it to TTL each block; core X's tap counts it down once a block
           (core-local track 0). Only core X writes it; the other core only reads it.
  ACT_X    core X's tap state, written only by core X's local track 0: 0 = idle (neither WANT is
           live), else the blocks it has published, 1..5 (5 = warm, held there).
  every track's tap publishes only while its core's ACT is not 0; moncommit returns at once then.
  The tap's first block after a DSP boot (sctap's GSEED seed) sets WANT = TTL and ACT = 5: it starts
  wanted and warm, as the ungated tap publishes from its first block.

A keyed COMPRESSOR takes the key from the bus only while its own core's ACT is 5. Both taps read both
WANT words, so they wake together, at most a block apart: own ACT 5 puts the other core's at 4 or
more. The same-core bus is gen 0 and the foreign read two generations behind, so four blocks of
publishing cover every slot it can read. Until then it self-detects that block, exactly as KEY OFF
(scdet's zz20: MON off, the stock detector on the track's own input), so a waking bus never hands it
stale audio. A wake takes 5 blocks (~1.8 ms): the same as turning KEY 1.8 ms later.
While any keyed COMPRESSOR runs, WANT never reaches 0, ACT stays 5 and the code paths are the
ungated ones, so a keyed compressor's sound is unchanged.

Measured in ot_emu (2026-12-08): stock's per-track loop does not run before the first play after a
project load, and a COMPRESSOR's proc starts ~3 blocks into it. Without the boot seed above, a keyed
COMPRESSOR's first hit self-detected and its release carried the difference for ~0.5 s.

TTL is 32 blocks: longer than MON's 16-block fade-out, so a MON fade that starts when the last keyed
COMPRESSOR goes (KEY OFF, or the effect changed) finishes before moncommit stops.

Garbage: a WANT of 0 or below reads as not wanted; one above TTL counts down from there, publishing
meanwhile (the ungated behaviour); a negative ACT is made positive (abs) before it counts, so a warm-up
always ends; a positive ACT above 4 reads as warm (the ungated behaviour). The payload inits zero both halves of the window
region (NOTES "Session 115"), so these are guards, not the normal path.

Words: WANT = SBASE - 3, ACT = SBASE - 4 (slot +$3dfd / +$3dfc of T3's / T7's FX2 slot), below
GSEED (+$3dfe) and above every stock effect's reach (DARK REVERB's highest write +$3da2, Session 115).
They are NOT free beside octabam/Modwerk effects that end their rings at +$3DFD (E-Verb, Mini Verb):
that is why this form is the standalone/KYOTI one only.

Registers: sctap's own budget (a, b, r1; r6 reloaded by its displaced instruction), scdet's proven set
(b, x0), moncommit's (b). No extra rts in sctap: the builders find scdet right after it.

Size: the gate is ~47 words; the gated form is assembled with one-word branches (dsp_xasm STOCK_SHORT,
as BLACKPYRAMIDS_303's voice is), which reclaims ~46, so it fits V1.8BC's DSP plan beside the voice.
"""

TTL = 0x20
WARM = 5


def _once(src, old, new, what):
    if src.count(old) != 1:
        raise ValueError(f"sc_idle_gate: {what}: expected exactly one match in patch_sc_dsp3.asm, "
                         f"found {src.count(old)} (the source moved; update tools/sc_idle_gate.py)")
    return src.replace(old, new)


def _hex(v):
    return f"${v:x}"


def words(sbase, fsbase):
    """{token: address} for one payload, from its window bases (SBASE own, FSBASE foreign)."""
    return {"@WANT@": sbase - 3, "@ACT@": sbase - 4, "@FWANT@": fsbase - 3, "@FACT@": fsbase - 4}


_TAP_GATE = "        bne     zz30                    ; not this core's local index 0 -> skip\n"
_TAP_GATE_NEW = "        bne     zz91                    ; not this core's local index 0 -> idle gate only\n"

_SEED_BRA = "        bra     zz30\nzz29:\n"
_SEED_BRA_NEW = """; -- IDLE GATE: the tap's first block after a DSP boot starts wanted and warm, as the ungated tap
;    publishes from its first block: a keyed COMPRESSOR's first blocks read what it would have --
        move    #>@TTL@,x0
        move    x0,y:>@WANT@
        move    #>@WARM@,x0
        move    x0,y:>@ACT@
        bra     zz90
zz29:
"""

_ADV_END = "        move    a,y:(r1)\nzz30:\n"
_ADV_END_NEW = """        move    a,y:(r1)
; -- IDLE GATE (tools/sc_idle_gate.py), core-local track 0, once a block: count this core's want
;    down and set ACT (0 = idle, 1..4 = blocks published, 4 = warm) --
zz90:
        move    y:>@WANT@,b            ; this core's want
        tst     b
        ble     zz92                    ; 0 (or negative garbage): not wanted here
        sub     #>1,b
        move    b,y:>@WANT@            ; counts down; a keyed COMPRESSOR here sets it to TTL again
        bra     zz94                    ; wanted here -> publish
zz92:
        move    y:>@FWANT@,b           ; the other core's want (read only: that core writes it)
        tst     b
        bgt     zz94                    ; wanted there -> publish
        clr     b                       ; nobody keys a COMPRESSOR: idle
        bra     zz96
zz94:
        move    y:>@ACT@,b
        abs     b                       ; negative garbage must not stall the warm-up
        cmp     #>@WARM@,b
        bge     zz96                    ; warm (or positive garbage): kept
        add     #>1,b
zz96:
        move    b,y:>@ACT@
; -- every track: publish only while this core's tap is not idle --
zz91:
        move    y:>@ACT@,b
        tst     b
        beq     zz99                    ; idle: no copy, just the displaced instruction
zz30:
"""

_TAP_EXIT = "zz01:\n        move    x:>$208,r6"
_TAP_EXIT_NEW = "zz01:\nzz99:\n        move    x:>$208,r6"

_DET = """        move    a1,r4
        move    n6,b
        tst     b
        bne     zz16
"""
_DET_NEW = _DET + """; -- IDLE GATE (tools/sc_idle_gate.py), reader side: keep this core's tap wanted, and take the key
;    from the bus only once this core's tap is warm (the other core's is then at least 4 blocks in,
;    the cores being at most a block apart); until then self-detect, as KEY OFF --
        move    #>@TTL@,x0
        move    x0,y:>@WANT@
        move    y:>@ACT@,b
        cmp     #>@WARM@,b
        blt     zz20
"""

_MON = "scmonbody:\n"
_MON_NEW = """scmonbody:
; -- IDLE GATE (tools/sc_idle_gate.py): nothing keyed on either core for TTL blocks, so no MON is
;    armed or fading on this core: leave the track's audio as it is --
        move    y:>@ACT@,b
        tst     b
        beq     mc31
"""
_MON_RTS = """        move    a,y:(r3)              ; MON_FADE = 0 (also clears any garbage)
        rts                            ; dry: the track's own audio, untouched
"""
_MON_RTS_NEW = """        move    a,y:(r3)              ; MON_FADE = 0 (also clears any garbage)
mc31:
        rts                            ; dry: the track's own audio, untouched
"""


def gated_form(src, sbase, fsbase):
    """patch_sc_dsp3.asm's text (layout tokens may still be unsubstituted) -> the idle-gated text.
    sbase/fsbase: this payload's own and foreign window bases (ints)."""
    out = _once(src, _TAP_GATE, _TAP_GATE_NEW, "sctap's core-local gate")
    out = _once(out, _SEED_BRA, _SEED_BRA_NEW, "sctap's seed exit")
    out = _once(out, _ADV_END, _ADV_END_NEW, "sctap's counter advance end")
    out = _once(out, _TAP_EXIT, _TAP_EXIT_NEW, "sctap's displaced exit")
    out = _once(out, _DET, _DET_NEW, "scdet's keyed path")
    out = _once(out, _MON, _MON_NEW, "moncommit's body")
    out = _once(out, _MON_RTS, _MON_RTS_NEW, "moncommit's dry return")
    tok = dict(words(sbase, fsbase), **{"@TTL@": TTL, "@WARM@": WARM})
    for k, v in tok.items():
        out = out.replace(k, _hex(v))
    return out
