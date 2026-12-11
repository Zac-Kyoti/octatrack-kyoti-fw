# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
SIDECHAIN_COMPRESSOR's idle gate (2026-12-08, BP backlog item 31): tools/patch_sc_dsp3.asm rewritten so
the key tap (`sctap`) and the MON commit (`moncommit`) stop copying while no COMPRESSOR anywhere is
keyed. Their per-track work is SIDECHAIN's whole always-on DSP cost, about 45 modelled cycles a sample
on each core, paid in KYOTI and the standalone even in a project with no COMPRESSOR.

A rewrite, like tools/sc_shared.py: tools/patch_sc_dsp3.asm is not edited, so octabam's and Modwerk's
copies (and their pins of its text) are untouched. The per-core standalone/KYOTI layout always uses it
(build_sidechain_compressor.py, FINAL 2026-12-10); the words it needs are free there only.

The design (Jannik's lost-update objection on Modwerk, docs/OCTATRACK_PACKAGE_DSP_HOOKS.md, does not
apply: every word has one writing core):

  WANT_X   this core's want: every keyed COMPRESSOR on core X (scdet's keyed path, not the split
           block's second call) sets it to TTL each block; core X's tap counts it down once a block
           (core-local track 0). Only core X writes it; the other core only reads it.
  ACT_X    core X's tap state, written only by core X's local track 0: positive (ON) = publishing;
           -k = idle, clearing its bus, k chunks to go; 0 = idle with its bus cleared.
  every track's tap copies only while its core's ACT is positive; moncommit returns at once otherwise.

Wanted (either core's WANT positive): ACT = ON. Not wanted: ACT goes -7 .. 0 over 8 blocks, each
block writing zeros over one $40-word chunk of this core's half of the window (~4 cycles a sample
while it lasts). So an idle bus holds silence.

Window only: this form's tap writes each track's block once, into the window, not also into the
same-core keybus; a same-core reader reads the window slot its key track last wrote. The dispatcher
runs a core's tracks in ascending order, one pass a block (x:$420 = the core's first track, then +1:
A P:$383 / P:$51b, B P:$310), so that is this block's generation when the key track is this track or
runs before it, and the last block's when it runs after it: the words the keybus held. Saves about
7 cycles a sample a core while anything is keyed (ot_emu, OT DEMO RIG as saved: 2,190 -> 2,183 / 1,496
-> 1,489). The keybus keeps only gen 1, each COMPRESSOR's own MON stash.

A keyed COMPRESSOR reads the bus at once, with no warm-up. What it finds:
  - after a DSP boot: the tap's first block (sctap's GSEED seed) starts wanted, as the ungated tap
    publishes from its first block, and the bus is zero (the payload inits): identical to ungated.
  - after a stop and a project load: in ot_emu stock runs no track between a load and the first play,
    so the ungated bus then holds the tracks' last pre-FX input before the load, silence once the
    transport has stopped; the gated bus holds silence too (cleared when it went idle).
  - MON and the key engage one block later when the wake is that block's (the tap ran before the
    reader set WANT), as part of the "KEY turned on" case below.
  - when KEY is turned on (or a keyed COMPRESSOR is picked, or a Part change brings one) after ~12 ms
    with nothing keyed: the key blocks the taps have not yet rewritten are silent -- none for a
    same-core key dispatched before the reader, one for one after it, about two for a key on the
    other core (its reader is two generations behind). The ungated bus has the live key there.
While any keyed COMPRESSOR runs, WANT never reaches 0, ACT stays ON and the code paths are the
ungated ones, so a keyed compressor's sound is unchanged.

TTL is 32 blocks: longer than MON's 16-block fade-out, so a MON fade that starts when the last keyed
COMPRESSOR goes (KEY OFF, or the effect changed) finishes before moncommit stops.

Garbage (the payload inits zero these words; guards only): a WANT of 0 or below reads as not wanted;
one above TTL counts down from there, publishing meanwhile (the ungated behaviour); an ACT below -12
is clamped to -12 before it indexes a chunk; any positive ACT is publishing.

