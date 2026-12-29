| SPDX-License-Identifier: MIT
| SPDX-FileCopyrightText: 2026 Zac Kyoti
    .text
| =====================================================================
|  SIDE-CHAIN COMPRESSOR  --  step 1 of 4: menu only (the DSP still
|  ignores every new parameter; this proves the ColdFire control-surface
|  side + the dynamic KEY formatter on real hardware).
|
|  Adds  KEY  to the COMPRESSOR effect page 2 (parameter-descriptor slot
|  7, right after RMS).  Value semantics (Session 77, cross-core SIDECHAIN --
|  widened from the original 0..4 "same-core siblings only" range once the
|  DSP side could reach any track, see NOTES.md "Session 77"):
|      0        = OFF  (stock behaviour: the compressor keys off its own
|                       track, unchanged)
|      1 .. 8   = track T1..T8, ANY of the eight tracks, flat -- same value
|                 on both payloads, no longer relative to the edited track's
|                 own DSP core.
|      9 .. 255 = OFF (KEY RANGE, 2026-12-28: the count is stock's 128 again, see below)
|
|  Everything except this formatter is a data poke done by
|  build_sidechain.py (name / value-count 2->5 / default 1->0 / the
|  A-array formatter pointer / zero the stale B-array widget pointer).
| =====================================================================

    .equ SPRINTF,   0x40013a08      | int sprintf(char *buf, const char *fmt, ...)
    .equ S_OFF,     0x400b4e78      | stock "OFF" string literal

| ---- KEY formatter  --  A-array callback: void fmt(char *buf, int value) ----
|  No link frame (matches the stock per-slot formatters, e.g. FUN_4003c14c
|  ON/OFF and FUN_4003c718 "%d").  Stack on entry:
|      0(%sp) = return addr   4(%sp) = buf   8(%sp) = value
|  Convention: %d0/%d1/%a0/%a1 are scratch; %d2+ must be preserved
|  (FUN_4003c7a0 saves %d2), so this routine touches only %d0/%d1/%a1.
| key_step: KEY's step handler (descriptor P+0x12a + 4*8). Stock's generic handler
|  (0x4003240c) multiplies a turn by 7 while the encoder is held down; this one asks the
|  unscaled tally (0x4003249c, as stock's SRC SETUP editor does) for the steps and adds them
|  to the value, so a pressed turn moves KEY one position per detent, like a plain one.
|  handler(enc, delta, value) -> new value. d0/d1/a0/a1 only.
|
|  KEY RANGE (2026-12-28): KEY's count is stock's 128, so the caller clamps to 0..127 and this
|  handler keeps a turn on 0..8. A KEY above 8 reads OFF everywhere (key_fmt, the switch, the
|  DSP); a turn steps from OFF. Such a KEY is what a COMPRESSOR saved on stock firmware holds:
|  stock's slot 8..11 defaults 127 / 0 / 0 / 0, i.e. KEY 127, KGN 0 (-64), KBAS 0, KWID 0 (0.5
|  octave), and a key picked under KGN -64 and a low-pass half an octave above 20 Hz is nearly
|  silent. So on that first turn KGN 0 becomes 64 (unity) and KWID 0 becomes 127 (OFF), the
|  side-chain's defaults; a KGN or KWID already turned is kept. The row is found from the encoder
|  handler, which calls this with a1 = this slot's byte in the working Part (FX1 0x4003ac40 /
|  FX2 0x4003aa38) and writes it there, to the battery-SRAM bank (that byte - bank +
|  0x1001614e) and to the lane (FX1 0x80000842 / FX2 0x80000848 + track * 72 + slot - 6), then
|  marks the Part changed. The same three copies are written here, only when the return address
|  is one of the two handlers' (0x4003ac68 / 0x4003aa60; build_sidechain_compressor.py asserts
|  them). Nothing rewrites a KEY when a Part loads any more (sc_key127 is gone).
    .equ STEP_TALLY, 0x4003249c
    .equ DBPTR,      0x46c82456         | -> the bank blob (the working Parts)
    .equ SRAM_BANK,  0x1001614e         | the battery-SRAM bank copy (0x40025770)
    .equ CUR_TRACK,  0x80000000
    .equ RET_FX1,    0x4003ac68         | the FX1 / FX2 page-2 encoder handlers, after the call
    .equ RET_FX2,    0x4003aa60
    .equ LANE_FX1,   0x80000842         | + track * 72 + slot - 6: the lane byte
    .equ LANE_FX2,   0x80000848

    .balign 2
    .global key_step
