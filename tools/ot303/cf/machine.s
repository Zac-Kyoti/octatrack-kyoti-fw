| SPDX-License-Identifier: MIT
| SPDX-FileCopyrightText: 2026 Zac Kyoti; ported from octabam modules/analog-bassdrum/machine.s
| (repeat98, MIT), which measured these seams (and Machinedrum's before it).
|
| OT-303 registration: machine row 5 in the track's machine chooser and in SRC SETUP, stored as FLEX
| plus the signature 'O','T',1 in unused NEIGHBOR page bytes (part + 0x2a + 18 + 30 t), on any track,
| one per DSP core. An assignment seeds both Part copies with the OT-303's knobs from when the track
| last left it, or the defaults (FLEX's values stashed beside the signature, put back when the track
| leaves OT-303, its knobs parked in their place); reselecting keeps the patch. Each stub is reached by a detour (tools/build_blackpyramids_303.py) and replays the stock
| instructions it displaced. ANALOG BD's engine browser is not ported (no detours on the pool).
        .text
| octabam's MACHINES client form (OT303_MC_CLIENT, tools/ot303/octabam_module.py): MACHINES holds the machine list,
| SRC SETUP, their commits, the Part validator, the page resolver, LFO SETUP's names and the UI tick, so the stubs for
| those sites are left out and bp_mc_admit (below) answers its admit question; control.c has the other hooks.
        .ifndef OT303_MC_CLIENT
        .global ot_machine_name, ot_src_names, ot_main_commit, ot_src_commit, ot_src_commit2
        .global ot_name_a, ot_name_b, ot_setup_row, ot_chooser_row, ot_setup_open, ot_chooser_open
        .global ot_setup_edit6, ot_setup_draw6, ot_resolve_pb, ot_validate, ot_stock_validate
        .global ot_tick_hook, ot_pmtr_pb
        .else
        .global bp_mc_admit
        .global ot_row_type             | HOOKS' machine_ui asks it at the [TRACK] double-tap (d0 the type -> the row)
        .endif
        .global ot_glyph, ot_step_hook, ot_note_hook, ot_chooser_level, ot_setup_value_hook
        .global ot_slic_a, ot_slic_b, ot_slic_c
        .global ot_live_req_hook, ot_live_midi_hook, ot_live_chrom_hook, ot_live_rel_hook, ot_oneshot_hook
        .global ot_rec_chrom_hook, ot_rec_midi_hook, ot_idle_hook, ot_render
        .global ot_plock_hook
        .global ot_paste_hook, bp_uitail, ot_reject_name
        .ifndef OT303_MC_CLIENT         | the client form: MACHINES carries the SRC page (HOOKS' page copy / paste)
        .global ot_pgcopy_hook, ot_pgpaste_hook, ot_pgundo_hook
        .endif
        .global ot_led_hook, ot_slices_hook, ot_slots_hook, ot_oct_hook, ot_chrom_key_hook, ot_chrom_limit_hook, ot_chrom_img_hook, ot_page_key_hook

        .equ    OT_ROW, 5
        .equ    FLEX, 1
        .equ    SRC_CURSOR, 0x460d5c30
        .equ    BANK_PTR, 0x46c82456
        .equ    PART_OFF, 0x8ed80
        .equ    SRAM_PART, 0x100a4ece
        .equ    SIG_OFF, 0x2a + 18
        .equ    PAGE2_GAP, 0x1da - 0x2a
        .equ    PB_TABLE, 0x400d5f38

        .ifndef OT303_MC_CLIENT         | MACHINES' sites: the list, SRC SETUP, the commits
| a0 = the Part, d0 = the track, d1 = 1 sign / 0 clear: control.c ot_assign (FLEX's values stashed
| while the track is an OT-303, put back when it leaves; both Part copies). Keeps every register.
ot_sig_write:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %d1,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a0,-(%sp)
        jsr     ot_assign
        lea     12(%sp),%sp
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        rts

| the chooser's row name: row 5 is ours, the rest stock (0x400334d8 displaced: move.l d2,-(sp);
| move.l 8(sp),d1)
ot_machine_name:
        move.l  4(%sp),%d0
        cmpi.l  #OT_ROW,%d0
        beq.s   1f
        move.l  %d2,-(%sp)
        move.l  8(%sp),%d1
        jmp     (0x400334de).l
1:      lea     ot_name(%pc),%a0
        move.l  %a0,%d0
        rts

| SRC SETUP's six machine names (the stock five, then ours): the operand of `lea abs.l,a5`
        .balign 4
ot_src_names:
        .long   0x400b3eac
        .long   0x400b3e98
        .long   0x400b7c67
        .long   0x400b5413
        .long   0x400b7a63
        .long   ot_name

ot_admit:
        lea     -20(%sp),%sp
        movem.l %d1/%a0-%a1,8(%sp)
        move.l  %a0,(%sp)
        move.l  %d0,4(%sp)
        jsr     ot_admit_track
        movem.l 8(%sp),%d1/%a0-%a1
        lea     20(%sp),%sp
        rts

| the main chooser's commit (0x4007981c: its three displaced words replayed below)
ot_main_commit:
        lea     -12(%sp),%sp
        movem.l %d0-%d1/%a0,(%sp)
        movea.l %a1,%a0
        adda.l  %d0,%a0
        adda.l  #PART_OFF,%a0
        move.l  %d1,%d0
        cmpi.l  #OT_ROW,%d4
        bne.s   .mc_other
        bsr     ot_admit
        tst.l   %d0
        beq.s   .mc_refuse
        move.l  %d1,%d0
        moveq   #1,%d1
        bsr     ot_sig_write
        moveq   #FLEX,%d4
        bra.s   .mc_store
.mc_other:
        moveq   #0,%d1
        bsr     ot_sig_write
.mc_store:
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        .word   0x7710,0x1084,0xd081
        jmp     (0x40079822).l
.mc_refuse:
        movem.l (%sp),%d0-%d1/%a0
        lea     12(%sp),%sp
        pea     0x30.w
        pea     ot_reject_name(%pc)
        jsr     (0x4005a2b8).l
        addq.l  #8,%sp
        jmp     (0x4007989c).l

| SRC SETUP's two commit paths
ot_src_commit:
        pea     (0x4005a61c).l
        bra.s   ot_src_common
ot_src_commit2:
        pea     (0x4005a856).l
ot_src_common:
        move.l  (SRC_CURSOR).l,%d1
        lea     -12(%sp),%sp
        movem.l %d0/%d2/%a0,(%sp)
        movea.l %a1,%a0
        adda.l  %d0,%a0
        adda.l  #PART_OFF,%a0
        move.l  %d2,%d0
        cmpi.l  #OT_ROW,%d1
        bne.s   .sc_other
        bsr     ot_admit
        tst.l   %d0
        beq.s   .sc_refuse
        move.l  %d2,%d0
        moveq   #1,%d1
        bsr     ot_sig_write
        moveq   #FLEX,%d1
        bra.s   .sc_go
.sc_other:
        move.l  %d1,-(%sp)
        moveq   #0,%d1
        bsr     ot_sig_write
        move.l  (%sp)+,%d1
.sc_go:
        movem.l (%sp),%d0/%d2/%a0
        lea     12(%sp),%sp
        rts
.sc_refuse:
        movem.l (%sp),%d0/%d2/%a0
        lea     12(%sp),%sp
        moveq   #0,%d1
        move.b  (%a0),%d1
        move.l  %d1,(SRC_CURSOR).l
        pea     0x30.w
        pea     ot_reject_name(%pc)
        jsr     (0x4005a2b8).l
        addq.l  #8,%sp
        rts

ot_setup_open:
        move.b  (%a0),%d3
        move.l  %d0,-(%sp)
        mvs.b   %d3,%d0
        bsr     ot_row_type
        move.l  %d0,%d3
        move.l  (%sp)+,%d0
        mvs.b   %d3,%d4
        pea     (0x400bb704).l
        jmp     (0x400585e6).l

| SETUP's editor and drawer use the track's FLEX slot for row 5 (d2/d6 = the row; replays d * 6); the editor
| takes NEIGHBOR's on a track that is not an OT-303 (the parked knobs, MT35)
ot_setup_edit6:
        cmpi.l  #FLEX,%d2               | FLEX's row on an OT-303 track shows FLEX's stash: not editable
        bne.s   2f                      | here (its bytes are the OT-303's SETUP knobs)
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %d4,-(%sp)
        jsr     ot_track_is
        addq.l  #4,%sp
        tst.l   %d0
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        beq.s   2f
        jmp     (0x4003a624).l
2:      cmpi.l  #OT_ROW,%d2               | the OT-303 row: FLEX's bytes on an OT-303 track, the parked
        bne.s   1f                      | knobs (NEIGHBOR's SETUP bytes) on another (control.c)
        lea     -12(%sp),%sp
        movem.l %d1/%a0-%a1,(%sp)
        move.l  %d4,-(%sp)
        jsr     ot_setup_edit_row
        addq.l  #4,%sp
        move.l  %d0,%d2
        movem.l (%sp),%d1/%a0-%a1
        lea     12(%sp),%sp
1:      move.l  %d2,%d0
        lsl.l   #3,%d0
        add.l   %d2,%d2
        sub.l   %d2,%d0
        jmp     (0x4003a536).l
ot_setup_draw6:
        clr.l   (ot_preview_flex).l
        clr.l   (ot_preview_ot).l
        cmpi.l  #FLEX,%d6
        bne.s   2f
        moveq   #1,%d7
        move.l  %d7,(ot_preview_flex).l
2:      cmpi.l  #OT_ROW,%d6
        bne.s   1f
        moveq   #1,%d7
        move.l  %d7,(ot_preview_ot).l
        moveq   #FLEX,%d6
1:      move.l  %d6,%d7
        lsl.l   #3,%d7
        add.l   %d6,%d6
        sub.l   %d6,%d7
        jmp     (0x4003cda0).l

ot_chooser_open:
        mvs.b   (%a0),%d0
        bsr     ot_row_type
        move.l  %d0,-(%sp)
        pea     (0x460e7386).l
        jmp     (0x40078890).l

        .endif

| the machine window's focus (0x400788c4, a0 = the track's type byte): stock opens STATIC and FLEX
| (type < 2) on the sample list, any other machine on the machine list. An OT-303 (stored as FLEX)
| reads as its row (5): a track double-tap shows the machine list, as for THRU / NEIGHBOR / PICKUP.
ot_chooser_level:
        mvz.b   (%a0),%d0
        bsr     ot_row_type
        moveq   #1,%d2
        cmp.l   %d0,%d2
        jmp     (0x400788ca).l

        .ifndef OT303_MC_CLIENT         | MACHINES' sites: the names, the row highlights
ot_name_a:
        bsr.s   ot_name_pick
        jmp     (0x4003d722).l
ot_name_b:
        bsr.s   ot_name_pick
        jmp     (0x4004c374).l
ot_name_pick:
        bsr     ot_row_type
        lea     ot_src_names(%pc),%a0
        move.l  (%a0,%d0.l*4),%d1
        rts

ot_setup_row:
        mvs.b   (%a0),%d0
        lea     24(%sp),%sp
        bsr.s   ot_row_type
        jmp     (0x4003c986).l
ot_chooser_row:
        mvs.b   (%a0),%d0
        bsr.s   ot_row_type
        cmp.l   %d0,%d2
        bne.s   1f
        jmp     (0x400786ce).l
1:      jmp     (0x400786fc).l
        .endif

| d0 = the stored type, a0 -> it in the Part: 5 for an OT-303 track
ot_row_type:
        lea     -20(%sp),%sp
        movem.l %d1/%a0-%a1,8(%sp)
        move.l  %d0,(%sp)
        move.l  %a0,4(%sp)
        jsr     ot_type
        movem.l 8(%sp),%d1/%a0-%a1
        lea     20(%sp),%sp
        rts

        .ifndef OT303_MC_CLIENT         | MACHINES' sites: the page resolver, LFO SETUP's names
ot_resolve_pb:
        mvs.b   %d5,%d0
        bsr     ot_row_type
        cmpi.l  #OT_ROW,%d0
        bne.s   1f
        move.l  %a0,-(%sp)
        jsr     ot_track_page
        addq.l  #4,%sp
        jmp     (0x40031ed6).l
1:      lea     (PB_TABLE).l,%a0
        jmp     (0x40031ece).l

| MT13: the LFO page's PMTR formatter (0x4003bf64) names a machine destination from PB_TABLE by the
| track's stored type (a0 -> the Part type byte; d1 = the track): an OT-303 (stored as FLEX) reads row 5,
| our page, so it lists PTCH CUT RES ENV DEC ACC
ot_pmtr_pb:
        mvs.b   (%a0),%d0
        bsr     ot_row_type
        lea     (PB_TABLE).l,%a0
        jmp     (0x4003c054).l          | a2 = PB_TABLE[d0]

        .endif

| MT18, live notes (control.c ot_live_*). The stock voice request 0x40005030(track, cmd, flags, slot):
| its callers for a track key, a chromatic key, the trig preview and MIDI notes 36-43 mark the track's
| live note pending (ret, track, cmd to C). Replays the 8 displaced bytes.
ot_live_req_hook:
        move.l  8(%sp),-(%sp)           | cmd
        move.l  8(%sp),-(%sp)           | track
        move.l  8(%sp),-(%sp)           | the return address
        jsr     ot_live_req
        lea     12(%sp),%sp
        lea     -24(%sp),%sp
        movem.l %d2-%d6/%a2,(%sp)
        jmp     (0x40005038).l

| a MIDI chromatic note (0x4000e746: d2 = the track, (a3) = the note, 1(a3) its velocity, a5 = the mailboxes, d4 -> the
| staged PTCH lock, a2 -> the held note): post the START; on an OT-303 track skip FLEX's PTCH lock
| (control.c keeps the note as a pitch offset)
ot_live_midi_hook:
        moveq   #29,%d1
        move.l  %d1,(%a5,%d2.l*4)
        mvz.b   1(%a3),%d0              | MT27: the velocity (the message is status, note, velocity)
        move.l  %d0,-(%sp)
        mvz.b   (%a3),%d0
        move.l  %d0,-(%sp)
        move.l  %d2,-(%sp)
        jsr     ot_live_midi
        lea     12(%sp),%sp
        tst.l   %d0
        beq.s   1f
        jmp     (0x4000e75a).l
1:      jmp     (0x4000e74c).l

| a chromatic trig key (0x4004fc84: d2 = the track, a2 = 5 idx + 4, FLEX's PTCH value): on an OT-303
| track the staged PTCH lock is not written (control.c keeps idx - 12 as a pitch offset)
ot_live_chrom_hook:
        move.l  16(%sp),-(%sp)          | the chromatic handler's caller (MT23)
        move.l  %a2,-(%sp)
        move.l  %d2,-(%sp)
        jsr     ot_live_chrom
        lea     12(%sp),%sp
        tst.l   %d0
        bne.s   1f
        move.l  %d2,%d0
        lsl.l   #5,%d0
        lea     (0x46c7dfda).l,%a0
        move.w  %a2,%d1
        move.b  %d1,(%a0,%d0.l)
1:      jmp     (0x4004fc94).l

| the frame builder's release (0x4000b4f6: the track's mailbox has bit 6; 114(sp) = the track, a1
| live): control.c ot_live_release. Replays the 10 displaced bytes.
ot_live_rel_hook:
        move.l  %a1,-(%sp)
        move.l  118(%sp),-(%sp)
        jsr     ot_live_release
        addq.l  #4,%sp
        move.l  (%sp)+,%a1
        move.b  (0x80001828).l,%d4
        move.b  %d4,118(%sp)
        jmp     (0x4000b500).l

| a one-shot trig the step handler schedules (0x4009d4a8: d7 = the track, a0/a1 live): control.c
| ot_oneshot queues its note when armed. Replays the 6 displaced bytes.
ot_oneshot_hook:
        lea     -8(%sp),%sp
        movem.l %a0-%a1,(%sp)
        move.l  %d7,-(%sp)
        jsr     ot_oneshot
        addq.l  #4,%sp
        movem.l (%sp),%a0-%a1
        lea     8(%sp),%sp
        moveq   #61,%d2
        move.l  %d2,(%a0,%d7.l*4)
        jmp     (0x4009d4ae).l

| MT19: a chromatic key recorded live (0x4004fd0c: d2 = the track, a2 = FLEX's pitch value, d0 = the
| step): the PTCH lock in this machine's units (control.c ot_rec_pitch). Replays the 20 displaced
| bytes, the pushes and the call to 0x40042158; continues at its stack pop.
ot_rec_chrom_hook:
        move.l  %d0,-(%sp)
        move.l  20(%sp),-(%sp)          | the chromatic handler's caller (MT23)
        move.l  %a2,-(%sp)
        move.l  %d2,-(%sp)
        jsr     ot_rec_chrom_pitch
        lea     12(%sp),%sp
        move.l  %d0,%a0
        move.l  (%sp)+,%d0
        move.l  (0x46c7e956).l,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a0,-(%sp)
        clr.l   -(%sp)
        move.l  %d2,-(%sp)
        jsr     (0x40042158).l
        jmp     (0x4004fd20).l

| MT19: a MIDI chromatic note recorded live (0x40062604: (a2 + 2) = the note, the track at
| 0x80000000): stock pushes FLEX's value 5 note - 356; this pushes ot_rec_pitch's. Replays the 14
| displaced bytes (d0, a0 are dead after them; d1 is kept).
ot_rec_midi_hook:
        move.l  %d1,-(%sp)
        mvs.b   2(%a2),%d0
        move.l  %d0,%d1
        lsl.l   #2,%d1
        add.l   %d1,%d0
        subi.l  #356,%d0
        move.l  %d0,-(%sp)
        mvz.b   (0x80000000).l,%d0
        move.l  %d0,-(%sp)
        jsr     ot_rec_pitch
        addq.l  #8,%sp
        move.l  (%sp)+,%d1
        move.l  %d0,-(%sp)
        jmp     (0x40062612).l

| MT22: the silent renderer 0x400047f0(track, ping, start, end), the packer's call for a track with no
| voice: an OT-303 track whose DSP core has not had the tables yet renders through ot_render instead
| (control.c ot_idle_feed). Replays the 6 displaced bytes.
ot_idle_hook:
        move.l  16(%sp),-(%sp)          | end
        move.l  8(%sp),-(%sp)           | track
        jsr     ot_idle_feed
        addq.l  #8,%sp
        tst.l   %d0
        beq.s   1f
        jmp     ot_render               | the same arguments, the same return
1:      move.l  %d2,-(%sp)
        move.l  20(%sp),%d1
        jmp     (0x400047f6).l

| MT23, the trig-key modes (control.c). The trig LEDs (0x40044006: d1 the routine's argument): SLOTS /
| SLICES on an OT-303 track take stock's no-slot path 0x400441cc (all dark, the playhead while playing).
ot_led_hook:
        lea     -12(%sp),%sp
        movem.l %d1/%a0-%a1,(%sp)
        jsr     ot_trigmode_dark
        tst.l   %d0
        movem.l (%sp),%d1/%a0-%a1
        lea     12(%sp),%sp
        bne.s   1f
        move.l  (0x460d16f0).l,%d0
        jmp     (0x4004400c).l
1:      jmp     (0x400441cc).l

| SLICES' key handler 0x4004f8dc(track, idx, event): inert on an OT-303 track
ot_slices_hook:
        move.l  4(%sp),-(%sp)
        jsr     ot_track_is
        addq.l  #4,%sp
        tst.l   %d0
        beq.s   1f
        moveq   #0,%d0
        rts
1:      lea     -12(%sp),%sp
        movem.l %d2-%d4,(%sp)
        jmp     (0x4004f8e4).l

| SLOTS' key handler 0x4004fa54(track, idx, event): inert on an OT-303 track
ot_slots_hook:
        move.l  4(%sp),-(%sp)
        jsr     ot_track_is
        addq.l  #4,%sp
        tst.l   %d0
        beq.s   1f
        moveq   #0,%d0
        rts
1:      move.l  %d3,-(%sp)
        move.l  %d2,-(%sp)
        move.l  12(%sp),%d2
        jmp     (0x4004fa5c).l

| CHROMATIC's octave (0x40045918, FUNC + LEFT / RIGHT; 8(sp) = the key): 0..3 on an OT-303 track
ot_oct_hook:
        move.l  8(%sp),-(%sp)
        jsr     ot_chrom_oct
        addq.l  #4,%sp
        moveq   #1,%d2
        jmp     (0x40045920).l

| a chromatic trig key (0x40050254, a0 = the key): another track never sees an OT-303 track's octave
ot_chrom_key_hook:
        lea     -12(%sp),%sp
        movem.l %d1/%a0-%a1,(%sp)
        jsr     ot_chrom_sanitize
        movem.l (%sp),%d1/%a0-%a1
        lea     12(%sp),%sp
        move.l  (0x460d16fc).l,%d0
        jmp     (0x4005025a).l

| the chromatic handler's range (0x4004fba8: d2 the track, a2 idx, d0 the event; 16(sp) its caller)
ot_chrom_limit_hook:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  32(%sp),-(%sp)
        move.l  %d2,-(%sp)
        jsr     ot_chrom_limit
        addq.l  #8,%sp
        cmp.l   %a2,%d0
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        bcs.s   2f
        blt.s   2f
        moveq   #24,%d1
        jmp     (0x4004fbb4).l
2:      moveq   #24,%d1
        jmp     (0x4004fd68).l

| the CHROMATIC screen's keyboard image (0x40044968): the full one at every octave on an OT-303 track
ot_chrom_img_hook:
        lea     -12(%sp),%sp
        movem.l %d0/%a0-%a1,(%sp)
        mvz.b   (0x100b14cc).l,%d0
        move.l  %d0,-(%sp)
        jsr     ot_track_is
        addq.l  #4,%sp
        tst.l   %d0
        movem.l (%sp),%d0/%a0-%a1
        lea     12(%sp),%sp
        bne.s   1f
        moveq   #1,%d1
        cmp.l   (0x460d16fc).l,%d1
        bne.s   1f
        jmp     (0x40044972).l
1:      moveq   #1,%d1
        jmp     (0x40044988).l

        .ifndef OT303_MC_CLIENT         | MACHINES' sites: the validator, the UI tick
ot_validate:
        jmp     ot_validate_part
ot_stock_validate:
        lea     -96(%sp),%sp
        movem.l %d2-%d7/%a2-%fp,(%sp)
        jmp     (0x40002320).l

| publishes our page in the page table's row 5 (memory writes only: no UI or kernel call here)
ot_tick_hook:
        jsr     0x4005213c
        jsr     0x4007e940
        jsr     ot_ui_tick
        jmp     0x40052228

        .endif

| the side columns' machine letter: the stock drawer (0x40040088, track d4, its type in a4) pushes the
| glyph from a table at fp - 24 indexed by type, or the M glyph (0x400bb3a6) for a MASTER T8; an
| OT-303 track gets a 3 (control.c ot_glyph3; the user's choice). Replays the 16 displaced bytes
| (0x4004012c: pea 1(a2); move.l d3,-(sp); pea 0x400bf10a; the glyph) and goes on at the draw call.
| d0/d1/a0/a1 are free here (the draw call clobbers them).
ot_glyph:
        move.l  %d4,-(%sp)
        jsr     ot_track_is
        addq.l  #4,%sp
        pea     1(%a2)
        move.l  %d3,-(%sp)
        pea     (0x400bf10a).l
        tst.l   %d0
        bne.s   1f
        move.l  -24(%fp,%a4.l*4),-(%sp)
        jmp     (0x4004013c).l
1:      pea     ot_glyph3
        jmp     (0x4004013c).l

        .ifdef OT303_MC_CLIENT
| MACHINES' admit hook, in HOOKS' admit ABI: a0 = the Part (or a Part'), d0 = the track, a1 = the signature's place ->
| d0 = 0 to admit, else the message (control.c bp_admit: one BLKPYRAMD per DSP core); every other register kept, the
| flags set by tst.l d0.
bp_mc_admit:
        lea     -12(%sp),%sp
        movem.l %d1/%a0-%a1,(%sp)
        move.l  %a1,-(%sp)
        move.l  %d0,-(%sp)
        move.l  %a0,-(%sp)
        jsr     bp_admit
        lea     12(%sp),%sp
        movem.l (%sp),%d1/%a0-%a1
        lea     12(%sp),%sp
        tst.l   %d0
        rts
        .endif

| One BLKPYRAMD per DSP core (control.c, "One BLKPYRAMD per DSP core, on every path"). TRACK PASTE: stock's paste
| wrapper 0x4002b988(pattern, track) -- the paste key's handler calls it (0x4005eb50) after saving the undo copy;
| it pastes the clipboard 0x460c8122 with 0x4002b654 when the clipboard holds an audio track -- asks
| control.c ot_paste_ok first. Refused: nothing pasted (the toast is ot_paste_ok's), the undo state cleared as
| stock's own undo leaves it (0x460c80f4 / 0x460c80f0), 0 returned: the handler then shows no PASTE TRACK.
| (Its entry, not 0x4002b654's: VARISPEED owns that one, and stock's undo calls it too -- an undo that brings a
| second one back is the net's.) Replays the 8 displaced bytes.
ot_paste_hook:
        move.l  8(%sp),-(%sp)           | the track
        move.l  8(%sp),-(%sp)           | the pattern
        pea     (0x460c8122).l          | the clipboard
        jsr     ot_paste_ok
        lea     12(%sp),%sp
        tst.l   %d0
        bne.s   1f
        clr.l   (0x460c80f4).l
        clr.l   (0x460c80f0).l
        rts                             | d0 = 0: nothing pasted
1:      moveq   #4,%d0
        cmp.l   (0x460d0ffa).l,%d0
        jmp     (0x4002b990).l          | its beq follows on these flags

        .ifndef OT303_MC_CLIENT         | the client form: MACHINES carries the SRC page, with its limits (octabam's
                                        | HOOKS paste_guard: the copy keeps the signature, the paste asks every admit)
| SRC page copy / paste (control.c ot_pgcopy / ot_pgpaste). The page copy 0x40026314(buffer, part, track, page,
| midi): what the page is copied from, then the displaced lea/movem.
ot_pgcopy_hook:
        move.l  20(%sp),-(%sp)          | midi
        move.l  20(%sp),-(%sp)          | page
        move.l  20(%sp),-(%sp)          | track
        move.l  20(%sp),-(%sp)          | part
        move.l  20(%sp),-(%sp)          | the buffer
        jsr     ot_pgcopy
        lea     20(%sp),%sp
        lea     -24(%sp),%sp
        movem.l %d2-%d5/%a2-%a3,(%sp)
        jmp     (0x4002631c).l
| The page paste 0x40028fc4(part, track, page, midi), from the clipboard: d0 = 0 refused (nothing pasted), else
| the displaced two pushes and on.
ot_pgpaste_hook:
        move.l  16(%sp),-(%sp)          | midi
        move.l  16(%sp),-(%sp)          | page
        move.l  16(%sp),-(%sp)          | track
        move.l  16(%sp),-(%sp)          | part
        pea     (0x460c8122).l          | the clipboard
        jsr     ot_pgpaste
        lea     20(%sp),%sp
        tst.l   %d0
        bne.s   1f
        rts
1:      move.l  16(%sp),-(%sp)
        move.l  16(%sp),-(%sp)
        jmp     (0x40028fcc).l
| The page UNDO 0x40028f40, at its `pea 0x460bf218` (0x40028f94, before the jsr 0x40027e4c with part, track, page,
| midi already pushed): restore the machine the page was saved from, then leave the pea's long on the stack.
ot_pgundo_hook:
        move.l  16(%sp),-(%sp)          | midi
        move.l  16(%sp),-(%sp)          | page
        move.l  16(%sp),-(%sp)          | track
        move.l  16(%sp),-(%sp)          | part
        pea     (0x460bf218).l          | the undo buffer
        jsr     ot_pgpaste
        lea     20(%sp),%sp
        move.l  (%sp)+,%a1
        pea     (0x460bf218).l
        jmp     (%a1)
        .endif

| The UI task's message loop, common tail 0x40062d1c (`tst.l 0x46c7c72c`, then stock's beq.w on its flags): the
| standalone image's jsr from there; KYOTI V1.8BC's Clyps owns the site (cl_uitail) and calls this first. The fast
| path (control.c bp_fp): back at once -- the displaced test, rts keeps its flags for the beq.w -- when the bank,
| the flag, the periodic count, the UI and engine Parts, the playing / pending pattern and the active Part's
| machine bytes and signature words are as the net's last full pass left them; else that full pass (bp_net).
| About 55 instructions idle. d0/d1/a0/a1 are free here (VARISPEED_EMUS's vg_tick uses the same site so; Clyps
| calls it at cl_uitail's entry): used without saving.
        .equ    BP_FP_CNT, 4
        .equ    BP_FP_WAKE, 52
bp_uitail:
        lea     (bp_fp).l,%a1
        move.l  (BANK_PTR).l,%d0
        beq.w   bp_ut_idle                      | no bank yet
        cmp.l   (%a1),%d0
        bne.w   bp_ut_full                      | another bank
        tst.l   BP_FP_WAKE(%a1)
        bne.w   bp_ut_full                      | a load, a paste, a Clyps load
        subq.l  #1,BP_FP_CNT(%a1)
        beq.w   bp_ut_full                      | the periodic full pass
        mvz.b   (0x100b14cf).l,%d0
        cmp.l   8(%a1),%d0
        bne.w   bp_ut_full                      | the UI's Part
        mvz.b   (0x80000003).l,%d0
        cmp.l   12(%a1),%d0
        bne.w   bp_ut_full                      | the engine's Part
        move.l  (0x800065bc).l,%d0
        cmp.l   16(%a1),%d0
        bne.w   bp_ut_full                      | PLAY_BANK, ACT_PAT, PEND_BANK
        mvz.b   (0x800065c0).l,%d0
        cmp.l   20(%a1),%d0
        bne.w   bp_ut_full                      | PEND_PAT: a cued change, before it lands
        movea.l 24(%a1),%a0             | the active Part: its machine bytes, two longs
        move.w  0x22(%a0),%d0
        swap    %d0
        move.w  0x24(%a0),%d0
        cmp.l   28(%a1),%d0
        bne.w   bp_ut_full
        move.w  0x26(%a0),%d0
        swap    %d0
        move.w  0x28(%a0),%d0
        cmp.l   32(%a1),%d0
        bne.w   bp_ut_full
        move.w  60(%a0),%d0             | ... the signature words ('O','T'), two tracks a long
        swap    %d0
        move.w  90(%a0),%d0
        cmp.l   36(%a1),%d0
        bne.w   bp_ut_full
        move.w  120(%a0),%d0
        swap    %d0
        move.w  150(%a0),%d0
        cmp.l   40(%a1),%d0
        bne.w   bp_ut_full
        move.w  180(%a0),%d0
        swap    %d0
        move.w  210(%a0),%d0
        cmp.l   44(%a1),%d0
        bne.w   bp_ut_full
        move.w  240(%a0),%d0
        swap    %d0
        move.w  270(%a0),%d0
        cmp.l   48(%a1),%d0
        bne.w   bp_ut_full
bp_ut_idle:
        tst.l   (0x46c7c72c).l
        rts
bp_ut_full:
        jsr     bp_net
        tst.l   (0x46c7c72c).l
        rts

        .ifndef OT303_MC_CLIENT         | (the client's name is MACHINES' CLIENTS entry)
ot_name:                                | MT17: the machine's display name (BlackPyramids_303; 9 characters fit
        .asciz  "BLKPYRAMD"             | the chooser, SRC SETUP, the track box and PLAYBACK>name, ot_emu)
        .endif
ot_reject_name:                         | the refusal toast (one BLKPYRAMD per DSP core)
        .ifdef OT303_MC_CLIENT
        .asciz  "MACHINE LIMIT"         | octabam: MACHINES' own wording, as every machine's (the author, 2026-12-30)
        .else
        .asciz  "ONE 303 PER CORE!"
        .endif
        .balign 2

| the sequencer's step handler 0x4009d1e8 (track, bank, pattern, step, ...; about 3 frames before the
| step): control.c ot_step reads an OT-303 note step's gate and slide first. Replays the 8 displaced
| bytes (lea -104(sp),sp; movem.l d2-d7/a2-a6,(sp)) and goes on after them. d0/d1/a0/a1 are free at
| the entry (the handler loads them before it reads them).
ot_step_hook:
        move.l  16(%sp),-(%sp)
        move.l  16(%sp),-(%sp)
        move.l  16(%sp),-(%sp)
        move.l  16(%sp),-(%sp)
        jsr     ot_step
        lea     (16-104,%sp),%sp
        movem.l %d2-%d7/%a2-%fp,(%sp)
        jmp     0x4009d1f0

| the step handler queues a note (0x4009d422: the trig's condition passed, code 29 goes in for track
| d7): control.c ot_note queues its gate and slide. Replays the 12 displaced bytes (lea 0x46c7a810,a0;
| moveq #29,d2; move.l d2,(a0,d7.l*4)). d0/d1/a0/a1 are reloaded before they are read after it.
ot_note_hook:
        move.l  %d7,-(%sp)
        jsr     ot_note
        addq.l  #4,%sp
        lea     (0x46c7a810).l,%a0
        moveq   #29,%d2
        move.l  %d2,(%a0,%d7.l*4)
        jmp     (0x4009d42e).l

| SRC SETUP's value read (0x4003ce02: d6 = the byte at Part + 0x1da + fp + d7 + d3, fp = part 0x18b2 +
| track 30, d7 = row 6, d3 = the knob): control.c ot_setup_value (FLEX's stash for FLEX's row on an
| OT-303 track). Replaces the 20 bytes up to 0x4003ce16; a1 is live after them, d0/d1/a0 are not.
ot_setup_value_hook:
        move.l  %a1,-(%sp)
        move.l  %d7,-(%sp)
        move.l  %d3,-(%sp)
        move.l  %fp,-(%sp)
        jsr     ot_setup_value
        lea     12(%sp),%sp
        move.l  (%sp)+,%a1
        move.b  %d0,%d6
        jmp     (0x4003ce16).l

| Three stock reads of the current machine's SLIC byte (address = the register + 585563): control.c
| ot_setup_byte gives an OT-303 track FLEX's own value. Each saves d0/d1/a0/a1 and puts the result
| where stock would: ot_slic_a (0x4003b33c, LEN's label: d0's low byte, a1 the address),
| ot_slic_b (0x40044dbe: tst.b, the CCR kept to its beq), ot_slic_c (0x4004fee2: d6's low byte).
ot_slic_a:
        adda.l  #585563,%a1
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %a1,-(%sp)
        jsr     ot_setup_byte
        addq.l  #4,%sp
        move.b  %d0,3(%sp)
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        jmp     (0x4003b344).l
ot_slic_b:
        adda.l  #585563,%a0
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %a0,-(%sp)
        jsr     ot_setup_byte
        addq.l  #4,%sp
        tst.b   %d0
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        jmp     (0x40044dc6).l
ot_slic_c:
        adda.l  #585563,%a0
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %a0,-(%sp)
        jsr     ot_setup_byte
        addq.l  #4,%sp
        move.b  %d0,%d6
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        jmp     (0x4004feea).l

| CHROMATIC's PAGE key (0x4004fde4, a0 live): control.c ot_page_idx gives the note's idx on an OT-303
| track, played through the chromatic handler 0x4004fb94(track, idx, a0) as stock does on octave 0;
| otherwise stock's own test (octave 0 plays idx 16, others nothing)
ot_page_key_hook:
        lea     -8(%sp),%sp
        movem.l %d1/%a0,(%sp)
        jsr     ot_page_idx
        movem.l (%sp),%d1/%a0
        lea     8(%sp),%sp
        tst.l   %d0
        bmi.s   1f
        move.l  %a0,-(%sp)
        move.l  %d0,-(%sp)
        mvz.b   (0x100b14cc).l,%d0
        move.l  %d0,-(%sp)
        jsr     (0x4004fb94).l
        jmp     (0x4004fe00).l          | pops the three, then on as stock
1:      tst.l   (0x460d16fc).l
        bne.s   2f
        jmp     (0x4004fdee).l
2:      jmp     (0x4004ff96).l

| MT31: the p-lock editor's test for an existing lock (0x40050ce2: d0 = the lock, sign-extended, -1 none;
| d5 the knob, d2 the page, d6 the step, d3 the track, a0 + a2 + 0x59 the lock byte, a1 the bank). Tells
| control.c ot_plock_new the step of every held trig's handler call; for a trig with no lock yet it may
| return the value the lock starts from (OT-303 PTCH, FUNC / push): written as the lock, marked as stock's
| new lock is (0x46c7d48c[step] |= 1 << track), and the handler path takes it. Otherwise as stock.
ot_plock_hook:
        lea     -16(%sp),%sp
        movem.l %d0-%d1/%a0-%a1,(%sp)
        move.l  %d0,-(%sp)
        move.l  %d6,-(%sp)
        move.l  %d2,-(%sp)
        move.l  %d5,-(%sp)
        jsr     ot_plock_new
        lea     16(%sp),%sp
        move.l  %d0,4(%sp)              | into the d1 slot
        movem.l (%sp),%d0-%d1/%a0-%a1
        lea     16(%sp),%sp
        cmpi.l  #-1,%d0
        bne.s   1f                      | a lock: the handler path
        tst.l   %d1
        bmi.s   2f                      | stock's new lock
        move.b  %d1,(0x59,%a2,%a0.l)
        moveq   #1,%d0
        lsl.l   %d3,%d0
        lea     (0x46c7d48c).l,%a0
        move.b  (0,%a0,%d6.l),%d1
        or.l    %d1,%d0
        move.b  %d0,(0,%a0,%d6.l)
1:      jmp     (0x40050d8e).l
2:      jmp     (0x40050cea).l

| ot_render: the FLEX renderer (kind table slot 1; every FLEX track, twice a frame), its front. The one case the full
| renderer (control.c ot_render_full) would only pass on to stock's FLEX renderer -- the engine Part as last seen
| (ot_eng_seen: forget_stale has nothing to do), a track that was not an OT-303 (ot_was_ot) and is not one in the Part it
| plays (control.c play_part + signed_track, the same reads) -- jumps there at once, the arguments as they came; anything
| else goes to ot_render_full, unchanged. (The full renderer cost each FLEX track ~80 instructions a call, ~1,200 a frame
| on a project with no BLKPYRAMD: tools/load_audit, 2026-12-07.) Uses d0 d1 a0 a1 (scratch in the C ABI).
ot_render:
        mvz.b   (0x80000002).l,%d0
        lsl.l   #8,%d0
        mvz.b   (0x80000003).l,%d1
        or.l    %d1,%d0
        mvz.w   (ot_eng_seen).l,%d1
        cmp.l   %d1,%d0
        bne.w   9f                              | the engine Part moved: the full renderer (forget_stale)
        move.l  4(%sp),%d1                      | the track
        moveq   #7,%d0
        cmp.l   %d1,%d0
        bcs.w   8f                              | track 8+: stock's
        lea     (ot_was_ot).l,%a0
        tst.b   (%a0,%d1.l)
        bne.w   9f                              | it was an OT-303: the full renderer (its idle record)
        lea     (0x8000182a).l,%a0              | play_part: the track's bank (+0) and Part (+8)
        mvz.b   8(%a0,%d1.l),%d0
        cmpi.l  #3,%d0
        bhi.s   5f
        mulu.w  #0x18b2,%d0                     | Part x PART_STRIDE
        movea.l %d0,%a1
        mvz.b   (%a0,%d1.l),%d0
        cmpi.l  #15,%d0
        bhi.s   5f
        lea     ot_bank_stride,%a0
        mulu.l  (%a0),%d0                       | bank x 0x9b340
        adda.l  %d0,%a1
        adda.l  #0x400e21e0 + PART_OFF,%a1
        bra.s   6f
5:      movea.l (BANK_PTR).l,%a1                | part_base: the UI Part
        adda.l  #PART_OFF,%a1
        mvz.b   (0x100b14cf).l,%d0
        andi.l  #3,%d0
        mulu.w  #0x18b2,%d0
        adda.l  %d0,%a1
6:      mvz.b   0x22(%a1,%d1.l),%d0             | signed_track: FLEX ...
        cmpi.l  #FLEX,%d0
        bne.w   8f
        mulu.w  #30,%d1                         | ... and 'O', 'T', 1 at the Part + 60 + 30 t
        adda.l  %d1,%a1
        mvz.b   60(%a1),%d0
        cmpi.l  #0x4f,%d0
        bne.w   8f
        mvz.b   61(%a1),%d0
        cmpi.l  #0x54,%d0
        bne.w   8f
        mvz.b   62(%a1),%d0
        cmpi.l  #1,%d0
        bne.w   8f
9:      jmp     (ot_render_full).l              | an OT-303 (or anything but the plain case)
8:      jmp     (0x40004008).l                  | stock's FLEX renderer
        .align  2
ot_bank_stride:
        .long   0x9b340