Words: WANT = SBASE - 3, ACT = SBASE - 4 (slot +$3dfd / +$3dfc of T3's / T7's FX2 slot), below
GSEED (+$3dfe) and above every stock effect's reach (DARK REVERB's highest write +$3da2, Session 115).
They are NOT free beside octabam/Modwerk effects that end their rings at +$3DFD (E-Verb, Mini Verb):
that is why this form is the standalone/KYOTI one only.

Registers: sctap's own budget (a, b, r1, n1; r6 reloaded by its displaced instruction), scdet's proven
set (x0), moncommit's (b). No extra rts in sctap: the builders find scdet right after it.

Size: the gated form is assembled with one-word branches (dsp_xasm STOCK_SHORT, as BLACKPYRAMIDS_303's
voice is): 696 words (the ungated final 677). V1.8BC fits it only beside the word-trimmed voice
(2026-12-08: 925 / 921 words), with 1 word spare on payload A.
"""

TTL = 0x20
ON = 0x10000            # ACT while publishing (`move #1,b`, q2)
CHUNKS = 8              # this core's window half, $40 words a chunk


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
_SEED_BRA_NEW = """; -- IDLE GATE: the tap's first block after a DSP boot starts wanted, as the ungated tap publishes
;    from its first block --
        move    #>@TTL@,x0
        move    x0,y:>@WANT@
        bra     zz90
zz29:
"""

_ADV_END = "        move    a,y:(r1)\nzz30:\n"
_ADV_END_NEW = """        move    a,y:(r1)
; -- IDLE GATE (tools/sc_idle_gate.py), core-local track 0, once a block: count this core's want
;    down; ACT 1 = publishing, 0 = idle with the bus cleared, -k = idle, k chunks left to clear --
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
; nobody keys a COMPRESSOR: idle. Clear this core's window half, one $40-word chunk a block, so a
; waking reader finds silence, as after a stop
        move    y:>@ACT@,b
        tst     b
        beq     zz91                    ; idle and cleared
        bgt     zz95                    ; was publishing: start clearing
        cmp     #>@NEGCH@,b
        bge     zz96                    ; -k, k <= the chunk count: carry on
zz95:
        move    #>@NEGCH@,b            ; -(chunk count); also clamps garbage
zz96:
        add     #>1,b                   ; b = -c, c = the chunk cleared now (counts down to 0)
        move    b,y:>@ACT@
        neg     b                       ; b = c
        asl     #6,b,b                  ; chunk c of this core's window half
        move    b1,n1
        move    #>@SBASE@,r1
        lua     (r1)+n1,r1
        clr     b
        do      #<$40,>zz93
        move    b,y:(r1)+
zz93:
        bra     zz91
zz94:
        move    #1,b                    ; (q2) stores $10000: any positive ACT is "publishing"
        move    b,y:>@ACT@
; -- every track: publish only while this core's tap is publishing --
zz91:
        move    y:>@ACT@,b
        tst     b
        ble     zz99                    ; idle or clearing: no copy, just the displaced instruction
zz30:
"""

_TAP_EXIT = "zz01:\n        move    x:>$208,r6"
_TAP_EXIT_NEW = "zz01:\nzz99:\n        move    x:>$208,r6"

_DET = """        move    a1,r4
        move    n6,b
        tst     b
        bne     zz16
"""
_DET_NEW = _DET + """; -- IDLE GATE (tools/sc_idle_gate.py), reader side: keep this core's tap wanted --
        move    #>@TTL@,x0
        move    x0,y:>@WANT@
"""

_MON = "scmonbody:\n"
_MON_NEW = """scmonbody:
; -- IDLE GATE (tools/sc_idle_gate.py): nothing keyed on either core for TTL blocks, so no MON is
;    armed or fading on this core: leave the track's audio as it is --
        move    y:>@ACT@,b
        tst     b
        ble     mc31
"""
_MON_RTS = """        move    a,y:(r3)              ; MON_FADE = 0 (also clears any garbage)
        rts                            ; dry: the track's own audio, untouched