key_step:
    move.l  %a1,-(%sp)                  | the handler's a1: KEY's byte in the working Part
    move.l  12(%sp),-(%sp)              | delta
    move.l  12(%sp),-(%sp)              | enc
    jsr     STEP_TALLY
    addq.l  #8,%sp
    movea.l (%sp)+,%a1
    moveq   #8,%d1
    cmp.l   12(%sp),%d1
    bcc.s   ks_add                      | 0..8: as before (unsigned: a negative is above 8)
    move.l  (%sp),%d1                   | above 8: OFF, so the turn counts from 0 ...
    lea     LANE_FX1,%a0
    cmpi.l  #RET_FX1,%d1
    beq.s   ks_row
    lea     LANE_FX2,%a0
    cmpi.l  #RET_FX2,%d1
    bne.s   ks_clamp                    | ... and from an unknown caller, nothing more
ks_row:
    mvz.b   CUR_TRACK,%d1
    mulu.w  #72,%d1
    adda.l  %d1,%a0                     | a0 = the lane's slot 6 (RMS)
    move.l  %d0,-(%sp)                  | the steps
    moveq   #1,%d0                      | KGN: slot 9 = KEY + 1
    moveq   #64,%d1
    bsr.s   ks_fix
    moveq   #3,%d0                      | KWID: slot 11 = KEY + 3
    moveq   #127,%d1
    bsr.s   ks_fix
    move.l  (%sp)+,%d0
    bra.s   ks_clamp
ks_add:
    add.l   12(%sp),%d0                 | + the current value
ks_clamp:
    tst.l   %d0
    bpl.s   ks_lo
    moveq   #0,%d0
ks_lo:
    moveq   #8,%d1
    cmp.l   %d1,%d0
    ble.s   ks_hi
    move.l  %d1,%d0
ks_hi:
    rts
