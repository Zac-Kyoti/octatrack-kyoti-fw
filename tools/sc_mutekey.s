| SPDX-License-Identifier: MIT
| SPDX-FileCopyrightText: 2026 Zac Kyoti
| =====================================================================
|  MUTED SC KEY's frame hook (SIDECHAIN_COMPRESSOR; what it does: tools/patch_sidechain.s,
|  "MUTED SC KEY"). One source, two forms:
|   - KYOTI: tools/patch_sidechain.s `.include`s it under SC_MUTEKEY, beside its PERSONALIZE
|     row; the setting is the long at SCKEY_MODE = sc_mutekey_word (--defsym 0x800000d4).
|   - octabam (octabam-modules/sidechain-compressor/manifest.py): assembled on its own with
|     --defsym SC_MUTEKEY_UNIT=1 as a DRAM unit; its remix.inc gives COMP_ID and the macro
|     `mk_word reg` (remix.brain.read_macro: one load from BRAIN's value table when the setting
|     is live, else the remix's constant, BRAIN.md section 5). Sam, PR #8, 2026-12-10: octabam
|     owns the word.
|  Only exactly 1 stops the key (KYOTI: INACTIVE; octabam: MUTE STOPS on).
|  A COMPRESSOR with MON ON (only 3) is left alone (the author, 2026-12-28): MON plays the key in
|  place of the track, so no ducking is heard while it is on, and MON keeps the muted key audible.
|  Back to MON OFF, the next frame zeroes KGN again.
| =====================================================================
    .ifdef SC_MUTEKEY_UNIT
    .include "remix.inc"
    .text
    .endif
    .equ MUTE_STATE, 0x80000008
    .equ VPING,      0x800000e0
    .equ VRECORDS,   0x80000110
    .equ VWRITER,    0x40004bd4
    .equ MK_BACK,    0x4000d0ea

    .balign 2
    .global sc_mutekey
sc_mutekey:
    jsr     VWRITER                     | displaced stock call: this frame's FX ids
    lea     (-20,%sp),%sp
    movem.l %d0-%d3/%a0,(%sp)
    .ifdef SC_MUTEKEY_UNIT
    mk_word %d0                         | BRAIN's long, or the remix's constant (remix.inc)
    moveq   #1,%d2
    cmp.l   %d2,%d0
    .else
    moveq   #1,%d0
    cmp.l   SCKEY_MODE,%d0
    .endif
    bne.w   mk_out                      | ACTIVE: stock
    move.l  MUTE_STATE,%d1
    move.l  %d1,%d2
    andi.l  #0xff,%d2                   | d2 = solo bits
    lsr.l   #8,%d1                      | d1 = mute bits (low byte)
    tst.l   %d2
    beq.s   mk_nosolo
    moveq   #-1,%d1                     | a solo: every track not soloed is cut
mk_nosolo:
    not.l   %d2
    and.l   %d2,%d1
    andi.l  #0xff,%d1                   | d1 = the silenced tracks
    beq.s   mk_out
    move.l  VPING,%d0
    moveq   #9,%d2
    lsl.l   %d2,%d0
    movea.l %d0,%a0
    adda.l  #VRECORDS,%a0               | track 0's voice record, this ping
    moveq   #8,%d3
mk_loop:
    move.b  (55,%a0),%d0                | FX1 id
    cmpi.b  #COMP_ID,%d0
    bne.s   mk_fx2
    mvz.b   (38,%a0),%d0                | its KEY: 0 OFF, 1..8 T1..T8
    subq.l  #1,%d0
    moveq   #7,%d2
    cmp.l   %d2,%d0
    bhi.s   mk_fx2                      | OFF (now -1) or out of range
    btst    %d0,%d1
    beq.s   mk_fx2
    move.b  (37,%a0),%d0                | its MON
    cmpi.b  #3,%d0
    beq.s   mk_fx2                      | MON ON (only 3): the key stays audible in MON
    move.b  #0x80,(39,%a0)              | KGN byte: the zero word
mk_fx2:
    move.b  (57,%a0),%d0                | FX2 id
    cmpi.b  #COMP_ID,%d0
    bne.s   mk_next
    mvz.b   (50,%a0),%d0
    subq.l  #1,%d0
    moveq   #7,%d2
    cmp.l   %d2,%d0
    bhi.s   mk_next
    btst    %d0,%d1
    beq.s   mk_next
    move.b  (49,%a0),%d0
    cmpi.b  #3,%d0
    beq.s   mk_next
    move.b  #0x80,(51,%a0)
mk_next:
    lea     (64,%a0),%a0
    subq.l  #1,%d3
    bne.s   mk_loop
mk_out:
    movem.l (%sp),%d0-%d3/%a0
    lea     (20,%sp),%sp
    jmp     MK_BACK