"""
_MON_RTS_NEW = """        move    a,y:(r3)              ; MON_FADE = 0 (also clears any garbage)
mc31:
        rts                            ; dry: the track's own audio, untouched
"""

# Window only (2026-12-08): the tap no longer writes the same-core keybus; a same-core reader reads its
# key from the window, the generation its key track last wrote (the dispatcher runs a core's tracks in
# ascending order once a block, x:$420 from the core's first track: A P:$383 / $51b, B P:$310): this
# block's when the key track is this track or one before it, the last block's after it. The same words
# the keybus held; the copy loop is one instruction a word instead of two.
_TAPCOPY = """; -- this track's keybus slot (gen 0) -> r1 --
        move    x:>$420,a               ; a1 = track index 0..7
        asl     #6,a,a                  ; a1 = index * $40
        move    a1,n1
        move    #>@KEYB@,r1
        lua     (r1)+n1,r1              ; r1 -> keybus slot (gen 0)
"""
_TAPCOPY_NEW = """; -- (sc_idle_gate: no keybus copy; same-core readers read the window) --
"""
_TAPLOOP = """        do      #<$20,>zz01
        move    a,y:(r1)+               ; keybus
        move    x:(r0)+,a   a,y:(r6)+   ; window; a = next word
"""
_TAPLOOP_NEW = """        do      #<$20,>zz01
        move    x:(r0)+,a   a,y:(r6)+   ; window; a = next word
"""
_SAME = """        move    r4,a
        asl     #6,a,a
        move    a1,n1
        move    #>@KEYB@,r1
        lua     (r1)+n1,r1            ; r1 -> keybus[abs] gen 0
        bra     zz25
"""
_SAME_NEW = """; (sc_idle_gate) the window slot the key track last wrote: this block's generation if it runs
; before this track or is this track, else the last block's
        move    x:>$420,x0              ; my track
        move    r4,a                    ; the key track
        cmp     x0,a                    ; key - me (accumulator-pair cmp: dsp_xasm refuses it)
        move    y:>@GCNT@,b             ; (moves leave the flags)
        ble     zzs1
        add     #>3,b                   ; key after me: GCNT - 1 (mod 4)
zzs1:
        and     #>3,b                   ; gen 0..3
        move    b1,x0
        move    r4,a
        sub     #>@COREBASE@,a          ; the key's local index 0..3
        asl     #2,a,a
        add     x0,a                    ; local*4 + gen
        asl     #5,a,a
        move    a1,n1
        move    #>@SBASE@,r1
        lua     (r1)+n1,r1              ; r1 -> the key's window slot
        bra     zz25
"""


def gated_form(src, sbase, fsbase, keyb_local):
    """patch_sc_dsp3.asm's text (layout tokens may still be unsubstituted) -> the idle-gated text.
    sbase/fsbase: this payload's own and foreign window bases; keyb_local: its first track's keybus slot."""
    out = _once(src, _TAP_GATE, _TAP_GATE_NEW, "sctap's core-local gate")
    out = _once(out, _SEED_BRA, _SEED_BRA_NEW, "sctap's seed exit")
    out = _once(out, _ADV_END, _ADV_END_NEW, "sctap's counter advance end")
    out = _once(out, _TAP_EXIT, _TAP_EXIT_NEW, "sctap's displaced exit")
    out = _once(out, _DET, _DET_NEW, "scdet's keyed path")
    out = _once(out, _TAPCOPY, _TAPCOPY_NEW, "sctap's keybus pointer")
    out = _once(out, _TAPLOOP, _TAPLOOP_NEW, "sctap's copy loop")
    out = _once(out, _SAME, _SAME_NEW, "scdet's same-core source")
    out = _once(out, _MON, _MON_NEW, "moncommit's body")
    out = _once(out, _MON_RTS, _MON_RTS_NEW, "moncommit's dry return")
    tok = dict(words(sbase, fsbase), **{"@TTL@": TTL, "@NEGCH@": (-CHUNKS) & 0xFFFFFF})
    for k, v in tok.items():
        out = out.replace(k, _hex(v))
    return out