| ks_fix: slot KEY + d0 still 0 (stock's) -> d1, in the working Part (a1 + d0), the SRAM bank
| (a1 + d0 - bank + SRAM_BANK) and the lane (a0 + 2 + d0). a0/a1 kept; d0/d1 spent.
ks_fix:
    tst.b   (0,%a1,%d0.l)
    bne.s   ks_kept
    move.b  %d1,(0,%a1,%d0.l)           | the working Part
    move.b  %d1,(2,%a0,%d0.l)           | the lane (KEY is the lane's slot 6 + 2)
    move.l  %a0,-(%sp)
    movea.l %a1,%a0
    adda.l  %d0,%a0
    suba.l  DBPTR,%a0
    adda.l  #SRAM_BANK,%a0
    move.b  %d1,(%a0)                   | the battery-SRAM bank
    movea.l (%sp)+,%a0
ks_kept:
    rts

    .equ FMT_ONOFF, 0x4003c14c          | stock "OFF" / "ON"
    .equ SWITCH_FN, 0x40046f10          | stock 2-position switch, (.., value at 16(%sp), ..)

    .balign 2
    .global mon_step
mon_step:                               | as key_step, then kept on 2..3
    move.l  8(%sp),-(%sp)
    move.l  8(%sp),-(%sp)
    jsr     STEP_TALLY
    addq.l  #8,%sp
    moveq   #3,%d1
    cmp.l   12(%sp),%d1
    beq.s   ms_add                      | ON (3) steps from 3
    moveq   #2,%d1                      | anything else is shown OFF: it steps from 2
ms_add:
    add.l   %d1,%d0
    moveq   #2,%d1
    cmp.l   %d1,%d0
    bge.s   ms_lo
    move.l  %d1,%d0
ms_lo:
    moveq   #3,%d1
    cmp.l   %d1,%d0
    ble.s   ms_hi
    move.l  %d1,%d0
ms_hi:
    rts

    .balign 2
    .global mon_fmt
mon_fmt:
    moveq   #3,%d0
    cmp.l   8(%sp),%d0
    seq     %d0                         | 0xff if the value is 3, else 0
    lsr.l   #7,%d0
    move.l  %d0,8(%sp)                  | only 3 -> ON; 2, and an older save's 0/1, -> OFF
    jmp     FMT_ONOFF

    .balign 2
    .global mon_widget
mon_widget:
    moveq   #3,%d0
    cmp.l   16(%sp),%d0
    seq     %d0
    lsr.l   #7,%d0
    move.l  %d0,16(%sp)                 | only 3 -> right; anything else -> left
| The switch prints its own label through the formatter at 24(%sp) (the row's A, mon_fmt) with
| THIS 0/1 (0x40046f78), so it gets stock's ON/OFF, which takes 0/1; mon_fmt (only 3 is ON) would
| print OFF for both (BC_SCMK4 on the unit, 2026-12-10).
    move.l  #FMT_ONOFF,%d0
    move.l  %d0,24(%sp)
    jmp     SWITCH_FN

    .balign 2
    .global key_fmt
key_fmt:
    move.l  4(%sp),%a1             | a1 = buf
    move.l  8(%sp),%d0             | d0 = value
    moveq   #8,%d1
    cmp.l   %d0,%d1
    bcs.b   kf_off                 | above 8 (unsigned): OFF, as the DSP plays it (KEY RANGE)
    tst.l   %d0
    bne.b   kf_track

|  value 0 -> "OFF": rewrite the two stack args in place and tail-jump to
|  sprintf, exactly as FUN_4003c14c does.
kf_off:
    move.l  #S_OFF,%d1
    move.l  %d1,8(%sp)             | arg2 := "OFF"
    move.l  %a1,4(%sp)            | arg1 := buf  (unchanged)
    jmp     SPRINTF                | tail: sprintf(buf, "OFF")

|  value 1..8 -> "T<n>", n = value directly -- Session 77 dropped the old
|  CUR_TRACK/coreBase indirection entirely: KEY is now a flat absolute track
|  picker, so the value on the stack already IS the track number to print.
kf_track:
    move.l  %d0,-(%sp)             | sprintf arg: n = value
    pea     kf_fmt                  | sprintf arg: "T%d"
    move.l  %a1,-(%sp)            | sprintf arg: buf
    jsr     SPRINTF
    lea     12(%sp),%sp
    rts

    .balign 2
kf_fmt:
    .asciz  "T%d"

| =====================================================================
|  Page 2 since the major version (2026-10-19): RMS · MON · KEY · KGN · KBAS · KWID.
|
|  MON (slot 7): 2 = OFF (left), 3 = ON (right), default 2. 0 and 1 are what a compressor
|  saved before holds (stock's hidden 1, or the inverted MON of 2026-10-19..25). The count
|  is 4 (octabam writes min 0); mon_step keeps a turn on 2..3. Only 3 is ON, everywhere
|  (mon_fmt, mon_widget, the DSP; 2026-12-09, Modwerk #2789): a 0/1 reads and plays OFF,
|  and a turn steps from OFF, so it is left as it is.
|
|  hp_fmt: KBAS, the HP's frequency on the DSP's grid f = 20 Hz * 2^(g/16)
|  (tools/sc_keyfilt.py): 0 = OFF, n = g round((n-1) * 159/126). Shown as "20".."990",
|  "1.0k".."9.9k", "10k".."19k" (4 characters at most). F10 = f * 10 =
|  200 * 2^(g/16) = (200 * HZT[g & 15]) >> (15 - g/16), HZT[i] = 2^(i/16) * 32768.
|  lp_fmt: KWID, the LP's distance above KBAS in octaves, "0.5".."9.9", 127 = OFF:
|  tenths = round(5 + m * 151/126 * 10/16) = (3068 m + 22528) >> 12 (equal for every m).
|  A-array callbacks: void fmt(char *buf, int value). d0/d1/a0/a1 only.
| =====================================================================
    .balign 2
    .global hp_fmt
hp_fmt:
    move.l  8(%sp),%d0
    beq.w   hz_off
    subq.l  #1,%d0
    mulu.w  #323,%d0
    addi.l  #128,%d0
    lsr.l   #8,%d0                      | g = round((n - 1) * 159 / 126)
    bra.s   hz_go

    .balign 2
    .global lp_fmt
lp_fmt:
    move.l  8(%sp),%d1
    cmpi.l  #127,%d1
    beq.w   hz_off
    mulu.w  #3068,%d1
    addi.l  #22528,%d1
    moveq   #12,%d0
    lsr.l   %d0,%d1                     | tenths of an octave
    movea.l 4(%sp),%a1                  | buf
    lea     wd_d,%a0
    bra.s   hz_tenths
hz_go:
    move.l  %d0,%d1
    andi.l  #15,%d1
    lea     hzt,%a0
    move.w  (0,%a0,%d1.l*2),%d1         | HZT[g & 15]
    mulu.w  #200,%d1                    | 200 * HZT (< 2^24)
    lsr.l   #4,%d0                      | octave 0..9
    neg.l   %d0
    addi.l  #15,%d0
    lsr.l   %d0,%d1                     | d1 = F10 = 10 * f
    movea.l 4(%sp),%a1                  | buf
    cmpi.l  #10000,%d1
    bcc.s   hz_k
    addq.l  #5,%d1
    divu.w  #10,%d1
    andi.l  #0xffff,%d1                 | f in Hz
    move.l  %d1,-(%sp)
    pea     hz_d
    bra.s   hz_print2
hz_k:
    cmpi.l  #100000,%d1
    bcc.s   hz_kk
    addi.l  #500,%d1
    divu.w  #1000,%d1
    andi.l  #0xffff,%d1                 | tenths of a kHz
    lea     hz_dk,%a0
hz_tenths:                              | d1 = tenths, a0 = "%d.%d..." format, a1 = buf
    divu.w  #10,%d1                     | low word units, high word tenths
    move.l  %d1,%d0
    swap    %d0
    andi.l  #0xffff,%d0
    move.l  %d0,-(%sp)
    andi.l  #0xffff,%d1
    move.l  %d1,-(%sp)
    move.l  %a0,-(%sp)
    move.l  %a1,-(%sp)
    jsr     SPRINTF
    lea     16(%sp),%sp
    rts
hz_kk:
    addi.l  #5000,%d1
    move.l  #10000,%d0
    divu.l  %d0,%d1                     | kHz (F10 / 10000, F10 < 2^18)
    move.l  %d1,-(%sp)
    pea     hz_k1
hz_print2:
    move.l  %a1,-(%sp)
    jsr     SPRINTF
    lea     12(%sp),%sp
    rts
hz_off:
    move.l  #S_OFF,%d1
    move.l  %d1,8(%sp)
    jmp     SPRINTF                     | sprintf(buf, "OFF"), as key_fmt does

    .balign 2
hzt:
    .word   0x8000, 0x85ab, 0x8b96, 0x91c4, 0x9838, 0x9ef5, 0xa5ff, 0xad58, 0xb505, 0xbd09, 0xc567, 0xce25, 0xd745, 0xe0cd, 0xeac1, 0xf525
hz_d:
    .asciz  "%d"
hz_dk:
    .asciz  "%d.%dk"
wd_d:
    .asciz  "%d.%d"
hz_k1:
    .asciz  "%dk"

| =====================================================================
|  KEY list-widget trampoline  --  forces LFO TRIG's own B-callback
|  (0x40046450, list-style "OFF"/"T1".."T4" renderer, see build_sidechain_compressor.py's
|  LIST_FN) into its simple single-centered-value mode instead of its
|  3-row scroll-preview mode.
|
|  Disassembled 0x40046450 in full (Session 76 continued yet again (8)):
|  its 5th stack argument (a caller-supplied flags word, read into %d5 at
|  the callee's own +68(%sp) after its own -48 frame -- i.e. at +20(%sp)
|  as seen from HERE, before that frame exists) has bit 1 as an internal
|  mode switch:
|      bit1 SET    -> measuretext once, drawtext the formatted value
|                      (from the SAME buffer key_fmt already filled)
|                      CENTERED on one line. Exactly "name + value", no
|                      icon -- this is what real stock LFO TRIG must get
|                      from its own (unlocated) caller.
|      bit1 CLEAR  -> a second branch that formats/measures/draws THREE
|                      separate rows (a fresh, uninitialised second
|                      buffer at one of them) -- this is the garbage
|                      3-line render COMPRESSOR's own generic per-slot
|                      dispatcher drives us into, for reasons not fully
|                      traced (its caller-context builder was not found
|                      despite two dedicated passes -- background agent +
|                      direct).
|  Two dedicated tracing passes couldn't find WHERE that flags word
|  originates, so rather than reproduce the caller's own setup, this
|  trampoline just patches the one bit we need on the stack in place
|  before falling straight into the real function -- same return address,
|  same argument layout, LIST_FN re-reads its own (now-corrected) copy.
|  d0/d1/a0/a1 scratch per the same convention key_fmt/kfilt_fmt rely on
|  (LIST_FN's own %moveml saves d2-d6/a2-a5, not d0/d1/a0/a1).
| =====================================================================
    .equ LIST_FN, 0x40046450

    .balign 2
    .global key_list_fix
key_list_fix:
    move.l  20(%sp),%d0
    or.l    #2,%d0
    move.l  %d0,20(%sp)
    jmp     LIST_FN

| =====================================================================
|  KEY RANGE (2026-12-28; Modwerk #3216 asked to drop the per-frame check): KEY's count is
|  stock's 128 and every KEY above 8 is OFF where KEY is read: key_fmt, key_step, the switch
|  (tools/ui_switch.s sw9_widget), the DSP (scdet), MUTE MODES' key mask (p1_key) and MUTED SC
|  KEY (sc_mutekey, 1..8 only). With count 128 stock's Part validator clamps nothing in KEY, so
|  a COMPRESSOR saved on stock firmware loads with its KEY 127 and plays OFF, as stock did.
|  Nothing rewrites a stored KEY: sc_norm (a per-frame scan at the page-2 copiers) and sc_key127
|  (the validator's clamp for KEY turned into a side-chain reset) are both gone. A KEY above 8
|  is harmless however it arrives: a stock save, stock's whole-Part apply writing page 2 before
|  the FX id (0x40009094: a moment of another effect's bytes under COMPRESSOR's id), another
|  module writing a page. key_step gives a stock row the side-chain's KGN and KWID on the first
|  turn of KEY. tools/diag_sc_norm_drop.py runs the load paths, tools/emu_sc_keyrange.py the turn.
|  MON: only 3 is ON everywhere (mon_fmt, mon_widget, mon_step, the DSP), so a stock 1 is OFF.
| =====================================================================
    .equ COMP_ID,  0x18                 | COMPRESSOR's FX id (also sc_mutekey.s)

    .ifdef SC_MUTEKEY
| =====================================================================
|  MUTED SC KEY (2026-12-09; the author's most requested SIDE-CHAIN change): a PERSONALIZE
|  row, MUTED SC KEY = ACTIVE / INACTIVE. ACTIVE (the default, and stock's way) = a muted KEY
|  track keeps keying. INACTIVE = while the KEY track is silenced (muted, or cut by another
|  track's solo: stock's rule at 0x40004db8), every COMPRESSOR keyed from it hears no key.
|  KYOTI only (--defsym SC_MUTEKEY=1, set by build_kyoti.py with MUTE_MODES present: the row
|  rides MUTE MODE's relocated PERSONALIZE arrays and its 0x64 -> 0x70 ANDY restore). The
|  standalone build has no setting (always ACTIVE); octabam sets the word from BRAIN.
|
|  sc_mutekey runs once a frame, `jmp`-spliced over the frame builder's `jsr 0x40004bd4`
|  (0x4000d0e4), which it replays: that call puts this frame's FX ids into the DSP voice
|  records, which the copy loop at 0x4000cb2a has just rewritten from the lane. Then, for each
|  COMPRESSOR slot whose KEY (1..8) names a silenced track, the KGN byte becomes exactly 0x80:
|  scdet's KEY GAIN index lands on the one zero word after the 16 gains (sc_tables.
|  key_gain_table), and the applied gain glides to 0 (-40 dB in ~23 ms, 0 in ~49 ms). Only the
|  record is touched, so the page, the Part and the lane keep the real KGN, and the next
|  frame's copy brings it back. A COMPRESSOR with MON ON (only 3) is skipped (2026-12-28): MON
|  plays the key in place of the track, so it stays audible there and no ducking is heard.
|  MUTE MODES reads only the record's KEY byte (+38 / +50), never
|  KGN, so its behaviour does not change. The record walk is Sam's (sambanks, octabam#1389
|  scmutekey.s); here the setting is this module's and the byte is written, not OR'd.
|
|  Voice record of track t: 0x80000110 + ping*0x200 + t*64 (ping 0x800000e0, as 0x40004bd4
|  computes it); FX1 id +55, FX2 id +57; FX1's MON +37, KEY +38, KGN +39; FX2's +49, +50, +51.
|  MUTE_STATE 0x80000008: bits 0..7 solo, 8..15 mute.
|
|  SETTING: the long at `sc_mutekey_word`, which the host binds (Sam, PR #8, 2026-12-09):
|  KYOTI --defsym sc_mutekey_word=0x800000d4 (free: reference/kb/memory-map.md; kept by MUTE
|  MODE's widened ANDY restore, shadow 0x100fff64); octabam binds it to its BRAIN setting's
|  global (a long, Binary ON = 1). Only exactly 1 is INACTIVE; anything else (0, a word
|  nothing maintained before this) is ACTIVE. The PERSONALIZE row below is KYOTI's only
|  (SC_MUTEKEY_ROW); octabam drives the word from BRAIN instead.
| =====================================================================
    .equ SCKEY_MODE, sc_mutekey_word
    .include "sc_mutekey.s"             | the hook (tools/sc_mutekey.s; octabam links it as its own unit)

| ---- the PERSONALIZE row (label, getter, setter: as MUTE MODE's, patch_mutemode.s) ----
    .ifdef SC_MUTEKEY_ROW
    .equ SH_SCKEY,   0x100fff64         | battery shadow = 0x100fff00 + (0x800000d4 - 0x80000070)
| "MUTED SC KEY" = ACTIVE / INACTIVE (the author, 2026-12-12; the 2026-12-09 design, back after a
| checkbox "MUTED SC KEY DUCKS" from 2026-12-09 to 2026-12-12). ACTIVE (the word not 1: today's
| behaviour, the default) = a muted key still ducks; INACTIVE (the word 1) = it stops. Text values
| from a getter, as MUTE MODE's row (patch_mutemode.s).
    .global lbl_sckey
lbl_sckey:
    .asciz  "MUTED SC KEY"
mk_s_on:
    .asciz  "ACTIVE"
mk_s_off:
    .asciz  "INACTIVE"
    .balign 2
| getter: the right-hand column's text
    .global get_sckey
get_sckey:
    lea     mk_s_on,%a0
    moveq   #1,%d0
    cmp.l   SCKEY_MODE,%d0
    bne.s   gk_ret
    lea     mk_s_off,%a0
gk_ret:
    move.l  %a0,%d0
    rts
| setter: (delta @ 4(sp), wrap @ 8(sp)); index 0 ACTIVE, 1 INACTIVE = the word; [YES] wraps,
| LEFT/RIGHT clamp
    .global set_sckey
set_sckey:
    moveq   #1,%d0
    cmp.l   SCKEY_MODE,%d0
    beq.s   sk_cur                      | 1: INACTIVE
    moveq   #0,%d0                      | anything else is ACTIVE
sk_cur:
    add.l   4(%sp),%d0
    tst.l   8(%sp)
    beq.s   sk_clamp
    moveq   #1,%d1
    and.l   %d1,%d0                     | wrap over 0..1
    bra.s   sk_store
sk_clamp:
    tst.l   %d0
    bpl.s   sk_hi
    moveq   #0,%d0
sk_hi:
    moveq   #1,%d1
    cmp.l   %d1,%d0
    ble.s   sk_store
    move.l  %d1,%d0
sk_store:
    move.l  %d0,SCKEY_MODE              | volatile runtime word
    move.l  %d0,SH_SCKEY                | battery shadow: the key handler re-checksums
    rts
    .endif                              | SC_MUTEKEY_ROW
    .endif                              | SC_MUTEKEY
