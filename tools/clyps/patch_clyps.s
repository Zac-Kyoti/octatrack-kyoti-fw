| SPDX-License-Identifier: MIT
| SPDX-FileCopyrightText: 2026 Zac Kyoti
|
| CLYPS (reference/handoffs/CLYPS_SCOPE.md): Clyps mode, the Clyps view (2 x 8 table of the active
| track's sequence in each pattern of a bank) and the Clyps grid (trig LEDs), with the held /
| latched states of scope §1.1. A load copies the source track record into the playing pattern:
| at once when stopped, cued while running (§1.5a). Saved sequences ([FUNC]+[YES] / [FUNC]+[NO],
| §1.6). Originals (§1.5, redefined by the user 2026-10-26): a track's original is what it held when
| its bank was last loaded (power-on, LOAD PROJECT, a reload); Clyps snapshots every bank as it is
| loaded, and the ORIG entry / [PAGE] / [FUNC]+[PAGE] put a track back from that snapshot.
|
| Calling conventions (stock, C): args on the stack, caller pops; d0-d1/a0-a1 scratch,
| d2-d7/a2-a6 preserved. Key handlers are called as handler(code@4, event@8):
| event 1 = press, 2 = hold/repeat, 0 = release.
|
| State lives in this blob (it runs from RAM), never in 0x80006a40+ (CLAUDE.md).

| ---------------------------------------------------------------- stock addresses (scope §3)
    .equ PLAY_BANK,   0x800065bd        | the PLAYED bank (pair with ACT_PAT, RELOAD S92)
    .equ ACT_PAT,     0x800065be
    .equ UI_BANK,     0x80000002        | the bank the SRAM mirror holds
    .equ CUR_TRACK,   0x80000000        | active track 0..7
    .equ MIDI_MODE,   0x80000012        | LONG, != 0 -> MIDI tracks (stock: tst.l / clr.l / move.l;
                                        | a byte read sees its high byte, always 0 -- the CLYP6 bug)
    .equ BLOB,        0x400e21e0
    .equ BANKSTRIDE,  0x9b340
    .equ PATSTRIDE,   0x8ed8
    .equ TRAC_A,      0x91a
    .equ MIDI_BASE,   0x48d0
    .equ TRAC_M,      0x8b0
    .equ SRAM_PAT,    0x1001614e        | SRAM mirror of the UI bank's 16 slabs
    .equ TRAILER,     0x8e50            | slab + 0x8e50: the pattern trailer (beyond d16 range,
    .equ T_MLEN,      0                 | so it is addressed through a register)
    .equ T_MSCALE,    2                 | u16 master length at +0 (-1 = INF)
    .equ T_LEN,       3
    .equ T_SCALE,     4
    .equ T_SMODE,     5                 | 0 = NORMAL
    .equ T_PART,      7                 | the pattern's Part 0..3 (slab + 0x8e57)
| FULL loads (scope §1.7): one track's Part slice, applied for that track only
    .equ PART_OFF,    0x8ed80           | a bank's 4 Parts, after its 16 slabs
    .equ PARTSZ,      0x18b2
    .equ SRAM_PART,   0x100a4ece        | the SRAM mirror's Parts (SRAM_PAT + PART_OFF)
    .equ PEDIT,       0x95048           | bank + : byte, bit p = Part p edited (stock's paste)
    .equ PEDIT_S,     0x100b145e        | ... its SRAM copy
    .equ PSAVED,      0x9b312           | bank + part: != 0 = the Part has a SAVE PART copy
    .equ PSAVECPY,    0x9504a           | bank + part * PARTSZ: the SAVE PART copies
    .equ BDIRTY,      0x9b332           | bank + : long 1 = the bank has changed
    .equ DIRTY2,      0x100f8598        | long 1 (stock's paste sets it with the two above)
    .equ TRK_APPLY,   0x40001f18        | (bank, part, t): one audio track's Part values -> the engine
                                        | (engine state + memcpy only: tick-safe)
    .equ ENG_RESTART, 0x8000184c        | byte, bit t: restart the voice (a new machine, 0x400973b4)
    .equ PICKUP_SET,  0x40097290        | stock's PICKUP setup after a machine change (UI context)
    .equ MENG,        0x46c76dc0        | 8 x 68 B: a MIDI track's page values (32) + setup (36)
    .equ MDES,        0x46c7738c        | 24 x 16 B: the MIDI LFOs' designer waves
    .equ MSLP,        0x46c7750c        | 24 x u16: ... their slopes
    .equ MBANK,       0x8000666e        | byte[8] bank / [8+m] Part the MIDI track's values came from
    .equ MZERO,       0x8000664e        | long[8], cleared by stock's apply
| stock's UI refresh after a Part change (the tail of its Part-reload shortcut, 0x4005e0a8)
    .equ PR_A,        0x4004d948        | (-1)
    .equ PR_B,        0x40032208
    .equ PR_C,        0x4004d640
    .equ PR_D,        0x400486cc
    .equ PR_E,        0x4006dbe8
    .equ PR_F,        0x40077b00
    .equ PR_G,        0x4002f2f8
    .equ FUNC_HELD,   0x46c7dd26        | code 0x2d
    .equ PTN_HELD,    0x46c7dd3e        | code 0x2e
    .equ BANK_HELD,   0x46c7dd56        | code 0x2f
    .equ PTN_CONSUMED,0x460d173e        | !=0 on [PTN] release -> teardown only, no window
    .equ BANK_SEL,    0x460e73c6        | 2 -> [BANK] release takes the (no-op) dismiss
    .equ WIN_SLOT,    0x460d1e5c        | SHOW_WIN popup handle (SELECT BANK lives here)
    .equ WIN_ONCLOSE, 0x460d1e60
    .equ BANK_TEARDOWN,0x4007b408       | SELECT BANK's onClose: pops its layers
    .equ DISMISS,     0x40056a70        | dismiss the SHOW_WIN popup (runs its onClose)
    .equ BANK_TAP,    0x460e73c2        | [BANK] "tap eligible": set on press (unless latched), hold
    .equ BANK_PICK,   0x460e73b8        | the bank a [BANK] + trig picked (BANK_SEL 1)
    .equ BANK_LATCH,  0x460e73bc        | SELECT BANK latched (a tap's release)
    .equ BANK_LAYER,  0x400cff14        | [BANK]'s keymap layer: the trigs pick a bank, then a pattern
    .equ BANK_LEDL,   0x400cff28        | ... and its LED layer
    .equ SHOW_WIN,    0x40059f8c        | (title, ticks, sticky, onClose): the SELECT window
    .equ BANK_TITLE,  0x400b7302        | "SELECT BANK"
    .equ WIN_STICKY,  0x40031200        | the SHOW_WIN window stays (no countdown)
    .equ PTN_LAYER,   0x400bf0f2        | stock [PTN]'s keymap layer (trigs pick a pattern)
    .equ PTN_LEDL,    0x400bebfe        | ... and its LED layer
    .equ PAT_HASDATA, 0x4009a464        | (pattern, bank) -> != 0: stock lights it green
| the page LEDs: LED k (0..3) = red die 0x48 + 2k, green = + 1
    .equ ARR_ACT,     0x460d1aec        | arranger running
    .equ POPUP,       0x460e5cd0        | a blocking MLNOTIFY dialog is up
    .equ LAYER_PUSH,  0x40031494
    .equ LAYER_POP,   0x4003146c
    .equ LED_PUSH,    0x4007e760
    .equ LED_POP,     0x4007e81c
    .equ LED_PAINT,   0x4007e998        | (slot) repaint + flush
    .equ LED_TBL,     0x400a74ce        | trig n red die id (long); green = +1
    .equ LED_BRI,     0x400135b0        | (id, 0..15)
    .equ LED_ON,      0x400131a0        | (id)
    .equ LED_OFF,     0x400131c8        | (id)
    .equ WIN_NEW,     0x4005829c        | (w, h, dx, dy, prio, close_cb) -> win or 0
    .equ WIN_DEL,     0x40055db4        | (&handle): destroy, RDRAW, handle = 0
    .equ RECT,        0x40012254        | (surf, x0, y0, x1, y1, mode) 0 clear, -1 xor
    .equ TEXT,        0x40012bd8        | (font, surf, x, y, mode, str)
    .equ SPRINTF,     0x40013a08
    .equ RDRAW,       0x46c7c72c
    .equ MEMCPY,      0x40020898        | (dst, src, n)
    .equ SEQ_DIRTY,   0x40029b9c        | (t 0..7): dirty flags + refresh, as stock's undo-restore
    .ifndef TRK_BASE
    .equ TRK_BASE,    0x40040250        | stock base TRACK handler (press, release, hold). In an image
    .endif                              | with RELOAD_FROM_PROJECT's detour there, point it at a stub
    .equ FUNC_PRESS,  0x4004e954        | stock [FUNC] press (sets 0x46c7c730)
    .equ FUNC_REL,    0x400568e4        | stock [FUNC] release
    .equ PTN_RESUME,  0x4005a04a        | after `move.l 8(sp),d0 ; moveq #1,d1`
    .equ BANKR_RESUME,0x4007b3e8        | after `moveq #2,d0 ; cmp.l 0x460e73c6,d0`
    .equ RUNNING,     0x800065b8        | long: 1 while the transport runs
    .equ PEND_BANK,   0x800065bf
    .equ PEND_PAT,    0x800065c0
    .equ MASTER_STEP, 0x800065b2        | u16: the master step, ++ at each master tick 0
    .equ TICK_CTR,    0x800065b6        | byte: master ticks within the step
    .equ SCALE_IX,    0x8000663d        | byte: the live master scale index
    .equ LEN_TBL,     0x400aba50        | long[scale]: ticks per step (2 = 1x = 6)
    .equ QUANT_TBL,   0x400d80dc        | long[17]: CHAIN AFTER lengths in steps, [0] = -1 (off)
    .equ PROJ_QUANT,  0x8000004e        | byte: the project default CHAIN AFTER index
    .equ STEP_ARR,    0x800064d0        | byte[16]: per-track step   (audio 0..7, MIDI 8..15)
    .equ STEPM1_ARR,  0x800064e0        | byte[16]: per-track step - 1 (mod len)
    .equ TICKS_ARR,   0x800064f0        | byte[16]: per-track ticks within the step
    .equ TSCALE_ARR,  0x8000663e        | byte[16]: per-track scale cache
    .equ CNTDN_ARR,   0x800065c3        | byte[16]: stock's per-track landing countdown, < 0 idle
    .equ RELOAD_ARR,  0x800065d3        | byte[16]: per-track reload (a first fire's ahead = tps - reload)
    .equ FFIRE,       0x80006624        | word: first-fire mask, bit per track
    .equ HOLD_MASK,   0x80006626        | word: skip one advance, bit per track
    .equ SCLK,        0x4610757c        | audio-domain sample clock (fire-time base)
    .equ MCLK,        0x46107564        | MIDI-domain clock
    .equ COND_RESET,  0x400a539c        | (t | -1): A:B pass counters / FILL latches fresh (stock's switch)
    .equ COND_CNT,    0x46107918        | long[16]: a track's A:B pass counter (++ at its wraps, 0x400a536c)
    .equ COND_PRE,    0x46107979        | byte[16]: PRE's latch (COND_RESET(t) sets 1)
    .equ LAND_RESUME, 0x400a1f78        | after `move.b 0x80006687,%d0` (stock's ble.w follows)
    .equ UIT_RESUME,  0x40062d22        | after `tst.l 0x46c7c72c` (stock's beq.w follows)
    .equ WRAP_RESUME, 0x400a43a6        | after `move.l (a2),d0 ; moveq #1,d2 ; or.l d2,d0`
    .equ PRIO,        0                 | WIN_NEW(prio p) evicts every window with prio >= p (0x4005829c):
                                        | at 0, stock's menus (the Parts menu: 1), SELECT windows (10),
                                        | toasts and the name editor (5) all open over Clyps and leave
                                        | it there (the user, 2026-10-29: Parts over Clyps). Was 3.
    .equ HOV_CURRP,   1                 | CL44b: cl_hov, the header while an execute flash runs: "PTN LOAD: CURR PTN+PRT",
    .equ HOV_TEMP,    2                 | "Tn LOAD: TEMP TRK",
    .equ HOV_PSEQ,    3                 | "Tn LOAD: PROJ TRK SEQ" (RQ_TRKSEQ + 2),
    .equ HOV_PFULL,   4                 | "Tn LOAD: PROJ TRK FULL" (RQ_TRKFULL + 2)
    .equ HOV_ORIG,    5                 | CL45: an ORIG track load's "ORIG TRK SEQ / FULL" 
                                        | CL45 (the user, 2026-11-23): each lasts as stock's toast does -- its own toast
                                        | while that is up (cl_hsetb), else TOAST_DUR UI ticks (cl_hovtick)
    .equ HOV_TOAST,   7                 | CL47: a toast whose header is the usual one (SAVE FIRST!)
    .equ HOV_TSAVE,   8                 | C2-AE (the author, 2026-11-30): a temp save, "Tn SAVE: TEMP TRK" /
                                        | "MULTI SAVE: TEMP TRKS", as the reload's LOAD header
    .equ HOV_PPTN,    6                 | CL45 (the user): [PTN]+[BANK]+trig, "PTN LOAD: PROJ PTN" (26 px)
    .equ TOAST_H,     0x460d1e70        | stock's toast window (0: none up)
    .equ FL_TICKS,    30                | the load confirmation: 30 UI ticks of 1/60 s = 0.5 s (the user,
    .equ FL_HALF,     5                 | 2026-10-30), its phase toggling every 5 ticks: 3 inverted /
                                        | normal cycles (6 Hz)
    .equ TOAST_T,     0x460d1e6c        | stock's toast countdown, read by the UI tick 0x40056c28
    .equ SYS_Q,       0x460d17ae        | CL39b: the sys task's queue (keys, the UI tail run there; prio 1)
    .equ KPOST,       0x40000c3c        | CL39b: kernel post(queue, msg) -- from a task only (CLAUDE.md)
    .equ UITICK_RES,  0x40056c2e       | after `move.l 0x460d1e6c,%d0` (stock's beq follows)
    .equ CL_BLINK,    30                | the flash period: stock's trig LED tick (0x400340e4, period 30)
                                        | flash: its trig tick gives a locked trig's green die 3 ticks
                                        | every period, so the red trig blinks yellow
    .equ CUE_TRK,     0x40083dc4        | stock [CUE] + TRACK: cue toggle
    .equ TRK_SELECT,  0x40083bf8        | (t 0..7): select track t on the side you are on (the TRACK
                                        | release's 0x40083e40 calls it)
    .equ RSETUP_WIN,  0x460d10cc        | the Recording Setup menu's window (0 = closed; opener 0x4002fec4)
    .equ ARM_REC,     0x400834d8        | stock ARM REC TRK (TRACK + [YES]), DISARM REC TRK (+ [NO])
    .equ DISARM_REC,  0x40083488
    .equ SEL_PEND,    0x460fab44        | a TRACK press's "select on release" (0x40083e40 tests + clears it)
    .equ HELD_TRK,    0x460fab40        | held TRACK keys, bit t (stock's TRACK press / release)
    .equ LAYERS_HEAD, 0x460d165c        | the keymap layer chain: base first, then each pushed layer
    .equ TOAST,       0x4005a2b8        | (text, dur): stock's block toast (legal from a key handler)
    .equ HK_TRK,      32                | CL47: cl_hkeys' bit for any TRACK key held
    .equ TOAST_DUR,   0x30              | stock's standard duration
    .equ SCLK,        0x4610757c        | the audio engine's time accumulator: ~127 M units / s
                                        | (2880 per sample at 44.1 kHz, measured in the emulator)
    .equ TEXT_EDIT,   0x4007e664        | (maxchars, title, buf, layout, done_cb(confirmed)): stock's name
                                        | editor (RENAME PART, project naming: layout 0 = the full one);
                                        | its window is prio 5, so the Clyps view (3) stays under it.
                                        | maxchars = the characters it lets you type: the cursor stops at
                                        | maxchars - 1 (0x4007e57e), and [YES] writes maxchars + 1 bytes
                                        | back (0x4007e3a4; RENAME PART: 6 into 7-byte names)
| names on the card: per bank, <project>/clypsNN.work and clypsNN.strd (NN 01..16), kept in step
| with stock's own bankNN.work / .strd -- written, copied, restored, deleted and exported with them.
| All of it runs in stock's project worker task (0x4008445c, prio 1), where stock does its own bank
| file I/O; every error of ours is swallowed, never stock's result. Facts: research 2026-10-27
| (scope §10.2).
    .equ FOPEN,       0x40016864        | (h, path, mode, buf, bufsize) -> 1 / < 0 (-12 missing)
    .equ FREAD,       0x40016564        | (h, dst, n) -> 1 / 0 EOF / < 0
    .equ FWRITE,      0x400166b8        | (h, src, n) -> 1 / < 0
    .equ FCLOSE,      0x4001677c        | (h) -> 1 / < 0; "w": the file gets exactly what was written
    .equ FCOPY,       0x40016388        | (dst, src, allow_empty) -> 1 / -12 src missing; unlinks dst
    .equ FS_SIZE,     0x46c8241e        | -> size(fd)
    .equ FS_UNLINK,   0x46c82432        | -> unlink(path)
    .equ PROJDIR,     0x40025230        | (0, 0) -> "<set>/<project>" (a static buffer: use at once)
    .equ FBUF,        0x460a8f60        | the worker's 64 KB file buffer (free at our hook points)
    .equ FBUFSZ,      4096
    .equ S_R,         0x400b3289        | "r"
    .equ S_W,         0x400b328b        | "w"
    .equ DEL_ONE,     0x4008ec08        | DELETE PROJECT's own (file), a1 = its context: unlink if present
    .equ EXP_ONE,     0x4009115c        | EXPORT TO SET's own (src, dst, set, name, required, cb)
    .equ NF_SIZE,     8+256*10          | "CLYP", u16 version 1, u16 256, then 256 names of 10 B
    .equ NAME_W,      10                | a sequence name: 9 characters + NUL (9 x 4 - 1 = 35 px: the
                                        | 37 px a slot has after its number)
    .equ BANKS_RESUME,0x400905dc        | the masked bank loader 0x400905d4(ctx, mask, ...) after its
                                        | `lea -328(sp),sp ; movem.l d2-d7/a2-a6,(sp)` (8 B)
    .equ SRAM_RESTORE,0x4000fbb4        | (bank): the SRAM mirror -> RAM (power-on resume: the
                                        | current bank's unsaved edits; one caller 0x40025808)
    .equ BANKSZ,      0x95048           | one bank's ORIGINALS: its 16 slabs + its 4 working Parts (PART_OFF +
                                        | 4 * PARTSZ; the live bank's SAVE PART copies, flags and names after
                                        | them are never read from a snapshot: 405 KB less, the user 2026-11-04)
    .equ RESET_BANKS, 0x4000fd34        | (flag): every bank to defaults (bank 0 init, copied over 1..15)
    .equ CL_MAGIC,    0x434c5950        | 'CLYP': the DRAM part is loaded (cl_magic)
| sources other than a slot: the bank byte of a cue / provenance code (bank << 8 | pattern)
    .equ SRC_ORIG,    0xfd              | the track's original (the load snapshot) on the playing pattern
    .equ SRC_SAVED,   0xfe              | the track's saved sequence
    .equ SRC_CARD,    0xfc              | the track as saved on the card (staged: RQ_SLAB / RQ_PART, clyps_reload.s)

| ---- the view's geometry (window-local, y = 0 is the bottom row; text occupies y..y+4). Measured
| in the emulator by rendering stock's own compositor output (tools/clyps_render.py).
    .equ WIN_W,       112               | screen columns 8..119: on stock's own border lines
    .equ WIN_H,       64                | (the main playback window's and ATTR's), the user's spec
    .equ WIN_DX,      -1                | x = (128 - 112) / 2 + 1 - 1 = 8
    .equ FONT_S,      0x400ba876        | the interface font: 3 px glyphs, 1 px apart, 5 rows
    .equ FONT_WTAB,   0x400c246a        | ... its width table, one byte per character code
    .equ DIGIT_W,     4                 | digit advance
    .equ ROW_PITCH,   6                 | 5 px text + 1 px between rows (2 px tried and dropped by the
                                        | user, 2026-10-27)
    .equ HDR_Y,       57                | header: lit band 55..63 (63 = the border), text 57..61:
                                        | two lit rows above and below the inverted text
    .equ BODY_TOP,    54                | the rows' field: y 1..54 (border at 0, band from 55)
    .equ ROW0_Y,      46                | row r text at 46 - 6r: the 47-row block 4..50, centred in
                                        | 1..54 (4 rows above, 3 below: the field is odd by one); a bar /
                                        | box (text +- 1) stays inside the field (cl_bary clips anyway)
| The cells (the user, 2026-10-27; "full span" 2026-11-07), x from the frame (0) to the right: 1 px, the
| bar / box edge (2), the arrow's point (3), 1 px, the "edited" x (5..7), 1 px, the slot number (column 1
| has only single digits: x 9), the label (up to 35 px: a 9-character name), the edge (52); 2 px; column 2's
| edge (55), point (56), 1 px, x (58..60), 1 px, numbers (62..68), label, edge (109), 1 px, the frame (111).
| Per column (cl_colx): the 2-digit number field's x, the bar / box edges, the x's x.
    .equ EMP_DX,      12                | "---" (11 px) centred in the 35 px label: places 4..6
    .equ SUM_GAP,     2                 | the number field (2 x DIGIT_W) + 2 = the label at col + 10
    .equ BOX_R,       109               | a dark header box's right column (text ends at 107)
    .equ LOADP_A,     21                | "LOAD: " advance (20 px + 1)

| Two sections, linked together (tools/build_clyps.py): `.text` = the ROM part in the classic cave
| (the sequencer-tick code -- phase D, the wrap body -- and the cue state it touches: ISR code
| stays out of DRAM, build_kyoti.py's policy); `.dram` = everything else (the UI task's handlers,
| the view, the grid, the keymap / LED layers), linked at the arena reserve and carried by the
| boot loader (tools/dram/). The buffers (CL_BSS_SIZE) follow `.dram`'s end, uninitialised.
| Calls between the two are absolute (jsr / lea abs.l): a pc-relative branch across them fails
| the link (R_68K_PC16 overflow), so nothing slips through.
| CLYPS_ALLDRAM (KYOTI, scope §1.10): the ROM part goes to `.dram` too -- KYOTI's caves are full, and
| DRAM is in place before any hook can run (the loader runs from the boot site 0x4000050c, before
| the tasks, the UI and the sequencer start; DIRECT JUMP's phase-D hook ran from DRAM on the
| unit in OBKYOTI6-12, caves.md §5).
| CL_OCTABAM (octabam-modules/clyps): the octabam form -- one DRAM unit in octabam's platform runtime, linked
| with every other module's (`-Ttext`): `.dram` is `.text` there. DIRECT JUMP KYOTI is another unit of that link
| (CLYPS requires it): its entries are weak references the link binds (unbound, 0, only in the author's
| reference link). The buffers are octabam's DramRegion `cl_bss`. STORE (a required module) holds Part save,
| the masked bank load and the power-on bank restore: Clyps is its client there (cl_st_*). With
| BLACKPYRAMIDS_303 in the remix (CL_BP) Clyps makes V1.8BC's two calls into it, weak references as DIRECT
| JUMP's. Nothing here changes a byte of the standalone or KYOTI images.
    .macro DRAMSEC
    .ifdef CL_OCTABAM
    .text
    .else
    .section .dram,"ax"
    .endif
    .endm
    .ifdef CL_OCTABAM
    .weak   dj_land, dj_toggle, dj_state, DJ_MODE, cl_bss
    .equ    DJ_LAND,  dj_land
    .equ    DJ_TOGGLE, dj_toggle
    .equ    DJ_STATE, dj_state
    .equ    CL_DJMODE, 1
    .global cl_st_partsaved, cl_st_loadmask_pre, cl_st_loadmask_post, cl_st_fromcs1, cl_tsy, cl_tsn
    .ifdef CL_BP                        | BLACKPYRAMIDS_303 in the remix (its manifest's select): V1.8BC's two calls
    .weak   bp_refuse_load, bp_uitail   | one BLKPYRAMD per core on FULL loads; its UI-tail net (an Override there)
    .equ    BP_CLASH, bp_refuse_load
    .equ    BP_UITAIL, bp_uitail
    .endif
    .weak   mc_admit_track              | HOOKS: every present machine's admit check for a track of a Part' (cl_mcgate; 0: no limit)
    .weak   mc_all_sigs                 | HOOKS: every machine signature the remix signs a track with (cl_ismc)
    .global cl_mc_after                 | the machines' counts ask it (octabam #1364 item 4, #1387)
    .equ    CL_GATE, 1                  | the load gate (cl_bpgate): the machines' limits always, BP's with CL_BP
    .else
    .ifdef DJ_MODE
    .equ    CL_DJMODE, 1                | DIRECT JUMP's mode word, when the image has it
    .endif
    .ifdef BP_CLASH                     | KYOTI V1.8BC: the load gate is BLACKPYRAMIDS_303's alone
    .equ    CL_GATE, 1
    .endif
    .endif
    .macro ROMSEC
    .ifdef CLYPS_ALLDRAM
    DRAMSEC
    .else
    .text
    .endif
    .endm
    .macro FWDCHK                       | a menu over Clyps: this key is the base keymap's (cl_under)
    jsr     cl_under
    tst.l   %d0
    bne.w   cl_fwdbase
    .endm
    .macro STKRST                       | a Clyps action press ends stock's CLEAR / PASTE undo (cl_stkrst)
    jsr     cl_stkrst
    .endm
    .global cl_ptn, cl_bankp, cl_bankr, cl_land, cl_uitail, cl_wrap, cl_projload, cl_rstall, cl_creset, cl_psv
    .global cl_yes, cl_no
    .global cl_hwrite, cl_hstorep, cl_hstoreb, cl_hrestp, cl_hrestb, cl_hdel, cl_hexp, cl_hsan
    DRAMSEC

| ================================================================ detours
| [PTN] key handler 0x4005a044 (press, release, hold). Replaces 6 B:
|   move.l 8(sp),%d0 ; moveq #1,%d1
| A press with [BANK] held enters Clyps; everything else is stock's (inside Clyps only the chord's
| own [PTN] reaches here: PTN_CONSUMED makes its release a teardown).
cl_ptn:
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.b   cp_stock                    | (release, hold)
    tst.l   BANK_HELD                   | [BANK] held: [PTN] completes the chord
    beq.b   cp_stock
    tst.b   cl_open
    bne.b   cp_stock
    jsr     cl_gate
    tst.l   %d0
    beq.b   cp_stock
    pea     1                           | 1 = [BANK] came first: undo its press
    jsr     cl_enter
    addq.l  #4,%sp
    rts                                 | stock's press never runs
cp_stock:
    move.l  8(%sp),%d0
    moveq   #1,%d1
    jmp     PTN_RESUME

| [BANK] press handler 0x4007af80. Replaces 6 B: tst.l 0x460e73bc
| With [PTN] held: enter Clyps. Otherwise stock's press WITHOUT its window: SELECT BANK opens on the
| release of a plain tap (the user, 2026-10-29; RELOAD_FROM_PROJECT's inversion, patch_reload3.s
| rl3_bank_show / rl3_bank_rel), so a chord begun with [BANK] flashes no window.
cl_bankp:
    tst.l   PTN_HELD
    beq.b   cb_def
    tst.b   cl_open
    bne.b   cb_def
    jsr     cl_gate
    tst.l   %d0
    beq.b   cb_def
    clr.l   -(%sp)                      | 0 = [PTN] came first: nothing to undo
    jsr     cl_enter
    addq.l  #4,%sp
    rts                                 | no SELECT BANK, no [BANK] layers
cb_def:
    moveq   #1,%d0
    move.b  %d0,cl_bkdef
    bra.w   cl_bkdefer

| [BANK] release handler 0x4007b3e0. Replaces 8 B: moveq #2,d0 ; cmp.l 0x460e73c6,d0. A release
| of a deferred press (cl_bankp) finishes it (cl_bkrel); otherwise stock's.
cl_bankr:
    tst.b   cl_bkdef
    beq.b   cl_bankr_stock
    clr.b   cl_bkdef
    moveq   #0,%d1                      | no arrows paged (outside Clyps)
    bra.w   cl_bkrel
cl_bankr_stock:
    moveq   #2,%d0
    cmp.l   BANK_SEL,%d0
    jmp     BANKR_RESUME

| cl_bkdefer: stock's [BANK] press (0x4007af80 and its tail 0x4007af30) without SHOW_WIN: the overlay
| that makes the trigs pick a bank IS pushed. SHOW_WIN would first have dismissed whatever SELECT
| window is up (its onClose pops its layers): done here.
cl_bkdefer:
    tst.l   BANK_LATCH
    seq     %d0
    andi.l  #1,%d0
    move.l  %d0,BANK_TAP                | a second tap on a latched SELECT BANK closes it
    jsr     DISMISS
    clr.l   BANK_SEL
    clr.l   BANK_PICK
    clr.l   BANK_LATCH
    pea     BANK_LAYER
    jsr     LAYER_PUSH
    pea     BANK_LEDL
    jsr     LED_PUSH
    clr.l   (%sp)
    jsr     LED_PAINT
    addq.l  #8,%sp
    rts

| cl_bkrel (d1 = 1: the arrows paged during the hold): finish a deferred [BANK] gesture. Something
| picked on the grid -> stock's own release; paged -> just the overlay off; a plain tap -> SELECT
| BANK now, latched as stock's release latches it; the tap that closes a latched one -> overlay off.
cl_bkrel:
    tst.l   BANK_SEL
    bne.w   cl_bankr_stock
    tst.l   %d1
    bne.b   br_tear
    tst.l   BANK_TAP
    beq.b   br_tear
    pea     BANK_TEARDOWN
    clr.l   -(%sp)
    pea     0xf0
    pea     BANK_TITLE
    jsr     SHOW_WIN
    lea     16(%sp),%sp
    moveq   #1,%d0
    move.l  %d0,BANK_LATCH
    jmp     WIN_STICKY
br_tear:
    jmp     BANK_TEARDOWN

| ================================================================ entering / leaving
| d0 = 1 when Clyps may open now
cl_gate:
    moveq   #0,%d0
    tst.l   ARR_ACT
    bne.b   cg_no
    tst.l   POPUP
    bne.b   cg_no
    moveq   #1,%d0
cg_no:
    rts

| cl_enter(bankfirst). Clyps opens on the bank of the pattern you are on (its slot highlighted).
cl_enter:
    tst.l   4(%sp)
    beq.b   ce_noundo
    move.l  WIN_SLOT,%d0
    beq.b   ce_tear
    move.l  WIN_ONCLOSE,%d0
    cmpi.l  #BANK_TEARDOWN,%d0
    bne.b   ce_tear
    jsr     DISMISS                     | closes SELECT BANK; its onClose pops the layers
    bra.b   ce_noundo
ce_tear:
    jsr     BANK_TEARDOWN               | no window: pop the layers it pushed directly
ce_noundo:
                                        | C2-AB (the author, 2026-11-30): the opening chord still held, [YES] and the
                                        | trigs work at once (C2-O's cl_qopen gone): chord + trig = that card pattern
    moveq   #2,%d0
    move.l  %d0,BANK_SEL                | [BANK] release -> dismiss (nothing up: no-op)
    moveq   #1,%d0
    move.l  %d0,PTN_CONSUMED            | [PTN] release -> teardown only
    clr.b   cl_bkdef                    | the chord's [BANK]: its release is stock's (BANK_SEL 2)
    clr.b   cl_ptfwd
    clr.b   cl_bkfwd
    jsr     cl_vplay                    | CL40 (the user, 2026-11-21): the view opens on the playing pattern's bank
                                        | (CL44: first -- a track without arrows gets them on a box in that view)
    jsr     cl_trk                      | the active track's own pre-select arrows (cl_pre, the user,
    move.l  %d0,-(%sp)                  | 2026-11-06), else the box on its sequence (2026-11-04)
    jsr     cl_pload
    tst.l   %d0
    bne.b   ce_ph
    jsr     cl_boxhome
ce_ph:
    move.l  (%sp)+,%d0
    move.b  %d0,cl_lastt
    moveq   #0,%d0                      | the pattern you are on at the open (cl_uitail: a later change
    move.b  PLAY_BANK,%d0               | moves the view, not one made while Clyps was closed)
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    move.w  %d0,cl_lastp
    clr.b   cl_wassu                    | CL36: a SETUP open now closes with our WIN_NEW (prio 0 evicts it): noted
    movea.l 0x400bcd14,%a0
    tst.l   8(%a0)
    beq.b   ce_nsu
    moveq   #1,%d0
    move.b  %d0,cl_wassu
ce_nsu:
    pea     cl_close                    | close_cb: eviction lands in the same teardown
    pea     PRIO
    clr.l   -(%sp)                      | dy
    pea     WIN_DX
    pea     WIN_H
    pea     WIN_W
    jsr     WIN_NEW
    lea     24(%sp),%sp
    move.l  %d0,cl_win
    beq.b   ce_fail                     | all 5 window slots busy: stay out of Clyps
    moveq   #1,%d0
    move.b  %d0,cl_open
    clr.w   cl_grp                      | no group (scope §1.9)
    clr.b   cl_uok                      | CLYPS 2: nothing to undo at the open
    clr.b   cl_uswp                     | C2-AB: no switch of one on its way either
    jsr     cl_uwqoff
    clr.b   cl_unew
    clr.b   cl_uredo
    clr.b   cl_undop
    clr.b   cl_cuh
    jsr     cl_gupd
    jsr     cl_flstop
    clr.b   cl_hov                      | CL45: a fresh view, the usual header
    pea     cl_layer
    jsr     LAYER_PUSH
    pea     cl_led
    jsr     LED_PUSH
    addq.l  #8,%sp
    jsr     cl_refresh
ce_fail:
    rts

| the one teardown: [NO] AND the window's close_cb (eviction). Nothing else closes Clyps (the
| user, 2026-10-27). Idempotent; stock never clears a slot's close_cb, so it may be called again.
cl_close:
    tst.b   cl_open
    beq.w   cc_out
    moveq   #0,%d0                      | CL42: the screen's arrows into their track's record (the open loads them)
    move.b  cl_lastt,%d0
    jsr     cl_psave
    clr.b   cl_open
    clr.b   cl_pkw                      | CL36: no deferred return
    jsr     cl_showunder                | CL37: a SETUP hidden under ours back on screen
    tst.b   cl_pk                       | CL35: closed mid-peek -- Clyps' encoder list back in its layer (popped below)
    beq.b   cc_npk
    clr.b   cl_pk
    lea     cl_encs,%a0
    move.l  %a0,cl_layer+8
cc_npk:
    clr.w   cl_grp                      | the group ends with Clyps: the tab and the LED colours
    jsr     cl_gupd                     | go back to the active track
    jsr     cl_flstop
    clr.b   cl_hov                      | CL45: no execution header left behind (cl_hovtick)
    tst.l   cl_win
    beq.b   cc_nowin
    pea     cl_win
    jsr     WIN_DEL                     | destroys, RDRAW = 1, cl_win = 0
    addq.l  #4,%sp
cc_nowin:
    pea     cl_layer
    jsr     LAYER_POP
    pea     cl_led
    jsr     LED_POP
    clr.l   (%sp)
    jsr     LED_PAINT                   | slot 0 back to whatever is underneath
    moveq   #7,%d0
    move.l  %d0,(%sp)
    jsr     LED_PAINT                   | and the page LEDs (stock's step indicator)
    addq.l  #8,%sp
    moveq   #1,%d0
    move.l  %d0,RDRAW
cc_out:
    rts

| ================================================================ keymap handlers
| The highlight (inverted bar) = the pattern you are on, in its bank; it moves only when the pattern
| changes. The select box (1 px frame) = what a [YES] loads: (cl_sbank, cl_cur), cl_cur 16 = ORIG.
| [BANK] held: the arrows page the shown bank instead (the slot selector rests).

| bank paging: d0 = +1 / -1. A [BANK] pressed in Clyps that pages opens no SELECT BANK on release.
cl_page:
    moveq   #1,%d1
    move.b  %d1,cl_bkused
    move.l  %d0,-(%sp)
    jsr     cl_flstop
    move.l  (%sp)+,%d0
    moveq   #0,%d1
    move.b  cl_bank,%d1
    add.l   %d0,%d1
    andi.l  #15,%d1
    move.b  %d1,cl_bank
    jsr     cl_pfollow
    bra.w   cl_refresh

| cl_vplay: the view to the playing pattern's bank, the arrows with it (CL40: opening Clyps, the user 2026-11-21 --
| was the arrows' / the box's bank). Only there: CL42 (the user) the view moves only when you page or open Clyps. Uses d0.
cl_vplay:
    move.b  PLAY_BANK,%d0
    move.b  %d0,cl_bank
|   fall through
| cl_pfollow: the view went to another bank -- the arrows go with it, on the same slot number (the user,
| 2026-11-13). Their state goes along: tucked under the box in their bank, they show in another (the box is
| not there) and tuck again back home; moved meanwhile (cl_pshow), they show wherever. None: nothing.
| Uses d0.
cl_pfollow:
    move.b  cl_bank,%d0                 | CLYPS 2: the arrows are always shown, in the bank viewed
    move.b  %d0,cl_sbank
    rts

| UP 0x33 / DOWN 0x20: the box through 1..16 -> ORIG -> 1, wrapping, auto-repeat (hold events).
| A move made in another bank than the box's brings the box into the shown bank (same slot).
| [BANK] held: UP = previous bank, DOWN = next bank. [PTN]+[BANK] held: the box moves (C2-AB, the author 2026-11-30:
| CL43's "the chord held, arrows do nothing" gone; only [BANK] alone pages).
cl_k_ud:
    FWDCHK
    STKRST
    tst.l   8(%sp)
    beq.b   ku_out
    tst.l   BANK_HELD
    beq.b   ku_sel
    tst.l   PTN_HELD                    | C2-AB: [PTN]+[BANK] held -- the box moves, as with nothing held
    bne.b   ku_sel
    moveq   #1,%d0
    move.l  4(%sp),%d1
    cmpi.l  #0x33,%d1
    bne.w   cl_page
    moveq   #-1,%d0
    bra.w   cl_page
ku_sel:
    moveq   #16,%d0                     | 16 slots (no ORIG entry since 2026-11-02: your own slot is it)
    movea.l %d0,%a1                     | a1 = entries in the cycle
    moveq   #0,%d0
    move.b  cl_cur,%d0
    move.l  4(%sp),%d1
    cmpi.l  #0x33,%d1
    bne.b   ku_down
    tst.l   %d0                         | UP = previous
    bne.b   ku_prev
    move.l  %a1,%d0
ku_prev:
    subq.l  #1,%d0
    bra.b   ku_set
ku_down:
    addq.l  #1,%d0
    cmpa.l  %d0,%a1
    bne.b   ku_set
    moveq   #0,%d0
ku_set:
    move.b  %d0,cl_cur
    jsr     cl_flstop
    move.b  cl_bank,%d0                 | CL40: the shown bank first -- cl_pshow saves the track's record (it kept
    move.b  %d0,cl_sbank                | the bank the arrows came from)
    jsr     cl_pshow
    jsr     cl_draw
    clr.l   -(%sp)
    jsr     LED_PAINT                   | the yellow box LED follows
    addq.l  #4,%sp
ku_out:
    rts

| LEFT 0x34 / RIGHT 0x21: the box to the same row of the other column (1 <-> 9 ... 8 <-> 16; no wrap: LEFT
| in the left column / RIGHT in the right one do nothing, CL34);
| nothing on ORIG. [BANK] held: LEFT = previous bank, RIGHT = next bank ([PTN]+[BANK]: the box moves, C2-AB).
cl_k_lr:
    FWDCHK
    STKRST
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.w   kl_out
    tst.l   BANK_HELD
    beq.b   kl_sel
    tst.l   PTN_HELD                    | C2-AB: as cl_k_ud
    bne.b   kl_sel
    moveq   #1,%d0
    move.l  4(%sp),%d1
    cmpi.l  #0x34,%d1
    bne.w   cl_page
    moveq   #-1,%d0
    bra.w   cl_page
kl_sel:
    moveq   #0,%d0                      | CL34 (the user, 2026-11-13): no wrap -- LEFT only from the right column,
    move.b  cl_cur,%d0                  | RIGHT only from the left one; at the edge nothing happens
    move.l  4(%sp),%d1
    cmpi.l  #0x34,%d1
    bne.b   kl_r
    cmpi.l  #8,%d0
    bcs.b   kl_out
    subq.l  #8,%d0
    bra.b   kl_set
kl_r:
    cmpi.l  #8,%d0
    bcc.b   kl_out
    addq.l  #8,%d0
kl_set:
    move.b  %d0,cl_cur
    jsr     cl_flstop
    move.b  cl_bank,%d0                 | CL40: the shown bank first -- cl_pshow saves the track's record (it kept
    move.b  %d0,cl_sbank                | the bank the arrows came from)
    jsr     cl_pshow
    jsr     cl_draw
    clr.l   -(%sp)
    jsr     LED_PAINT
    addq.l  #4,%sp
kl_out:
    rts

| TRIG 1-16 (codes 0x00..0x0f): the box to that slot of the shown bank, and load it (cued while
| running). [BANK] held: nothing yet (stock's bank select inside Clyps is the next step).
cl_k_trig:
    FWDCHK
    STKRST
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.w   kt_out
    tst.l   BANK_HELD                   | [BANK] held alone (from the chord that opened Clyps):
    beq.w   kt_go                       | nothing; with [PTN] too: the pattern reload
    tst.l   PTN_HELD
    beq.w   kt_out
    moveq   #0,%d0                      | CL41 (the user, 2026-11-21): pattern N of the bank SHOWN, from the card
    move.b  cl_bank,%d0                 | (was the playing bank's) -- not one stock refuses ("BANK UNAVAILABLE",
    move.l  #BANKSTRIDE,%d1             | 0x4007b30c, the status cl_ptnbank reads)
    muls.l  %d0,%d1
    movea.l %d1,%a0
    adda.l  #BLOB+0x9b336,%a0
    tst.l   (%a0)
    bne.w   kt_out
    lsl.l   #8,%d0
    moveq   #15,%d1
    and.l   4(%sp),%d1
    or.l    %d1,%d0                     | d0 = bank << 8 | N
| kt_card (d0 = bank << 8 | N): that pattern from the card -- the chord + trig, and the chord + [YES] for the pattern
| you are on (kp_pat)
kt_card:
    move.l  %d0,-(%sp)                  | CLYPS 2: the pattern you are on: an undo point; C2-AB: another pattern too
    moveq   #0,%d1                      | (its switch: cl_uswl)
    move.b  PLAY_BANK,%d1
    lsl.l   #8,%d1
    move.b  ACT_PAT,%d1
    cmp.l   %d1,%d0
    bne.b   kc_sw
    jsr     cl_uplay
    bra.b   kc_nj
kc_sw:
    moveq   #U_SWW,%d1                  | C2-AB: another pattern -- a switch load, an undo point once it lands
    jsr     cl_uswl
kc_nj:
    move.l  (%sp)+,%d0
    clr.l   -(%sp)                      | (no track)
    move.l  %d0,-(%sp)                  | bank << 8 | N
    pea     RQ_PTN
    jsr     cl_rlreq
    move.l  4(%sp),%d0                  | CL40: the pattern's slot flashes, as every load's
    lea     12(%sp),%sp
    jsr     cl_flcode
    moveq   #HOV_PPTN,%d0               | "PTN LOAD: PROJECT" for a toast's time (C2-AE, the author: no toast for a
    jsr     cl_hset                     | pattern from the card, as for every pattern load)
    bra.w   cl_refresh                  | (CLYPS 2: Clyps stays open, however the chord began)
kt_go:
    tst.l   PTN_HELD                    | CL43 (the user, I5): [PTN] alone held + trig is always stock's pattern
    beq.b   kt_slot                     | pick (e.g. the chord opened Clyps, [BANK] let go first): its [PTN] +
    tst.l   FUNC_HELD                   | (CLYPS 2: [FUNC]+[PTN] + trig = that pattern as originally loaded)
    bne.w   kt_orig
    moveq   #1,%d0                      | trig handler, of the bank shown (cl_ptfwd: CL39c's splices; C2-AB: its undo
                                        | point, cl_ptnpick)
    move.b  %d0,cl_ptfwd
    move.l  8(%sp),-(%sp)
    move.l  8(%sp),-(%sp)
    jsr     0x40056b2c
    addq.l  #8,%sp
    clr.b   cl_ptfwd
    rts
kt_slot:
    jsr     cl_uplay                    | CLYPS 2: for the undo
    move.l  4(%sp),%d0                  | an execution: the active track takes the trig's slot, every other
    andi.l  #15,%d0                     | member its own (cl_exec; the user, 2026-11-06)
    move.l  %d0,-(%sp)
    jsr     cl_exec
    addq.l  #4,%sp
    bra.w   cl_refresh
| CLYPS 2 (the author, 2026-11-25): [FUNC]+[PTN] (either first) + trig N = pattern N of the bank shown as originally
| loaded, in one gesture: the pattern you are on = ORIG PTN (in place, kp_orig); another = a pattern change to it with
| its originals put back (cl_origpat: the card's pattern reload of it, the originals as the source). Not a bank stock
| refuses, nor one without its originals. Nothing on [PTN]'s release (no SELECT PATTERN).
kt_orig:
    moveq   #1,%d0
    move.l  %d0,PTN_CONSUMED
    moveq   #0,%d0
    move.b  cl_bank,%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d0,%d1
    movea.l %d1,%a0
    adda.l  #BLOB+0x9b336,%a0
    tst.l   (%a0)                       | stock's "BANK UNAVAILABLE" (as the chord + trig)
    bne.b   kt_out
    move.w  cl_snapok,%d1
    btst    %d0,%d1
    beq.b   kt_out                      | no originals for that bank
    moveq   #15,%d1
    and.l   4(%sp),%d1                  | d1 = N
    cmp.b   PLAY_BANK,%d0
    bne.b   kto_go
    cmp.b   ACT_PAT,%d1
    beq.w   kp_orig                     | the pattern you are on
kto_go:
    move.l  %d0,-(%sp)
    lsl.l   #8,%d0
    or.l    %d1,%d0
    move.l  %d0,-(%sp)                  | 0(sp) = bank << 8 | N
    move.l  (%sp),%d0                   | C2-AB: a switch load (its originals), an undo point once it lands
    moveq   #U_SWW,%d1
    jsr     cl_uswl
    jsr     cl_uwi                      | ... W keeps the Part cl_origpat overwrites (cl_pwrite)
    jsr     cl_uset
    move.l  %a0,cl_pwx
    move.l  4(%sp),%d0
    moveq   #15,%d1
    and.l   (%sp),%d1
    jsr     cl_origpat                  | d0 = bank, d1 = N
    move.l  (%sp),%d0
    addq.l  #8,%sp
    jsr     cl_flcode                   | its slot flashes; its cue then blinks (stock's pending pattern)
    bra.w   cl_refresh
kt_out:
    rts

| [YES]: load the box's entry (a slot of its bank, or ORIG: restore); Clyps stays. The [PTN]+[BANK]
| chord held -> nothing: DIRECT JUMP must not toggle there (the user, 2026-10-25). [PTN]+[YES]
| ([PTN] held, [BANK] not) -> DIRECT JUMP's toggle in an image that has it (--defsym DJ_TOGGLE=
| its entry), nothing here; never a load. [FUNC]+[YES] -> save (§1.6).
cl_k_yes:
    FWDCHK
    STKRST
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.b   ky_out                      | [FUNC]+[YES]: the same, FULL (cl_exec reads cl_fn)
    tst.l   PTN_HELD
    beq.b   ky_noptn
    tst.l   BANK_HELD                   | CLYPS 2 (the author, 2026-11-27: back, after C2-8 removed them): the chord +
    bne.w   kp_pat                      | [YES] = the playing pattern from the card, [FUNC]+[PTN]+[YES] = it as loaded
    tst.l   FUNC_HELD                   | (ORIG PTN) -- whichever bank is in view (its trig acts on the bank shown)
    bne.w   kp_orig
.ifdef DJ_TOGGLE
    jmp     DJ_TOGGLE                   | [PTN]+[YES]: DIRECT JUMP on / off (a tail call: our
.endif                                  | (keycode, event) are its arguments, in place)
    rts
ky_noptn:
    jsr     cl_uplay                    | CLYPS 2: for the undo
    pea     -1                          | an execution: each target its arrows, else its select box, else
    jsr     cl_exec                     | its original (cl_exec; the user, 2026-11-06)
    addq.l  #4,%sp
    bra.w   cl_refresh
ky_out:
    rts

| [NO]: close Clyps (the only key that does). [FUNC]+[NO]: a cue waiting -> cancel it, else undo / redo (cl_fnno).
| C2-AI (the author, 2026-12-03): with the Multi showing, [NO] alone hides it, as a [CUE] tap does (its members
| remembered, cl_gsave; [CUE] brings it back), and Clyps stays open: a second [NO] closes it. [CUE] held: nothing.
cl_k_no:
    STKRST
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.b   kn_out
    tst.b   cl_fn
    bne.w   cl_fnno                     | CLYPS 2: [FUNC]+[NO] = undo the last load (C2-AB: a cue waiting -- cancel it)
    tst.b   cl_cuh
    bne.b   kn_out
    tst.w   cl_grp
    beq.w   cl_close
    clr.w   cl_grp                      | the Multi showing: hidden (remembered), as kq_rel's tap
    jsr     cl_flstop
    jsr     cl_gupd
    bra.w   cl_draw
kn_out:
    rts

| cl_fnno ([FUNC]+[NO] in Clyps; C2-AB, the author 2026-11-30): a cue waiting -> it is cancelled (cl_cancel), and
| never an undo / redo then; nothing to cancel -> the undo / redo (cl_undo). DIRECT JUMP on: always the undo / redo.
cl_fnno:
    jsr     cl_cancel
    tst.l   %d0
    beq.w   cl_undo
    rts

| cl_cancel -> d0 = the things cancelled (0: none, nothing done). What waits for a cued point -- never what lands
| legato (in place at a track's next step: ORIG / temp / card track loads, a card or ORIG reload of the pattern you are
| on, an undo / redo; DIRECT JUMP on: every cue lands so, nothing is cancelled):
|   * the tracks' cued loads (cl_inst 0: CHAIN AFTER / the master wrap), single or Multi; a together landing only
|     whole (every member cued so: its flags go with it);
|   * a pattern switch cued (stock's [PTN] + trig, Clyps' card / ORIG / current load of another pattern, an undo /
|     redo of one): stock's own cancel (the playing pattern cued, the chain off); the pattern a load wrote is put back
|     as it was (cl_uxcancel, the author: never found changed later);
|   * a card read of another pattern not done: voided (cl_cardvoid -- a stale read writes nothing, switches nowhere).
| Toast "CUE CANCELLED" (one: a track, a pattern) / "CUES CANCELLED". The undo is untouched: a cued load becomes
| the undo only when it lands (cl_ucommit), so the one whose cues went is no undo. Keeps d2-d7/a2-a6.
cl_cancel:
    move.l  #0xffff,%d0                 | every track, and the pattern side
    moveq   #1,%d1
    bra.b   cx_go
| cl_cxtrk (d0 = the tracks) -> d0 = the count: only those tracks' waiting cues, no pattern side (C2-AD, cl_exec:
| a press of what the active track plays cancels a Multi's cues whole). Toast as cl_cancel. Keeps d2-d7/a2-a6.
cl_cxtrk:
    moveq   #0,%d1
cx_go:
.ifdef CL_DJMODE
    tst.l   DJ_MODE
    beq.b   cx_dj
    moveq   #0,%d0
    rts
cx_dj:
.endif
    lea     -20(%sp),%sp
    movem.l %d2-%d6,(%sp)
    move.l  %d1,%d6                     | d6 = the pattern side too
    move.l  %d0,%d3
    moveq   #0,%d2                      | d2 = the count
    jsr     cl_cxmask
    and.l   %d0,%d3                     | d3 = the tracks to cancel (bit t)
    moveq   #0,%d4
    move.w  cl_tog,%d4                  | a together landing: whole or not at all, counted once
    beq.b   cx_nt
    move.l  %d4,%d0
    and.l   %d3,%d0
    cmp.l   %d4,%d0
    beq.b   cx_tw
    not.l   %d4                         | a member lands in place: the landing stays, all of it
    and.l   %d4,%d3
    moveq   #0,%d4
    bra.b   cx_nt
cx_tw:
    not.l   %d0
    and.l   %d0,%d3
    addq.l  #1,%d2
cx_nt:
    move.l  %d3,%d0                     | + one per track
cx_c:
    tst.l   %d0
    beq.b   cx_cd
    move.l  %d0,%d1
    subq.l  #1,%d1
    and.l   %d1,%d0
    addq.l  #1,%d2
    bra.b   cx_c
cx_cd:
    or.l    %d4,%d3                     | d3 = every track to cancel, d4 = the together landing's
    tst.l   %d6
    beq.b   cx_np
    jsr     cl_cxpat                    | the pattern side
    add.l   %d0,%d2
cx_np:
    tst.l   %d2
    beq.w   cx_done
cx_cues:
    move.w  %sr,%d5                     | the tick must not see half of it (it preempts the UI task): masked,
    move.w  #0x2700,%sr                 | as stock's MIDI OUT writer 0x40010bc8 masks
    lea     cl_cue,%a0
    lea     cl_arm,%a1
    moveq   #0,%d0
cx_l:
    btst    %d0,%d3
    beq.b   cx_ln
    move.w  #0xffff,(%a0)
    clr.b   (%a1)
cx_ln:
    addq.l  #2,%a0
    addq.l  #1,%a1
    addq.l  #1,%d0
    cmpi.l  #16,%d0
    bne.b   cx_l
    tst.l   %d4                         | the together landing cancelled: its flags with it
    beq.b   cx_ntg
    clr.w   cl_tog
    clr.b   cl_togr
    clr.b   cl_togp
    clr.b   cl_lnkp
    clr.b   cl_lnkon
    clr.b   cl_pwhole
cx_ntg:
    move.w  %d5,%sr
    jsr     cl_count
    tst.b   cl_unew                     | the load whose cues these were: no undo of it (it never landed) --
    beq.b   cx_nun                      | the undo stays the one before (the author: a cancelled cue never
    moveq   #0,%d0                      | touches the undo)
    move.w  cl_ucm,%d0
    beq.b   cx_nun
    and.l   %d3,%d0
    cmp.w   cl_ucm,%d0
    bne.b   cx_nun
    clr.b   cl_unew
    clr.b   cl_uchg
cx_nun:
    move.l  %d2,%d0                     | the toast
    jsr     cl_cxtoast
    jsr     cl_refresh
cx_done:
    move.l  %d2,%d0
    movem.l (%sp),%d2-%d6
    lea     20(%sp),%sp
    rts

| [CUE] 0x2a in Clyps (scope §1.9): not stock's cue. While it is held the group can change ([CUE] +
| TRACK, cl_k_cuet: our sub-map cl_csub, chained after stock's 0x400bf2a0, wins) and the header
| reads MULTI; the tab and the active LED colours show the members only. Press and release.
| C2-T (the author, 2026-11-28): [CUE] toggles the Multi -- a TAP with it showing hides it: let go within CUE_TAP UI
| ticks (cl_cuht, counted by cl_uitick; [CUE]'s record has no hold events: its delay must stay the base keymap's 0)
| with nothing pressed while it was held (no TRACK, trig, arrow or [YES]: cl_cuact). A hold, or a hold with another
| key, never toggles. Pressed with it hidden, the remembered one is back (cl_gsave); none remembered: built as
| before. Its members stay remembered until a project load.
    .equ CUE_TAP,     20                | UI ticks (1/60 s): a press shorter than a third of a second is a tap
cl_k_cue:
    FWDCHK
    STKRST
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.b   kq_rel
    clr.b   cl_cuact                    | (cl_stkrst marks every other press while it is held)
    clr.b   cl_cuht
    moveq   #0,%d0
    move.w  cl_grp,%d0
    sne     %d1
    move.b  %d1,cl_cuon                 | it was showing at the press
    tst.w   %d0
    bne.b   kq_hold
    move.w  cl_gsave,%d0                | hidden: the remembered one back
    move.w  %d0,cl_grp
    beq.b   kq_hold
    jsr     cl_gtail                    | 2026-12-05: the active track a member: it stays; else the member the
kq_hold:                                | Multi was last left on (cl_grest)
    moveq   #1,%d0
    move.b  %d0,cl_cuh
    jsr     cl_gupd
    bra.w   cl_draw
kq_rel:
    tst.l   %d0
    bne.b   kq_out                      | (hold)
    clr.b   cl_cuh
    tst.b   cl_cuon
    beq.b   kq_up
    tst.b   cl_cuact
    bne.b   kq_up
    moveq   #CUE_TAP,%d0
    cmp.b   cl_cuht,%d0
    bls.b   kq_up                       | held (cl_cuht >= CUE_TAP): no toggle
    clr.w   cl_grp                      | a tap with the Multi showing: hidden (remembered)
    jsr     cl_flstop
kq_up:
    jsr     cl_gupd
    bra.w   cl_draw
kq_out:
    rts

| [CUE] held + TRACK n: track n (MIDI n + 8 on the MIDI side) in / out of the group. Press only.
| The view follows the group (the user, 2026-11-04): an added track is selected; after a removal,
| the newest remaining member on the side you are on, else the track you were on before the group
| began (same side only), else no change. Never switches sides: the screen and the device's side
| must agree. cl_gord = the members in add order (cl_gn entries, newest last).
cl_k_cuet:
    jsr     cl_under                    | a menu over Clyps: stock's [CUE] + TRACK (its sub-map 0x400bf2a0)
    tst.l   %d0
    beq.b   kcu_ours
    jmp     CUE_TRK
kcu_ours:
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.w   kcu_out
    jsr     cl_flstop
    move.l  4(%sp),%d0
    andi.l  #7,%d0
    tst.l   MIDI_MODE
    beq.b   kcu_t
    addq.l  #8,%d0
kcu_t:
    move.l  %d2,-(%sp)
    move.l  %d0,%d2                     | d2 = t
    jsr     cl_gdrop                    | t out of the add order (in again below when added)
    moveq   #0,%d1
    move.w  cl_grp,%d1
    bne.b   kcu_tg
    clr.b   cl_gn                       | the group begins: a fresh order, and where you were
    moveq   #-1,%d0                     | (2026-12-05: no member left on either side yet)
    move.b  %d0,cl_glast
    move.b  %d0,cl_glast+1
    jsr     cl_trk
    move.b  %d0,cl_gpre
kcu_tg:
    bchg    %d2,%d1
    move.w  %d1,cl_grp
    btst    %d2,%d1
    beq.b   kcu_v                       | removed
    moveq   #0,%d0
    move.b  cl_gn,%d0
    lea     cl_gord,%a0
    move.b  %d2,(%a0,%d0.l)
    addq.l  #1,%d0
    move.b  %d0,cl_gn
kcu_v:
    move.w  cl_grp,%d0                  | C2-T: remembered (cl_k_cue brings it back)
    move.w  %d0,cl_gsave
    moveq   #1,%d0
    move.b  %d0,cl_cuact                | ... and no toggle at [CUE]'s release
    jsr     cl_gview
    move.l  (%sp)+,%d2
    jsr     cl_gupd
    bra.w   cl_refresh                  | the view may have moved
kcu_out:
cl_k_nop:
    rts

| CL35 / CL36 (the user, 2026-11-14 / 15): PLAYBACK 0x22 / AMP 0x23 / LFO 0x24 / FX1 0x25 / FX2 0x26 held in Clyps = a
| peek at that page, in the mode it is in (page 1 or SETUP, as the user left it); the encoders reach it while the key is
| held; the release brings the Clyps view back. A plain press of the page already current does NOT go to stock (stock's
| 0x40055720 would toggle SETUP); another page, or a quick second press (stock's double tap: 0x400c0aac = the key,
| 0x460d5de0 <= 14), goes to stock's press 0x4005578c, which switches page / toggles SETUP. [FUNC] + a page key
| (cl_k_fpeek, our FUNC sub-map) = stock's FUNC press 0x400322f0 (SETUP <-> page 1) + the peek. The window stays
| allocated and linked; only its visible bit goes (window +32 bit 0: the compositor 0x40013ad8 skips a window without
| it). CL35 unlinked it: the window manager 0x4005829c finds a free slot by the linked bit (+32 bit 5), so a SETUP
| window opened during the peek was built INTO Clyps' window (the offset); re-creating it (CL36 draft) evicted SETUP
| (WIN_NEW(prio 0) evicts every window with prio >= 0). Opening Clyps closes an open SETUP the same way, so cl_enter
| notes it (cl_wassu / cl_wasp) and the first peek at that page opens it again (rule b). Clyps' layer lists no
| encoders meanwhile. Several page keys: back when the last is released (cl_pk). Uses d0-d1/a0-a1.
cl_k_peek:
    FWDCHK
    move.l  4(%sp),%d0
    subi.l  #0x22,%d0
    moveq   #1,%d1
    lsl.l   %d0,%d1                     | d1 = this key's bit
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    beq.b   kqpk_press
    tst.l   %d0
    beq.w   kqpk_rel
    rts                                 | a hold: nothing
kqpk_press:
    tst.l   FUNC_HELD                   | CL47c (the user on CLB16): [FUNC] held, as stock: SETUP <-> page 1 on every
    bne.w   kqf_press                   | press -- after a peek's return (cl_layer popped / pushed) the held [FUNC]'s
    bsr.w   kqpk_begin                  | sub-map no longer reached cl_k_fpeek: the press came here and only peeked
    move.l  4(%sp),%d0
    subi.l  #0x22,%d0
    lea     0x400a7280,%a0              | stock's page of the key
    move.l  (%a0,%d0.l*4),%d0
    moveq   #0,%d1
    move.b  0x46c7d8d8,%d1              | the current page
    cmp.l   %d1,%d0
    bne.b   kqpk_stock                  | another page: stock switches
    tst.b   cl_wassu                    | this page was in SETUP when Clyps opened (which closed it): open it again
    beq.b   kqpk_nsu
    clr.b   cl_wassu
    movea.l 0x400bcd14,%a0
    tst.l   8(%a0)
    bne.b   kqpk_nsu
    pea     3                           | CL38: event 3 (stock's double tap) -- 0x400322f0 opens SETUP from closed
    move.l  8(%sp),-(%sp)               | only for event 3 or with [FUNC] held (0x46c7dd26); event 1 did nothing
    jsr     0x400322f0
    addq.l  #8,%sp
    bra.b   kqpk_draw
kqpk_nsu:
    move.l  0x400c0aac,%d0
    cmp.l   4(%sp),%d0
    bne.b   kqpk_arm
    moveq   #14,%d1
    cmp.l   0x460d5de0,%d1
    bge.b   kqpk_stock                  | a quick second press: stock's double tap (SETUP <-> page 1)
kqpk_arm:
    move.l  4(%sp),%d0                  | the page as it is: arm stock's double tap only
    move.l  %d0,0x400c0aac
    clr.l   0x460d5de0
    bra.b   kqpk_draw
kqpk_stock:
    pea     1
    move.l  8(%sp),-(%sp)               | (key, 1) (4(%sp) + the pea)
    jsr     0x4005578c
    addq.l  #8,%sp
kqpk_draw:
    moveq   #1,%d0
    move.l  %d0,RDRAW
    rts
| cl_k_fpeek: [FUNC] + a page key in Clyps -- stock's FUNC press (SETUP <-> page 1), shown while held.
cl_k_fpeek:
    FWDCHK
    move.l  4(%sp),%d0
    subi.l  #0x22,%d0
    moveq   #1,%d1
    lsl.l   %d0,%d1
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    beq.b   kqf_press
    tst.l   %d0
    beq.b   kqpk_rel
    rts
kqf_press:
    bsr.w   kqpk_begin
    pea     1
    move.l  8(%sp),-(%sp)
    jsr     0x400322f0
    addq.l  #8,%sp
    bra.b   kqpk_draw
| the release (d1 = the key's bit): the last page key up -> the Clyps view again
kqpk_rel:
    not.l   %d1
    move.b  cl_pk,%d0
    and.l   %d1,%d0
    move.b  %d0,cl_pk
    bne.b   kqpk_out                    | another page key still held
    moveq   #14,%d0                     | CL36 (the user, 2026-11-15): inside stock's double-tap window (0x460d5de0
    cmp.l   0x460d5de0,%d0              | <= 14, ~230 ms of LED ticks since the press) Clyps waits -- a second tap
    blt.b   kqpk_show                   | goes on peeking; cl_pkt shows it once the window is past
    moveq   #1,%d0
    move.b  %d0,cl_pkw
    rts
| kqpk_show: the Clyps view again (the encoders, the window's visible bit, a redraw)
kqpk_show:
    clr.b   cl_pkw
    moveq   #0,%d0
    bsr.w   kqpk_encs                   | the encoders Clyps' again
    movea.l cl_win,%a0
    lea     35(%a0),%a0
    bset    #0,(%a0)                    | the window visible again
    move.l  cl_win,-(%sp)               | and on top: a page switched during the peek relinks its own surface above
    jsr     0x400117b4                  | ours (stock's bring-to-front: unlink + link at the tail, nothing between)
    addq.l  #4,%sp
    jsr     cl_hideunder                | CL37: a SETUP window under ours shows at our edges -- hidden while we show
    pea     cl_layer                    | CL38: a SETUP opened during the peek pushed its key layer ABOVE ours (the
    jsr     LAYER_POP                   | last layer listing a key wins: its [NO] closed SETUP, not Clyps): ours back on
    jsr     LAYER_PUSH                  | top (pop + push: a push is idempotent); the LED layer the same
    pea     cl_led
    jsr     LED_POP
    jsr     LED_PUSH
    addq.l  #8,%sp
    jsr     cl_refresh
    moveq   #1,%d0
    move.l  %d0,RDRAW
kqpk_out:
    rts
| kqpk_begin (d1 = the key's bit): the first page key down -> the window deleted, the encoders to the page. Keeps d1.
kqpk_begin:
    tst.b   cl_pkw                      | CL36: the second tap of a double tap -- still hidden, encoders the page's
    beq.b   kqb_nw
    clr.b   cl_pkw
    bra.b   kqb_or
kqb_nw:
    tst.b   cl_pk
    bne.b   kqb_or
    move.l  %d1,-(%sp)
    jsr     cl_flstop
    jsr     cl_showunder                | CL37: the windows hidden under ours (a SETUP) back for the peek
    movea.l cl_win,%a0
    lea     35(%a0),%a0
    bclr    #0,(%a0)                    | the window not drawn (kept, linked)
    moveq   #1,%d0
    move.l  %d0,RDRAW
    moveq   #-1,%d0
    bsr.w   kqpk_encs
    move.l  (%sp)+,%d1
kqb_or:
    move.b  cl_pk,%d0
    or.l    %d1,%d0
    move.b  %d0,cl_pk
    rts
| kqpk_encs (d0 = 0: Clyps' encoder records in its layer; -1: none, the layers below own the encoders), then the
| layer rebuild. The rebuild copies a layer's encoder records as they are (no -1 pass-down for encoders, measured:
| 0x40031406..48) and skips a layer whose encoder list is 0 (0x400313f0).
kqpk_encs:
    lea     cl_encs,%a0
    tst.l   %d0
    beq.b   kqe_set
    suba.l  %a0,%a0
kqe_set:
    move.l  %a0,cl_layer+8
    jmp     0x4003125c

| cl_gdrop: track d2 out of cl_gord. Keeps d2. Uses d0, d1, a0, a1.
cl_gdrop:
    lea     cl_gord,%a0
    movea.l %a0,%a1                     | write pointer
    moveq   #0,%d0                      | read index
gd_l:
    cmp.b   cl_gn,%d0
    bcc.b   gd_end
    move.b  (%a0,%d0.l),%d1
    cmp.b   %d1,%d2
    beq.b   gd_skip
    move.b  %d1,(%a1)+
gd_skip:
    addq.l  #1,%d0
    bra.b   gd_l
gd_end:
    move.l  %a1,%d0
    sub.l   %a0,%d0
    move.b  %d0,cl_gn
    rts

| cl_gview: select the group's view track -- the newest member (cl_gord, from the end) on the side
| you are on, else cl_gpre if it is on this side, else nothing. Selects only on a change, through
| stock's TRK_SELECT. Keeps d2-d7. Uses d0, d1, a0, a1.
cl_gview:
    move.l  %d3,-(%sp)
    moveq   #0,%d1
    tst.l   MIDI_MODE
    beq.b   gv_s
    moveq   #8,%d1                      | d1 = this side's bit 3
gv_s:
    moveq   #0,%d0
    move.b  cl_gn,%d0
    lea     cl_gord,%a0
gv_l:
    subq.l  #1,%d0
    bmi.b   gv_pre
    moveq   #0,%d3
    move.b  (%a0,%d0.l),%d3
    eor.l   %d1,%d3
    btst    #3,%d3
    bne.b   gv_l                        | the other side's member: skip it
    eor.l   %d1,%d3                     | d3 = the track
    bra.b   gv_try
gv_pre:
    moveq   #0,%d3
    move.b  cl_gpre,%d3
    move.l  %d3,%d0
    eor.l   %d1,%d0
    btst    #3,%d0
    bne.b   gv_out                      | it was on the other side: stay
gv_try:
    jsr     cl_trk
    cmp.l   %d3,%d0
    beq.b   gv_out
    andi.l  #7,%d3
    move.l  %d3,-(%sp)
    jsr     TRK_SELECT
    addq.l  #4,%sp
gv_out:
    move.l  (%sp)+,%d3
    rts

| The author, 2026-12-05: the active track moves on its own only while a Multi is built, or when the Multi shows
| and the active track is not a member -- then to the member the Multi was last left on, on the side you are on
| (cl_glast), else the newest (cl_gview). A member stays: one you moved to with the Multi hidden or Clyps closed too.
| cl_gtail (the UI tail with [CUE] up; the [CUE] press that brings a Multi back): a group -- the active track a
| member: remembered (cl_gmark); else cl_grest. Keeps d2-d7. Uses d0, d1, a0, a1.
cl_gtail:
    tst.w   cl_grp
    beq.b   gt_out
    jsr     cl_trk
    move.w  cl_grp,%d1
    btst    %d0,%d1
    bne.b   gm_set
    bra.b   cl_grest
| cl_gmark: a group and the active track a member: cl_glast[its side] = it.
cl_gmark:
    tst.w   cl_grp
    beq.b   gt_out
    jsr     cl_trk
    move.w  cl_grp,%d1
    btst    %d0,%d1
    beq.b   gt_out
gm_set:
    lea     cl_glast,%a0
    btst    #3,%d0
    beq.b   gm_s
    addq.l  #1,%a0
gm_s:
    move.b  %d0,(%a0)
gt_out:
    rts
| cl_grest: the member last left on this side (cl_glast), if it still is one; else cl_gview.
cl_grest:
    lea     cl_glast,%a0
    tst.l   MIDI_MODE
    beq.b   gr_s
    addq.l  #1,%a0
gr_s:
    moveq   #0,%d0
    move.b  (%a0),%d0
    bmi.b   gr_v                        | none on this side
    move.w  cl_grp,%d1
    btst    %d0,%d1
    beq.b   gr_v                        | no longer a member
    move.l  %d0,%d1                     | d1 = the track (cl_trk uses d0 only)
    jsr     cl_trk
    cmp.l   %d1,%d0
    beq.b   gr_out
    andi.l  #7,%d1
    move.l  %d1,-(%sp)
    jsr     TRK_SELECT
    addq.l  #4,%sp
gr_out:
    rts
gr_v:
    bra.w   cl_gview

| cl_gmask = 0 without a group, else 0x10000 | the members (bit t, MIDI 8..15): the painters' test
| (cl_act4 / cl_act5). A group = [CUE] held or members picked, while Clyps is open. Then the track
| LEDs are repainted; the sidebar follows on stock's next 0x40052200 pass. Uses d0, d1, a0, a1.
cl_gupd:
    moveq   #0,%d0
    tst.b   cl_open
    beq.b   gu_set
    move.w  cl_grp,%d0
    tst.b   cl_cuh
    bne.b   gu_m
    tst.l   %d0
    beq.b   gu_set
gu_m:
    ori.l   #0x10000,%d0
gu_set:
    move.l  %d0,cl_gmask
    pea     6
    jsr     LED_PAINT
    addq.l  #4,%sp
    moveq   #1,%d0
    move.l  %d0,RDRAW
    rts

| d0 != 0: the header shows the group (MULTI; not while the [PTN]+[BANK] chord is held: its
| ORIG PTN+PART is the whole pattern's). Uses d0.
| cl_under -> d0 != 0 while the Recording Setup menu is open over Clyps (its window 0x460d10cc; its
| opener 0x4002fec4 pushes a layer listing only [NO], [FUNC], [MIDI], the scene keys and the encoder
| pushes). The keys it does not list fall through to our layer; in stock they reach the base keymap,
| so FWDCHK sends them there (cl_fwdbase): the menu works as on stock and Clyps underneath is left
| alone (the user, 2026-11-02). Not "any layer above ours": a held key's sub-map (TRACK, [FUNC], [CUE])
| is linked into the same chain above us. Uses d0.
cl_under:
    move.l  RSETUP_WIN,%d0
    rts

| cl_fwdbase(code, event): the base keymap's record for `code` (the first layer of the chain), its
| press / release / hold handler by the event, as a tail call; none: nothing. Uses d0, d1, a0, a1.
cl_fwdbase:
    movea.l LAYERS_HEAD,%a0
    movea.l 4(%a0),%a0                  | its key records (26 B each, ended by 0xff)
fb_l:
    moveq   #0,%d0
    move.b  (%a0),%d0
    cmpi.l  #0xff,%d0
    beq.b   fb_none
    cmp.l   4(%sp),%d0
    beq.b   fb_hit
    lea     26(%a0),%a0
    bra.b   fb_l
fb_hit:
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    beq.b   fb_p
    tst.l   %d0
    beq.b   fb_r
    move.l  10(%a0),%d1                 | a hold
    bra.b   fb_go
fb_p:
    move.l  2(%a0),%d1
    bra.b   fb_go
fb_r:
    move.l  6(%a0),%d1
fb_go:
    tst.l   %d1
    beq.b   fb_none
    movea.l %d1,%a1
    jmp     (%a1)
fb_none:
    rts

cl_ismulti:
    jsr     cl_hstate
    btst    #1,%d0
    bne.b   im_no
    move.l  cl_gmask,%d0
    rts
im_no:
    moveq   #0,%d0
    rts

| d0 != 0: the select box is on the playing pattern's own slot and it has an original -- that slot is
| the ORIG entry (the user, 2026-11-02: no 17th slot; loading your own slot was a no-op anyway).
| Uses d0, d1, a0, a1.
cl_onorig:
    move.b  cl_sbank,%d0
    cmp.b   PLAY_BANK,%d0
    bne.b   oo_no
    move.b  cl_cur,%d0
    cmp.b   ACT_PAT,%d0
    bne.b   oo_no
    jmp     cl_origok
oo_no:
    moveq   #0,%d0
    rts

| cl_textw (a0 = string) -> d0 = its width in the interface font (widths 0x400c246a, 1 px apart).
| Uses d0, d1, a0, a1.
cl_textw:
    moveq   #0,%d0
    lea     FONT_WTAB,%a1
tw_l:
    moveq   #0,%d1
    move.b  (%a0)+,%d1
    beq.b   tw_e
    move.b  (%a1,%d1.l),%d1
    addq.l  #1,%d1
    add.l   %d1,%d0
    bra.b   tw_l
tw_e:
    tst.l   %d0
    beq.b   tw_o
    subq.l  #1,%d0
tw_o:
    rts

| [PAGE] (SCALE) 0x1b: nothing in Clyps (CL29, the user, 2026-11-12) -- the original is the trig of the pattern
| you are on (ORIG SEQ; [FUNC] + it: ORIG SEQ/MCH/FX, cl_exec), ORIG PTN [FUNC]+[PTN] + [YES] or + its trig (kp_orig).
| Until CL28 [PAGE] restored (and with the chord, the whole pattern).
cl_k_page:
    FWDCHK
    rts
| kp_pat: the [PTN]+[BANK] chord + [YES] -- the playing pattern from the card, wherever the view is (kt_card)
kp_pat:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    bra.w   kt_card
| kp_orig: ORIG PTN, the pattern you are on as loaded -- [FUNC]+[PTN] + [YES] (wherever the view is) or + its trig
kp_orig:
    jsr     cl_uplay                    | CLYPS 2: for the undo
    jsr     cl_restorepat
.ifdef CL_GATE
    tst.b   cl_bpno                     | refused (cl_bpgate): no flash
    bne.w   cl_refresh
.endif
    moveq   #0,%d0                      | CL40 (the user, 2026-11-21) the pattern's slot flashes, as
    move.b  PLAY_BANK,%d0               | every load's (was the ORIG PTN+PART header box)
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    jsr     cl_flcode
    bra.w   cl_refresh

| d0: bit 0 = [BANK] held without [PTN] (the arrows page: "BANK A" boxed), bit 1 = the [PTN]+[BANK]
| chord held ("PTN LOAD: PROJ PTN"), bit 2 = [PTN] held without [BANK] (CL42: "PTN LOAD: CURR PTN"), bit 3 = [PTN]
| and [FUNC] held without [BANK] (CLYPS 2: "PTN LOAD: ORIG PTN", the grid shows the originals). Uses d0.
cl_hstate:
    moveq   #0,%d0
    tst.l   BANK_HELD
    beq.b   hs_p
    moveq   #1,%d0
    tst.l   PTN_HELD
    beq.b   hs_out
    moveq   #2,%d0
hs_out:
    rts
hs_p:
    tst.l   PTN_HELD
    beq.b   hs_out
    moveq   #4,%d0
    tst.l   FUNC_HELD
    beq.b   hs_out
    moveq   #8,%d0
    rts

| TRACK 1-8 (0x10..0x17): every event goes through stock's own base handler, as the base keymap
| does (press marks the key held in 0x460fab40 and handles double taps; the RELEASE selects the
| track and clears the held mark). After the release the view and the grid follow.
cl_k_track:
    FWDCHK
    STKRST
    tst.w   cl_grp                      | a group (and [CUE] up): only a member can be the active track --
    beq.b   ktr_any                     | another track's key does nothing, the view stays (the user,
    tst.l   PTN_HELD                    | ([PTN] / [BANK] + its TRACK: on, consumed -- ktr_req refuses it)
    bne.b   ktr_any
    tst.l   BANK_HELD
    bne.b   ktr_any
    tst.b   cl_cuh                      | 2026-11-06: multi-select owns the interface until it ends)
    bne.b   ktr_any
    move.l  4(%sp),%d0
    andi.l  #7,%d0
    tst.l   MIDI_MODE
    beq.b   ktr_m
    addq.l  #8,%d0
ktr_m:
    move.w  cl_grp,%d1
    btst    %d0,%d1
    bne.b   ktr_any
    rts
ktr_any:
    move.l  8(%sp),%d0                  | CL44: the hold / release of a card reload's TRACK press keep its flash
    tst.b   cl_trl
    beq.b   ktr_stop
    subq.l  #1,%d0
    beq.b   ktr_stop                    | a new press: as always
    tst.l   8(%sp)
    bne.b   ktr_ns
    clr.b   cl_trl                      | its release
    bra.b   ktr_ns
ktr_stop:
    clr.b   cl_trl
    jsr     cl_flstop
ktr_ns:
|   a card reload (scope §1.8, the user 2026-10-30): [PTN] alone held = the sequence, [BANK] alone
|   held = the sequence + its machine / FX (the track's Part slice); both held: nothing. The press
|   is the reload (not forwarded: no track change, as RELOAD_FROM_PROJECT); C2-AE (the author, 2026-11-30):
|   its hold and release are swallowed too (cl_tsw) -- forwarded, a long hold's release selected the track
    moveq   #7,%d1
    and.l   4(%sp),%d1                  | d1 = the key's bit
    move.l  8(%sp),%d0
    subq.l  #1,%d0
    beq.b   ktr_pr
    moveq   #0,%d0
    move.b  cl_tsw,%d0
    btst    %d1,%d0
    beq.w   ktr_fwd                     | not a reload's press: stock's, as always
    tst.l   8(%sp)
    bne.b   ktr_sw                      | its hold: nothing
    bclr    %d1,%d0                     | its release: nothing, done
    move.b  %d0,cl_tsw
ktr_sw:
    rts
ktr_pr:
    move.b  cl_tsw,%d0
    bclr    %d1,%d0                     | a new press: whatever it does decides
    move.b  %d0,cl_tsw
    tst.l   PTN_HELD
    beq.b   ktr_b
    tst.l   BANK_HELD
    bne.w   ktr_fwd
    moveq   #1,%d0
    move.l  %d0,PTN_CONSUMED            | no SELECT PATTERN on [PTN]'s release (1, not stock's -1:
    moveq   #RQ_TRKSEQ,%d1              | -1 closes Clyps as a pattern pick)
    bra.b   ktr_req
ktr_b:
    tst.l   BANK_HELD
    beq.w   ktr_fwd
    moveq   #1,%d0
    move.b  %d0,cl_bkused               | no SELECT BANK on [BANK]'s release
    moveq   #RQ_TRKFULL,%d1
ktr_req:
|   CLYPS 2 (the author, 2026-11-25): a Multi member's TRACK reloads every member (each its own track); a non-member's
|   nothing (the author, 2026-11-26: as its temp save / reload); every TRACK pressed while [PTN] / [BANK] is held adds its own. The flash only when the track the
|   view shows is one of them (a slot that is not targeted never flashes); the toast names the track pressed ("T3 SEQ" /
|   "M2 FULL", line 2 "RELOADED FROM PROJ"), a Multi's "TRK SEQS" / "TRKS FULL".
    move.l  4(%sp),%d0
    andi.l  #7,%d0
    tst.l   MIDI_MODE
    beq.b   ktr_t
    addq.l  #8,%d0
ktr_t:
    lea     -16(%sp),%sp
    movem.l %d2-%d5,(%sp)
    moveq   #7,%d3                      | C2-AE: this key's press was a reload chord's (its hold / release go)
    and.l   20(%sp),%d3
    moveq   #0,%d5
    move.b  cl_tsw,%d5
    bset    %d3,%d5
    move.b  %d5,cl_tsw
    move.l  %d1,%d4                     | d4 = kind (RQ_TRKSEQ / RQ_TRKFULL)
    move.l  %d0,%d2                     | d2 = t
    moveq   #1,%d3
    lsl.l   %d2,%d3                     | d3 = the tracks: t alone ...
    moveq   #0,%d0
    move.w  cl_grp,%d0
    beq.b   ktr_one
    and.l   %d0,%d3
    beq.w   ktr_no                      | ... a Multi's non-member: nothing
    move.l  %d0,%d3                     | ... or, t a member, the whole Multi
ktr_one:
.ifdef CL_GATE
    clr.b   cl_rqref                    | 2026-12-05: a refusal by these requests (a staged copy: at once)
    clr.b   cl_rqdef
.endif
    jsr     cl_uplay                    | CLYPS 2: for the undo (a later TRACK in the same hold: taken again --
                                        | before IT; the earlier ones are still on their way)
    moveq   #0,%d5
ktr_l:
    btst    %d5,%d3
    beq.b   ktr_n
    move.l  %d5,-(%sp)                  | t
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)                  | the playing pattern
    move.l  %d4,-(%sp)
    jsr     cl_rlreq
    lea     12(%sp),%sp
ktr_n:
    addq.l  #1,%d5
    cmpi.l  #16,%d5
    bne.b   ktr_l
.ifdef CL_GATE
    tst.b   cl_rqref                    | 2026-12-05 (the author): refused at the press (the card's copy was read
    bne.w   ktr_ref                     | already): its message alone -- no flash, header or toast
    moveq   #-1,%d0
    move.w  %d0,cl_dfc
.endif
    jsr     cl_trk
    btst    %d0,%d3
    beq.b   ktr_nfl                     | the view's track not reloaded: no flash
    moveq   #0,%d0                      | CL44 (the user, 2026-11-22): the execute flash on the slot it lands on,
    move.b  PLAY_BANK,%d0               | the pattern you are on -- also when nothing differs (its toast, CL43);
    lsl.l   #8,%d0                      | drawn only with that bank shown, as ORIG PTN+PRT's
    move.b  ACT_PAT,%d0
.ifdef CL_GATE
    move.w  %d0,cl_dfc                  | (cl_dpshow)
.else
    jsr     cl_flcode
.endif
ktr_nfl:
    move.l  %d3,%d0                     | CLYPS 2 (the author): a Multi's several tracks -- "TRK SEQS" / "TRKS FULL",
    moveq   #0,%d1                      | "MULTI LOAD:"; else the track pressed ("Tn SEQ", cl_rlreq), each press its own
    jsr     cl_popc                     | toast (a new toast, a new time)
    cmpi.l  #1,%d1
    beq.b   ktr_h
    lea     rq_s_seqs,%a0               | several: "TRK SEQS" / "TRKS FULL"
    cmpi.l  #RQ_TRKSEQ,%d4
    beq.b   ktr_pl
    lea     rq_s_fulls,%a0
ktr_pl:
    lea     rq_line1,%a1
ktr_cp:
    move.b  (%a0)+,%d0
    move.b  %d0,(%a1)+
    bne.b   ktr_cp
    moveq   #-1,%d2                     | the header: "MULTI LOAD:"
ktr_h:
    move.l  %d4,%d0                     | CL44b: the header reads "Tn LOAD: PROJ TRK SEQ" / "... FULL" meanwhile
    addq.l  #2,%d0                      | (RQ_TRKSEQ 1 / RQ_TRKFULL 2 -> HOV_PSEQ 3 / HOV_PFULL 4); CL45: until its
.ifndef CL_GATE
    move.l  %d2,%d1                     | toast, then while that is up (rd_show)
    jsr     cl_hsetq
    moveq   #1,%d0                      | CL47 (the user, 2026-11-24): its toast at the press -- this message's UI
    move.b  %d0,cl_ctoast               | tail (cl_rqtoast, once: rq_msg), the header bound to it there
.else
    move.b  %d0,cl_dhk
    move.l  %d2,cl_dht
    cmpi.l  #RQ_TRKFULL,%d4             | 2026-12-05 (the author): a FULL one whose copy is not read yet may still be
    bne.b   ktr_now                     | refused when it is (a machine's limit): its flash, header and toast wait
    jsr     cl_gany                     | for the read (cl_rqarm -> cl_dpshow), so a refusal shows alone. SEQ, and
    tst.l   %d0                         | builds where nothing can refuse: at the press (CL47)
    beq.b   ktr_now
    tst.b   rq_need                     | its read still to come (to start, queued, running, or its end not yet
    bne.b   ktr_dfr                     | handled: cl_rldone -> cl_rqarm will run); else it was read already and
    tst.b   rq_kind                     | decided at the press (a staged copy; or, in the emulator, a job that ran
    bne.b   ktr_dfr                     | inside the press)
    tst.b   rq_busy
    bne.b   ktr_dfr
    tst.b   rq_arm
    beq.b   ktr_now
ktr_dfr:
    moveq   #1,%d0
    move.b  %d0,cl_rqdef
    bra.b   ktr_end
ktr_now:
    jsr     cl_dpshow
ktr_end:
.endif
    movem.l (%sp),%d2-%d5
    lea     16(%sp),%sp
    moveq   #1,%d0
    move.b  %d0,cl_trl
    bra.w   cl_draw
ktr_no:
    movem.l (%sp),%d2-%d5
    lea     16(%sp),%sp
    rts
.ifdef CL_GATE
ktr_ref:
    movem.l (%sp),%d2-%d5
    lea     16(%sp),%sp
    moveq   #1,%d0
    move.b  %d0,cl_trl
    bra.w   cl_draw
| cl_dpshow: a card reload's press feedback -- the slot flash (cl_dfc), the header (cl_dhk, cl_dht; bound to its toast:
| cl_hsetq) and its toast (CL47: cl_ctoast, the UI tail's cl_rqtoast). At the press; a FULL one that may be refused,
| when its read passed (cl_rqarm). UI task. Uses d0-d1/a0-a1.
cl_dpshow:
    moveq   #0,%d0
    move.w  cl_dfc,%d0
    cmpi.l  #0xffff,%d0
    beq.b   dp_nf
    jsr     cl_flcode
dp_nf:
    moveq   #0,%d0
    move.b  cl_dhk,%d0
    move.l  cl_dht,%d1
    jsr     cl_hsetq
    moveq   #1,%d0
    move.b  %d0,cl_ctoast
    rts
.endif
ktr_fwd:
    move.l  8(%sp),-(%sp)
    move.l  8(%sp),-(%sp)
    jsr     TRK_BASE
    addq.l  #8,%sp
    tst.l   8(%sp)
    beq.w   cl_refresh                  | release: the track has changed
    rts

| [PTN] / [BANK] pressed while Clyps is open (keys pressed AFTER our layer went up reach these
| records, and their hold / release come back here, even after Clyps has closed). Scope §1.0
| step 2: both behave as in stock.
|  * [PTN]: stock's own handler for every event: its press pushes the pattern-pick layer, a tap
|    opens SELECT PATTERN on release. A pattern picked that way is a real pattern change and closes
|    Clyps (cl_uitail).
|  * [BANK]: stock's press without SELECT BANK (the overlay that makes the trigs pick a bank IS
|    pushed). Held, the arrows page the shown bank instead (the header boxes "BANK A"). The release
|    of a plain tap opens SELECT BANK (RELOAD_FROM_PROJECT's inversion). A bank picked on the grid
|    stays pending, as in stock; the pattern picked after it is a real change and closes Clyps.
|  * the chord's second key ([PTN] with [BANK] held, or the reverse): swallowed.
|  * [FUNC]+[BANK]: name the box's sequence; [FUNC]+[PTN]: nothing.
cl_k_chord:
    FWDCHK
    STKRST
    move.l  8(%sp),%d0
    move.l  4(%sp),%d1
    cmpi.l  #0x2f,%d1
    beq.w   kc_bank
|   [PTN]
    cmpi.l  #1,%d0
    bne.b   kc_pfwd
    tst.b   cl_fn
    beq.b   kc_pnf
    tst.b   cl_ptfwd                    | CLYPS 2: [FUNC]+[PTN] over a SELECT PATTERN a [PTN] tap latched (its layer
    beq.w   kc_out                      | above ours: its trigs would pick, its [NO] close it) -- closed as stock's
    clr.b   cl_ptfwd                    | next [PTN] press closes it (0x4005a062: DISMISS, its onClose 0x40043418
    jsr     DISMISS                     | pops the layers), so [FUNC]+[PTN] + trig / [YES] are ours
    bra.w   cl_refresh
kc_pnf:
    clr.b   cl_ptfwd
    tst.l   BANK_HELD
    beq.b   kc_pgo
    moveq   #1,%d1                      | the chord (again): no SELECT BANK on [BANK]'s release, and
    move.b  %d1,cl_bkused               | never the bank view while both are held (the user,
    tst.b   cl_bkfwd                    | 2026-10-30): a [BANK] pressed in Clyps took its overlay
    beq.b   kc_pch                      | down now
    clr.b   cl_bkfwd
    jsr     BANK_TEARDOWN               | its keymap + LED layers off (and a repaint)
kc_pch:
    bra.w   cl_refresh                  | the pattern view of the bank shown (cl_paint; CL41: the view stays)
kc_pgo:
    moveq   #1,%d1
    move.b  %d1,cl_ptfwd
kc_pfwd:
    tst.b   cl_ptfwd
    beq.w   kc_out
    tst.l   %d0
    bne.w   cp_stock
    clr.b   cl_ptfwd                    | the release ends the gesture -- CL40: unless it is a tap whose release
    tst.l   PTN_CONSUMED                | latches stock's SELECT PATTERN (0x4005a088: nothing consumed, the tap
    bne.w   cp_stock                    | flag 0x460d1ab2 set): that window is the gesture's, of the bank shown
    tst.l   0x460d1ab2                  | (grid and picks); the next [PTN] closes it (its release: no tap)
    beq.w   cp_stock
    moveq   #1,%d1
    move.b  %d1,cl_ptfwd
    bra.w   cp_stock                    | stock's [PTN] handler; (code, event) still at 4 / 8(sp)
|   [BANK]
kc_bank:
    cmpi.l  #1,%d0
    beq.b   kc_bpress
    tst.l   %d0
    bne.b   kc_bhold
    tst.b   cl_ptpop                    | released with [PTN] still held: its overlay back
    beq.b   kc_brl0
    clr.b   cl_ptpop
    tst.l   PTN_HELD
    beq.b   kc_brl0
    tst.b   cl_ptfwd
    beq.b   kc_brl0
    pea     PTN_LAYER
    jsr     LAYER_PUSH
    pea     PTN_LEDL
    jsr     LED_PUSH
    addq.l  #8,%sp
kc_brl0:
    tst.b   cl_bkfwd
    beq.w   kc_out
    bra.w   kc_brel
kc_bhold:
    tst.b   cl_bkfwd
    beq.w   kc_out
    moveq   #1,%d0                      | hold: tap-eligible again (stock's hold 0x4007af24)
    move.l  %d0,BANK_TAP
    rts
kc_bpress:
    clr.b   cl_bkfwd
    tst.b   cl_fn
    bne.w   cl_rename                   | [FUNC]+[BANK] (EDIT): name the box's sequence
    tst.l   PTN_HELD
    beq.b   kc_bgo
    moveq   #1,%d1                      | the chord (again): no SELECT PATTERN on [PTN]'s release;
    move.l  %d1,PTN_CONSUMED            | a [PTN] pressed in Clyps: stock's pattern-pick overlay and
    tst.b   cl_ptfwd                    | its LEDs off while both are held (the trigs and the LEDs
    beq.b   kc_bch                      | are Clyps' then); back on [BANK]'s release if [PTN] is
    pea     PTN_LAYER                   | still held. Stock's own teardown at [PTN]'s release pops
    jsr     LAYER_POP                   | them again: the pops search the lists, a missing layer is
    pea     PTN_LEDL                    | a no-op (0x4003146c / 0x4007e81c)
    jsr     LED_POP
    addq.l  #8,%sp
    moveq   #1,%d1
    move.b  %d1,cl_ptpop
kc_bch:
    bra.w   cl_refresh
kc_bgo:
    moveq   #1,%d0
    move.b  %d0,cl_bkfwd
    clr.b   cl_bkused
    bra.w   cl_bkdefer
kc_out:
    rts
kc_brel:
    clr.b   cl_bkfwd
    moveq   #0,%d1
    move.b  cl_bkused,%d1               | the arrows paged the view: no SELECT BANK
    bra.w   cl_bkrel

| [FUNC]+[BANK] in Clyps: stock's name editor (as project naming) on the sequence under the select
| box (nothing on ORIG). It edits a scratch copy; its [YES] stores it (cl_named), its [NO] keeps the
| old name; either way the Clyps view is under it again.
cl_rename:
    tst.b   cl_namesok
    beq.b   rn_out
    moveq   #0,%d0
    move.b  cl_cur,%d0
    move.l  %d0,%d1
    moveq   #0,%d0
    move.b  cl_sbank,%d0
    jsr     cl_nidx                     | d0 = the name's index (bank, pattern, active track)
    move.l  %d0,cl_nedit
    jsr     cl_nptr                     | a0 = its name
    lea     cl_nbuf,%a1
    moveq   #NAME_W,%d0
rn_cp:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d0
    bne.b   rn_cp
    clr.b   cl_nbuf+NAME_W-1
    pea     cl_named
    clr.l   -(%sp)                      | layout 0: the full editor, as project naming
    pea     cl_nbuf
    pea     cl_s_rename
    pea     NAME_W-1                    | 9 characters: input stops there, and the copy back
    jsr     TEXT_EDIT                   | (10 bytes) fills cl_nbuf exactly
    lea     20(%sp),%sp
rn_out:
    rts

| the editor's done_cb(confirmed): [YES] stores the name; the view and grid redraw (Clyps stays)
cl_named:
    tst.l   4(%sp)
    beq.w   nd_draw
    move.l  cl_nedit,%d0
    jsr     cl_nptr
    lea     cl_nbuf,%a1
    moveq   #NAME_W,%d0
nd_cp:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d0
    bne.b   nd_cp
    clr.b   -1(%a0)
|   CLYPS 2 (the author, 2026-11-26): the new name shows at once wherever that sequence plays -- every pattern whose
|   track loaded it from this slot (its select-box record, cl_bxt: (bank << 4 | slot) ^ P) gets it
    move.l  %d2,-(%sp)
    moveq   #0,%d2                      | d2 = P
nd_pl:
    move.l  cl_nedit,%d1
    andi.l  #15,%d1                     | d1 = the track
    move.l  %d2,%d0
    lsl.l   #4,%d0
    add.l   %d1,%d0                     | P * 16 + t
    lea     cl_bxt,%a0
    moveq   #0,%d1
    move.b  (%a0,%d0.l),%d1
    beq.b   nd_pn                       | none
    eor.l   %d2,%d1
    move.l  cl_nedit,%d0
    lsr.l   #4,%d0
    cmp.l   %d0,%d1
    bne.b   nd_pn
    move.l  cl_nedit,%d0                | this pattern's track plays it: the name
    jsr     cl_nptr
    movea.l %a0,%a1
    move.l  cl_nedit,%d1
    andi.l  #15,%d1
    move.l  %d2,%d0
    lsl.l   #4,%d0
    add.l   %d1,%d0
    move.l  %a1,-(%sp)
    jsr     cl_nptr
    movea.l (%sp)+,%a1
    moveq   #NAME_W,%d0                 | a1 = the slot's name, a0 = the pattern's track's
nd_pc:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d0
    bne.b   nd_pc
nd_pn:
    addq.l  #1,%d2
    cmpi.l  #256,%d2
    bne.b   nd_pl
    move.l  (%sp)+,%d2
nd_draw:
    tst.b   cl_open
    beq.b   nd_out
    jsr     cl_refresh
nd_out:
    rts

| [FUNC]: redraws (the FULL label arrives with FULL loads)
| CLYPS 2: [FUNC] down while a [PTN] pressed in Clyps is held (stock's pattern-pick layer and its LEDs up, cl_ptfwd):
| that layer comes down (its trigs would pick, its [YES] is DIRECT JUMP's toggle) so the trigs and [YES] reach ours --
| [FUNC]+[PTN] + trig / [YES] = ORIG (kt_orig, kp_orig) -- and nothing on [PTN]'s release; back up when [FUNC] is let go
| with [PTN] still held, as the chord's [BANK] does (kc_bpress / kc_brl0).
cl_k_func:
    move.l  8(%sp),%d0
    beq.b   kf_rel
    cmpi.l  #1,%d0
    bne.w   kf_out                      | hold events: nothing (stock's record has no hold handler)
    move.l  %d0,-(%sp)
    move.l  8(%sp),-(%sp)
    jsr     FUNC_PRESS                  | stock's own press (its state 0x46c7c730)
    addq.l  #8,%sp
    moveq   #1,%d0
    move.b  %d0,cl_fn
    tst.l   PTN_HELD
    beq.w   kf_draw
    tst.l   BANK_HELD
    bne.w   kf_draw
    tst.b   cl_ptfwd
    beq.w   kf_draw
    tst.b   cl_fptpop
    bne.w   kf_draw
    move.b  %d0,cl_fptpop
    move.l  %d0,PTN_CONSUMED
    pea     PTN_LAYER
    jsr     LAYER_POP
    pea     PTN_LEDL
    jsr     LED_POP
    addq.l  #8,%sp
    bra.w   cl_refresh
kf_rel:
    clr.l   -(%sp)
    move.l  8(%sp),-(%sp)
    jsr     FUNC_REL                    | stock's own release
    addq.l  #8,%sp
    clr.b   cl_fn
    tst.b   cl_fptpop
    beq.w   kf_draw
    clr.b   cl_fptpop
    tst.l   PTN_HELD
    beq.b   kf_ref
    tst.b   cl_ptfwd
    beq.b   kf_ref
    tst.l   BANK_HELD
    bne.b   kf_ref
    pea     PTN_LAYER
    jsr     LAYER_PUSH
    pea     PTN_LEDL
    jsr     LED_PUSH
    addq.l  #8,%sp
kf_ref:
    bra.w   cl_refresh
kf_draw:
    bra.w   cl_draw
kf_out:
    rts

| ================================================================ the load confirmation
| (the user, 2026-10-29) after a load, the select box flashes as an inverted bar (text inverted too)
| for 0.5 s (cl_draw: cl_fph). An arrow, bank paging, a TRACK key or
| closing stops it at once; a new pick restarts it on the new slot.
cl_florig:                              | CL34: an ORIG track load -- its slot (the highlight) flashes, the
    bsr.b   cl_fls                      | header reads ORIG without flashing (CL45: a toast's time, HOV_ORIG)
    moveq   #HOV_ORIG,%d0
    bra.w   cl_hset
cl_flcode:                              | CL40: d0 = a slot (bank << 8 | slot) flashes -- a whole pattern picked
    move.w  %d0,cl_fcode                | ([PTN] + trig, [PTN]+[BANK]+trig / [YES]), as a load's slot does
    bra.b   cl_fls
cl_flstart:                             | the select box flashes
    jsr     cl_targets                  | nothing loaded ([CUE] held, no member: the user, 2026-11-06):
    tst.l   %d0                         | no confirmation, the arrows stay
    beq.b   fs_out
cl_fls:
    clr.b   cl_hov                      | CL44b: a new flash -- its caller sets the header it reads, if any
    clr.b   cl_bt                       | CL40: the cued blink starts after the flash (30 UI ticks = one period)
    moveq   #FL_TICKS,%d0
    move.b  %d0,cl_flk
    moveq   #FL_HALF,%d0
    move.b  %d0,cl_fcnt
    moveq   #1,%d0
    move.b  %d0,cl_fph
fs_out:
    rts
cl_flstop:                              | CL45: the execution header outlives the flash (cl_hovtick ends it)
    clr.b   cl_flk
    clr.b   cl_fph
    rts
| cl_hset (d0 = HOV_*, d1 = its track; 0xff several) / cl_hsetb (the same, bound to the toast just posted): CL45 (the
| user, 2026-11-23) the execution header lasts exactly as long as its toast shows -- bound, it ends when stock's
| toast window goes, runs out or a newer toast replaces it; without a toast, TOAST_DUR UI ticks (stock's standard
| toast time). A new one replaces the old at once with its own full time; a key pressed meanwhile that changes the
| header ([PTN], [BANK], [FUNC], [CUE]: cl_hkeys, cl_draw) ends it. Uses d0-d1/a0.
cl_hsetq:                               | CL47: a card reload's header -- bound at once if its toast is up already
    bsr.b   cl_hset                     | (rq_msg used: the job or the tail ran first), else when this message's
    tst.b   rq_msg                      | tail shows it (rd_show) -- either order binds it
    bne.b   hq_out
    tst.l   TOAST_H
    bne.b   hb_bind
hq_out:
    rts
cl_hsetb:
    bsr.b   cl_hset
hb_bind:
    move.l  TOAST_T,%d0
    move.l  %d0,cl_hovc
    moveq   #1,%d0
    move.b  %d0,cl_hovb
    rts
cl_hset:
    move.l  %d0,-(%sp)
    move.b  %d1,cl_hovt
    moveq   #TOAST_DUR,%d0
    move.b  %d0,cl_hovk
    clr.b   cl_hovb
    bsr.b   cl_hkeys
    andi.l  #HK_TRK-1,%d0               | (a TRACK key is the trigger, not the chord: [PTN] / [BANK] + TRACK)
    move.b  %d0,cl_hovh                 | the keys held now (the gesture's own)
    move.l  (%sp)+,%d0
    move.b  %d0,cl_hov                  | CL47: last -- a draw in between (the sys task) sees the old header or the
    rts                                 | whole new one, never the new kind with the old keys (it ended it)
| cl_hkeys -> d0 = the keys that shape the header: [BANK] 1, [PTN] 2, [FUNC] 8, [CUE] 16. Uses d0. CL47: the keys
| themselves, not cl_hstate's bits -- letting go of one key of the [PTN]+[BANK] chord (state 2 -> 1 / 4) read as a
| new key and ended "PTN LOAD: PROJ PTN" at the chord's release instead of with its toast.
cl_hkeys:
    moveq   #0,%d0
    tst.l   BANK_HELD
    beq.b   hk_p
    moveq   #1,%d0
hk_p:
    tst.l   PTN_HELD
    beq.b   hk_f
    addq.l  #2,%d0
hk_f:
    tst.b   HELD_TRK+3                  | CL47: any TRACK key (HK_TRK) -- a chord key only for the temp actions
    beq.b   hk_t
    ori.l   #HK_TRK,%d0
hk_t:
    tst.b   cl_fn
    beq.b   hk_c
    ori.l   #8,%d0
hk_c:
    tst.b   cl_cuh
    beq.b   hk_out
    ori.l   #16,%d0
hk_out:
    rts
| cl_hrel (the UI tail, after every message, while cl_hov): CL47 (the user, 2026-11-24: "Allow all toasts and header
| text changes to be dismissed upon release of the various chords that initiate them") -- a key of the chord held at
| the execution (cl_hovh: [BANK], [PTN], [FUNC], [CUE]; the TRACK keys for the temp actions) let go: the header ends and
| its toast closes at the next UI tick (as DIRECT JUMP's [PTN] release does); none held (a lone trig or [YES]): its
| time only. A newly pressed [BANK] / [PTN] / [FUNC] / [CUE] ends the header (CL45), the toast stays. Uses d0-d1/a0.
cl_hrel:
    tst.b   cl_hov
    beq.b   hr_out
    bsr.w   cl_hkeys
    moveq   #0,%d1
    move.b  cl_hovh,%d1
    movea.l %d0,%a0                     | the keys held now
    not.l   %d0
    and.l   %d1,%d0
    bne.b   hr_rel                      | one of the chord's let go
    move.l  %a0,%d0
    not.l   %d1
    and.l   %d1,%d0
    andi.l  #HK_TRK-1,%d0
    beq.b   hr_out                      | no new one
    bra.w   hv_end
hr_rel:
cl_hdrop:
    tst.b   cl_hovb
    beq.w   hv_end
    tst.l   TOAST_H
    beq.w   hv_end
    moveq   #1,%d0
    move.l  %d0,TOAST_T                 | closed by stock's UI tick next
    bra.w   hv_end
hr_out:
    rts
| cl_hovtick (the UI tick, cl_uitick, while cl_hov): the header's time; at its end a redraw is asked of the sys
| task (cl_dreq). Uses d0-d1/a0-a1.
cl_hovtick:
    tst.b   cl_hovb
    beq.b   hv_cnt
    move.l  TOAST_T,%d0                 | bound (read before stock's own decrement in this tick):
    beq.b   hv_end                      | run out (or a timeless toast replaced it)
    tst.l   TOAST_H
    beq.b   hv_end                      | closed
    cmp.l   cl_hovc,%d0
    bhi.b   hv_end                      | a newer toast replaced it
    subq.l  #1,%d0
    move.l  %d0,cl_hovc
    rts
hv_cnt:
    moveq   #0,%d0
    move.b  cl_hovk,%d0
    subq.l  #1,%d0
    move.b  %d0,cl_hovk
    bgt.b   hv_out
| cl_hend (a card reload refused after its toast showed at the press): the header ends, and the refusal's
| toast, which replaced the press's, stays its time (the author, 2026-12-04: the refusal takes precedence;
| closing the toast here closed the refusal's a tick after it showed)
hv_end:
cl_hend:
    clr.b   cl_hov
    clr.b   cl_hovb
    tst.b   cl_open
    beq.b   hv_out
    jmp     cl_dreq
hv_out:
    rts
| cl_flashtick: one UI tick (cl_uitick, UI task, every 1/60 s while cl_flk != 0)
cl_flashtick:
    tst.b   cl_open
    bne.b   ft_go
    bra.w   cl_flstop
ft_go:
    moveq   #0,%d0
    move.b  cl_flk,%d0
    subq.l  #1,%d0
    move.b  %d0,cl_flk
    beq.b   ft_end
    moveq   #0,%d0
    move.b  cl_fcnt,%d0
    subq.l  #1,%d0
    move.b  %d0,cl_fcnt
    bne.b   ft_out
    moveq   #FL_HALF,%d0
    move.b  %d0,cl_fcnt
    moveq   #0,%d0
    move.b  cl_fph,%d0
    eori.l  #1,%d0
    move.b  %d0,cl_fph
    jmp     cl_dreq                     | CL39b: drawn by the sys task (cl_uitail)
ft_end:
    clr.b   cl_fph
    jmp     cl_dreq
ft_out:
    rts

| ================================================================ helpers
| d0 = active track 0..15 (MIDI tracks 8..15)
cl_trk:
    moveq   #0,%d0
    move.b  CUR_TRACK,%d0
    andi.l  #7,%d0
    tst.l   MIDI_MODE
    beq.b   ct_out
    addq.l  #8,%d0
ct_out:
    rts

    ROMSEC
| cl_slab(bank, pat) -> a0
cl_slab:
    move.l  4(%sp),%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d1,%d0
    movea.l #BLOB,%a0
    adda.l  %d0,%a0
    move.l  8(%sp),%d0
    move.l  #PATSTRIDE,%d1
    muls.l  %d1,%d0
    adda.l  %d0,%a0
    rts

| cl_toff(t) -> d0 = record offset in the slab, d1 = record length
cl_toff:
    move.l  4(%sp),%d0
    cmpi.l  #8,%d0
    bcc.b   to_midi
    move.l  #TRAC_A,%d1
    muls.l  %d1,%d0
    rts
to_midi:
    subq.l  #8,%d0
    move.l  #TRAC_M,%d1
    muls.l  %d1,%d0
    addi.l  #MIDI_BASE,%d0
    rts

    DRAMSEC
| d0 = (bank << 8) | pattern of the sequence playing on the active track: its Clyps source
| while the load still belongs to the playing pattern, otherwise the playing pattern itself
| cl_srccode -> d0 = (bank << 8) | slot of the active track's sequence: where its playing sequence was
| loaded from (cl_playing); its original, saved sequence or a card reload -> the playing pattern's own
| slot. Uses d0, d1, a0.
cl_srccode:
    jsr     cl_playing
    move.l  %d0,%d1
    lsr.l   #8,%d1
    cmpi.l  #16,%d1
    bcs.b   sc2_out
    moveq   #0,%d0                      | ORIG / SAVED: the pattern's own slot
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
sc2_out:
    rts

| cl_boxhome: a track without arrows of its own (no record): they start on its select box when that is in the bank
| viewed, else on the highlight when that is in view (else the box's slot number). CLYPS 2 (the author, 2026-11-25):
| the arrows are always shown, nothing hides them. CL41: the shown bank stays. Uses d0, d1, a0.
cl_boxhome:
    jsr     cl_srccode
    move.l  %d0,%d1
    lsr.l   #8,%d1
    cmp.b   cl_bank,%d1
    beq.b   bh_set                      | the box in the bank viewed (or the highlight: ORIG / SAVED / card)
    move.b  PLAY_BANK,%d1
    cmp.b   cl_bank,%d1
    bne.b   bh_set                      | neither in view: the box's slot number
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0                 | the highlight
bh_set:
    move.b  %d0,%d1
    andi.l  #15,%d1
    move.b  %d1,cl_cur
    move.b  cl_bank,%d0                 | in the bank viewed (the first arrow moves them there anyway)
    move.b  %d0,cl_sbank
    rts

| cl_cueslot -> d0 = the active track's cued slot (bank << 8 | slot; an original / saved / card source: the
| pattern's own slot), -1 = none. Uses d0, d1, a0.
cl_cueslot:
    jsr     cl_trk
    add.l   %d0,%d0
    lea     cl_cue,%a0
    moveq   #0,%d1
    move.w  (%a0,%d0.l),%d1
    cmpi.l  #0xffff,%d1
    beq.b   cs2_none
    move.l  %d1,%d0
    lsr.l   #8,%d0
    cmpi.l  #16,%d0
    bcs.b   cs2_ok
    moveq   #0,%d1
    move.b  PLAY_BANK,%d1
    lsl.l   #8,%d1
    move.b  ACT_PAT,%d1
cs2_ok:
    andi.l  #0x0f0f,%d1
    move.l  %d1,%d0
    rts
cs2_none:
    moveq   #-1,%d0
    rts

| cl_pcue (CL39, the user 2026-11-20) -> d0 = stock's cued pattern change, PEND_BANK << 8 | PEND_PAT: a [PTN] +
| trig, or a card reload of another pattern ([PTN]+[BANK]+trig -> cl_ptnswitch), waiting for CHAIN AFTER / the
| pattern's end (DIRECT JUMP on: its landing step); -1 = none -- stopped, nothing cued (PEND_PAT 0xff), or the cue
| is the playing pattern (stock's own cancel, cl_ptncancel, ORIG PTN+PRT). The test the chord's grid uses (pv_cue).
| Uses d0-d1.
cl_pcue:
    tst.l   RUNNING
    beq.b   pq_none
    moveq   #0,%d0
    move.b  PEND_BANK,%d0
    cmpi.l  #16,%d0
    bcc.b   pq_none
    moveq   #0,%d1
    move.b  PEND_PAT,%d1
    cmpi.l  #16,%d1
    bcc.b   pq_none
    lsl.l   #8,%d0
    or.l    %d1,%d0
    moveq   #0,%d1
    move.b  PLAY_BANK,%d1
    lsl.l   #8,%d1
    move.b  ACT_PAT,%d1
    cmp.l   %d1,%d0
    beq.b   pq_none
    rts
pq_none:
    moveq   #-1,%d0
    rts

| cl_ptnbank / cl_ptnbank2 / cl_ptnpat (CL39c, the user 2026-11-20): [PTN] pressed in Clyps (cl_ptfwd) acts on the bank
| Clyps shows (cl_bank, paged with [BANK] + arrows): stock's [PTN] + trig 0x40056b2c cues (that bank, N) -- the call
| stock's own cross-bank cue makes (0x4007b36e) -- and stock's [PTN] LED painter 0x400353d4 shows that bank: its
| patterns' data (green), a cue in it (yellow), no red (cl_ptnpat 16: the playing pattern is not in it). Splices
| `mvzb <bank / pattern>,%d0` -> jsr (build_clyps.py DETOURS). A bank stock refuses (0x4007b30c: "BANK UNAVAILABLE")
| is not paged to. Only reached with stock's [PTN] layer up, long after the DRAM part is in place. Keep all but d0.
cl_ptnbank:                             | 0x40056b60, 0x40035522: stock reads the current bank 0x100b14ce
    moveq   #0,%d0
    move.b  0x100b14ce,%d0
    bra.b   pb_go
cl_ptnbank2:                            | 0x400354ae: stock reads its twin 0x80000002
    moveq   #0,%d0
    move.b  UI_BANK,%d0
pb_go:
    tst.b   cl_open
    beq.b   pb_out
    tst.b   cl_ptfwd
    beq.b   pb_out
    lea     -12(%sp),%sp
    movem.l %d0-%d1/%a0,(%sp)
    moveq   #0,%d0
    move.b  cl_bank,%d0
    andi.l  #15,%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d0,%d1
    movea.l %d1,%a0
    adda.l  #BLOB+0x9b336,%a0
    tst.l   (%a0)                       | stock's "BANK UNAVAILABLE" flag (0x4007b30c)
    bne.b   pb_keep
    move.l  %d0,(%sp)                   | the paged bank
pb_keep:
    movem.l (%sp),%d0-%d1/%a0
    lea     12(%sp),%sp
pb_out:
    rts
cl_ptnpat:                              | 0x40035432: stock reads the playing pattern 0x100b14d0 (its red LED)
    bsr.b   cl_ptnbank
    cmp.b   0x100b14ce,%d0
    bne.b   pp_none
    moveq   #0,%d0
    move.b  0x100b14d0,%d0
    rts
pp_none:
    moveq   #16,%d0                     | a paged bank: none of its patterns plays
    rts
cl_ptnpick:                             | 0x40056b60, stock's [PTN] + trig (d2 = N): CL40 (the user, 2026-11-21) a pattern
    bsr.b   cl_ptnbank                  | picked in Clyps -- another than the one you are on -- gets the load
    tst.b   cl_ptfwd                    | confirmation flash on its slot (drawn by the tail, cl_drq); its cue then
    beq.b   pk3_out                     | blinks (CL46: its slot's text)
    tst.b   cl_open
    beq.b   pk3_out
    lea     -16(%sp),%sp
    movem.l %d0-%d1/%a0-%a1,(%sp)
    lsl.l   #8,%d0
    or.l    %d2,%d0
    move.l  %d0,-(%sp)
    jsr     cl_flcode                   | CL44b (the user, 2026-11-22): the pattern you are on too (a cancel / CURR
                                        | PTN+PRT) -- one rule: every execution flashes its slot
    move.l  (%sp)+,%d0
    bsr.w   cl_uswcur                   | C2-AB: another pattern -- a switch load (as it is), an undo point once it lands
    moveq   #1,%d0
    move.b  %d0,cl_drq
pk3_r:
    movem.l (%sp),%d0-%d1/%a0-%a1
    lea     16(%sp),%sp
pk3_out:
    rts


| cl_uswcur (d0 = bank << 8 | N; Clyps open): a current pattern load (stock's pick in Clyps) of another pattern than
| yours -> its undo point (cl_uswl, nothing rewritten); of yours -> a cancel of what was cued (C2-AC: its toast).
| Keeps d2-d7/a2-a6.
cl_uswcur:
    moveq   #0,%d1
    move.b  PLAY_BANK,%d1
    lsl.l   #8,%d1
    move.b  ACT_PAT,%d1
    cmp.l   %d1,%d0
    beq.b   uc2_own
    moveq   #0,%d1
    jmp     cl_uswl
uc2_own:
    jsr     cl_cxpat                    | C2-AC (the author, 2026-11-30): your own pattern picked cancels what was
    tst.l   %d0                         | cued -- a card / original load's pattern back as it was -- with the toast
    beq.b   uc2_out
    jmp     cl_cxtoast
uc2_out:
    rts

| cl_bkpick (CL44, the user 2026-11-22): stock's [BANK] layer, its pattern pick (0x4007b37c, the second trig after
| [BANK] + a bank's trig; args as pushed for 0x400a1030: bank, pattern) -- the cue as stock makes it; in Clyps the view
| then pages to that bank, as a paging (the arrows follow), and the picked slot gets the execute flash (CL44b: also
| the pattern you are on -- one rule) and the header reads "PTN LOAD: CURR PTN+PRT" meanwhile, so its cue box blinks
| and lands in view. The bank's trig alone changes nothing (a [NO] or
| release after it makes no change). A user gesture: the view still never follows a landing. Keeps d2-d7/a2-a6.
cl_bkpick:
    moveq   #0,%d0
    move.b  7(%sp),%d0
    lsl.l   #8,%d0
    move.b  11(%sp),%d0
    move.l  %d0,-(%sp)                  | the pick, before it may land (stopped: at once)
    tst.b   cl_open
    beq.b   bk4_nu
    bsr.w   cl_uswcur                   | C2-AB: another pattern -- a switch load (as it is), an undo point
    move.l  (%sp),%d0
bk4_nu:
    move.l  12(%sp),-(%sp)
    move.l  12(%sp),-(%sp)
    jsr     0x400a1030
    addq.l  #8,%sp
    move.l  (%sp)+,%d1
    tst.b   cl_open
    beq.b   bk4_out
    move.l  %d1,-(%sp)
    jsr     cl_flstop
    move.b  7+4(%sp),%d0
    move.b  %d0,cl_bank
    jsr     cl_pfollow
    move.l  (%sp)+,%d0
    move.l  %d0,-(%sp)
    jsr     cl_flcode
    moveq   #HOV_CURRP,%d0              | CL45: no toast -- a toast's time
    jsr     cl_hset
    addq.l  #4,%sp
    bra.w   cl_refresh
bk4_out:
    rts

| cl_cblink (the UI task's 1/60 s tick, cl_uitick; Clyps open): the blink clock (CLYPS 2: the grid's too). While the active track has a load cued, its slot
| blinks (CL46: its text; CL40-CL45 the box's frame; until CL39c its arrows) at a fixed 120 BPM whatever the tempo (the user,
| 2026-11-13: as the grid's red / yellow flash) -- a 0.5 s period of 30 ticks, shown for the first two thirds (20 ticks), hidden for the last (10); each cue starts shown. The
| screen is redrawn when the phase changes, and once more when the cue ends. CL39 (the user, 2026-11-20): a stock
| pattern cue (cl_pcue) blinks in the same phase -- its slot's second highlight (cl_draw); the screen is redrawn
| too whenever that cue starts, changes, lands or goes (cl_pcq). CL46: the texts are hidden in the off phase, so
| nothing cued = the on phase (cl_cph 1), and a track cue other than the one drawn (cl_cq: new, landed, cancelled,
| another track's) redraws too. Uses d0-d1/a0-a1.
cl_cblink:
    tst.b   cl_open
    beq.w   cb_out
    lea     -8(%sp),%sp
    movem.l %d2-%d3,(%sp)
    jsr     cl_pcue
    moveq   #0,%d2                      | d2 = 1: redraw the screen (a cue started, changed, landed or went)
    cmp.w   cl_pcq,%d0
    beq.b   cb_pk
    move.w  %d0,cl_pcq
    moveq   #1,%d2
cb_pk:
    jsr     cl_cueslot
    cmp.l   cl_cq,%d0                   | CL46: not the track cue drawn last: redraw
    beq.b   cb_tq
    moveq   #1,%d2
cb_tq:
    moveq   #0,%d3                      | d3 = something cued shows (its text blinks)
    tst.l   %d0
    bpl.b   cb_cq
    move.w  cl_pcq,%d0
    cmpi.w  #-1,%d0
    beq.b   cb_clk
cb_cq:
    moveq   #1,%d3
|   CLYPS 2 (the author, 2026-11-26): ONE clock for every blink in Clyps, locked to stock's locked-trig flash (cl_blink,
|   the LED tick, restarts it: ~0.5 s): on (cl_cph) the first 20 UI ticks (a cued text shows, flashing LEDs lit), off the rest; and the
|   arrows on the highlight / the select box (cl_rph) yellow the first 3, red the rest (stock's p-locked trig). The grid is
|   painted from these phases (cl_paint, at the UI tail: cl_lrq), so the LEDs and the screen turn on together.
cb_clk:
    moveq   #0,%d0
    move.b  cl_bt,%d0                   | d0 = UI ticks since stock's LED tick (0 = the first after it): the phases
    moveq   #1,%d1                      | read this count, cl_bt keeps the next one (C2-H: comparing after the
    add.l   %d0,%d1                     | increment gave a 2-tick flick and 19 on)
    cmpi.l  #60,%d1                     | (cl_blink restarts it every ~30; free-running only if its tick stops)
    bcs.b   cb_k
    moveq   #0,%d1
cb_k:
    move.b  %d1,cl_bt
    moveq   #0,%d1
    cmpi.l  #3,%d0                      | the arrows' yellow flick: 3 ticks at the on edge (stock's p-locked trig)
    bcc.b   cb_r
    moveq   #1,%d1
cb_r:
    cmp.b   cl_rph,%d1
    beq.b   cb_r2
    move.b  %d1,cl_rph
    moveq   #1,%d1
    move.b  %d1,cl_lrq                  | the grid repainted at the UI tail
cb_r2:
    moveq   #0,%d1
    cmpi.l  #20,%d0
    bcc.b   cb_p
    moveq   #1,%d1
cb_p:
    cmp.b   cl_cph,%d1
    beq.b   cb_p2
    move.b  %d1,cl_cph
    moveq   #1,%d1
    move.b  %d1,cl_lrq
    or.l    %d3,%d2                     | the screen too, when a cued text shows
cb_p2:
    tst.l   %d2
    beq.b   cb_nd
    moveq   #1,%d0
    move.b  %d0,cl_drq                  | CL39b: the sys task draws (cl_uitail), never this UI task
cb_nd:
    movem.l (%sp),%d2-%d3
    addq.l  #8,%sp
    tst.b   cl_drq
    bne.b   cb_post
    tst.b   cl_lrq
    beq.b   cb_out
cb_post:
    jmp     cl_dpost
cb_out:
    rts

| cl_dreq / cl_dpost (CL39b, 2026-11-20; the UI task's tick only): the UI tick (cl_uitick) runs in the UI task (prio 3,
| 0x40056c40, queue 0x460d1664), every other cl_draw -- keys, the UI tail -- in the sys task (prio 1, queue 0x460d17ae).
| A draw from the tick preempted a sys-task draw midway (CL39 on the unit: garbage text, blank cells, stray pixels after
| loads: cl_buf, the surface and the XORed cells are shared). So the tick only asks: cl_drq, and a type-0 message on the
| sys queue, which the loop sends straight to its tail 0x40062d1c (msg[0] - 1 = 255 > 77, 0x40061ce2; the UI gate's
| own tail post): cl_uitail draws there. The kernel post 0x40000c3c from a task (not the frame path), as DIRECT JUMP
| posts on this queue. Uses d0-d1/a0-a1.
cl_dreq:
    moveq   #1,%d0
    move.b  %d0,cl_drq
cl_dpost:                               | CL39c: one message outstanding at most (cl_dpend, cleared by the tail)
    tst.b   cl_dpend
    bne.b   dp_out
    moveq   #1,%d0
    move.b  %d0,cl_dpend
dp_post:
    pea     cl_dmsg
    pea     SYS_Q
    jsr     KPOST
    addq.l  #8,%sp
dp_out:
    rts

| cl_hideunder / cl_showunder (CL37, the user 2026-11-15): Clyps' window is 112 px wide; a SETUP window under it (full
| width) shows at its edges (page 1's edges are the main screen's track tabs, which stay). The current page object
| [0x400bcd14] holds its SETUP window at +8 while SETUP is open (measured: the compositor list head -> tail = the main
| screen 0x460d1758, SETUP 0x46c7d384 = [0x400bcd14]+8, Clyps 0x46c7d34c). While the Clyps view shows that window loses
| its visible bit (+32 bit 0; cl_hidw remembers it); peek start / Clyps' close give it back. Uses d0-d1/a0-a1.
cl_hideunder:
    movea.l 0x400bcd14,%a0
    move.l  8(%a0),%d0
    beq.b   hu_out                      | no SETUP open
    cmp.l   cl_win,%d0
    beq.b   hu_out
    movea.l %d0,%a1
    lea     35(%a1),%a1
    btst    #0,(%a1)
    beq.b   hu_out                      | not drawn anyway
    bclr    #0,(%a1)
    move.l  %d0,cl_hidw
    moveq   #1,%d0
    move.l  %d0,RDRAW
hu_out:
    rts
cl_showunder:
    move.l  cl_hidw,%d0
    beq.b   su_out
    clr.l   cl_hidw
    movea.l %d0,%a1
    lea     35(%a1),%a1
    btst    #5,(%a1)                    | still linked (a SETUP closed meanwhile stays closed)
    beq.b   su_out
    bset    #0,(%a1)
    moveq   #1,%d0
    move.l  %d0,RDRAW
su_out:
    rts

| cl_pkt (UI tick): a peek released inside stock's double-tap window comes back once it is past. Uses d0-d1/a0-a1.
cl_pkt:
    tst.b   cl_pkw
    beq.b   pt_out
    tst.b   cl_open
    beq.b   pt_clr
    moveq   #14,%d0
    cmp.l   0x460d5de0,%d0
    blt.w   kqpk_show
    rts
pt_clr:
    clr.b   cl_pkw
pt_out:
    rts

| cl_psv: detour at stock SAVE PART's only exit 0x4004a9c4 (FUN_4004a908, its one caller the Parts menu 0x4002dd12;
| replaces `movem.l (sp),d2-d4/a2-a3 ; lea 20(sp),sp`, 8 B, replayed here with the rts). CL36 (the user, 2026-11-15):
| the Part just saved becomes the original of that Part of the current bank -- ORIG TRK FULL / ORIG PTN+PRT bring it
| back as saved; the sequences' originals are untouched. Its slices kept from before Clyps (the CL29 shadow) go too,
| the saved Part being the new baseline. d4 = the Part; the bank = the one in the SRAM mirror (UI_BANK); no originals
| for it yet: nothing. octabam: this exit belongs to STORE (partsaved) -- a Clyps module is a STORE client there.
    .ifdef CL_OCTABAM
cl_st_partsaved:                        | STORE's partsaved (d0 = the Part): as cl_psv, d4 = the Part
    move.l  %d0,%d4
    .endif
cl_psv:
    moveq   #0,%d0
    move.b  UI_BANK,%d0
    andi.l  #15,%d0
    move.w  cl_snapok,%d1
    btst    %d0,%d1
    beq.b   pv3_out
    move.l  %d4,%d1
    andi.l  #3,%d1                      | d1 = the Part
    move.l  %d0,%d2
    lsl.l   #2,%d2
    add.l   %d1,%d2
    add.l   %d2,%d2
    lea     cl_shok,%a0
    clr.w   (%a0,%d2.l)                 | its 16 tracks' shadow bits ((bank * 4 + Part) * 16 + t)
    move.l  #PARTSZ,%d3
    muls.l  %d1,%d3                     | d3 = Part * PARTSZ
    movea.l 0x46c82456,%a0              | the current bank's blob
    adda.l  #PART_OFF,%a0
    adda.l  %d3,%a0                     | src = its working Part (just saved)
    move.l  #BANKSZ,%d2
    muls.l  %d0,%d2
    addi.l  #SNAPB+PART_OFF,%d2
    add.l   %d3,%d2                     | dst = the originals' Part
    pea     PARTSZ
    move.l  %a0,-(%sp)
    move.l  %d2,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
pv3_out:
    .ifdef CL_OCTABAM
    rts                                 | STORE replays stock's epilogue
    .else
    movem.l (%sp),%d2-%d4/%a2-%a3
    lea     20(%sp),%sp
    rts
    .endif


cl_playing:
    jsr     cl_trk
| cl_playt (d0 = track): the same for any track
cl_playt:
    move.l  %d2,-(%sp)
    add.l   %d0,%d0
    move.l  %d0,%d1                     | d1 = 2 * track
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0                 | d0 = the playing pattern
    lea     cl_home,%a0
    moveq   #0,%d2
    move.b  (%a0,%d1.l),%d2
    lsl.l   #8,%d2
    move.b  1(%a0,%d1.l),%d2
    cmp.l   %d0,%d2
    bne.b   cy_rec
    lea     cl_src,%a0
    moveq   #0,%d0
    move.b  (%a0,%d1.l),%d0
    lsl.l   #8,%d0
    move.b  1(%a0,%d1.l),%d0
cy_out:
    move.l  (%sp)+,%d2
    rts
cy_rec:                                 | CL47 (the user, 2026-11-24): the last load homed elsewhere -- this pattern's
    move.l  %d0,%d2                     | own record (cl_bxt), else the pattern itself
    lsr.l   #4,%d2
    move.l  %d0,-(%sp)
    andi.l  #15,%d0
    add.l   %d0,%d2                     | d2 = P, bank << 4 | pattern
    move.l  %d2,%d0
    lsl.l   #5,%d0
    add.l   %d1,%d0
    lsr.l   #1,%d0                      | P * 16 + track
    lea     cl_bxt,%a0
    move.b  (%a0,%d0.l),%d1
    move.l  (%sp)+,%d0
    andi.l  #0xff,%d1
    beq.b   cy_out                      | none: the pattern itself
    eor.l   %d2,%d1                     | the source, bank << 4 | slot
    move.l  %d1,%d0
    lsr.l   #4,%d0
    lsl.l   #8,%d0
    andi.l  #15,%d1
    or.l    %d1,%d0
    bra.b   cy_out

| cl_bxrec (d0 = track, d1 = a load's code: bank << 8 | slot; SRC_* << 8 or the pattern's own slot = none): CL47 (the
| user, 2026-11-24) the select box per track AND pattern -- the slot last loaded into that track while that pattern
| played, kept when the pattern changes: cl_bxt[P * 16 + track] = (bank << 4 | slot) ^ P, P = bank << 4 | pattern
| (0 = none: the pattern's own slot). Written for the playing pattern beside cl_home / cl_src (cl_provset, cl_apply,
| cl_hoff); a card reload of a pattern clears its row; a project load clears it all (boot: .dram's zeros). Uses d0-d1/a0.
cl_bxrec:
    move.l  %d2,-(%sp)
    move.l  %d0,-(%sp)                  | the track
    moveq   #0,%d2
    move.b  PLAY_BANK,%d2
    lsl.l   #4,%d2
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    add.l   %d0,%d2                     | d2 = P
    move.l  %d1,%d0
    lsr.l   #8,%d0
    cmpi.l  #16,%d0
    bcc.b   bx_off                      | SRC_ORIG / SAVED / CARD: none
    lsl.l   #4,%d0
    andi.l  #15,%d1
    or.l    %d0,%d1
    eor.l   %d2,%d1                     | the pattern's own slot: 0
    bra.b   bx_st
bx_off:
    moveq   #0,%d1
bx_st:
    lsl.l   #4,%d2
    add.l   (%sp)+,%d2
    lea     cl_bxt,%a0
    move.b  %d1,(%a0,%d2.l)
    move.l  (%sp)+,%d2
    rts
| cl_hoff (d0 = track): its provenance off -- cl_home and the playing pattern's record (CL47). Uses d0-d1/a0.
cl_hoff:
    move.l  %d0,-(%sp)
    moveq   #-1,%d1
    bsr.b   cl_bxrec
    move.l  (%sp)+,%d0
    add.l   %d0,%d0
    lea     cl_home,%a0
    moveq   #-1,%d1
    move.b  %d1,(%a0,%d0.l)
    move.b  %d1,1(%a0,%d0.l)
    rts

| cl_nlocks (a0 = a track record, d0 = its track, MIDI 8..15) -> d0 = its locks, counted by STEP as the trigs
| are (at most 64; the user, 2026-11-06): the steps with a trigless (lock) trig (+0x08) or a parameter lock (a
| 32 B row of the 64 with a byte != 0xff: audio +0x59, MIDI +0x30), each step once. Step n is bit n of the
| 64-bit mask, stored big-endian (+0 = steps 63..32, +4 = 31..0) -- checked on 100 real tracks: the locked rows
| lie on the trig steps. Keeps d2-d7/a0/a2-a6.
cl_nlocks:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a0,(%sp)
    lea     0x59(%a0),%a1
    cmpi.l  #8,%d0
    bcs.b   nl_a
    lea     0x30(%a0),%a1
nl_a:
    move.l  8(%a0),%d4                  | d4 = steps 63..32: the lock trigs, then | the locked rows
    move.l  12(%a0),%d5                 | d5 = steps 31..0
    moveq   #0,%d2                      | d2 = step
nl_r:
    move.l  %d2,%d0                     | a step a lock trig already counts: its row is not read (the
    cmpi.l  #32,%d0                     | user, 2026-11-07)
    bcc.b   nl_rh
    btst    %d0,%d5
    bne.b   nl_n
    bra.b   nl_rs
nl_rh:
    subi.l  #32,%d0
    btst    %d0,%d4
    bne.b   nl_n
nl_rs:
    moveq   #0,%d0
nl_b:
    move.b  (%a1,%d0.l),%d1
    cmpi.b  #-1,%d1
    bne.b   nl_hit
    addq.l  #1,%d0
    cmpi.l  #32,%d0
    bne.b   nl_b
    bra.b   nl_n
nl_hit:
    move.l  %d2,%d0
    cmpi.l  #32,%d0
    bcc.b   nl_hi
    bset    %d0,%d5
    bra.b   nl_n
nl_hi:
    subi.l  #32,%d0
    bset    %d0,%d4
nl_n:
    lea     32(%a1),%a1
    addq.l  #1,%d2
    cmpi.l  #64,%d2
    bne.b   nl_r
    moveq   #0,%d1
    move.l  %d4,%d0
    bsr.w   cl_popc
    move.l  %d5,%d0
    bsr.w   cl_popc
    move.l  %d1,%d0
    movem.l (%sp),%d2-%d5/%a0
    lea     20(%sp),%sp
    rts

| cl_classify(rec, midi) -> d0 = 0 empty, 1 half (data, no sample/note trigs), 2 full
cl_classify:
    movea.l 4(%sp),%a0
    move.l  (%a0),%d0                   | +0x00 note / sample trigs
    or.l    4(%a0),%d0
    bne.b   cf_full
    tst.l   8(%sp)
    bne.b   cf_midi
    lea     8(%a0),%a1                  | audio: +0x08..+0x37 trigless layers + recorder trigs
    moveq   #12,%d1
cf_lay:
    tst.l   (%a1)+
    bne.b   cf_half
    subq.l  #1,%d1
    bne.b   cf_lay
    lea     0x59(%a0),%a1               | locks: 64 x 32 B, 0xff = none (byte-aligned)
    bra.b   cf_locks
cf_midi:
    move.l  8(%a0),%d0                  | MIDI: +0x08 trigless layer
    or.l    12(%a0),%d0
    bne.b   cf_half
    lea     0x30(%a0),%a1
cf_locks:
    move.l  #0x800,%d1
cf_lk:
    moveq   #0,%d0
    move.b  (%a1)+,%d0
    cmpi.l  #0xff,%d0
    bne.b   cf_half
    subq.l  #1,%d1
    bne.b   cf_lk
    moveq   #0,%d0
    rts
cf_half:
    moveq   #1,%d0
    rts
cf_full:
    moveq   #2,%d0
    rts

| rebuild the 16 classes for (cl_bank, active track), then redraw the view and the grid
cl_refresh:
    lea     -16(%sp),%sp
    movem.l %d2-%d4/%a2,(%sp)
    jsr     cl_trk                      | another track than at the last refresh (TRACK, [MIDI], a group's
    cmp.b   cl_lastt,%d0                | view): the track left keeps its pre-select arrows (cl_pre), the
    beq.b   crf_same                    | new one gets ITS own back, else the box on its sequence (the user,
    move.l  %d0,-(%sp)                  | 2026-11-04 / 06); in a group the position is shared and stays
    moveq   #0,%d0                      | (2026-11-05)
    move.b  cl_lastt,%d0
    jsr     cl_psave
    move.l  (%sp)+,%d0
    jsr     cl_pload                    | (a group too: every member its own arrows, the user 2026-11-06)
    tst.l   %d0
    bne.b   crf_same
    jsr     cl_boxhome
crf_same:
    moveq   #0,%d0                      | the one cursor choke point: 16 slots
    move.b  cl_cur,%d0
    andi.l  #15,%d0
    move.b  %d0,cl_cur
crf_cur:
    jsr     cl_trk
    move.l  %d0,%d3                     | d3 = track
    move.b  %d0,cl_lastt
    move.l  %d3,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d4                     | d4 = record offset
    moveq   #0,%d2                      | d2 = pattern
crf_lp:
    move.l  %d2,-(%sp)
    moveq   #0,%d0
    move.b  cl_bank,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    adda.l  %d4,%a0
    moveq   #0,%d0
    cmpi.l  #8,%d3
    scc     %d0                         | MIDI flag
    move.l  %d0,-(%sp)
    move.l  %a0,-(%sp)
    jsr     cl_classify
    addq.l  #8,%sp
    lea     cl_cls,%a0
    move.b  %d0,(%a0,%d2.l)
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   crf_lp
    movem.l (%sp),%d2-%d4/%a2
    lea     16(%sp),%sp
    jsr     cl_draw
    clr.l   -(%sp)
    jsr     LED_PAINT
    addq.l  #4,%sp
    rts

| ================================================================ loads
| d0 = the tracks a load / restore acts on, bit t (MIDI 8..15): the group's members, or the active
| track. Uses d0, d1.
cl_targets:
    move.l  cl_gmask,%d0
    bne.b   tg_out
    jsr     cl_trk
    moveq   #1,%d1
    lsl.l   %d0,%d1
    move.l  %d1,%d0
tg_out:
    andi.l  #0xffff,%d0
    rts

| cl_cueload(t, code, now): source `code` (bank<<8 | pattern, SRC_SAVED<<8, SRC_ORIG<<8; + 0x10000 =
| FULL, with its machine / FX: audio only, a MIDI load always is) onto track t of the playing pattern. Stopped: at once. Running: cued (scope §1.5a), the sequencer tick lands
| it (cl_land / cl_wrap); now != 0 arms it at once: it lands at the track's next window start,
| phase-continuous ([FUNC]+[NO], O3).
cl_cueload:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    move.l  24(%sp),%d3                 | d3 = track
    move.l  28(%sp),%d2                 | d2 = code
    move.l  32(%sp),%d4                 | d4 = now
    move.l  %d2,%d5
    swap    %d5
    andi.l  #1,%d5                      | d5 = FULL (the MIDI side too since 2026-10-30: the user
                                        | wants SEQ vs FULL there as on the audio side)
    andi.l  #0xffff,%d2
|   the incoming data already plays -- the record and its effective length / scale (cl_samein), and for
|   FULL the track's Part slice (cl_slsame): nothing is loaded, a pending cue for the track goes, the
|   provenance follows the pick (the user, 2026-11-06: "unless the playing data already matches")
    lea     cl_cue,%a2
    tst.b   cl_noskip                   | a pattern landing whose Part link changes: every track lands
    bne.b   lo_go
    jsr     cl_samein
    tst.l   %d0
    bne.b   lo_go
    tst.l   %d5
    beq.b   lo_same
    jsr     cl_slsame
    tst.l   %d0
    bne.b   lo_go
lo_same:
    jsr     cl_provset
    jsr     cl_nsame                    | CLYPS 2: its name comes all the same (a rename shows with the next load)
    bra.w   lo_cancel
lo_go:
    moveq   #1,%d0                      | CLYPS 2: a load that changes something (the undo's commit, cl_ucommit)
    move.b  %d0,cl_uchg
    moveq   #0,%d0                      | C2-AE: the tracks it loads (the undo's flash, cl_undo)
    move.w  cl_ldm,%d0
    bset    %d3,%d0
    move.w  %d0,cl_ldm
    addq.l  #1,cl_cxq                   | C2-AC: a load (no cancel toast)
    tst.l   RUNNING
    bne.b   lo_cue
    move.l  %d5,-(%sp)
    move.l  %d2,%d0
    andi.l  #0xff,%d0
    move.l  %d0,-(%sp)
    move.l  %d2,%d0
    lsr.l   #8,%d0
    move.l  %d0,-(%sp)
    move.l  %d3,-(%sp)
    jsr     cl_apply                    | at once
    lea     16(%sp),%sp
    tst.b   cl_bat
    beq.b   lo_post
    moveq   #1,%d0                      | a batch: its UI side once, at cl_bend
    lsl.l   %d3,%d0
    or.l    %d0,cl_batm
    bra.w   lo_out
lo_post:
    move.l  %d3,-(%sp)
    jsr     cl_post_ui
    addq.l  #4,%sp
    bra.w   lo_out
lo_cue:
    lea     cl_cue,%a2
lo_set:
    move.l  %d3,%d1
    add.l   %d1,%d1
    move.w  %d2,(%a2,%d1.l)             | cue[t] = code
    moveq   #0,%d0                      | C2-AB: cued by the load in progress (cl_ucommit)
    move.w  cl_ucm,%d0
    bset    %d3,%d0
    move.w  %d0,cl_ucm
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    lea     cl_cueh,%a0
    move.w  %d0,(%a0,%d1.l)             | the pattern it is aimed at
    lea     cl_cuef,%a0
    move.b  %d5,(%a0,%d3.l)
|   CL25 (the user, 2026-11-11): the kind of landing -- 1 in place (now: ORIG / temp / card, the track's
|   next step), 2 DIRECT JUMP on (the next master step, armed at once as DIRECT JUMP arms at the request),
|   0 cued (the CHAIN AFTER gate / the master wrap). It picks the step grid and the trig conditions.
    moveq   #1,%d1
    tst.l   %d4
    bne.b   lo_kind
    moveq   #0,%d1
.ifdef CL_DJMODE
    tst.l   DJ_MODE
    beq.b   lo_kind
    moveq   #2,%d1
    moveq   #1,%d4                      | armed at once
.endif
lo_kind:
    lea     cl_inst,%a0
    move.b  %d1,(%a0,%d3.l)
    lea     cl_arm,%a0
    move.b  %d4,(%a0,%d3.l)             | 0 = wait for the gate; 1 = armed already
    jsr     cl_count
    bra.b   lo_out
lo_cancel:
    move.l  %d3,%d1
    add.l   %d1,%d1
    move.w  (%a2,%d1.l),%d0             | C2-AC: a cue there went (cl_exec's toast)
    cmpi.w  #-1,%d0
    beq.b   lo_cn0
    addq.l  #1,cl_cxn
lo_cn0:
    moveq   #-1,%d0
    move.w  %d0,(%a2,%d1.l)
    lea     cl_arm,%a0
    clr.b   (%a0,%d3.l)
    jsr     cl_count
lo_out:
    movem.l (%sp),%d2-%d5/%a2
    lea     20(%sp),%sp
    rts

| cl_samein (d3 = track, d2 = code: bank << 8 | pattern / SRC_* << 8) -> d0 = 0 when that source's record equals
| what the track plays now -- cl_same (audio +0x899 aside) and the same effective length / scale. 1 otherwise
| or without the source. Keeps d2-d7/a2-a6.
cl_samein:
    lea     -16(%sp),%sp
    movem.l %d4-%d5/%a2-%a3,(%sp)
    moveq   #0,%d0
    move.b  %d2,%d0
    move.l  %d0,-(%sp)                  | spat
    move.l  %d2,%d0
    lsr.l   #8,%d0
    andi.l  #0xff,%d0
    move.l  %d0,-(%sp)                  | sbank
    move.l  %d3,-(%sp)
    jsr     cl_srcrec
    lea     12(%sp),%sp
    move.l  %a0,%d4
    beq.b   si_ne
    movea.l %a0,%a3                     | a3 = the source record
    lsl.l   #8,%d0
    or.l    %d1,%d0
    movea.l %d0,%a2                     | a2 = its effective length << 8 | scale
    move.l  %d3,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d5                     | d5 = the record offset
    move.l  %d3,%d4                     | d4 = the track (cl_efflen)
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    move.l  %a0,-(%sp)
    jsr     cl_efflen                   | the playing one's
    movea.l (%sp)+,%a0
    cmpa.l  %d0,%a2
    bne.b   si_ne
    adda.l  %d5,%a0
    movea.l %a3,%a1
    move.l  %d3,%d0
    jsr     cl_same
    bra.b   si_out
si_ne:
    moveq   #1,%d0
si_out:
    movem.l (%sp),%d4-%d5/%a2-%a3
    lea     16(%sp),%sp
    rts

| cl_slsame (d3 = track, d2 = code) -> d0 = 0 when the track's Part slice (cl_slA / cl_slM) in the playing Part
| equals that source's: a slot -> its pattern's Part; SRC_ORIG -> the playing pattern's Part as loaded;
| SRC_SAVED -> the Part saved with it. 1 otherwise. Keeps d2-d7/a2-a6.
cl_slsame:
    lea     -28(%sp),%sp
    movem.l %d2-%d6/%a2-%a3,(%sp)
    move.l  %d2,%d4
    lsr.l   #8,%d4
    andi.l  #0xff,%d4                   | d4 = sbank / SRC_*
    cmpi.l  #SRC_SAVED,%d4
    bne.b   ss_ns
    lea     cl_svalid,%a0
    tst.b   (%a0,%d3.l)
    beq.w   ss_ne
    move.l  %d3,%d0
    move.l  #PARTSZ,%d1
    muls.l  %d1,%d0
    movea.l #SAVEPART,%a3
    adda.l  %d0,%a3
    bra.b   ss_live
ss_ns:
    cmpi.l  #SRC_CARD,%d4
    bne.b   ss_nc
    tst.b   rq_stok
    beq.w   ss_ne
    movea.l #RQ_PART,%a3
    bra.b   ss_live
ss_nc:
    cmpi.l  #SRC_ORIG,%d4
    bne.b   ss_slot
    jsr     cl_origok
    tst.l   %d0
    beq.w   ss_ne
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #SNAPB,%a1
    jsr     cl_partin
    movea.l %a0,%a3
    bra.b   ss_live
ss_slot:
    move.l  %d4,%d0
    moveq   #0,%d1
    move.b  %d2,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin
    move.l  %a0,-(%sp)                  | CL29: a slice Clyps overwrote in that Part reads as it was
    move.l  %d0,-(%sp)
    move.l  %d4,-(%sp)
    move.l  %d3,-(%sp)
    jsr     cl_shsrc
    lea     16(%sp),%sp
    movea.l %d0,%a3                     | a3 = the source Part
ss_live:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin
    movea.l %a0,%a2                     | a2 = the playing Part
    move.l  %d3,%d2
    lea     cl_slA,%a1
    cmpi.l  #8,%d2
    bcs.b   ss_seg
    subq.l  #8,%d2
    lea     cl_slM,%a1
ss_seg:
    moveq   #0,%d0
    move.w  (%a1)+,%d0                  | offset
    cmpi.l  #0xffff,%d0
    beq.b   ss_eq
    moveq   #0,%d1
    move.w  (%a1)+,%d1                  | stride
    muls.l  %d2,%d1
    add.l   %d1,%d0
    moveq   #0,%d3
    move.w  (%a1)+,%d3                  | size
    moveq   #0,%d4
    move.w  (%a1)+,%d4                  | count
    moveq   #0,%d5
    move.w  (%a1)+,%d5                  | step
ss_rep:
    move.l  %d3,%d1
    lea     (%a2,%d0.l),%a0
    move.l  %a1,-(%sp)
    lea     (%a3,%d0.l),%a1
ss_b:
    move.b  (%a0)+,%d6
    cmp.b   (%a1)+,%d6
    bne.b   ss_neb
    subq.l  #1,%d1
    bne.b   ss_b
    movea.l (%sp)+,%a1
    add.l   %d5,%d0
    subq.l  #1,%d4
    bne.b   ss_rep
    bra.b   ss_seg
ss_neb:
    addq.l  #4,%sp
ss_ne:
    moveq   #1,%d0
    bra.b   ss_out
ss_eq:
    moveq   #0,%d0
ss_out:
    movem.l (%sp),%d2-%d6/%a2-%a3
    lea     28(%sp),%sp
    rts

| cl_provset (d3 = track, d2 = code): the provenance of a load that needed no data -- a slot (or SAVED): the
| track plays it on the playing pattern; its own slot / SRC_ORIG: none. Uses d0-d1/a0.
cl_provset:
    move.l  %d3,%d0                     | CL47: this pattern's record too
    move.l  %d2,%d1
    jsr     cl_bxrec
    move.l  %d3,%d1
    add.l   %d1,%d1
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d2,%d0
    beq.b   pv2_off
    move.l  %d2,%d0
    lsr.l   #8,%d0
    cmpi.b  #SRC_ORIG,%d0
    beq.b   pv2_off
    cmpi.b  #SRC_CARD,%d0
    beq.b   pv2_off
    lea     cl_src,%a0
    move.b  %d0,(%a0,%d1.l)
    move.b  %d2,1(%a0,%d1.l)
    lea     cl_home,%a0
    move.b  PLAY_BANK,%d0
    move.b  %d0,(%a0,%d1.l)
    move.b  ACT_PAT,%d0
    move.b  %d0,1(%a0,%d1.l)
    rts
pv2_off:
    lea     cl_home,%a0
    moveq   #-1,%d0
    move.b  %d0,(%a0,%d1.l)
    move.b  %d0,1(%a0,%d1.l)
    rts

| cl_exec(k): an execution -- [YES] (k = -1) or a trig (k = its slot), [FUNC] = FULL (the user, 2026-11-06). For
| every target (cl_targets: the group's members, or the active track) the slot it takes:
|   * a trig: the active track the trig's slot (of the shown bank); with [CUE] held every member that slot;
|   * else its pre-select arrows (the active track's on screen; another member's record, cl_pre);
|   * else its select box (where its sequence was loaded from);
|   * else its highlight (its own slot): its original (SRC_ORIG).
| Each through cl_cueload (cued while running; nothing when it already plays that data), in one batch; the
| active track's slot gets the load confirmation (its own slot: the header's ORIG flash).
cl_exec:
    lea     -28(%sp),%sp
    movem.l %d2-%d7/%a2,(%sp)
    clr.l   cl_cxn                      | C2-AC (the author, 2026-11-30): a press of what plays already cancels the
    clr.l   cl_cxq                      | cues it had -- "CUE CANCELLED" / "CUES CANCELLED" when nothing loads
    move.l  32(%sp),%d7                 | d7 = k
    jsr     cl_trk
    move.l  %d0,%d6                     | d6 = the active track
    jsr     cl_targets
    move.l  %d0,%d5                     | d5 = the targets
    beq.w   ex2_out                     | none ([CUE] held, no member)
    moveq   #0,%d4
    tst.b   cl_fn
    beq.b   ex2_f
    move.l  #0x10000,%d4                | d4 = FULL
ex2_f:
    movea.l #-1,%a2                     | a2 = the active track's slot
    jsr     cl_bbeg
    moveq   #0,%d2
ex2_l:
    btst    %d2,%d5
    beq.w   ex2_n
    tst.l   %d7
    bmi.b   ex2_nk
    tst.b   cl_cuh                      | a trig with [CUE] held: every member that slot (the user,
    bne.b   ex2_trig                    | 2026-11-06: one slot for all, as before)
ex2_nk:
    cmp.l   %d6,%d2
    bne.b   ex2_rec
    tst.l   %d7
    bmi.b   ex2_act
ex2_trig:
    moveq   #0,%d3                      | the active track (or, [CUE] held, any member), a trig: its slot
    move.b  cl_bank,%d3
    lsl.l   #8,%d3
    or.l    %d7,%d3
    bra.w   ex2_have
ex2_act:
    moveq   #0,%d3                      | the active track's arrows (CLYPS 2: always shown)
    move.b  cl_sbank,%d3
    lsl.l   #8,%d3
    move.b  cl_cur,%d3
    bra.w   ex2_have
ex2_rec:
    lea     cl_pre,%a0                  | another member's arrows
    move.l  %d2,%d0
    add.l   %d0,%d0
    moveq   #0,%d3
    move.w  (%a0,%d0.l),%d3
    btst    #15,%d3
    beq.b   ex2_box
    andi.l  #0x0f0f,%d3
    bra.b   ex2_have
ex2_box:
    move.l  %d2,%d0                     | its select box, else its own slot
    jsr     cl_playt
    move.l  %d0,%d3
    move.l  %d3,%d0
    lsr.l   #8,%d0
    cmpi.l  #16,%d0
    bcs.b   ex2_have
    moveq   #0,%d3                      | SAVED (no select box): its own slot
    move.b  PLAY_BANK,%d3
    lsl.l   #8,%d3
    move.b  ACT_PAT,%d3
ex2_have:
    cmp.l   %d6,%d2
    bne.b   ex2_nact
    movea.l %d3,%a2
ex2_nact:
    moveq   #0,%d0                      | its own slot: its original
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d3,%d0
    bne.b   ex2_ld
    jsr     cl_origok
    tst.l   %d0
    beq.b   ex2_n                       | no originals: nothing
    move.l  #SRC_ORIG<<8,%d3
ex2_ld:
    or.l    %d4,%d3
    move.l  %d3,%d0                     | a load (not a restore): the whole execution is cued (the user,
    lsr.l   #8,%d0                      | 2026-11-09: a mixed one lands at the cued point, together)
    cmpi.b  #SRC_ORIG,%d0
    beq.b   ex2_st
    moveq   #1,%d0
    move.b  %d0,cl_xany
ex2_st:
    lea     cl_xc,%a0
    move.l  %d2,%d0
    lsl.l   #2,%d0
    move.l  %d3,(%a0,%d0.l)
ex2_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.w   ex2_l
|   C2-AD (the author on C2-AC, 2026-11-30): the active track's pick is what it plays and cues wait on the targets --
|   a cancel of them all, nothing loads (a Multi member's own arrows / box would cue its slot again and land it)
    btst    %d6,%d5
    beq.b   ex2_go
    tst.b   cl_noskip
    bne.b   ex2_go
    jsr     cl_cxmask
    and.l   %d5,%d0
    beq.b   ex2_go
    lea     cl_xc,%a0
    move.l  (%a0,%d6.l*4),%d2
    bmi.b   ex2_go
    move.l  %d6,%d3
    move.l  %d2,%d4                     | (d4: FULL, bit 16)
    andi.l  #0xffff,%d2
    jsr     cl_samein
    tst.l   %d0
    bne.b   ex2_go
    btst    #16,%d4
    beq.b   ex2_cx
    jsr     cl_slsame
    tst.l   %d0
    bne.b   ex2_go
ex2_cx:
    move.l  %d5,%d0
    jsr     cl_cxtrk
    bra.w   ex2_none
ex2_go:
.ifdef CL_GATE
    moveq   #-1,%d1                     | KYOTI V1.8BC: a second BLKPYRAMD on a core -- the whole execution is
    jsr     cl_bpgate                   | refused (cl_bpgate; each target its code in cl_xc)
    tst.l   %d0
    beq.w   ex2_bp
.endif
|   pass 2: restores in place (the track's next step, in phase), unless something here loads
    moveq   #0,%d2
ex2_p:
    lea     cl_xc,%a0
    move.l  %d2,%d0
    lsl.l   #2,%d0
    move.l  (%a0,%d0.l),%d3
    bmi.b   ex2_pn
    moveq   #-1,%d0
    move.l  %d0,(%a0,%d2.l*4)
    moveq   #1,%d0
    tst.b   cl_xany
    beq.b   ex2_now
    moveq   #0,%d0
ex2_now:
    move.l  %d0,-(%sp)
    move.l  %d3,-(%sp)
    move.l  %d2,-(%sp)
    jsr     cl_cueload
    lea     12(%sp),%sp
ex2_pn:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   ex2_p
    clr.b   cl_xany
    jsr     cl_bend
|   the confirmation: the active track's slot
    move.l  %a2,%d0
    bmi.b   ex2_out
    moveq   #0,%d1
    move.b  PLAY_BANK,%d1
    lsl.l   #8,%d1
    move.b  ACT_PAT,%d1
    cmp.l   %d1,%d0
    beq.b   ex2_hdr
    move.w  %d0,cl_fcode                | the flash on the loaded slot (the arrows stay where they are)
    jsr     cl_flstart
    bra.b   ex2_out
ex2_hdr:
    move.w  %d0,cl_fcode                | its own slot: CL34 (the user, 2026-11-13) the highlighted slot flashes,
                                        | the header reads ORIG TRK SEQ / ALL steadily meanwhile
    jsr     cl_florig
ex2_out:
    move.l  cl_cxn,%d0
    beq.b   ex2_nt
    tst.l   cl_cxq
    bne.b   ex2_nt
    jsr     cl_cxtoast
ex2_nt:
    movem.l (%sp),%d2-%d7/%a2
    lea     28(%sp),%sp
    rts
.ifdef CL_GATE
ex2_bp:                                 | refused: nothing loads -- every target's code goes, the batch ends empty
.endif
ex2_none:
    lea     cl_xc,%a0
    moveq   #15,%d0
    moveq   #-1,%d1
eb_l:
    move.l  %d1,(%a0,%d0.l*4)
    subq.l  #1,%d0
    bpl.b   eb_l
    clr.b   cl_xany
    jsr     cl_bend
    bra.w   ex2_out

.ifdef CL_GATE
| ---------------------------------------------------------------- KYOTI V1.8BC: one BLKPYRAMD per DSP core
| (the author, 2026-11-17) A FULL load that would put a second BLACKPYRAMIDS_303 track on a DSP core (T1-4,
| T5-8) is refused whole -- its sequence too, every member of a group, nothing loaded or cued -- with that
| feature's toast (ONE 303 PER CORE!). Asked before every FULL load: an execution (cl_exec, ORIG
| SEQ/MCH/FX too), ORIG PTN+PART (cl_restorepat), a temp reload (ty_ours), the card's (cl_rqarm, cl_rqarm1).
| cl_bpgate (d0 = the tracks, bit t; d1 = the code for each, -1: each its cl_xc) -> d0 = 1 go, 0 refused
| (cl_bpno = 1). The question is BLACKPYRAMIDS_303's: BP_CLASH = its bp_refuse_load(dst, src[8], tracks), dst
| the playing pattern's Part, src[t] the Part t's slice comes from -- this load's, or a FULL load still cued
| for t -- else 0. Keeps d2-d7/a2-a6.
| The waiting loads (2026-12-04, cl_mcwait / cl_wguard): d1 = -2 asks again for every FULL load still cued (its
| tracks are "this load", d0 unused; cl_bpno untouched); -3 the same from the sequencer tick with its own sources
| buffer (cl_bpsv2: the tick may preempt a press's question halfway). Both quiet (2026-12-05): no toast, the message
| kept in cl_mcmsg (BLACKPYRAMIDS_303's rule asked by cl_bpq, as its own bp_refuse_load toasts) -- cl_mcwait shows
| it under what went ("T3 LOAD CANCELLED").
cl_bpgate:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    move.l  %d0,%d5                     | d5 = the tracks
    move.l  %d1,%d4                     | d4 = the code, or -1 / -2 / -3
    lea     cl_bpsv,%a2                 | a2 = the sources
    cmpi.l  #-2,%d4
    bgt.b   bg_nw
    bne.b   bg_w3
    jsr     cl_wfull                    | the waiting loads: their tracks
    move.l  %d0,%d5
    bra.b   bg_m
bg_w3:
    lea     cl_bpsv2,%a2
    jsr     cl_wfull
    move.l  %d0,%d5
    bra.b   bg_m
bg_nw:
    cmpi.l  #-1,%d4
    bne.b   bg_m
    moveq   #0,%d5                      | cl_exec: its targets
    moveq   #7,%d3
bg_x:
    lea     cl_xc,%a0
    move.l  (%a0,%d3.l*4),%d0
    cmpi.l  #-1,%d0
    beq.b   bg_xn
    bset    %d3,%d5
bg_xn:
    subq.l  #1,%d3
    bpl.b   bg_x
bg_m:
    moveq   #0,%d3                      | d3 = t
bg_l:
    moveq   #0,%d0                      | its source: none
    btst    %d3,%d5
    beq.b   bg_cue
    cmpi.l  #-2,%d4
    ble.b   bg_cue                      | the waiting loads: each its cue's
    move.l  %d4,%d2
    cmpi.l  #-1,%d2
    bne.b   bg_c
    lea     cl_xc,%a0
    move.l  (%a0,%d3.l*4),%d2
bg_c:
    btst    #16,%d2                     | the sequence alone: t keeps its slice
    beq.b   bg_set
    jsr     cl_bpsrc
    bra.b   bg_set
bg_cue:                                 | not in this load: a FULL load of t still cued
    lea     cl_cue,%a0
    move.l  %d3,%d1
    add.l   %d1,%d1
    moveq   #0,%d2
    move.w  (%a0,%d1.l),%d2
    cmpi.l  #0xffff,%d2
    beq.b   bg_set
    lea     cl_cuef,%a0
    tst.b   (%a0,%d3.l)
    beq.b   bg_set
    jsr     cl_bpsrc
bg_set:
    move.l  %d0,(%a2,%d3.l*4)
    addq.l  #1,%d3
    moveq   #8,%d0
    cmp.l   %d3,%d0
    bne.b   bg_l
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin                   | a0 = the playing pattern's Part
.ifdef CL_OCTABAM
    move.l  %a0,%d3                     | (d3 is free now) the Part, for cl_mcgate
.endif
.ifdef BP_CLASH
    cmpi.l  #-2,%d4
    bgt.b   bg_bpa
    movea.l %a2,%a1                     | the waiting loads: BLACKPYRAMIDS_303's rule, quietly (cl_bpq)
    move.l  %d5,%d0
    jsr     cl_bpq
    bra.b   bg_nbp
bg_bpa:
    move.l  %d5,-(%sp)
    move.l  %a2,-(%sp)
    move.l  %a0,-(%sp)
    jsr     BP_CLASH                    | 1 = refused (its toast shown)
    lea     12(%sp),%sp
bg_nbp:
.else
    moveq   #0,%d0
.endif
.ifdef CL_OCTABAM
    tst.l   %d0
    bne.b   bg_no                       | BLACKPYRAMIDS_303 refused it: one toast
    movea.l %d3,%a0
    movea.l %a2,%a1
    moveq   #0,%d1
    cmpi.l  #-2,%d4
    bgt.b   bg_mq
    moveq   #1,%d1                      | the waiting loads: quiet
bg_mq:
    move.l  %d5,%d0
    jsr     cl_mcgate                   | 1 = refused (its toast shown, or kept: cl_mcmsg)
bg_no:
.endif
    cmpi.l  #-2,%d4
    ble.b   bg_nno                      | the waiting loads: cl_bpno is the presses'
    move.b  %d0,cl_bpno
bg_nno:
    eori.l  #1,%d0
    movem.l (%sp),%d2-%d5/%a2
    lea     20(%sp),%sp
    rts

| ---------------------------------------------------------------- the waiting loads (the author, 2026-12-04)
| A load with its sound is asked at its press (cl_bpgate). One that waits -- DIRECT JUMP off: for the pattern
| change -- can meet a Part that changed meanwhile: a machine chosen in the list, a paste. Landing anyway could
| leave the Part past a machine's limit (CX OSC past its count can freeze the unit). So the waiting loads with
| their sound are asked again, all together, as one load:
|  * cl_mcwait, the UI tail after every UI message (the moment the Part changed): refused -> every one of them
|    goes, sequences too (refused whole), with the limit's message at once, and no CUE CANCELLED;
|  * cl_wguard, the sequencer tick, before any of them can land: the net under that (a change the UI tail has
|    not seen yet). Refused -> they go the same way, before a step of them sounds; the message waits for the UI
|    tail (cl_wref). (BLACKPYRAMIDS_303's own net repairs a clash only AFTER a landing: a step would sound.)
| cl_wfull -> d0 = the audio tracks with a load with its sound waiting (bit t). Uses d0-d1/a0-a1.
cl_wfull:
    move.l  %d2,-(%sp)
    moveq   #0,%d0
    moveq   #0,%d1
    lea     cl_cue,%a0
    lea     cl_cuef,%a1
wf_l:
    move.w  (%a0)+,%d2
    cmpi.w  #-1,%d2
    beq.b   wf_n
    tst.b   (%a1,%d1.l)
    beq.b   wf_n
    bset    %d1,%d0
wf_n:
    addq.l  #1,%d1
    cmpi.l  #8,%d1
    bne.b   wf_l
    move.l  (%sp)+,%d2
    rts
| cl_wdrop (d0 = tracks): their cues go (a together landing whole: every member, its flags), masked as cl_cancel
| (the tick preempts the UI task) -> d0 = the tracks that went. Uses d0-d1/a0-a1.
cl_wdrop:
    lea     -8(%sp),%sp
    movem.l %d2-%d3,(%sp)
    moveq   #0,%d1
    move.w  cl_tog,%d1
    move.l  %d1,%d2
    and.l   %d0,%d2
    beq.b   wd_nt
    or.l    %d1,%d0                     | one member: the whole together landing
wd_nt:
    move.l  %d0,%d3                     | d3 = the tracks
    move.w  %sr,%d2
    move.w  #0x2700,%sr
    lea     cl_cue,%a0
    lea     cl_arm,%a1
    moveq   #0,%d1
wd_l:
    btst    %d1,%d3
    beq.b   wd_n
    move.w  #0xffff,(%a0)
    clr.b   (%a1)
wd_n:
    addq.l  #2,%a0
    addq.l  #1,%a1
    addq.l  #1,%d1
    cmpi.l  #16,%d1
    bne.b   wd_l
    moveq   #0,%d1
    move.w  cl_tog,%d1
    and.l   %d3,%d1
    beq.b   wd_ntg
    clr.w   cl_tog
    clr.b   cl_togr
    clr.b   cl_togp
    clr.b   cl_lnkp
    clr.b   cl_lnkon
    clr.b   cl_pwhole
wd_ntg:
    move.w  %d2,%sr
    jsr     cl_count
    move.l  %d3,%d0
    movem.l (%sp),%d2-%d3
    lea     8(%sp),%sp
    rts
| cl_mcwait (the UI tail, after every UI message). Keeps d2-d7/a2-a6.
cl_mcwait:
    lea     -8(%sp),%sp
    movem.l %d2-%d3,(%sp)
    moveq   #0,%d3
    move.w  cl_wref,%d3                 | the sequencer tick refused these (cl_wguard): its message now
    beq.b   mw_ui
    clr.w   cl_wref
    bra.b   mw_msg
mw_ui:
    jsr     cl_wfull
    tst.l   %d0
    beq.b   mw_out                      | nothing waits with its sound
    moveq   #-2,%d1
    jsr     cl_bpgate                   | quiet: the message in cl_mcmsg
    tst.l   %d0
    bne.b   mw_out
    jsr     cl_wfull
    jsr     cl_wdrop
    move.l  %d0,%d3
mw_msg:
    bsr.w   cl_wmsg                     | "T3 LOAD CANCELLED" / the limit's message
mw_book:
    tst.b   cl_unew                     | the load whose cues these were is no undo (it never landed), as
    beq.b   mw_nun                      | cl_cancel: the undo stays the one before
    moveq   #0,%d0
    move.w  cl_ucm,%d0
    beq.b   mw_nun
    and.l   %d3,%d0
    cmp.w   cl_ucm,%d0
    bne.b   mw_nun
    clr.b   cl_unew
    clr.b   cl_uchg
mw_nun:
    tst.b   cl_open
    beq.b   mw_out
    jsr     cl_refresh
mw_out:
    movem.l (%sp),%d2-%d3
    lea     8(%sp),%sp
    rts
| cl_wmsg (d3 = the tracks that went): what went over the limit's message (the author, 2026-12-05) -- one track
| "T3 LOAD CANCELLED" (MIDI "M2 ..."), several "3 LOADS CANCELLED"; line 2 cl_mcmsg (MACHINE LIMIT,
| ONE 303 PER CORE!). UI task. Keeps d2-d7/a2-a6.
cl_wmsg:
    move.l  %d3,%d0
    moveq   #0,%d1
    jsr     cl_popc                     | d1 = how many
    cmpi.l  #1,%d1
    beq.b   wm_one
    move.l  %d1,-(%sp)
    pea     cl_s_wn
    pea     cl_wl1
    jsr     SPRINTF
    lea     12(%sp),%sp
    bra.b   wm_show
wm_one:
    moveq   #0,%d0
wm_f:
    btst    %d0,%d3
    bne.b   wm_t
    addq.l  #1,%d0
    cmpi.l  #16,%d0
    bne.b   wm_f
    moveq   #0,%d0
wm_t:
    moveq   #7,%d1
    and.l   %d0,%d1
    addq.l  #1,%d1
    move.l  %d1,-(%sp)                  | its number
    moveq   #'T',%d1
    cmpi.l  #8,%d0
    bcs.b   wm_tc
    moveq   #'M',%d1
wm_tc:
    move.l  %d1,-(%sp)
    pea     cl_s_w1
    pea     cl_wl1
    jsr     SPRINTF
    lea     16(%sp),%sp
wm_show:
    lea     cl_wl1,%a0
    move.l  %a0,cl_wlines
    move.l  cl_mcmsg,%d0
    move.l  %d0,cl_wlines+4
    pea     2
    pea     cl_wlines
    jsr     cl_toast2
    addq.l  #8,%sp
    rts
| cl_gany -> d0 != 0 when a load with its sound can be refused at all: BLACKPYRAMIDS_303, or a machine with a
| limit in the image. A card reload's toast, header and flash wait for its read then (cl_rqdef). Uses d0.
cl_gany:
.ifdef BP_CLASH
    moveq   #1,%d0
.else
    moveq   #0,%d0
.endif
.ifdef CL_OCTABAM
    ori.l   #mc_admit_track,%d0
.endif
    rts
| cl_wguard (the sequencer tick; d0 = 1 at the master wrap, where every cue lands; 0 in phase D, where the armed
| ones and a together landing's land): before any of the waiting loads with their sound can land, asked again,
| quietly (cl_bpgate -3). Refused -> they all go (cl_wdrop), the UI tail shows the message (cl_wref). Keeps
| d2-d7/a2-a6.
cl_wguard:
    lea     -8(%sp),%sp
    movem.l %d2-%d3,(%sp)
    move.l  %d0,%d2
    jsr     cl_wfull
    move.l  %d0,%d3                     | d3 = the waiting loads with their sound
    beq.b   wg_out
    tst.l   %d2
    bne.b   wg_ask                      | the wrap: every one lands
    moveq   #0,%d0                      | phase D: only the armed and a together landing's can land now
    move.w  cl_tog,%d0
    lea     cl_arm,%a0
    moveq   #0,%d1
wg_a:
    tst.b   (%a0,%d1.l)
    beq.b   wg_an
    bset    %d1,%d0
wg_an:
    addq.l  #1,%d1
    cmpi.l  #8,%d1
    bne.b   wg_a
    and.l   %d3,%d0
    beq.b   wg_out
wg_ask:
    moveq   #-3,%d1
    jsr     cl_bpgate
    tst.l   %d0
    bne.b   wg_out
    move.l  %d3,%d0
    jsr     cl_wdrop
    moveq   #0,%d1
    move.w  cl_wref,%d1
    or.l    %d0,%d1
    move.w  %d1,cl_wref
wg_out:
    movem.l (%sp),%d2-%d3
    lea     8(%sp),%sp
    rts
| cl_mcsig (a0 = a Part, d0 = t) -> d0 = the signature t's machine bytes carry (three bytes), 0 when t is not
| FLEX. Uses d0-d1/a1.
cl_mcsig:
    mvz.b   0x22(%a0,%d0.l),%d1         | the machine
    subq.l  #1,%d1                      | FLEX
    bne.b   ms_no
    mulu.w  #30,%d0
    lea     0x3c(%a0,%d0.l),%a1
    mvz.b   (%a1)+,%d0
    lsl.l   #8,%d0
    mvz.b   (%a1)+,%d1
    or.l    %d1,%d0
    lsl.l   #8,%d0
    mvz.b   (%a1),%d1
    or.l    %d1,%d0
    rts
ms_no:
    moveq   #0,%d0
    rts

.ifdef BP_CLASH
| cl_bpq (a0 = the playing pattern's Part, a1 = the sources, d0 = the loads' tracks) -> d0 = 1 refused: BLACKPYRAMIDS_303's
| bp_refuse_load rule (tools/ot303/cf/control.c) without its toast, for the sequencer tick -- a core (T1-4, T5-8)
| would hold two BLKPYRAMD (FLEX, 'O' 'T' 1 at Part + 0x3c + 30 * track), one of them brought by these loads. The
| message kept in cl_mcmsg. Keeps d2-d7/a2-a6.
    .equ    SIG_OT,   0x4F5401          | BLACKPYRAMIDS_303: 'O' 'T' 1
cl_bpq:
    lea     -24(%sp),%sp
    movem.l %d2-%d5/%a2-%a3,(%sp)
    movea.l %a0,%a2                     | a2 = the Part
    movea.l %a1,%a3                     | a3 = the sources
    move.l  %d0,%d5                     | d5 = the loads' tracks
    moveq   #0,%d2                      | d2 = the Part's BLKPYRAMD tracks after the landing
    moveq   #0,%d3                      | d3 = those these loads bring
    moveq   #0,%d4                      | d4 = t
bq_l:
    move.l  (%a3,%d4.l*4),%d1
    movea.l %a2,%a0
    tst.l   %d1
    beq.b   bq_p
    movea.l %d1,%a0
bq_p:
    move.l  %d4,%d0
    bsr.w   cl_mcsig
    cmpi.l  #SIG_OT,%d0
    bne.b   bq_n
    bset    %d4,%d2
    tst.l   (%a3,%d4.l*4)
    beq.b   bq_n
    btst    %d4,%d5
    beq.b   bq_n
    bset    %d4,%d3
bq_n:
    addq.l  #1,%d4
    moveq   #8,%d0
    cmp.l   %d4,%d0
    bne.b   bq_l
    move.l  #0x0f,%d4                   | each core: brought one, and two there
bq_c:
    move.l  %d3,%d0
    and.l   %d4,%d0
    beq.b   bq_cn
    move.l  %d2,%d0
    and.l   %d4,%d0
    move.l  %d0,%d1
    subq.l  #1,%d1
    and.l   %d1,%d0
    bne.b   bq_ref
bq_cn:
    cmpi.l  #0xf0,%d4
    beq.b   bq_ok
    move.l  #0xf0,%d4
    bra.b   bq_c
bq_ref:
    lea     cl_s_bp1,%a0
    move.l  %a0,cl_mcmsg
    moveq   #1,%d0
    bra.b   bq_out
bq_ok:
    moveq   #0,%d0
bq_out:
    movem.l (%sp),%d2-%d5/%a2-%a3
    lea     24(%sp),%sp
    rts
.endif

.ifdef CL_OCTABAM
| ---------------------------------------------------------------- octabam: the machines' limits
| (the author, 2026-12-04; asked of the machines since 2026-12-19, octabam #1364 / #1483) A load with its sound
| skips the machine list, whose limits keep a Part playable. CLYPS keeps no copy of them: it builds the Part as it
| will be once the loads land -- a scratch copy of the playing pattern's Part' with each sourced track's machine
| byte (Part' + 0x22 + t) and signature place (Part' + 0x3c + 30 * t, 30 bytes) taken from the Part its slice
| comes from (this load's, and every FULL load still cued) -- and asks HOOKS' mc_admit_track for each of this
| load's tracks that brings a machine the remix has (cl_ismc): every present machine's admit routine, that track
| beside the other seven, the question the machine list and a track paste ask -> 0, or the refusing machine's own
| message (MACHINE LIMIT). A load that brings none always loads, as bp_refuse_load. (Not the whole Part: a list
| pick of CX OSC beside two OCTA303 / WAVE CF is CX OSC's own question, so the Part may hold what OCTA303's
| would refuse.) mc_admit_track and mc_all_sigs are weak references the runtime link binds (0: no machine with
| a limit in the remix). The scratch is not the playing Part', so the
| machines' counts get -1 from cl_mc_after there (no double count). The sequencer tick (cl_bpgate -3, its
| sources cl_bpsv2) has its own scratch: it may preempt a press's question halfway.
| cl_mcgate (a0 = the playing pattern's Part, d0 = this load's tracks, a1 = the sources (cl_bpsv / cl_bpsv2),
| d1 = 1 quiet: the message kept in cl_mcmsg, no toast) -> d0 = 1 refused (the toast shown), else 0. Keeps
| d2-d7/a2-a6.
    .equ    MC_SCR,   UNDO_C + U_SZ             | the presses' and the UI tail's scratch Part' (cl_bss)
    .equ    MC_SCR2,  MC_SCR + PARTSZ + 2       | the sequencer tick's
    .equ    MC_SIGW,  30                        | a track's signature place
cl_mcgate:
    lea     -28(%sp),%sp
    movem.l %d2-%d5/%a2-%a4,(%sp)
    movea.l %a0,%a2                     | a2 = the Part the loads land in
    movea.l %a1,%a3                     | a3 = the sources
    move.l  %d1,%d4                     | d4 = quiet
    move.l  %d0,%d5                     | d5 = this load's tracks
    move.l  #mc_admit_track,%d0
    beq.w   mg_ok                       | no machine with a limit in the remix
    moveq   #0,%d2                      | d2 = this load's tracks that bring a machine
    moveq   #0,%d3                      | d3 = t
mg_b:
    btst    %d3,%d5
    beq.b   mg_bn
    move.l  (%a3,%d3.l*4),%d0
    beq.b   mg_bn                       | t keeps its own slice
    movea.l %d0,%a0
    move.l  %d3,%d0
    bsr.w   cl_mcsig                    | d0 = t's signature there
    bsr.w   cl_ismc
    beq.b   mg_bn
    bset    %d3,%d2
mg_bn:
    addq.l  #1,%d3
    moveq   #8,%d0
    cmp.l   %d3,%d0
    bne.b   mg_b
    tst.l   %d2
    beq.w   mg_ok                       | it brings none
    lea     MC_SCR,%a4                  | a4 = the scratch Part'
    cmpa.l  #cl_bpsv2,%a3
    bne.b   mg_s1
    lea     MC_SCR2,%a4                 | the sequencer tick's
mg_s1:
    movea.l %a2,%a0
    movea.l %a4,%a1
    move.l  #PARTSZ/4,%d0
mg_cp:                                  | the Part as it is
    move.l  (%a0)+,(%a1)+
    subq.l  #1,%d0
    bne.b   mg_cp
    move.w  (%a0),(%a1)                 | PARTSZ = 4n + 2
    moveq   #0,%d3
mg_ap:                                  | each sourced track as it lands
    move.l  (%a3,%d3.l*4),%d0
    beq.b   mg_apn
    movea.l %d0,%a0
    move.b  0x22(%a0,%d3.l),%d1         | its machine
    move.b  %d1,0x22(%a4,%d3.l)
    move.l  %d3,%d1
    mulu.w  #MC_SIGW,%d1
    lea     0x3c(%a0,%d1.l),%a0         | its signature place
    lea     0x3c(%a4,%d1.l),%a1
    moveq   #MC_SIGW,%d1
mg_ac:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d1
    bne.b   mg_ac
mg_apn:
    addq.l  #1,%d3
    moveq   #8,%d0
    cmp.l   %d3,%d0
    bne.b   mg_ap
    moveq   #0,%d3
mg_q:                                   | each track that brings a machine, beside the other seven
    btst    %d3,%d2
    beq.b   mg_qn
    move.l  %d3,%d1
    mulu.w  #MC_SIGW,%d1
    lea     0x3c(%a4,%d1.l),%a1         | its signature's place
    movea.l %a4,%a0
    move.l  %d3,%d0
    jsr     mc_admit_track              | d0 = 0, or the refusing machine's message
    bne.b   mg_no
mg_qn:
    addq.l  #1,%d3
    moveq   #8,%d0
    cmp.l   %d3,%d0
    bne.b   mg_q
    bra.b   mg_ok
mg_no:
    movea.l %d0,%a0
    tst.l   %d4
    beq.b   mg_show
    move.l  %a0,cl_mcmsg                | quiet (the sequencer tick): the UI tail shows it (cl_mcwait)
    bra.b   mg_ref
mg_show:
    pea     TOAST_DUR
    move.l  %a0,-(%sp)
    jsr     TOAST
    addq.l  #8,%sp
mg_ref:
    moveq   #1,%d0
    bra.b   mg_out
mg_ok:
    moveq   #0,%d0
mg_out:
    movem.l (%sp),%d2-%d5/%a2-%a4
    lea     28(%sp),%sp
    rts

| cl_ismc (d0 = a signature, three bytes; 0 none) -> d0 = 1 when it is a machine the remix has (HOOKS' mc_all_sigs:
| every signature it signs a track with), else 0 (a slice signed by a machine the remix lacks plays as FLEX);
| tst.l done. Uses d0-d1/a1.
cl_ismc:
    tst.l   %d0
    beq.b   ic_no
    lsl.l   #8,%d0                      | the three bytes, then 0
    move.l  #mc_all_sigs,%d1
    beq.b   ic_no
    movea.l %d1,%a1
ic_l:
    move.l  (%a1)+,%d1
    beq.b   ic_no
    cmp.l   %d1,%d0
    bne.b   ic_l
    moveq   #1,%d0
    rts
ic_no:
    moveq   #0,%d0
    rts

| cl_mc_after (octabam #1364 item 4, #1387; the author, 2026-12-10) a0 = a Part', d0 = a track (0-7) -> d0 = -1
| when no load waiting with its sound (cl_wfull's: a FULL load still cued) writes that track of that Part', 0 when
| one does and the track will not be a machine, else the signature it lands with (three bytes, then 0). The
| machines' counts ask it in the UI task -- OCTA303 o3_nafter, WAVE CF wc_nafter, CX OSC ml_guard_p / ml_guard_x
| -- so a pick in the list or a paste keeps the room a waiting load needs: they count the Part now AND the Part
| once the loads land. The waiting loads land in the playing pattern's Part only (a pattern change or a reload of
| the track cancels them): any other Part' -> -1, CLYPS' own scratch Part' too (cl_mcgate). A machine is a FLEX
| track signed with a signature the remix has (cl_ismc: HOOKS' mc_all_sigs); a slice signed by a machine the
| remix lacks plays as FLEX -> 0. The cue is read with interrupts masked: the sequencer tick lands and drops them
| (cl_wdrop). The source is cl_bpgate's (cl_bpsrc). Keeps every other register.
cl_mc_after:
    lea     -32(%sp),%sp
    movem.l %d1-%d4/%a0-%a3,(%sp)
    move.l  %d0,%d3                     | d3 = t
    movea.l %a0,%a2                     | a2 = the Part' asked about
    moveq   #-1,%d4                     | d4 = the answer: no waiting load writes it
    moveq   #8,%d0
    cmp.l   %d0,%d3
    bcc.w   ma_out                      | (unsigned) not an audio track
    move.w  %sr,%d0
    andi.l  #0xffff,%d0
    movea.l %d0,%a3                     | a3 = the status register
    move.w  #0x2700,%sr
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin                   | a0 = the playing pattern's Part
    cmpa.l  %a0,%a2
    bne.w   ma_sr                       | another Part': none of the loads lands there
    lea     cl_cue,%a0
    move.l  %d3,%d1
    add.l   %d1,%d1
    moveq   #0,%d2
    move.w  (%a0,%d1.l),%d2             | d2 = t's cue (cl_bpsrc's code)
    cmpi.l  #0xffff,%d2
    beq.b   ma_sr                       | nothing waits for t
    lea     cl_cuef,%a0
    tst.b   (%a0,%d3.l)
    beq.b   ma_sr                       | the sequence alone: t keeps its slice
    jsr     cl_bpsrc                    | d0 = the Part t's slice comes from
    tst.l   %d0
    beq.b   ma_sr                       | none: t keeps its slice
    movea.l %d0,%a0
    move.l  %d3,%d0
    bsr.w   cl_mcsig                    | d0 = its signature there (three bytes), 0 when not FLEX
    moveq   #0,%d4                      | not a machine, until it is one
    move.l  %d0,%d2                     | (d2 is free now) the three bytes
    bsr.w   cl_ismc
    beq.b   ma_sr                       | a signature the remix lacks: it plays as FLEX
    move.l  %d2,%d4
    lsl.l   #8,%d4                      | the three bytes, then 0
ma_sr:
    move.l  %a3,%d0
    move.w  %d0,%sr
ma_out:
    move.l  %d4,%d0
    movem.l (%sp),%d1-%d4/%a0-%a3
    lea     32(%sp),%sp
    rts

.endif

| cl_bpsrc (d3 = t, d2 = code) -> d0 = the Part t's slice comes from (cl_fullone's sources), 0 = none.
| Uses d0-d1/a0-a1.
cl_bpsrc:
    move.l  %d4,-(%sp)
    move.l  %d2,%d4
    lsr.l   #8,%d4
    andi.l  #0xff,%d4                   | sbank / SRC_*
    moveq   #0,%d0
    cmpi.l  #SRC_SAVED,%d4
    bne.b   bs_ns
    lea     cl_svalid,%a0
    tst.b   (%a0,%d3.l)
    beq.b   bs_out
    move.l  %d3,%d0
    move.l  #PARTSZ,%d1
    muls.l  %d1,%d0
    addi.l  #SAVEPART,%d0
    bra.b   bs_out
bs_ns:
    cmpi.l  #SRC_CARD,%d4
    bne.b   bs_nc
    tst.b   rq_stok
    beq.b   bs_out
    move.l  #RQ_PART,%d0
    bra.b   bs_out
bs_nc:
    cmpi.l  #SRC_ORIG,%d4
    bne.b   bs_slot
    jsr     cl_origok
    tst.l   %d0
    beq.b   bs_out
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #SNAPB,%a1
    jsr     cl_partin
    move.l  %a0,%d0
    bra.b   bs_out
bs_slot:
    move.l  %d4,%d0
    moveq   #0,%d1
    move.b  %d2,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin
    move.l  %a0,-(%sp)                  | CL29: a slice Clyps overwrote in that Part reads as it was
    move.l  %d0,-(%sp)
    move.l  %d4,-(%sp)
    move.l  %d3,-(%sp)
    jsr     cl_shsrc
    lea     16(%sp),%sp
bs_out:
    move.l  (%sp)+,%d4
    rts
.endif

| cl_restorepat: ORIG PTN/PART (the user, 2026-10-29): the pattern you are on and its Part as
| loaded. Every track (all 16, whether changed or not) gets its original sequence AND its Part slice,
| cued like a load (one landing); the first of those landings also copies the Part bytes no track's
| slice holds (cl_slR, cl_pwhole), so the whole Part is as loaded; the pattern's own length / scale /
| mode come back with the last track (cl_back). Nothing without a snapshot.
cl_restorepat:
.ifdef CL_GATE
    clr.b   cl_bpno
.endif
    jsr     cl_origok
    tst.l   %d0
    beq.b   rp_out
.ifdef CL_GATE
    move.l  #0xff,%d0                   | KYOTI V1.8BC: every track's slice as loaded -- refused whole when a
    move.l  #0x10000+(SRC_ORIG<<8),%d1  | core would hold two BLKPYRAMD (cl_bpgate)
    jsr     cl_bpgate
    tst.l   %d0
    beq.b   rp_out
.endif
|   2026-11-09 (the user): in place, DIRECT JUMP or not -- the pattern you are on comes back as loaded on the
|   first step its tracks share, in phase (cl_togarm, as the card's reload of it); it replaces CL9's "pattern
|   change to itself" (removed in C2-AE). A pattern cued meanwhile
|   is cancelled first (restoring what you are on cancels a cued change, item 11).
    jsr     cl_ptncancel
    pea     SRC_ORIG
    jsr     cl_togarm
    addq.l  #4,%sp
rp_out:
    rts

| cl_savet(t): what track t plays now -> its saved sequence (the temp save), with its resolved length
| / scale written into the copy's own bytes (a NORMAL pattern's are the pattern's)
cl_savet:
    lea     -12(%sp),%sp
    movem.l %d2-%d3/%a2,(%sp)
    move.l  16(%sp),%d2                 | d2 = track
    move.l  %d2,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d3                     | d3 = record offset (d1 = length)
    move.l  %d1,-(%sp)
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    movea.l %a0,%a2                     | a2 = the playing slab
    move.l  %a2,%d0
    add.l   %d3,%d0
    move.l  %d0,-(%sp)                  | src
    move.l  %d2,%d0
    move.l  #TRAC_A,%d1
    muls.l  %d1,%d0
    addi.l  #SAVED_BASE,%d0
    move.l  %d0,-(%sp)                  | dst = saved[t]
    jsr     MEMCPY
    move.l  (%sp),%a1                   | a1 = saved[t]
    lea     12(%sp),%sp
    movea.l %a2,%a0
    adda.l  #TRAILER,%a0
    tst.b   T_SMODE(%a0)
    bne.b   sv_valid                    | PER TRACK: the record's own bytes are its length / scale
    moveq   #0x50,%d0
    cmpi.l  #8,%d2
    bcs.b   sv_off
    moveq   #0x28,%d0
sv_off:
    adda.l  %d0,%a1
    move.b  T_LEN(%a0),%d0
    move.b  %d0,(%a1)
    move.b  T_SCALE(%a0),%d0
    move.b  %d0,1(%a1)
sv_valid:
    moveq   #0,%d0                      | the Part it plays with (a FULL reload brings its slice)
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin
    move.l  %d2,%d0
    move.l  #PARTSZ,%d1
    muls.l  %d1,%d0
    addi.l  #SAVEPART,%d0
    pea     PARTSZ
    move.l  %a0,-(%sp)
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    lea     cl_svalid,%a0
    moveq   #1,%d0
    move.b  %d0,(%a0,%d2.l)
    tst.b   cl_namesok                  | and its name
    beq.b   sv_out
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #4,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    add.l   %d1,%d0
    lsl.l   #4,%d0
    add.l   %d2,%d0
    jsr     cl_nptr
    move.l  %d2,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #SNAMES,%a1
    adda.l  %d0,%a1
    moveq   #NAME_W,%d0
sv_nl:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d0
    bne.b   sv_nl
sv_out:
    movem.l (%sp),%d2-%d3/%a2
    lea     12(%sp),%sp
    rts

| ================================================================ temp save / reload
| The user, 2026-11-02: TRACK held + [YES] = temp save, TRACK held + [NO] = temp reload, outside and
| inside Clyps. The TRACK-held sub-map 0x400d164a (both base keymaps' TRACK records use it; Clyps' TRACK
| records carry none, so it chains there too) has its [YES] / [NO] records' press + release fields,
| stock's ARM / DISARM REC TRK 0x400834d8 / 0x40083488, pointed here (build_clyps.py SUBMAP). Stock's
| ARM / DISARM still run while the Recording Setup menu is open (its window 0x460d10cc), and only then.
| Every held track (0x460fab40, bit t; the MIDI tracks while they are showing); one toast, "TEMP TRK
| SAVED" / "TEMP TRK RELOADED" (the user, 2026-11-02: no track numbers). A reload is FULL: the sequence and
| the track's Part slice as saved, landing at the track's next step (in step) while playing.
cl_tsy:
    moveq   #0,%d1
    bra.b   cl_tsyn
cl_tsn:
    moveq   #1,%d1
cl_tsyn:
    tst.l   RSETUP_WIN
    beq.b   ty_ours
    tst.l   %d1                         | Recording Setup open: stock's own, untouched
    bne.b   ty_dis
    jmp     ARM_REC
ty_dis:
    jmp     DISARM_REC
ty_ours:
    move.l  8(%sp),%d0
    cmpi.l  #1,%d0
    bne.w   ty_out                      | the release: nothing
    clr.l   SEL_PEND                    | the TRACK keys' release then selects no track (the user, 2026-11-02)
    lea     -16(%sp),%sp
    movem.l %d2-%d5,(%sp)
    move.l  %d1,%d4                     | d4 = 0 save, 1 reload
    move.l  HELD_TRK,%d3
    andi.l  #0xff,%d3
    tst.l   MIDI_MODE
    beq.b   ty_sd
    lsl.l   #8,%d3                      | d3 = the held tracks, bit t (MIDI 8..15)
ty_sd:
    tst.b   cl_open                     | CLYPS 2 (the author, 2026-11-25): a Multi member held = every member
    beq.b   ty_ng
    moveq   #0,%d0
    move.w  cl_grp,%d0
    and.l   %d3,%d0
    beq.b   ty_ng
    moveq   #0,%d0
    move.w  cl_grp,%d0
    or.l    %d0,%d3
ty_ng:
    move.l  %d3,%d0
    moveq   #0,%d1
    jsr     cl_popc                     | d1 = how many
    tst.l   %d1
    beq.w   ty_done
.ifdef CL_GATE
    tst.l   %d4                         | KYOTI V1.8BC: a temp reload (FULL) of audio tracks, refused whole when
    beq.b   ty_bpok                     | a core would get a second BLKPYRAMD (cl_bpgate): no TEMP toast
    move.l  %d3,%d0
    andi.l  #0xff,%d0
    beq.b   ty_bpok
    move.l  #0x10000+(SRC_SAVED<<8),%d1
    jsr     cl_bpgate
    tst.l   %d0
    beq.w   ty_done
ty_bpok:
.endif
    tst.l   %d4                         | CLYPS 2: a temp reload (inside Clyps) can be undone
    beq.b   ty_nu
    tst.b   cl_open
    beq.b   ty_nu
    jsr     cl_uplay
ty_nu:
    jsr     cl_bbeg
    moveq   #0,%d2
    moveq   #0,%d5                      | d5 = how many were done
ty_l:
    btst    %d2,%d3
    beq.b   ty_n
    move.l  %d2,%d0
    jsr     cl_tsone                    | d0 = track, d4 = kind -> d0 = 1 if done
    add.l   %d0,%d5
ty_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   ty_l
    jsr     cl_bend
    tst.l   %d5                         | CL44b (the user, 2026-11-22): done -- the execute flash on the pattern you
    beq.b   ty_nfl                      | are on (its own slot: the track's sequence there)
    jsr     cl_trk                      | C2-AE (the author, 2026-11-30): only when the track shown is one of them --
    btst    %d0,%d3                     | another track's temp save / reload is told by its toast alone
    beq.b   ty_nfl
    tst.l   %d4
    beq.b   ty_fl
    lea     cl_svalid,%a0               | (a reload: it had a temp save)
    tst.b   (%a0,%d0.l)
    beq.b   ty_nfl
ty_fl:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    jsr     cl_flcode
ty_nfl:
    moveq   #-1,%d2                     | d2 = the one track (MIDI 8..15); -1: several held or a Multi's -- "TEMP TRKS
    move.l  %d3,%d1                     | SAVED / RELOADED", "MULTI LOAD: TEMP TRKS" (CL45; the author, 2026-11-26)
    subq.l  #1,%d1
    and.l   %d3,%d1
    bne.b   ty_m
    move.l  %d3,%d1
ty_lo:
    addq.l  #1,%d2
    lsr.l   #1,%d1
    bcc.b   ty_lo
ty_m:
|   the toast (CLYPS 2, the author): one track "T3 TEMP SAVED" / "M2 TEMP RELOADED"; several "TEMP TRKS SAVED" /
|   "TEMP TRKS RELOADED" (CL45); a reload with nothing saved for any of them "SAVE FIRST!"
    lea     cl_s_ttsvs,%a0
    tst.l   %d4
    beq.b   ty_k1
    lea     cl_s_ttrls,%a0
    tst.l   %d5
    bne.b   ty_k1
    lea     cl_s_savef2,%a0
    bra.b   ty_tgo
ty_k1:
    tst.l   %d2
    bmi.b   ty_tgo
    pea     cl_s_tsv
    tst.l   %d4
    beq.b   ty_k2
    move.l  #cl_s_trl,(%sp)
ty_k2:
    move.l  %d2,%d0
    andi.l  #7,%d0
    addq.l  #1,%d0
    move.l  %d0,-(%sp)
    moveq   #'T',%d0
    cmpi.l  #8,%d2
    bcs.b   ty_k3
    moveq   #'M',%d0
ty_k3:
    move.l  %d0,-(%sp)
    pea     cl_fmt_tmp                  | "%c%d %s"
    pea     cl_tbuf
    jsr     SPRINTF
    lea     20(%sp),%sp
    lea     cl_tbuf,%a0
ty_tgo:
    pea     TOAST_DUR
    move.l  %a0,-(%sp)
ty_toast:
    jsr     TOAST
    addq.l  #8,%sp
    moveq   #HOV_TOAST,%d0              | CL47 (the user, 2026-11-24): every temp toast ends with its TRACK keys
    tst.l   %d5
    beq.b   ty_hs                       | nothing done (SAVE FIRST!): the usual header
    moveq   #HOV_TSAVE,%d0              | C2-AE: a save: "Tn SAVE: TEMP TRK" (several: "MULTI SAVE: TEMP TRKS")
    tst.l   %d4
    beq.b   ty_hs
    moveq   #HOV_TEMP,%d0               | a reload done: "Tn LOAD: TEMP TRK" (several: "MULTI LOAD: TEMP TRKS")
ty_hs:
    move.l  %d2,%d1                     | while its toast is up (CL45)
    jsr     cl_hsetb
    moveq   #0,%d0                      | its chord: the TRACK keys
    move.b  cl_hovh,%d0
    ori.l   #HK_TRK,%d0
    move.b  %d0,cl_hovh
ty_view:
    tst.b   cl_open                     | inside Clyps: the view follows (SAVED TRK, the grid)
    beq.b   ty_done
    jsr     cl_refresh
ty_done:
    movem.l (%sp),%d2-%d5
    lea     16(%sp),%sp
ty_out:
    rts

| cl_tsone (d0 = track 0..15, d4 = 0 save / 1 reload): that track's temp save or reload (no toast).
| d0 = 1 if something was saved / reloaded. Keeps d2-d7 / a2-a6.
cl_tsone:
    move.l  %d2,-(%sp)
    move.l  %d0,%d2                     | d2 = track 0..15
ts_a:
    tst.l   %d4
    bne.b   ts_no
    move.l  %d2,-(%sp)                  | save
    jsr     cl_savet
    addq.l  #4,%sp
    bra.b   ts_done
ts_no:
    lea     cl_svalid,%a0               | reload
    tst.b   (%a0,%d2.l)
    beq.b   ts_none
    pea     1                           | armed at once: its next step, in step
    pea     0x10000+(SRC_SAVED<<8)      | FULL: the sound as saved -- sequence, machine, FX, pages,
                                        | scene locks, designer (the user, 2026-10-29)
    move.l  %d2,-(%sp)
    jsr     cl_cueload
    lea     12(%sp),%sp
ts_done:
    moveq   #1,%d0
    move.l  (%sp)+,%d2
    rts
ts_none:
    moveq   #0,%d0
    move.l  (%sp)+,%d2
    rts
    rts

| The masked bank loader 0x400905d4(ctx, mask, ...) (storage task): bit n of mask = bank n is read
| from the card. Every LOAD PROJECT goes through it (measured, emulator: mask 0xffff on a first
| load from 0x400853d8, 0xfffe on the power-on / reload resume from 0x40084d60, whose current bank
| comes back from the SRAM mirror instead: cl_sramrest). Entry: the banks being read lose their
| snapshot, and eight banks or more = a project load: the saved sequences, the provenance and every
| cue go (scope §1.6). The return goes through cl_ldexit, which snapshots every bank just read: the
| new originals. Then the loader's first two instructions, replayed.
    .ifdef CL_OCTABAM
cl_st_loadmask_pre:                     | STORE's loadmask_pre: d1 = the mask, d2 = the loader's return address
    clr.b   cl_ldproj
    move.l  %d2,cl_ldret                | (cl_ldret: the caller, compared below as stock's return slot is)
    move.l  %d1,%d0
    .else
cl_projload:
    clr.b   cl_ldproj                   | CLYPS 2: a project load? (set below: names / temp saves / all 16 banks' names)
    move.l  8(%sp),%d0
    .endif
    andi.l  #0xffff,%d0                 | d0 = the bank mask
    move.w  %d0,cl_ldmask
    moveq   #0,%d1
    move.w  cl_snapok,%d1
    not.l   %d0
    and.l   %d0,%d1
    move.w  %d1,cl_snapok               | no originals for these banks until the load is done
    lea     cl_cvok,%a0                 | CL25: nor the conversions Clyps made in them (cl_back)
    moveq   #0,%d1
pl_cv:
    move.w  cl_ldmask,%d0
    btst    %d1,%d0
    beq.b   pl_cvn
    clr.w   (%a0)
pl_cvn:
    addq.l  #2,%a0
    addq.l  #1,%d1
    cmpi.l  #16,%d1
    bne.b   pl_cv
    lea     cl_shok,%a0                 | CL29: nor the slices kept from before Clyps (8 B per bank)
    moveq   #0,%d1
pl_sh:
    move.w  cl_ldmask,%d0
    btst    %d1,%d0
    beq.b   pl_shn
    clr.l   (%a0)
    clr.l   4(%a0)
pl_shn:
    addq.l  #8,%a0
    addq.l  #1,%d1
    cmpi.l  #16,%d1
    bne.b   pl_sh
    moveq   #0,%d0
    move.w  cl_ldmask,%d0
    moveq   #0,%d1                      | d1 = banks in it
pl_cnt:
    tst.l   %d0
    beq.b   pl_counted
    move.l  %d0,%a0
    subq.l  #1,%d0
    move.l  %a0,-(%sp)
    and.l   (%sp)+,%d0                  | clear the lowest set bit
    addq.l  #1,%d1
    bra.b   pl_cnt
pl_counted:
    cmpi.l  #8,%d1
    bcs.w   pl_go
    .ifdef CL_OCTABAM
    move.l  cl_ldret,%d0
    .else
    move.l  (%sp),%d0                   | CLYPS 2 (the author's report, 2026-11-26): stock's job 5 (0x400256b8 -> 0x400228dc,
    .endif
    cmpi.l  #0x40084d66,%d0             | the loader from 0x40084d60: every bank but the UI one) is the power-on resume and
    bne.b   pl_proj                     | LOAD PROJECT's second command -- but it also runs at other times (measured: a stock
    tst.b   cl_nproj                    | PATTERN PASTE, via its message 9): with a project in place already it is no
    bne.w   pl_go                       | project load (the names, temp saves, arrows, cues stay; its banks' originals are
pl_proj:                                | retaken, cl_ldexit)
    moveq   #1,%d0
    move.b  %d0,cl_ldproj
    jsr     cl_projclr                  | a project: nothing of the one before (also a new project, cl_rsdram)
pl_go:
    .ifdef CL_OCTABAM
    rts                                 | STORE runs the loader, then loadmask_post (cl_st_loadmask_post)
    .else
    move.l  (%sp),cl_ldret              | the loader returns through cl_ldexit
    move.l  #cl_ldexit,(%sp)
    lea     -328(%sp),%sp               | displaced
    movem.l %d2-%d7/%a2-%a6,(%sp)
    jmp     BANKS_RESUME
    .endif

| the masked loader's return: snapshot every bank it read, then back to its caller (d0 kept)
    .ifdef CL_OCTABAM
cl_st_loadmask_post:                    | STORE's loadmask_post (registers its own)
    .endif
cl_ldexit:
    lea     -12(%sp),%sp
    movem.l %d0/%d2-%d3,(%sp)
.ifndef NOFILES
    jsr     cl_nload_all                | the names from the card first (they are part of the original)
.endif
    moveq   #0,%d2                      | d2 = bank
    moveq   #0,%d3
    move.w  cl_ldmask,%d3
le_l:
    btst    %d2,%d3
    beq.b   le_n
    move.l  %d2,-(%sp)
    jsr     cl_snapbank
    addq.l  #4,%sp
le_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   le_l
    tst.b   cl_ldproj                   | a project load, or a load of the bank you are on: no temp saves (C2-AH, the
    bne.b   le_ps                       | author, 2026-12-03; were the originals since 2026-11-02); another load (stock's
    move.b  PLAY_BANK,%d0               | job 5 after a pattern paste) leaves them
    btst    %d0,%d3
    beq.b   le_nps
le_ps:
    jsr     cl_tsclr
le_nps:
    movem.l (%sp),%d0/%d2-%d3
    lea     12(%sp),%sp
    .ifndef CL_OCTABAM
    move.l  cl_ldret,-(%sp)
    .endif
    rts

| 0x40025808 `jsr 0x4000fbb4` (the power-on resume: the current bank's unsaved edits, SRAM -> RAM)
| -> here: the same call, then that bank's snapshot (whatever wrote the bank last, its snapshot is
| taken last)
    .ifdef CL_OCTABAM
cl_st_fromcs1:                          | STORE's fromcs1 (d0 = the bank, after stock's copy): as below
    move.l  %d0,-(%sp)
    jsr     cl_snapbank
    addq.l  #4,%sp
    jmp     cl_tsclr
    .endif
cl_sramrest:
    move.l  4(%sp),-(%sp)
    jsr     SRAM_RESTORE
    addq.l  #4,%sp
    move.l  4(%sp),-(%sp)
    jsr     cl_snapbank
    addq.l  #4,%sp
    jmp     cl_tsclr                    | no temp saves (C2-AH)

| cl_projclr: a project load's or a new project's clean slate -- every sound stock's, no names, no pre-select
| arrows, no temp save (cl_svalid), no select-box records, no cues; Clyps closes. Keeps d2-d7 / a2-a6.
cl_projclr:
    clr.w   cl_fdirty                   | C2-Q: a project load -- every sound stock's again
    moveq   #-1,%d0
    move.w  %d0,cl_prwt                 | C2-V
    clr.w   cl_gsave                    | C2-T: and the remembered Multi
    movea.l #NAMES,%a0                  | a project: the names go (they live in memory only, for
    move.l  #(4096*NAME_W+16*NAME_W+4096*NAME_W)/4,%d0 | now) -- every sequence's, every saved one's, and the
                                        | names as loaded (NAMESNAP, right after: a bank this load does not
                                        | snapshot has none, never stale DRAM -- the user, 2026-11-06: ORIG
                                        | restores brought garbage names)
pl_n:
    clr.l   (%a0)+
    subq.l  #1,%d0
    bne.b   pl_n
    moveq   #1,%d0
    move.b  %d0,cl_namesok
    move.b  %d0,cl_pclose               | ... Clyps closes (the user, 2026-11-07), at the UI tail
    lea     cl_pre,%a0                  | ... no pre-select arrows (the slots are another project's)
    moveq   #8,%d0
pl_tp:
    clr.l   (%a0)+
    subq.l  #1,%d0
    bne.b   pl_tp
    lea     cl_svalid,%a0               | ... and no saved sequence survives
    clr.l   (%a0)+
    clr.l   (%a0)+
    clr.l   (%a0)+
    clr.l   (%a0)+
    lea     cl_home,%a0
    moveq   #-1,%d1
    moveq   #8,%d0
pl_h:
    move.l  %d1,(%a0)+
    subq.l  #1,%d0
    bne.b   pl_h
    lea     cl_bxt,%a0                  | CL47: ... and every pattern's select-box record
    move.l  #1024,%d0
pl_bx:
    clr.l   (%a0)+
    subq.l  #1,%d0
    bne.b   pl_bx
    moveq   #0,%d0
    move.b  cl_nproj,%d0
    addq.l  #1,%d0
    move.b  %d0,cl_nproj
    jsr     cl_dropall
    rts

| C2-AG (the author, 2026-12-03): a NEW project (stock's 0x400909d8, its reset 0x400909dc) is a clean slate too:
| cl_projclr (no names, ...), then every bank's snapshot (the originals: the empty banks), no temp saves.
| A project load also passes here (0x4008534c: the reset, then the masked load), which then clears again and
| reads the names (cl_projload, cl_ldexit). The standalone's ROM cl_rstall jumps here (no ROM growth): its
| caller's return address on the stack says which reset it was.
cl_rsdram:
    move.l  (%sp),%d0
    cmpi.l  #0x400909e2,%d0
    bne.w   cl_snapall                  | the other three resets: as before
cl_npnew:
    jsr     cl_projclr
    bra.w   cl_snapall

| cl_snapmask(mask): those banks -> their snapshots (SAVE BANK); no temp saves when the playing bank
| is one of them
cl_snapmask:
    lea     -8(%sp),%sp
    movem.l %d2-%d3,(%sp)
    move.l  12(%sp),%d3
    moveq   #0,%d2
sm_l:
    btst    %d2,%d3
    beq.b   sm_n
    move.l  %d2,-(%sp)
    jsr     cl_snapbank
    addq.l  #4,%sp
sm_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   sm_l
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    btst    %d0,%d3
    beq.b   sm_out
    jsr     cl_tsclr
sm_out:
    movem.l (%sp),%d2-%d3
    lea     8(%sp),%sp
    rts

| cl_snapall: every bank -> its snapshot, then no temp saves (cl_tsclr)
cl_snapall:
    move.l  %d2,-(%sp)
    moveq   #0,%d2
sa_l:
    move.l  %d2,-(%sp)
    jsr     cl_snapbank
    addq.l  #4,%sp
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   sa_l
    move.l  (%sp)+,%d2
|   fall through
| cl_tsclr: no temp saves (C2-AH, the author, 2026-12-03: a temp save is only ever what TRACK + [YES] saved;
| until then TRACK + [NO] says SAVE FIRST!). At every point the originals are taken -- power-on, a project load
| / reload, a new project, SAVE PROJECT, SAVE AS NEW, a bank reset, SAVE / RELOAD BANK of the bank you are on.
| From 2026-11-02 to C2-AG each was refilled with the track's original here instead. Data only (no UI).
cl_tsclr:
    lea     cl_svalid,%a0
    clr.l   (%a0)+
    clr.l   (%a0)+
    clr.l   (%a0)+
    clr.l   (%a0)+
    movea.l #SNAMES,%a0                 | and their names
    moveq   #(16*NAME_W)/4,%d0
ts_cl:
    clr.l   (%a0)+
    subq.l  #1,%d0
    bne.b   ts_cl
    rts

| cl_snapbank(bank): the bank as it is now -> its snapshot (the originals); mark it valid
cl_snapbank:
    pea     BANKSZ                      | its slabs + working Parts (BANKSZ < the live BANKSTRIDE)
    move.l  8(%sp),%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d1,%d0
    movea.l #BLOB,%a0
    pea     (%a0,%d0.l)                 | src: the live bank
    move.l  12(%sp),%d0
    move.l  #BANKSZ,%d1
    muls.l  %d1,%d0
    movea.l #SNAPB,%a0
    pea     (%a0,%d0.l)                 | dst: its snapshot
    jsr     MEMCPY
    lea     12(%sp),%sp
    move.l  4(%sp),%d0                  | the bank's names as loaded, too (ORIG restores them)
    move.l  #256*NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #NAMESNAP,%a0
    adda.l  %d0,%a0
    tst.b   cl_namesok
    bne.b   sb_nm
    move.l  #256*NAME_W/4,%d0           | no names yet (a reset before the first project load): none --
sb_clr:                                 | never the DRAM's leftovers (ORIG restores copy these)
    clr.l   (%a0)+
    subq.l  #1,%d0
    bne.b   sb_clr
    bra.b   sb_ok
sb_nm:
    pea     256*NAME_W
    movea.l #NAMES,%a1
    pea     (%a1,%d0.l)
    move.l  %a0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
sb_ok:
    move.l  4(%sp),%d1
    moveq   #0,%d0
    move.w  cl_snapok,%d0
    bset    %d1,%d0
    move.w  %d0,cl_snapok
    rts

    ROMSEC
| cl_apply(t, sbank, spat, full) -> d0 = 1 copied, 0 not (the playing pattern's own slot, or no saved
| sequence / original to put back). The record, its length/scale (scope §4.6) and the provenance. Writes RAM only (slab + our state): safe in
| the sequencer tick. sbank = SRC_SAVED / SRC_ORIG: the saved sequence / the original of t.
cl_apply:
    lea     -40(%sp),%sp
    movem.l %d2-%d7/%a2-%a5,(%sp)
    move.l  44(%sp),%d6                 | d6 = track 0..15
    move.l  48(%sp),%d2                 | d2 = source bank (or SRC_*)
    move.l  52(%sp),%d7                 | d7 = source pattern
    move.l  %d6,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d4                     | d4 = record offset
    move.l  %d1,%d5                     | d5 = record length
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    movea.l %a0,%a2                     | a2 = destination slab
    cmpi.l  #16,%d2
    bcc.b   ap_src                      | a saved sequence / an original: never the own slot
    move.l  %d7,-(%sp)
    move.l  %d2,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    cmpa.l  %a2,%a0
    beq.w   ap_own                      | the playing pattern's own slot: nothing to copy
ap_src:
    move.l  %d7,-(%sp)
    move.l  %d2,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_srcrec
    lea     12(%sp),%sp
    move.l  %a0,%d3
    beq.w   ap_none
    movea.l %a0,%a3                     | a3 = the source record
    movea.l %d0,%a4                     | a4 = its length
    movea.l %d1,%a5                     | a5 = its scale
ap_copy:
    movea.l %a2,%a1                     | CL25: a NORMAL destination -- what a conversion would overwrite, before
    adda.l  #TRAILER,%a1                | the copy brings the source's length / scale bytes (cl_convert marks it)
    tst.b   T_SMODE(%a1)
    bne.b   ap_cp2
    jsr     cl_cvsave
ap_cp2:
    move.l  %d5,-(%sp)
    move.l  %a3,-(%sp)
    move.l  %a2,%d0
    add.l   %d4,%d0
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    jsr     cl_nload                    | the name comes with the sequence
    tst.l   56(%sp)
    beq.b   ap_seq
    jsr     cl_fullone                  | FULL: its machine / FX too
ap_seq:
|   length / scale: the source's, resolved. Track len/scale bytes: audio +0x50/+0x51, MIDI +0x28/+0x29.
    moveq   #0x50,%d3
    cmpi.l  #8,%d6
    bcs.b   ap_lsoff
    moveq   #0x28,%d3
ap_lsoff:
    add.l   %d4,%d3                     | d3 = offset of this record's len byte
    lea     (%a2,%d3.l),%a0             | a0 -> the destination record's len byte
    cmpi.l  #SRC_CARD,%d2
    beq.w   ap_card
    cmpi.l  #SRC_ORIG,%d2
    bne.b   ap_wlen
    movea.l %a2,%a1                     | putting an original back onto a NORMAL pattern: its own
    adda.l  #TRAILER,%a1                | bytes stand (the slab comes back byte for byte)
    tst.b   T_SMODE(%a1)
    beq.b   ap_back
ap_wlen:
    move.l  %a4,%d0
    move.b  %d0,(%a0)
    move.l  %a5,%d0
    move.b  %d0,1(%a0)
    cmpi.l  #SRC_ORIG,%d2
    bne.b   ap_dst
ap_back:
    jsr     cl_back                     | put back: with every track original again, the pattern's
    move.l  %d6,%d0                     | length / scale / mode too; provenance off
    jsr     cl_hoff
    moveq   #1,%d0
    bra.w   ap_out
ap_dst:
    movea.l %a2,%a1
    adda.l  #TRAILER,%a1                | a1 -> the destination trailer
    tst.b   T_SMODE(%a1)
    bne.b   ap_prov                     | PER TRACK destination: done
    move.b  (%a0),%d0
    cmp.b   T_LEN(%a1),%d0
    bne.b   ap_conv
    move.b  1(%a0),%d0
    cmp.b   T_SCALE(%a1),%d0
    beq.b   ap_prov                     | NORMAL, same len/scale: nothing to convert
ap_conv:
    jsr     cl_convert                  | a2 = slab, d3 = len-byte offset (kept)
ap_prov:
|   provenance: this track now plays (sbank, spat) on the playing pattern
    move.l  %d2,%d1                     | CL47: this pattern's record too
    lsl.l   #8,%d1
    or.l    %d7,%d1
    move.l  %d6,%d0
    jsr     cl_bxrec
    move.l  %d6,%d0
    add.l   %d0,%d0
    lea     cl_src,%a0
    move.b  %d2,(%a0,%d0.l)
    move.b  %d7,1(%a0,%d0.l)
    lea     cl_home,%a0
    move.b  PLAY_BANK,%d1
    move.b  %d1,(%a0,%d0.l)
    move.b  ACT_PAT,%d1
    move.b  %d1,1(%a0,%d0.l)
    moveq   #1,%d0
    bra.b   ap_out
ap_card:                                | the card's copy, as the old job wrote it: NORMAL now -> the saved
    movea.l %a2,%a1                     | pattern's own length / scale come with it (the landing re-phases
    adda.l  #TRAILER,%a1                | on a change, cl_togland); PER TRACK now -> the track's resolved
    movea.l #RQ_SLAB+TRAILER,%a3        | bytes, and a pattern saved NORMAL that a Clyps load converted is
    tst.b   T_SMODE(%a1)                | undone once every track is original again (cl_back)
    bne.b   ac_pt
    move.b  T_LEN(%a3),%d0
    move.b  %d0,T_LEN(%a1)
    move.b  T_SCALE(%a3),%d0
    move.b  %d0,T_SCALE(%a1)
    tst.l   RUNNING
    bne.b   ac_off
    move.b  %d0,SCALE_IX                | stopped: the saved rate at once (running: cl_togland re-phases)
    bra.b   ac_off
ac_pt:
    move.l  %a4,%d0
    move.b  %d0,(%a0)
    move.l  %a5,%d0
    move.b  %d0,1(%a0)
    tst.b   T_SMODE(%a3)
    bne.b   ac_off
    jsr     cl_back
    moveq   #1,%d0
    move.b  %d0,cl_wslab
ac_off:
    move.l  %d6,%d0                     | a card reload is no Clyps load: provenance off
    jsr     cl_hoff
    moveq   #1,%d0
    bra.w   ap_out
ap_own:
    move.l  %d6,%d0                     | back to its own: provenance off
    jsr     cl_hoff
ap_none:
    moveq   #0,%d0
ap_out:
    movem.l (%sp),%d2-%d7/%a2-%a5
    lea     40(%sp),%sp
    rts

| cl_nsame (d3 = t, d2 = the load's code; cl_cueload's same-data path): CLYPS 2 (the author, 2026-11-26) -- a load
| whose data already plays still brings its source's NAME (a sequence named / renamed after it was loaded comes with
| the next load of it); a changed name is a change for the undo (cl_uchg). Keeps every register but d0-d1/a0-a1.
cl_nsame:
    lea     -12(%sp),%sp
    movem.l %d2/%d6-%d7,(%sp)
    move.l  %d3,%d6                     | t
    moveq   #0,%d7
    move.b  %d2,%d7                     | spat
    lsr.l   #8,%d2
    andi.l  #0xff,%d2                   | sbank / SRC_*
    move.l  %d6,%d0                     | the destination's name as it is
    jsr     cl_nlname
    lea     cl_nold,%a1
    moveq   #NAME_W,%d1
ns_k:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d1
    bne.b   ns_k
    jsr     cl_nload
    move.l  %d6,%d0
    jsr     cl_nlname
    lea     cl_nold,%a1
    moveq   #NAME_W,%d1
ns_c:
    move.b  (%a0)+,%d0
    cmp.b   (%a1)+,%d0
    bne.b   ns_chg
    subq.l  #1,%d1
    bne.b   ns_c
    bra.b   ns_out
ns_chg:
    moveq   #1,%d0
    move.b  %d0,cl_uchg
    move.b  %d0,cl_drq                  | the view shows it
ns_out:
    movem.l (%sp),%d2/%d6-%d7
    lea     12(%sp),%sp
    rts
| cl_nlname (d0 = t) -> a0 = the playing pattern's name of t. Uses d0-d1/a0.
cl_nlname:
    move.l  %d0,-(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #4,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    add.l   %d1,%d0
    lsl.l   #4,%d0
    add.l   (%sp)+,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #NAMES,%a0
    adda.l  %d0,%a0
    rts

| cl_nload (d6 = t, d2 = sbank or SRC_*, d7 = spat): the source's name -> the playing pattern's
| name of t (a slot's, the saved sequence's, or the one it had when loaded). Keeps d2-d7/a2-a6.
cl_nload:
    tst.b   cl_namesok
    beq.w   nl_out
    moveq   #0,%d0                      | the destination
    move.b  PLAY_BANK,%d0
    lsl.l   #4,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    add.l   %d1,%d0
    lsl.l   #4,%d0
    add.l   %d6,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #NAMES,%a1
    adda.l  %d0,%a1                     | a1 = the destination name
    cmpi.l  #SRC_SAVED,%d2
    beq.b   nl_saved
    cmpi.l  #SRC_ORIG,%d2
    beq.b   nl_orig
    cmpi.l  #SRC_CARD,%d2
    beq.b   nl_card
    move.l  %d2,%d0                     | a slot
    lsl.l   #4,%d0
    add.l   %d7,%d0
    lsl.l   #4,%d0
    add.l   %d6,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #NAMES,%a0
    adda.l  %d0,%a0
    bra.b   nl_cp
nl_saved:
    move.l  %d6,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #SNAMES,%a0
    adda.l  %d0,%a0
    bra.b   nl_cp
nl_card:
    move.l  %d6,%d0                     | the name the card holds for it (rq_names, staged)
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    lea     rq_nst,%a0
    adda.l  %d0,%a0
    bra.b   nl_cp
nl_orig:
    move.l  %a1,%d0                     | the same index in the names as loaded
    subi.l  #NAMES,%d0
    movea.l #NAMESNAP,%a0
    adda.l  %d0,%a0
nl_cp:
    cmpa.l  %a0,%a1
    beq.b   nl_out                      | its own slot
    moveq   #NAME_W,%d0
nl_l:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d0
    bne.b   nl_l
nl_out:
    rts


| ================================================================ FULL loads (scope §1.7)
| A FULL load carries the track's Part slice with its sequence: what stock's TRACK COPY / PASTE
| carries (machine, FX, levels, every page), plus its 16 scene-lock rows, per-scene bytes and LFO
| designer. It is written into the Part of the playing pattern and published for that one track
| (audio: stock's TRK_APPLY; MIDI: cl_mapply), at the landing tick like the sequence. The UI tail
| then owes the SRAM mirror, the edited flags, the PICKUP setup and the page redraw (cl_postpart).
| Audio: [FUNC] + trig / [FUNC]+[YES]. MIDI: every load (the user, 2026-10-28).

| cl_partin (a1 = BLOB or SNAPB, d0 = bank, d1 = pattern) -> a0 = the pattern's Part in that
| image, d0 = its index 0..3. Uses d0-d1/a0-a1.
cl_partin:
    move.l  %d2,-(%sp)
    move.l  #BANKSTRIDE,%d2
    cmpa.l  #SNAPB,%a1
    bne.b   pi_live
    move.l  #BANKSZ,%d2                 | the snapshot's banks are shorter (BANKSZ)
pi_live:
    muls.l  %d0,%d2
    adda.l  %d2,%a1                     | a1 = the bank
    move.l  #PATSTRIDE,%d2
    muls.l  %d1,%d2
    movea.l %a1,%a0
    adda.l  %d2,%a0
    adda.l  #TRAILER,%a0
    moveq   #0,%d0
    move.b  T_PART(%a0),%d0
    andi.l  #3,%d0
    move.l  #PARTSZ,%d2
    muls.l  %d0,%d2
    adda.l  #PART_OFF,%a1
    lea     (%a1,%d2.l),%a0
    move.l  (%sp)+,%d2
    rts

| cl_slice(t, dst Part, src Part): track t's slice (cl_slA / cl_slM: off, stride, size, count,
| step; ends with 0xffff). Uses d0-d1/a0-a1.
| cl_slrest(t, dst, src): the Part bytes no track's slice holds (cl_slR; t unused). Same frame.
cl_slrest:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    moveq   #0,%d2
    lea     cl_slR,%a2
    bra.b   sc_seg
cl_slice:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    move.l  24(%sp),%d2
    lea     cl_slA,%a2
    cmpi.l  #8,%d2
    bcs.b   sc_seg
    subq.l  #8,%d2
    lea     cl_slM,%a2
sc_seg:
    moveq   #0,%d0
    move.w  (%a2)+,%d0                  | offset
    cmpi.l  #0xffff,%d0
    beq.b   sc_out
    moveq   #0,%d1
    move.w  (%a2)+,%d1                  | stride
    muls.l  %d2,%d1
    add.l   %d1,%d0                     | d0 = offset + stride * t
    moveq   #0,%d3
    move.w  (%a2)+,%d3                  | size
    moveq   #0,%d4
    move.w  (%a2)+,%d4                  | count
    moveq   #0,%d1
    move.w  (%a2)+,%d1                  | step
sc_rep:
    movea.l 28(%sp),%a0
    adda.l  %d0,%a0
    movea.l 32(%sp),%a1
    adda.l  %d0,%a1
    move.l  %d3,%d5
sc_b:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d5
    bne.b   sc_b
    add.l   %d1,%d0
    subq.l  #1,%d4
    bne.b   sc_rep
    bra.b   sc_seg
sc_out:
    movem.l (%sp),%d2-%d5/%a2
    lea     20(%sp),%sp
    rts

| cl_slcmp(t, A, B) -> d0 = 1 when track t's slice differs between Parts A and B (cl_slice's tables, compared).
| Uses d0-d1/a0-a1.
cl_slcmp:
    lea     -24(%sp),%sp
    movem.l %d2-%d6/%a2,(%sp)
    move.l  28(%sp),%d2
    lea     cl_slA,%a2
    cmpi.l  #8,%d2
    bcs.b   sk_seg
    subq.l  #8,%d2
    lea     cl_slM,%a2
sk_seg:
    moveq   #0,%d0
    move.w  (%a2)+,%d0                  | offset
    cmpi.l  #0xffff,%d0
    beq.b   sk_eq
    moveq   #0,%d1
    move.w  (%a2)+,%d1                  | stride
    muls.l  %d2,%d1
    add.l   %d1,%d0
    moveq   #0,%d3
    move.w  (%a2)+,%d3                  | size
    moveq   #0,%d4
    move.w  (%a2)+,%d4                  | count
    moveq   #0,%d1
    move.w  (%a2)+,%d1                  | step
sk_rep:
    movea.l 32(%sp),%a0
    adda.l  %d0,%a0
    movea.l 36(%sp),%a1
    adda.l  %d0,%a1
    move.l  %d3,%d5
sk_b:
    move.b  (%a0)+,%d6
    cmp.b   (%a1)+,%d6
    bne.b   sk_ne
    subq.l  #1,%d5
    bne.b   sk_b
    add.l   %d1,%d0
    subq.l  #1,%d4
    bne.b   sk_rep
    bra.b   sk_seg
sk_eq:
    moveq   #0,%d0
    bra.b   sk_out
sk_ne:
    moveq   #1,%d0
sk_out:
    movem.l (%sp),%d2-%d6/%a2
    lea     24(%sp),%sp
    rts

| cl_fullone (d6 = t, d2 = sbank or SRC_*, d7 = spat): the source's slice of t -> the playing
| pattern's Part, published for t. Sources: a slot's Part; SRC_ORIG: the playing pattern's Part as
| loaded (the snapshot); SRC_SAVED: the Part saved with t's saved sequence. Keeps d2-d7/a2-a6.
cl_fullone:
    lea     -12(%sp),%sp
    movem.l %d4/%a2-%a3,(%sp)
    cmpi.l  #SRC_SAVED,%d2
    beq.b   fo_saved
    cmpi.l  #SRC_ORIG,%d2
    beq.b   fo_orig
    cmpi.l  #SRC_CARD,%d2
    beq.b   fo_card
    move.l  %d2,%d0
    move.l  %d7,%d1
    movea.l #BLOB,%a1
    bsr.w   cl_partin
    move.l  %a0,-(%sp)                  | CL29: a slice Clyps overwrote in that Part reads as it was
    move.l  %d0,-(%sp)
    move.l  %d2,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_shsrc
    lea     16(%sp),%sp
    movea.l %d0,%a0
    bra.b   fo_src
fo_card:
    tst.b   rq_stok
    beq.w   fo_out
    movea.l #RQ_PART,%a0
    bra.b   fo_src
fo_saved:
    lea     cl_svalid,%a0
    tst.b   (%a0,%d6.l)
    beq.w   fo_out
    move.l  %d6,%d0
    move.l  #PARTSZ,%d1
    muls.l  %d1,%d0
    movea.l #SAVEPART,%a0
    adda.l  %d0,%a0
    bra.b   fo_src
fo_orig:
    jsr     cl_origok
    tst.l   %d0
    beq.w   fo_out
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #SNAPB,%a1
    bsr.w   cl_partin
fo_src:
    movea.l %a0,%a3                     | a3 = the source Part
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #BLOB,%a1
    bsr.w   cl_partin
    movea.l %a0,%a2                     | a2 = the playing pattern's Part
    move.l  %d0,%d4                     | d4 = its index
|   audio: a new machine restarts the voice (as stock's machine edit, 0x400973b4) and owes the
|   PICKUP setup (UI tail). Judged against the machine that SOUNDS: when a pattern landing changes the
|   Part link (cl_lnkon), that is the old linked Part's, not the new one's (RELOAD_FROM_PROJECT's rule).
    cmpi.l  #8,%d6
    bcc.w   fo_copy
    movea.l %a2,%a0
    tst.b   cl_lnkon
    beq.b   fo_mc
    move.l  %d1,-(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d1,%d0
    movea.l #BLOB+PART_OFF,%a0
    adda.l  %d0,%a0
    moveq   #0,%d0
    move.b  cl_oldlnk,%d0
    move.l  #PARTSZ,%d1
    muls.l  %d1,%d0
    adda.l  %d0,%a0                     | a0 = the Part that was sounding
    move.l  (%sp)+,%d1
fo_mc:
    move.b  0x22(%a0,%d6.l),%d0
    cmp.b   0x22(%a3,%d6.l),%d0
    beq.b   fo_copy
    moveq   #1,%d0
    lsl.l   %d6,%d0
    tst.l   RUNNING                     | playing: with the publish, at the new sequence's first trig (cl_spdo)
    bne.b   fo_rsd
    move.b  ENG_RESTART,%d1
    or.l    %d1,%d0
    move.b  %d0,ENG_RESTART
    bra.b   fo_rsx
fo_rsd:
    move.b  cl_spr,%d1
    or.l    %d1,%d0
    move.b  %d0,cl_spr
fo_rsx:
    lea     cl_postm,%a0
    moveq   #1,%d0
    move.b  %d0,(%a0,%d6.l)
fo_copy:
|   a slice already the source's: nothing to copy or publish (RELOAD_FROM_PROJECT's rl_slcmp rule, 2026-11-09:
|   re-applying unchanged slices was needless engine work) -- except on a Part-link change, where every track goes
    clr.b   cl_fsame
    tst.b   cl_lnkon
    bne.b   fo_cp
    move.l  %a3,-(%sp)
    move.l  %a2,-(%sp)
    move.l  %d6,-(%sp)
    bsr.w   cl_slcmp
    lea     12(%sp),%sp
    tst.l   %d0
    bne.b   fo_cp
    moveq   #1,%d0
    move.b  %d0,cl_fsame
fo_cp:
    tst.b   cl_fsame
    bne.b   fo_cp2
    jsr     cl_shkeep                   | CL29: the slice as it was, before Clyps overwrites it the first time
fo_cp2:
    move.l  %a3,-(%sp)
    move.l  %a2,-(%sp)
    move.l  %d6,-(%sp)
    tst.b   cl_fsame
    bne.b   fo_cs
    bsr.w   cl_slice
    jsr     cl_shdrop                   | ... forgotten once it is back
fo_cs:
    tst.b   cl_pwhole                   | ORIG PTN/PART or the card's pattern: the first landing
    beq.b   fo_norest                   | brings the rest of the Part too (cl_restorepat, cl_togarm)
    cmpi.l  #SRC_ORIG,%d2
    beq.b   fo_rest
    cmpi.l  #SRC_CARD,%d2
    bne.b   fo_norest
fo_rest:
    clr.b   cl_pwhole
    moveq   #1,%d0
    move.b  %d0,cl_wpart                | the UI side owes the whole Part's mirror
    bsr.w   cl_slrest
fo_norest:
    lea     12(%sp),%sp
    tst.b   cl_fsame                    | unchanged: nothing reaches the engine
    bne.w   fo_out
|   playing (the user, 2026-11-09): the slice reaches the engine when the new sequence SOUNDS -- the
|   scheduler builds a step one step ahead, so a sequence landed at a step start is heard a step later;
|   TRK_APPLY now put the new volume etc. on the old sound a step early. The Part holds the slice now (the
|   builder reads it); the engine gets it, and a new machine its restart, when the new sequence first triggers
|   its sample (cl_spdo / cl_ftrig, the user 2026-11-12).
    tst.l   RUNNING
    beq.b   fo_now
    lea     cl_spp,%a0
    move.b  %d4,(%a0,%d6.l)
    lea     cl_spb,%a0
    move.b  PLAY_BANK,%d0
    move.b  %d0,(%a0,%d6.l)
    lea     cl_spd,%a0
    move.l  %d6,%d1
    add.l   %d1,%d1
    moveq   #-1,%d0
    move.w  %d0,(%a0,%d1.l)             | armed: the landing sets the count (cl_ffland; a wrap's: cl_spdo)
    moveq   #1,%d0
    move.b  %d0,cl_spn
    bra.b   fo_pubd
fo_now:
    move.l  %d6,%d0                     | publish it: this track only
    cmpi.l  #8,%d0
    bcs.b   fo_t
    subq.l  #8,%d0
fo_t:
    move.l  %d0,-(%sp)                  | t / m
    move.l  %d4,-(%sp)                  | part
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    cmpi.l  #8,%d6
    bcc.b   fo_m
    jsr     TRK_APPLY
    bra.b   fo_pub
fo_m:
    bsr.w   cl_mapply
fo_pub:
    lea     12(%sp),%sp
    jsr     cl_fdmark                   | C2-Q: a sound Clyps published itself
fo_pubd:
    lea     cl_postf,%a0
    moveq   #1,%d0
    move.b  %d0,(%a0,%d6.l)             | the UI side owes its part (cl_postpart)
fo_out:
    movem.l (%sp),%d4/%a2-%a3
    lea     12(%sp),%sp
    rts

| cl_mapply(bank, part, m): one MIDI track's Part values -> the engine: stock's whole-Part apply
| 0x40009094 does this for every m (0x400094b0..0x400095e0), RAM writes only.
cl_mapply:
    lea     -20(%sp),%sp
    movem.l %d2-%d4/%a2-%a3,(%sp)
    move.l  24(%sp),%d0                 | bank
    move.l  28(%sp),%d1                 | part
    move.l  32(%sp),%d2                 | m
    move.l  #BANKSTRIDE,%d3
    muls.l  %d0,%d3
    movea.l #BLOB+PART_OFF,%a2
    adda.l  %d3,%a2
    move.l  #PARTSZ,%d3
    muls.l  %d1,%d3
    adda.l  %d3,%a2                     | a2 = the Part
    moveq   #68,%d3
    muls.l  %d2,%d3
    movea.l #MENG,%a0
    adda.l  %d3,%a0                     | a0 = the engine's record m
    move.l  %d2,%d3
    lsl.l   #5,%d3
    movea.l %a2,%a1
    adda.l  #0x3e2,%a1
    adda.l  %d3,%a1                     | page values, 32 B
    moveq   #32,%d4
cm_p:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d4
    bne.b   cm_p
    moveq   #36,%d3
    muls.l  %d2,%d3
    movea.l %a2,%a1
    adda.l  #0x4e2,%a1
    adda.l  %d3,%a1                     | setup, 36 B
    movea.l %a1,%a3
    adda.l  #9,%a3                      | a3 = its 3 LFO waves
    moveq   #36,%d4
cm_s:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d4
    bne.b   cm_s
    moveq   #0,%d4                      | each LFO on a designer wave (> 10): its 16 B and slope
cm_d:
    move.b  (%a3,%d4.l),%d0
    extb.l  %d0
    moveq   #10,%d1
    cmp.l   %d1,%d0
    ble.b   cm_dn
    subi.l  #11,%d0                     | d0 = the designer it uses
    movea.l %a2,%a1
    adda.l  #0x1792,%a1
    move.l  %d0,%d1
    lsl.l   #4,%d1
    adda.l  %d1,%a1
    move.l  %d2,%d1                     | d1 = 3m + i
    add.l   %d1,%d1
    add.l   %d2,%d1
    add.l   %d4,%d1
    movea.l #MDES,%a0
    move.l  %d1,%d3
    lsl.l   #4,%d3
    adda.l  %d3,%a0
    moveq   #16,%d3
cm_w:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d3
    bne.b   cm_w
    movea.l %a2,%a1
    adda.l  #0x1812,%a1
    add.l   %d0,%d0
    adda.l  %d0,%a1
    movea.l #MSLP,%a0
    add.l   %d1,%d1
    adda.l  %d1,%a0
    move.w  (%a1),(%a0)
cm_dn:
    addq.l  #1,%d4
    cmpi.l  #3,%d4
    bne.b   cm_d
    movea.l #MBANK,%a0
    move.l  24(%sp),%d0
    move.b  %d0,(%a0,%d2.l)
    move.l  28(%sp),%d0
    move.b  %d0,8(%a0,%d2.l)
    move.l  %d2,%d0
    lsl.l   #2,%d0
    movea.l #MZERO,%a0
    clr.l   (%a0,%d0.l)
    movem.l (%sp),%d2-%d4/%a2-%a3
    lea     20(%sp),%sp
    rts

| the slices (scope §1.7): off, stride, size, count, step
cl_slA:
    .short 0x000, 1, 1, 1, 0            | FX1
    .short 0x008, 1, 1, 1, 0            | FX2
    .short 0x012, 2, 2, 1, 0            | levels
    .short 0x022, 1, 1, 1, 0            | machine
    .short 0x02a, 30, 30, 1, 0          | machine page 1 (all 5 machines)
    .short 0x1da, 30, 30, 1, 0          | machine page 2
    .short 0x11a, 24, 24, 1, 0          | AMP / LFO / FX1 / FX2 page 1
    .short 0x2f2, 30, 30, 1, 0          | LFO, AMP / FX page 2, MULT / TRIG
    .short 0x2ca, 5, 5, 1, 0            | slot record
    .short 0x602, 12, 12, 1, 0          | recorder setup
    .short 0x662, 32, 32, 16, 0x100     | 16 scene-lock rows
    .short 0x1662, 1, 1, 16, 10         | per-scene bytes
    .short 0x1702, 16, 16, 1, 0         | LFO designer
    .short 0x1782, 2, 2, 1, 0           | ... its slope
    .short 0xffff
cl_slM:
    .short 0x3e2, 32, 32, 1, 0          | page values
    .short 0x4e2, 36, 36, 1, 0          | setup: channel, bank, program, ...
    .short 0x1792, 16, 16, 1, 0         | LFO designer
    .short 0x1812, 2, 2, 1, 0           | ... its slope
    .short 0xffff
cl_slR:                                 | the rest of a Part (in no track's slice; measured)
    .short 0x010, 0, 2, 1, 0
    .short 0x166a, 0, 2, 16, 10         | per-scene bytes 8..9
    .short 0x1822, 0, 144, 1, 0         | the Part's tail
    .short 0xffff
    .align 2

| cl_srcrec(t, sbank, spat) -> a0 = the source record (0 = none), d0 = its resolved length, d1 =
| its resolved scale. sbank 0..15: a slot (a NORMAL pattern's length / scale are the pattern's);
| SRC_SAVED: saved[t] (resolved when saved); SRC_ORIG: t's record in the playing pattern's load
| snapshot (resolved through that snapshot's trailer). Uses d0-d1/a0-a1 only.
cl_srcrec:
    move.l  8(%sp),%d0
    cmpi.l  #SRC_SAVED,%d0
    beq.b   sr_saved
    cmpi.l  #SRC_ORIG,%d0
    beq.b   sr_orig
    cmpi.l  #SRC_CARD,%d0
    beq.w   sr_card
    move.l  4(%sp),-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,-(%sp)                  | the record offset
    move.l  16(%sp),-(%sp)              | spat
    move.l  16(%sp),-(%sp)              | sbank
    jsr     cl_slab
    addq.l  #8,%sp
    movea.l %a0,%a1
    adda.l  #TRAILER,%a1                | a1 -> the source trailer
    adda.l  (%sp)+,%a0                  | a0 -> the source record
    tst.b   T_SMODE(%a1)
    bne.w   sr_rec                      | PER TRACK: the record's own bytes
    moveq   #0,%d0
    move.b  T_LEN(%a1),%d0
    moveq   #0,%d1
    move.b  T_SCALE(%a1),%d1
    rts
sr_saved:
    move.l  4(%sp),%d0
    lea     cl_svalid,%a0
    tst.b   (%a0,%d0.l)
    beq.w   sr_none
    move.l  #TRAC_A,%d1
    muls.l  %d1,%d0
    movea.l #SAVED_BASE,%a0
    adda.l  %d0,%a0
    bra.w   sr_rec
sr_orig:
    jsr     cl_origok
    tst.l   %d0
    beq.b   sr_none
    move.l  4(%sp),-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,-(%sp)                  | the record offset
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    jsr     cl_snapslab                 | a0 = the playing pattern's slab, as loaded
    movea.l %a0,%a1
    adda.l  #TRAILER,%a1
    adda.l  (%sp)+,%a0                  | a0 = the original record
    tst.b   T_SMODE(%a1)
    bne.b   sr_rec                      | PER TRACK when loaded: the record's own bytes
    moveq   #0,%d0                      | NORMAL when loaded: the pattern's length / scale
    move.b  T_LEN(%a1),%d0
    moveq   #0,%d1
    move.b  T_SCALE(%a1),%d1
    rts
sr_card:                                | the card's copy, staged (2026-11-09: card reloads land like temp reload)
    tst.b   rq_stok
    beq.b   sr_none
    move.l  4(%sp),-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    movea.l #RQ_SLAB,%a0
    movea.l %a0,%a1
    adda.l  #TRAILER,%a1
    adda.l  %d0,%a0
    tst.b   T_SMODE(%a1)
    bne.b   sr_rec                      | PER TRACK as saved: the record's own bytes
    moveq   #0,%d0                      | NORMAL as saved: the saved pattern's length / scale
    move.b  T_LEN(%a1),%d0
    moveq   #0,%d1
    move.b  T_SCALE(%a1),%d1
    rts
sr_none:
    suba.l  %a0,%a0
    rts
sr_rec:                                 | a0 = a record whose own bytes count; t at 4(sp)
    move.l  4(%sp),%d1
    moveq   #0x50,%d0
    cmpi.l  #8,%d1
    bcs.b   sr_ra
    moveq   #0x28,%d0
sr_ra:
    movea.l %a0,%a1
    adda.l  %d0,%a1
    moveq   #0,%d0
    move.b  (%a1),%d0
    moveq   #0,%d1
    move.b  1(%a1),%d1
    rts

| d0 = 1 when the playing bank has its load snapshot (the originals). Uses d0-d1.
cl_origok:
    moveq   #0,%d1
    move.b  PLAY_BANK,%d1
    moveq   #0,%d0
    move.w  cl_snapok,%d0
    btst    %d1,%d0
    beq.b   ok_no
    moveq   #1,%d0
    rts
ok_no:
    moveq   #0,%d0
    rts

| cl_snapslab (d0 = bank, d1 = pattern) -> a0 = that pattern's slab in the load snapshot. d0-d1/a0.
cl_snapslab:
    move.l  %d1,-(%sp)
    move.l  #BANKSZ,%d1
    muls.l  %d1,%d0
    movea.l #SNAPB,%a0
    adda.l  %d0,%a0
    move.l  (%sp)+,%d0
    move.l  #PATSTRIDE,%d1
    muls.l  %d1,%d0
    adda.l  %d0,%a0
    rts

    .ifdef CL_OCTABAM
    .pushsection .text
    .else
    .pushsection .dram,"ax"          | CLYPS 2: UI-task code, the DRAM part (the cave is full)
    .endif
| cl_snaphas (d0 = bank, d1 = pattern) -> d0 != 0: that pattern AS ORIGINALLY LOADED has trigs -- stock's own
| PAT_HASDATA test (0x4009a464: the 8 audio + 8 MIDI records' trig masks), run on the load snapshot's slab by
| entering it after its address setup (0x4009a494: a0 = the slab, a1 = its MIDI records, d2 pushed -- its epilogue
| pops d2 and returns to our caller). No originals for the bank: 0 (CLYPS 2's [FUNC]+[PTN] grid). Uses d0-d1/a0-a1.
cl_snaphas:
    move.l  %d2,-(%sp)                  | (stock's epilogue pops it)
    move.w  cl_snapok,%d2
    btst    %d0,%d2
    beq.b   snh_no
    jsr     cl_snapslab                 | a0 = the original slab
    movea.l %a0,%a1
    adda.l  #0x48d8,%a1                 | its MIDI records, as stock's a1 (0x400e6ab8 - BLOB)
    jmp     0x4009a494
snh_no:
    move.l  (%sp)+,%d2
    moveq   #0,%d0
    rts

| cl_origpat (d0 = bank, d1 = N; UI task): CLYPS 2 (the author, 2026-11-25) -- [FUNC]+[PTN] + trig N of another
| pattern than the one you are on: pattern N as originally loaded (its slab, its Part link and that Part from the
| load snapshot), then the OT goes to it -- exactly the writes of the card's reload of another pattern (clyps_reload.s
| rj_ptn .. rj_lv) with the originals as their source, and its cue (cl_ptnswitch: CHAIN AFTER, or DIRECT JUMP's jump).
| Like a newer card request it replaces what a card generation had pending: its landings, its switch; a read posted
| and not started yet is voided (rq_void: it runs stale), a running one is stale by the generation. Uses d0-d1/a0-a1.
cl_origpat:
    lea     -40(%sp),%sp
    movem.l %d2-%d7/%a2-%a5,(%sp)
    move.l  %d0,%d6                     | d6 = bank
    move.l  %d1,%d7                     | d7 = N
    jsr     cl_cardvoid
    move.l  %d6,%d0
    move.l  %d7,%d1
    jsr     cl_snapslab
    movea.l %a0,%a3                     | a3 = the original slab
    move.l  %d6,%d0
    move.l  %d7,%d1
    movea.l #SNAPB,%a1
    jsr     cl_partin
    movea.l %a0,%a5                     | a5 = the original Part
    move.l  %d6,%d0
    lsl.l   #4,%d0
    add.l   %d7,%d0
    lsl.l   #4,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    addi.l  #NAMESNAP,%d0
    movea.l %d0,%a2                     | a2 = its names as loaded
    jsr     cl_pwrite
|   no Clyps load on it any more: its select-box records and every box homed on it go (rj_hp)
    move.l  %d6,%d0
    lsl.l   #4,%d0
    add.l   %d7,%d0
    lsl.l   #4,%d0
    lea     cl_bxt,%a0
    adda.l  %d0,%a0
    clr.l   (%a0)+
    clr.l   (%a0)+
    clr.l   (%a0)+
    clr.l   (%a0)
    lea     cl_home,%a0
    moveq   #16,%d1
op_hl:
    moveq   #0,%d0
    move.b  (%a0),%d0
    cmp.l   %d6,%d0
    bne.b   op_hn
    move.b  1(%a0),%d0
    cmp.l   %d7,%d0
    bne.b   op_hn
    moveq   #-1,%d0
    move.b  %d0,(%a0)
    move.b  %d0,1(%a0)
op_hn:
    addq.l  #2,%a0
    subq.l  #1,%d1
    bne.b   op_hl
|   and the OT goes to it (the card's own switch, at once here: nothing is left to wait for)
    move.b  %d6,%d0
    move.b  %d0,rq_jbk
    move.l  %d7,%d0
    ori.l   #0x80,%d0
    move.b  %d0,cl_ptngo
    jsr     cl_ptnswitch
    movem.l (%sp),%d2-%d7/%a2-%a5
    lea     40(%sp),%sp
    rts

| cl_cardvoid: a card generation's pending work goes, as a newer card request would make it go (cl_rlreq's rr_new):
| its landings, its switch; a read posted and not started is voided (rq_void: it runs stale), a running one is stale by
| the generation. UI task. Uses d0-d1/a0-a1.
cl_cardvoid:
    moveq   #0,%d0
    move.b  rq_gen,%d0
    addq.l  #1,%d0
    move.b  %d0,rq_gen
    tst.b   rq_kind
    beq.b   cv_nq
    moveq   #1,%d0
    move.b  %d0,rq_void
cv_nq:
    move.w  #0xffff,%d0
    move.w  %d0,rq_tgt
    clr.w   rq_seqm
    clr.w   rq_fullm
    clr.b   rq_ptnr
    clr.b   rq_stok
    clr.b   rq_arm
    clr.b   rq_live
    clr.b   rq_need
    clr.b   rq_msg
    clr.b   cl_ptngo
    jmp     cl_dropcard

| cl_pwrite (d6 = bank, d7 = N, a3 = a slab, a5 = a Part, a2 = 16 names; UI task): pattern N written from those --
| the card job's writes for another pattern (rj_ptn .. rj_lv): the slab (keeping the live bytes the bank file never
| holds: each audio record's +0x899, the tail +0x8e5c..), the Part at the restored link (applied when it is the one
| sounding, else marked), the SRAM mirror, the names. Keeps d2-d7/a2-a6.
cl_pwrite:
    lea     -32(%sp),%sp
    movem.l %d2-%d5/%a2-%a5,(%sp)
    move.l  %d7,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    movea.l %a0,%a4                     | a4 = the live slab
    lea     cl_obuf,%a1
    move.l  #0x899,%d0
op_k1:
    move.b  (%a4,%d0.l),%d1
    move.b  %d1,(%a1)+
    addi.l  #TRAC_A,%d0
    cmpi.l  #8*TRAC_A,%d0
    bcs.b   op_k1
    move.l  #0x8e5c,%d0
op_k2:
    move.b  (%a4,%d0.l),%d1
    move.b  %d1,(%a1)+
    addq.l  #1,%d0
    cmpi.l  #PATSTRIDE,%d0
    bcs.b   op_k2
    pea     PATSTRIDE
    move.l  %a3,-(%sp)
    move.l  %a4,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    lea     cl_obuf,%a1
    move.l  #0x899,%d0
op_r1:
    move.b  (%a1)+,%d1
    move.b  %d1,(%a4,%d0.l)
    addi.l  #TRAC_A,%d0
    cmpi.l  #8*TRAC_A,%d0
    bcs.b   op_r1
    move.l  #0x8e5c,%d0
op_r2:
    move.b  (%a1)+,%d1
    move.b  %d1,(%a4,%d0.l)
    addq.l  #1,%d0
    cmpi.l  #PATSTRIDE,%d0
    bcs.b   op_r2
    move.l  %d6,%d0
    move.l  %d7,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin                   | the restored link: a0 = that live Part, d0 = its index
    move.l  %a2,-(%sp)                  | (the names)
    movea.l %a0,%a2
    move.l  %d0,%d2
    move.l  cl_pwx,%d1                  | C2-AB: that Part as it is, first, into the set asked for (cl_xpsave)
    beq.b   op_nx
    clr.l   cl_pwx
    movea.l %d1,%a1
    jsr     cl_xpsave
op_nx:
    pea     PARTSZ
    move.l  %a5,-(%sp)
    move.l  %a2,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    cmp.l   %d6,%d0
    bne.b   op_pmk                      | another bank's Part never sounds: stock applies it at the landing
    moveq   #0,%d0
    move.b  RL_CURPART,%d0
    cmp.l   %d2,%d0
    beq.b   op_papply
op_pmk:
    move.l  %d2,%d3
    moveq   #0,%d4                      | the whole Part
    move.l  %d6,%d0
    jsr     cl_pmarkb
    bra.b   op_post
op_papply:
    move.l  %d2,-(%sp)
    move.l  %d6,-(%sp)
    jsr     RL_PARTAPP                  | the Part sounding: applied, and cl_postpart marks it
    addq.l  #8,%sp
    moveq   #1,%d0
    move.b  %d0,cl_wpart
    jsr     cl_trk
    lea     cl_postf,%a0
    moveq   #1,%d1
    move.b  %d1,(%a0,%d0.l)
op_post:
    jsr     cl_trk                      | the UI follows: the active track's post (rj_pb)
    moveq   #1,%d1
    lsl.l   %d0,%d1
    move.w  cl_post,%d0
    or.l    %d1,%d0
    move.w  %d0,cl_post
    moveq   #1,%d0
    move.l  %d0,RDRAW
|   the live cache (SRAM mirror, the UI bank only): its slab (rj_lt's pattern case)
    moveq   #0,%d0
    move.b  UI_BANK,%d0
    cmp.l   %d6,%d0
    bne.b   op_nm
    move.l  %d7,%d0
    move.l  #PATSTRIDE,%d1
    muls.l  %d1,%d0
    addi.l  #SRAM_PAT,%d0
    pea     PATSTRIDE
    move.l  %a4,-(%sp)
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
op_nm:
    movea.l (%sp)+,%a1                  | the names
    tst.b   cl_namesok
    beq.b   op_out
    move.l  %d6,%d0
    lsl.l   #4,%d0
    add.l   %d7,%d0
    lsl.l   #4,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    addi.l  #NAMES,%d0
    pea     16*NAME_W
    move.l  %a1,-(%sp)
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
op_out:
    movem.l (%sp),%d2-%d5/%a2-%a5
    lea     32(%sp),%sp
    rts

| ---------------------------------------------------------------- CLYPS 2: undo the last load ([FUNC]+[NO])
| The author, 2026-11-25: [FUNC]+[NO] puts back the state just before the last load made inside Clyps since it opened
| that CHANGED something (one level; none: nothing). Every load first takes cl_usave of the pattern it changes -- the
| pattern you are on (a pattern switch resets the undo; jumps are switches) -- its slab, its Part, its names,
| every track's provenance and that pattern's select-box row, into the spare of two sets (UNDO_A / UNDO_B). It becomes
| THE undo only once something really changes (cl_uchg: a load cl_cueload did not skip as already playing), at
| the UI tail; a gesture that loads nothing leaves the previous undo as it was. The undo, on the pattern you are on:
| staged in the card stage and landed as the card's reload of it lands (cl_togarm SRC_CARD: in place, legato, the next
| step its tracks share; no card toast), the provenance put back once it is out (cl_undop). A card read in progress
| (it writes the stage): refused this time.
    .equ U_BK,        0                 | a set: the pattern's bank, pattern (2 spare);
    .equ U_BX,        4                 | that pattern's select-box row (16); cl_src + cl_home (64); the 16
    .equ U_PV,        20                | names; the Part; the slab (small fields first: d16 displacements)
    .equ U_NAMES,     84
    .equ U_PART,      U_NAMES + 16*NAME_W
    .equ U_XP,        U_PART + PARTSZ           | C2-AB: the Part a switch load's / redo's write overwrote (another
    .equ U_XPI,       U_XP + PARTSZ             | ... index than S's link) and its index | 0x80 (0: none; cl_xpsave)
    .equ U_SLAB,      U_XPI + 2
    .equ U_SZ,        (U_SLAB + PATSTRIDE + 3) & ~3
| cl_uset (d0 = 0..2) -> a0 = that set. Uses d0-d1. C2-AB: three sets -- the undo (cl_uidx), the spare cl_usave fills
| (cl_usp) and W (cl_uwi: the third), which holds a pattern switch's set while that switch is on its way (cl_uswl, an
| undo / redo of one: cl_undo), safe from the loads made meanwhile.
cl_uset:
    andi.l  #3,%d0
    move.l  #U_SZ,%d1
    muls.l  %d1,%d0
    movea.l #UNDO_A,%a0
    adda.l  %d0,%a0
    rts
| cl_uwi -> d0 = W's index (3 - cl_uidx - cl_usp). Uses d0.
cl_uwi:
    move.l  %d1,-(%sp)
    moveq   #3,%d0
    moveq   #0,%d1
    move.b  cl_uidx,%d1
    sub.l   %d1,%d0
    move.b  cl_usp,%d1
    sub.l   %d1,%d0
    move.l  (%sp)+,%d1
    rts
| cl_usave (d0 = bank, d1 = pattern): keeps d2-d7/a2-a6. cl_uplay: the pattern you are on.
cl_uplay:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
cl_usave:
    lea     -16(%sp),%sp
    movem.l %d2-%d3/%a2-%a3,(%sp)
    move.l  %d0,%d2
    move.l  %d1,%d3
    moveq   #0,%d0
    move.b  cl_usp,%d0
    bsr.w   cl_uset
    movea.l %a0,%a3                     | a3 = the spare set
    move.b  %d2,U_BK(%a3)
    move.b  %d3,U_BK+1(%a3)
    clr.b   U_BK+2(%a3)                 | C2-AB: a load's set (cl_uswl marks a switch's: U_SW)
    clr.b   U_BK+3(%a3)
    clr.b   U_XPI(%a3)                  | ... no other Part held
    move.l  %d3,-(%sp)
    move.l  %d2,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    pea     PATSTRIDE
    move.l  %a0,-(%sp)
    pea     U_SLAB(%a3)
    jsr     MEMCPY
    lea     12(%sp),%sp
    move.l  %d2,%d0
    move.l  %d3,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin
    pea     PARTSZ
    move.l  %a0,-(%sp)
    move.l  %a3,%d0
    addi.l  #U_PART,%d0
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    move.l  %d2,%d0
    lsl.l   #4,%d0
    add.l   %d3,%d0
    lsl.l   #4,%d0
    lea     cl_bxt,%a0
    adda.l  %d0,%a0
    lea     U_BX(%a3),%a1
    moveq   #16,%d1
us_bx:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d1
    bne.b   us_bx
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    addi.l  #NAMES,%d0
    pea     16*NAME_W
    move.l  %d0,-(%sp)
    move.l  %a3,%d0
    addi.l  #U_NAMES,%d0
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    lea     cl_src,%a0
    lea     U_PV(%a3),%a1
    moveq   #64,%d1                     | cl_src and cl_home (32 B each, adjacent)
us_pv:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d1
    bne.b   us_pv
    clr.b   cl_uchg                     | a candidate: the undo once something changes (cl_ucommit)
    clr.w   cl_ucm                      | C2-AB: the tracks it cues (cl_cueload)
    moveq   #1,%d0
    move.b  %d0,cl_unew
    movem.l (%sp),%d2-%d3/%a2-%a3
    lea     16(%sp),%sp
    rts
| cl_ucommit (the UI tail): a candidate whose load changed something becomes the undo. Uses d0.
cl_ucommit:
    tst.b   cl_unew
    beq.b   uc_out
    tst.b   cl_uchg
    beq.b   uc_out
    moveq   #0,%d0                      | C2-AB (the author, 2026-11-30): a cancelled cue never touches the undo --
    move.w  cl_ucm,%d0                  | a load with a cancellable cue still waiting (cl_inst 0) becomes the undo
    beq.b   uc_go                       | only once it lands; cancelled first, it never does (cl_cancel)
    move.l  %d1,-(%sp)
    move.l  %d0,%d1
    bsr.w   cl_cxmask
    and.l   %d1,%d0
    move.l  (%sp)+,%d1
    tst.l   %d0
    bne.b   uc_out
uc_go:
    clr.b   cl_unew
    clr.b   cl_uchg
    clr.b   cl_uredo                    | a new load: its undo first (no redo left)
    jsr     cl_uswap
    moveq   #1,%d0
    move.b  %d0,cl_uok
uc_out:
    rts
| cl_uswap: the spare becomes the undo set, the undo set the spare. Uses d0.
cl_uswap:
    move.l  %d1,-(%sp)
    move.b  cl_uidx,%d0
    move.b  cl_usp,%d1
    move.b  %d1,cl_uidx
    move.b  %d0,cl_usp
    move.l  (%sp)+,%d1
    rts
| cl_cxpat -> d0 = the pattern things cancelled (0: none; cl_cancel, a pick of your own pattern: cl_uswcur): a card
| read of another pattern not done (voided), its switch at the UI tail, a pattern switch cued (stock's own cancel);
| a switch load's pattern back as it was, an undo / redo's undo state as before it (cl_uxcancel). Keeps d2-d7/a2-a6.
cl_cxpat:
    move.l  %d2,-(%sp)
    moveq   #0,%d2
    tst.b   rq_live                     | a card read of another pattern, not done
    beq.b   xp_nrq
    tst.b   rq_ptnr
    beq.b   xp_nrq
    move.b  rq_need,%d0
    bne.b   xp_rq
    move.b  rq_busy,%d0
    beq.b   xp_nrq
xp_rq:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.w   rq_tgt,%d0
    beq.b   xp_nrq                      | the pattern you are on: in place
    addq.l  #1,%d2
    jsr     cl_cardvoid
    jsr     cl_uwqoff                   | (its read never wrote: nothing to put back)
    bra.b   xp_ng
xp_nrq:
    tst.b   cl_ptngo                    | a pattern read done, its switch at the UI tail
    beq.b   xp_ng
    clr.b   cl_ptngo                    | (no stock cue of it yet)
    addq.l  #1,%d2
    jsr     cl_uxcancel                 | C2-AB: the pattern it wrote back as it was
xp_ng:
    tst.l   RUNNING
    beq.b   xp_np
    move.b  PEND_PAT,%d0                | a pattern switch cued (stock's or Clyps')
    cmpi.b  #0xff,%d0
    beq.b   xp_np
    cmp.b   ACT_PAT,%d0
    bne.b   xp_pp
    move.b  PEND_BANK,%d0
    cmp.b   PLAY_BANK,%d0
    beq.b   xp_np
xp_pp:
    addq.l  #1,%d2
    jsr     cl_ptncancel
    jsr     cl_uxcancel                 | C2-AB: a switch load's pattern back as it was; an undo / redo's: as before it
xp_np:
    tst.l   %d2
    beq.b   xp_out
    move.w  #0xffff,%d0
    move.w  %d0,cl_prwt                 | (C2-V: no pattern of Clyps' own reload cued any more)
xp_out:
    move.l  %d2,%d0
    move.l  (%sp)+,%d2
    rts
| cl_cxtoast (d0 = the things cancelled, > 0): "CUE CANCELLED" / "CUES CANCELLED". Uses d0-d1/a0-a1.
cl_cxtoast:
    pea     cl_s_cxl1
    cmpi.l  #1,%d0
    beq.b   ct_1
    move.l  #cl_s_cxln,(%sp)
ct_1:
    move.l  (%sp)+,%a0
    pea     TOAST_DUR
    move.l  %a0,-(%sp)
    jsr     TOAST
    addq.l  #8,%sp
    rts
| cl_cxmask -> d0 = the tracks whose cue waits for a cued point (cl_inst 0: cancellable, cl_cancel). Uses d0.
cl_cxmask:
    lea     -16(%sp),%sp
    movem.l %d2-%d3/%a0-%a1,(%sp)
    moveq   #0,%d0
    lea     cl_cue,%a0
    lea     cl_inst,%a1
    moveq   #0,%d2
cxm_l:
    move.w  (%a0)+,%d3
    cmpi.w  #-1,%d3
    beq.b   cxm_n
    tst.b   (%a1,%d2.l)
    bne.b   cxm_n
    bset    %d2,%d0
cxm_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   cxm_l
    movem.l (%sp),%d2-%d3/%a0-%a1
    lea     16(%sp),%sp
    rts
| cl_uprov (a0 = a set): the provenance and the select-box row as it holds them. Uses d0-d1/a0-a1.
cl_uprov:
    move.l  %a0,-(%sp)
    lea     U_PV(%a0),%a0
    lea     cl_src,%a1
    moveq   #64,%d1
up_pv:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d1
    bne.b   up_pv
    movea.l (%sp)+,%a0
| cl_ubx (a0 = a set): that pattern's select-box row as the set holds it. Uses d0-d1/a0-a1.
cl_ubx:
    moveq   #0,%d0
    move.b  U_BK(%a0),%d0
    lsl.l   #4,%d0
    moveq   #0,%d1
    move.b  U_BK+1(%a0),%d1
    add.l   %d1,%d0
    lsl.l   #4,%d0
    lea     cl_bxt,%a1
    adda.l  %d0,%a1
    lea     U_BX(%a0),%a0
    moveq   #16,%d1
up_bx:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d1
    bne.b   up_bx
    moveq   #1,%d0
    move.l  %d0,RDRAW
    rts
| cl_undo ([FUNC]+[NO] in Clyps). Nothing to undo (none since the open, or a pattern switch since: cl_uitail resets
| it) -> "NOTHING TO UNDO" (the author). A card read in progress: nothing (try again). CLYPS 2 (the author, 2026-11-26):
| it toggles -- the state it replaces goes into the spare set, which becomes the undo set: the next press redoes
| ("REDO LOAD"), the one after undoes again; a new load or a pattern switch ends it.
cl_undo:
    tst.b   cl_uswp                     | C2-AB: an undo / redo's own switch still on its way: nothing
    bne.w   ud_out
    move.w  cl_uwq,%d0                  | ... a switch load's (DIRECT JUMP on: [FUNC]+[NO] never cancels it): nothing --
    cmpi.w  #-1,%d0                     | unless nothing is on its way any more (its read failed, refused): then it
    beq.b   ud_nw                       | is no undo point
    jsr     cl_swpend
    tst.l   %d0
    bne.w   ud_out
    jsr     cl_uwqoff
ud_nw:
    clr.b   cl_unew                     | a pending candidate is no undo any more (the undo's own landings change)
    tst.b   rq_busy
    bne.w   ud_out                      | a card read is writing the stage: not now
    tst.b   cl_uok
    beq.w   ud_none
    moveq   #0,%d0
    move.b  cl_uidx,%d0
    bsr.w   cl_uset
    move.b  U_BK+2(%a0),%d0             | C2-AB: a pattern switch's set
    btst    #7,%d0
    bne.w   cl_usw
    move.b  U_BK(%a0),%d0               | (a set of another pattern: a switch it missed -- nothing)
    cmp.b   PLAY_BANK,%d0
    bne.w   ud_none
    move.b  U_BK+1(%a0),%d0
    cmp.b   ACT_PAT,%d0
    bne.w   ud_none
    clr.b   cl_uok
    lea     -12(%sp),%sp
    movem.l %d2/%a2/%a4,(%sp)
    movea.l %a0,%a4                     | a4 = the undo's set
    move.l  %a4,cl_upset
    jsr     cl_cardvoid
    jsr     cl_uplay                    | CLYPS 2 (the author, 2026-11-26): the state now -> the spare set: the next
    clr.b   cl_unew                     | [FUNC]+[NO] puts it back (a redo; then an undo again, and so on)
|   in place, as the card's reload of the pattern you are on
    pea     PATSTRIDE
    pea     U_SLAB(%a4)
    pea     RQ_SLAB
    jsr     MEMCPY
    lea     12(%sp),%sp
    pea     PARTSZ
    pea     U_PART(%a4)
    pea     RQ_PART
    jsr     MEMCPY
    lea     12(%sp),%sp
    pea     16*NAME_W
    pea     U_NAMES(%a4)
    pea     rq_nst
    jsr     MEMCPY
    lea     12(%sp),%sp
    move.b  rq_gen,%d0
    move.b  %d0,rq_sgen
    moveq   #1,%d0
    move.b  %d0,rq_stok
    clr.b   rq_msg                      | no card toast
    jsr     cl_ptncancel                | a pattern change cued meanwhile goes (restoring cancels)
    clr.w   cl_ldm
    pea     SRC_CARD
    jsr     cl_togarm
    addq.l  #4,%sp
    clr.b   rq_msg
    clr.b   cl_ctoast
    clr.b   cl_unew
    moveq   #1,%d0
    move.b  %d0,cl_undop                | the provenance back once it is out (cl_uitail)
    jsr     cl_trk                      | C2-AE (the author, 2026-11-30): the pattern's slot flashes only when the
    move.w  cl_ldm,%d1                  | track shown changes; another track's undo / redo: its toast alone
    btst    %d0,%d1
    beq.b   ud_nfl
    moveq   #0,%d0                      | the pattern's slot flashes; "UNDO LOAD" (the author)
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    jsr     cl_flcode
ud_nfl:
    movem.l (%sp),%d2/%a2/%a4
    lea     12(%sp),%sp
    jsr     cl_uswap                    | the spare becomes the undo set: the next press toggles
    moveq   #1,%d0
    move.b  %d0,cl_uok
ud_tg:
    pea     cl_s_undo                   | "UNDO LOAD" / "REDO LOAD" by turns
    tst.b   cl_uredo
    beq.b   ud_t1
    move.l  #cl_s_redo,(%sp)
ud_t1:
    move.b  cl_uredo,%d0
    eori.l  #1,%d0
    move.b  %d0,cl_uredo
    bra.b   ud_toast
ud_none:
    pea     cl_s_nundo
ud_toast:
    move.l  (%sp)+,%a0
    pea     TOAST_DUR
    move.l  %a0,-(%sp)
    jsr     TOAST
    addq.l  #8,%sp
    jmp     cl_refresh
ud_out:
    rts

| ---------------------------------------------------------------- C2-AB: pattern switches in the undo
| The author, 2026-11-30: a pattern load that switches to another pattern -- from the card, as originally loaded, or
| as it is (the current one: [PTN] + trig) -- is an undo point too, once its switch lands. A set of a switch (U_BK+2
| bit 7 U_SW): U_BK = S, the pattern switched to; +2 bits 0..3 / +3 = X, the pattern it came from; U_SWR (bit 6) = the
| set is a REDO; U_SWW (bit 5) = the load rewrote S (card / original: S's snapshot is in the set). The undo of one:
| only on S -- back to X (stock's cue / DIRECT JUMP's jump), S written back as it was once you have left it (cl_uland);
| the redo, only on X: S written as loaded again, then the switch to it. A pattern change that is not one of these
| still resets the undo (the author: option b). Cancelled ([FUNC]+[NO] while its switch waits, cl_cancel): the switch
| goes and S is back as it was (cl_uxcancel).
    .equ U_SW,        0x80
    .equ U_SWR,       0x40
    .equ U_SWW,       0x20
| cl_uswl (d0 = bank << 8 | N, another pattern; d1 = U_SWW when the load rewrites it): a switch load's set -- that
| pattern as it is now, and where you are -- into W until its switch lands (cl_uland) or goes. A switch load still on
| its way is replaced: its pattern back first (as cancelled). Keeps d2-d7/a2-a6.
cl_uswl:
    lea     -12(%sp),%sp
    movem.l %d2-%d3/%a2,(%sp)
    move.l  %d0,%d2
    move.l  %d1,%d3
    jsr     cl_uxcancel                 | (the one on its way, if any)
    moveq   #15,%d1
    and.l   %d2,%d1
    move.l  %d2,%d0
    lsr.l   #8,%d0
    andi.l  #15,%d0
    jsr     cl_usave                    | into the spare ...
    clr.b   cl_unew                     | (not a track load's candidate)
    moveq   #0,%d0
    move.b  cl_usp,%d0
    jsr     cl_uset
    ori.l   #U_SW,%d3
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    or.l    %d3,%d0
    move.b  %d0,U_BK+2(%a0)
    move.b  ACT_PAT,%d0
    move.b  %d0,U_BK+3(%a0)
    jsr     cl_uwi                      | ... which becomes W (W the spare)
    move.b  %d0,cl_usp
    move.w  %d2,cl_uwq
    move.w  %d2,cl_uexp
    movem.l (%sp),%d2-%d3/%a2
    lea     12(%sp),%sp
    rts
| cl_uwqoff: no switch load on its way any more. Uses d0.
cl_uwqoff:
    move.w  #0xffff,%d0
    move.w  %d0,cl_uwq
    move.w  %d0,cl_uexp
    rts
| cl_usw (a0 = the undo set, a switch's; from cl_undo): its undo (on S: back to X) or redo (on X: to S again).
cl_usw:
    lea     -16(%sp),%sp
    movem.l %d2-%d3/%a2/%a4,(%sp)
    movea.l %a0,%a4
    moveq   #0,%d2
    move.b  U_BK(%a4),%d2
    lsl.l   #8,%d2
    move.b  U_BK+1(%a4),%d2             | d2 = S
    moveq   #0,%d3
    move.b  U_BK+2(%a4),%d3
    andi.l  #15,%d3
    lsl.l   #8,%d3
    move.b  U_BK+3(%a4),%d3             | d3 = X
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0                 | d0 = the pattern you are on
    move.b  U_BK+2(%a4),%d1
    btst    #6,%d1
    bne.b   uw_redo
    cmp.l   %d2,%d0                     | the undo: on S only
    bne.w   uw_none
    moveq   #15,%d1
    and.l   %d2,%d1
    move.l  %d2,%d0
    lsr.l   #8,%d0
    jsr     cl_usave                    | S as it is now: the redo's set
    clr.b   cl_unew
    moveq   #0,%d0
    move.b  cl_usp,%d0
    jsr     cl_uset
    move.b  U_BK+2(%a4),%d1
    ori.l   #U_SWR,%d1
    move.b  %d1,U_BK+2(%a0)
    move.b  U_BK+3(%a4),%d1
    move.b  %d1,U_BK+3(%a0)
    moveq   #1,%d0
    move.b  %d0,cl_uswp                 | at the landing on X: S written back, the provenance (cl_uland)
    move.l  %d3,%d0
    bra.b   uw_go
uw_redo:
    cmp.l   %d3,%d0                     | the redo: on X only
    bne.w   uw_none
    moveq   #15,%d1
    and.l   %d2,%d1
    move.l  %d2,%d0
    lsr.l   #8,%d0
    jsr     cl_usave                    | S as it is now (as before the load): the next undo's set
    clr.b   cl_unew
    moveq   #0,%d0
    move.b  cl_usp,%d0
    jsr     cl_uset
    move.b  U_BK+2(%a4),%d1
    andi.l  #0xbf,%d1
    move.b  %d1,U_BK+2(%a0)
    move.b  U_BK+3(%a4),%d1
    move.b  %d1,U_BK+3(%a0)
    move.b  U_BK+2(%a4),%d1
    btst    #5,%d1
    beq.b   uw_nw
    movea.l %a0,%a1                     | (the next undo's set keeps the Part it overwrites)
    movea.l %a4,%a0
    jsr     cl_uwrite                   | S as loaded, now (as the load wrote it), then the switch
    move.w  %d2,cl_prwt                 | (C2-V / C2-AA: its Part was rewritten under the engine)
uw_nw:
    moveq   #2,%d0
    move.b  %d0,cl_uswp                 | at the landing on S: the provenance (cl_uland)
    move.l  %d2,%d0
uw_go:
    move.w  %d0,cl_uexp
    move.l  %d0,-(%sp)
    jsr     cl_ucue
    move.l  (%sp),%d0
    jsr     cl_flcode                   | its slot flashes
    addq.l  #4,%sp
    jsr     cl_uwi                      | (U, spare, W) = (the spare, W, the undo): the undone set is W until
    move.b  cl_usp,%d1                  | the landing
    move.b  %d1,cl_uidx
    move.b  %d0,cl_usp
    moveq   #1,%d0
    move.b  %d0,cl_uok
    movem.l (%sp),%d2-%d3/%a2/%a4
    lea     16(%sp),%sp
    bra.w   ud_tg
uw_none:
    movem.l (%sp),%d2-%d3/%a2/%a4
    lea     16(%sp),%sp
    bra.w   ud_none
| cl_ucue (d0 = bank << 8 | N): the OT goes there (cl_ptnswitch's cue: the chain off, stock's cue / DIRECT JUMP).
cl_ucue:
    move.l  %d2,-(%sp)
    move.l  %d0,%d2
    bra.w   pw_cue
| cl_uwrite (a0 = a switch's set, a1 = the set that keeps the Part the write overwrites, or 0): its pattern S written
| back from it (the card job's writes for another pattern, cl_pwrite), the other Part it holds (U_XPI: the one a load
| overwrote when it changed S's Part) back too, and S's select-box row. Keeps d2-d7/a2-a6.
cl_uwrite:
    lea     -36(%sp),%sp
    movem.l %d2-%d4/%d6-%d7/%a2-%a5,(%sp)
    movea.l %a0,%a4
    move.l  %a1,cl_pwx
    moveq   #0,%d6
    move.b  U_BK(%a4),%d6
    moveq   #0,%d7
    move.b  U_BK+1(%a4),%d7
    lea     U_SLAB(%a4),%a3
    lea     U_PART(%a4),%a5
    lea     U_NAMES(%a4),%a2
    jsr     cl_pwrite
    clr.l   cl_pwx
    moveq   #0,%d3
    move.b  U_XPI(%a4),%d3
    btst    #7,%d3
    beq.w   uwr_nx
    andi.l  #3,%d3                      | d3 = the other Part
    lea     U_SLAB(%a4),%a0
    adda.l  #TRAILER+7,%a0
    moveq   #0,%d0
    move.b  (%a0),%d0
    andi.l  #3,%d0                      | S's link as written
    cmp.l   %d3,%d0
    beq.w   uwr_nx                      | (the same Part: cl_pwrite wrote it)
    move.l  %d6,%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d1,%d0
    addi.l  #BLOB+PART_OFF,%d0
    move.l  #PARTSZ,%d1
    muls.l  %d3,%d1
    add.l   %d1,%d0
    movea.l %d0,%a2                     | a2 = that live Part
    pea     PARTSZ
    pea     U_XP(%a4)
    move.l  %a2,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    cmp.l   %d6,%d0
    bne.b   uwr_mk
    moveq   #0,%d0
    move.b  RL_CURPART,%d0
    cmp.l   %d3,%d0
    beq.b   uwr_ap
uwr_mk:
    moveq   #0,%d4                      | not sounding: stock's edited mark, the mirror (as rj_pmk)
    move.l  %d6,%d0
    jsr     cl_pmarkb
    bra.b   uwr_nx
uwr_ap:
    move.l  %d3,-(%sp)                  | the Part sounding: applied (as rj_papply)
    move.l  %d6,-(%sp)
    jsr     RL_PARTAPP
    addq.l  #8,%sp
    moveq   #1,%d0
    move.b  %d0,cl_wpart
    jsr     cl_trk
    lea     cl_postf,%a0
    moveq   #1,%d1
    move.b  %d1,(%a0,%d0.l)
uwr_nx:
    movea.l %a4,%a0
    jsr     cl_ubx
    moveq   #1,%d0
    move.b  %d0,cl_rfq                  | the view's slot classes again
    movem.l (%sp),%d2-%d4/%d6-%d7/%a2-%a5
    lea     36(%sp),%sp
    rts
| cl_xpsave (a0 = a live Part about to be overwritten, d0 = its index, a1 = a set): that Part into the set (U_XP,
| U_XPI). Keeps all but d1.
cl_xpsave:
    lea     -12(%sp),%sp
    movem.l %d0/%a0-%a1,(%sp)
    ori.l   #0x80,%d0
    move.b  %d0,U_XPI(%a1)
    pea     PARTSZ
    move.l  %a0,-(%sp)
    pea     U_XP(%a1)
    jsr     MEMCPY
    lea     12(%sp),%sp
    movem.l (%sp),%d0/%a0-%a1
    lea     12(%sp),%sp
    rts
| cl_xpw (a0 = the Part the card job is about to write, d0 = its index, d1 = N of bank rq_jbk; rj_ptn): a switch load
| of that pattern on its way -> that Part as it is into its set (W). Keeps all.
cl_xpw:
    lea     -20(%sp),%sp
    movem.l %d0-%d2/%a0-%a1,(%sp)
    moveq   #0,%d2
    move.b  rq_jbk,%d2
    lsl.l   #8,%d2
    andi.l  #15,%d1
    or.l    %d1,%d2
    moveq   #0,%d1
    move.w  cl_uwq,%d1
    cmp.l   %d2,%d1
    bne.b   xw_out
    jsr     cl_uwi
    jsr     cl_uset
    movea.l %a0,%a1
    movea.l 12(%sp),%a0
    move.l  (%sp),%d0
    jsr     cl_xpsave
xw_out:
    movem.l (%sp),%d0-%d2/%a0-%a1
    lea     20(%sp),%sp
    rts
| cl_swpend -> d0 != 0: a pattern switch is on its way (a card read of a pattern, its switch at the UI tail, or a
| pattern change cued). Uses d0-d1.
cl_swpend:
    moveq   #1,%d0
    tst.b   cl_ptngo
    bne.b   sp_y
    tst.b   rq_live
    beq.b   sp_s
    tst.b   rq_ptnr
    bne.b   sp_y
sp_s:
    tst.l   RUNNING
    beq.b   sp_n
    move.b  PEND_PAT,%d1
    cmpi.b  #0xff,%d1
    beq.b   sp_n
    cmp.b   ACT_PAT,%d1
    bne.b   sp_y
    move.b  PEND_BANK,%d1
    cmp.b   PLAY_BANK,%d1
    bne.b   sp_y
sp_n:
    moveq   #0,%d0
sp_y:
    rts
| cl_uland (cl_uitail: the pattern changed to cl_uexp): a switch load's -> its set is the undo; an undo's -> S written
| back (U_SWW), the provenance as at the load; a redo's -> the provenance. Uses d0-d1/a0-a1.
cl_uland:
    move.w  cl_uwq,%d0
    cmpi.w  #-1,%d0
    beq.b   ul_ud
    jsr     cl_uwqoff
    jsr     cl_uwi                      | W -> the undo (the undo -> W, free)
    move.b  %d0,cl_uidx
    clr.b   cl_uredo
    moveq   #1,%d0
    move.b  %d0,cl_uok
    rts
ul_ud:
    jsr     cl_uwqoff
    move.b  cl_uswp,%d0
    beq.b   ul_out
    clr.b   cl_uswp
    move.l  %d0,-(%sp)
    jsr     cl_uwi
    jsr     cl_uset                     | a0 = the set undone / redone (W)
    move.l  (%sp)+,%d0
    cmpi.b  #1,%d0
    bne.b   ul_pv
    move.b  U_BK+2(%a0),%d1
    btst    #5,%d1
    beq.b   ul_pv
    move.l  %a0,-(%sp)
    moveq   #0,%d0                      | (the redo's set, now the undo: keeps the Part the write overwrites)
    move.b  cl_uidx,%d0
    jsr     cl_uset
    movea.l %a0,%a1
    movea.l (%sp),%a0
    jsr     cl_uwrite
    movea.l (%sp)+,%a0
ul_pv:
    jsr     cl_uprov
    moveq   #1,%d0
    move.b  %d0,cl_drq
ul_out:
    rts
| cl_uxcancel (cl_cancel: a pattern switch went; cl_uswl: replaced): a switch load's -> its pattern back as it was
| (U_SWW); an undo / redo's -> the undo state as before that press (a redo's S back from the undo set). Uses d0-d1/a0-a1.
cl_uxcancel:
    move.w  cl_uwq,%d0
    cmpi.w  #-1,%d0
    beq.b   ux_ud
    jsr     cl_uwqoff
    jsr     cl_uwi
    jsr     cl_uset
    move.b  U_BK+2(%a0),%d1
    btst    #5,%d1
    beq.b   ux_out
    suba.l  %a1,%a1
    jmp     cl_uwrite
ux_ud:
    move.b  cl_uswp,%d0
    beq.b   ux_out
    clr.b   cl_uswp
    move.l  %d0,-(%sp)
    jsr     cl_uwqoff
    move.l  (%sp)+,%d0
    cmpi.b  #2,%d0
    bne.b   ux_rot
    moveq   #0,%d0                      | a redo wrote S: back as before it (the undo set holds that)
    move.b  cl_uidx,%d0
    jsr     cl_uset
    move.b  U_BK+2(%a0),%d1
    btst    #5,%d1
    beq.b   ux_rot
    suba.l  %a1,%a1
    jsr     cl_uwrite
ux_rot:
    jsr     cl_uwi                      | (U, spare, W) back to (W, the undo, the spare)
    move.b  cl_uidx,%d1
    move.b  %d1,cl_usp
    move.b  %d0,cl_uidx
    move.b  cl_uredo,%d0
    eori.l  #1,%d0
    move.b  %d0,cl_uredo
    moveq   #1,%d0
    move.b  %d0,cl_uok
ux_out:
    rts
    .popsection

| cl_cmpw (a0, a1, d0 = an even byte count) -> d0 = 0 equal, 1 not; a0/a1 advance. Uses d1.
cl_cmpw:
    lsr.l   #1,%d0
    beq.b   cw_eq
cw_l:
    move.w  (%a0)+,%d1
    cmp.w   (%a1)+,%d1
    bne.b   cw_ne
    subq.l  #1,%d0
    bne.b   cw_l
cw_eq:
    moveq   #0,%d0
    rts
cw_ne:
    moveq   #1,%d0
    rts

| cl_back (a2 = the playing slab): an original has been put back. When every track of the pattern
| equals its original again (its length / scale bytes aside: a conversion rewrote them), the
| pattern's own length / scale / mode (+0x50..+0x55) and every track's length / scale come back
| from the snapshot too: a NORMAL -> PER TRACK conversion is undone, the slab is as loaded.
cl_back:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a3,(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    jsr     cl_snapslab
    movea.l %a0,%a3                     | a3 = the snapshot slab
    moveq   #0,%d2                      | d2 = track
bk_l:
    move.l  %d2,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d3                     | d3 = record offset
    move.l  %d1,%d4                     | d4 = record length
    moveq   #0x50,%d5
    cmpi.l  #8,%d2
    bcs.b   bk_a
    moveq   #0x28,%d5                   | d5 = the len byte's offset in the record
bk_a:
    lea     (%a2,%d3.l),%a0
    lea     (%a3,%d3.l),%a1
    move.l  %d2,%d0
    jsr     cl_same                     | but its length / scale bytes (and audio +0x899)
    tst.l   %d0
    bne.w   bk_out
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   bk_l
|   every track original: a NORMAL -> PER TRACK conversion Clyps made on this pattern is undone -- the bytes it
|   overwrote come back (cl_cvsave). CL25 (the user, 2026-11-11): nothing else -- until CL24 the pattern's
|   length / scale / mode came back from the load snapshot, undoing the user's own master edits, mid-cycle.
    jsr     cl_cvidx                    | d0 = the playing (bank, pattern) index, a0 = its record
    lea     cl_cvok,%a1
    move.l  %d0,%d1
    lsr.l   #3,%d1
    adda.l  %d1,%a1                     | a1 -> its mark byte
    andi.l  #7,%d0                      | its bit (a register bclr counts mod 32)
    move.b  (%a1),%d1
    bclr    %d0,%d1
    beq.b   bk_out                      | Clyps did not convert it: nothing more
    move.b  %d1,(%a1)
    movea.l %a2,%a1
    adda.l  #TRAILER,%a1
    moveq   #6,%d0
bk_tr:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d0
    bne.b   bk_tr
    moveq   #0,%d0
bk_pa:
    move.l  #TRAC_A,%d1
    muls.l  %d0,%d1
    lea     0x50(%a2,%d1.l),%a1
    move.b  (%a0)+,(%a1)+
    move.b  (%a0)+,(%a1)+
    addq.l  #1,%d0
    cmpi.l  #8,%d0
    bne.b   bk_pa
    moveq   #0,%d0
bk_pm:
    move.l  #TRAC_M,%d1
    muls.l  %d0,%d1
    addi.l  #MIDI_BASE+0x28,%d1
    lea     (%a2,%d1.l),%a1
    move.b  (%a0)+,(%a1)+
    move.b  (%a0)+,(%a1)+
    addq.l  #1,%d0
    cmpi.l  #8,%d0
    bne.b   bk_pm
bk_out:
    movem.l (%sp),%d2-%d5/%a3
    lea     20(%sp),%sp
    rts

    DRAMSEC                 | CL25: landing-time only (the standalone cave is full)
| cl_cvidx -> d0 = PLAY_BANK * 16 + ACT_PAT, a0 = its conversion record in CVSAVE (6 trailer bytes +0x8e50..55,
| then the 8 audio and 8 MIDI tracks' length / scale). Uses d0-d1/a0.
cl_cvidx:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #4,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    or.l    %d1,%d0
    moveq   #CV_W,%d1
    muls.l  %d0,%d1
    movea.l #CVSAVE,%a0
    adda.l  %d1,%a0
    rts

| cl_cvmark: the playing pattern's CVSAVE record is valid (cl_convert ran). Keeps every register.
cl_cvmark:
    lea     -16(%sp),%sp
    movem.l %d0-%d1/%a0-%a1,(%sp)
    jsr     cl_cvidx
    lea     cl_cvok,%a1
    move.l  %d0,%d1
    lsr.l   #3,%d1
    adda.l  %d1,%a1
    andi.l  #7,%d0
    move.b  (%a1),%d1
    bset    %d0,%d1
    move.b  %d1,(%a1)
    movem.l (%sp),%d0-%d1/%a0-%a1
    lea     16(%sp),%sp
    rts

| cl_cvsave (a2 = the playing pattern's slab, NORMAL, before a load writes its track's length / scale): its
| trailer's first six bytes and every track's length / scale into its CVSAVE record (valid once cl_convert
| marks it). A record still marked holds a conversion not undone yet: it stays (ORIG PTN+PRT puts the
| trailer back first, so its tracks' restores meet a NORMAL destination). Keeps every register.
cl_cvsave:
    lea     -16(%sp),%sp
    movem.l %d0-%d1/%a0-%a1,(%sp)
    jsr     cl_cvidx
    lea     cl_cvok,%a1
    move.l  %d0,%d1
    lsr.l   #3,%d1
    adda.l  %d1,%a1
    andi.l  #7,%d0
    move.b  (%a1),%d1
    btst    %d0,%d1
    bne.b   cvs_out                     | marked: keep it
    movea.l %a2,%a1
    adda.l  #TRAILER,%a1
    moveq   #6,%d0
cs_tr:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d0
    bne.b   cs_tr
    moveq   #0,%d0
cs_pa:
    move.l  #TRAC_A,%d1
    muls.l  %d0,%d1
    lea     0x50(%a2,%d1.l),%a1
    move.b  (%a1)+,(%a0)+
    move.b  (%a1)+,(%a0)+
    addq.l  #1,%d0
    cmpi.l  #8,%d0
    bne.b   cs_pa
    moveq   #0,%d0
cs_pm:
    move.l  #TRAC_M,%d1
    muls.l  %d0,%d1
    addi.l  #MIDI_BASE+0x28,%d1
    lea     (%a2,%d1.l),%a1
    move.b  (%a1)+,(%a0)+
    move.b  (%a1)+,(%a0)+
    addq.l  #1,%d0
    cmpi.l  #8,%d0
    bne.b   cs_pm
cvs_out:
    movem.l (%sp),%d0-%d1/%a0-%a1
    lea     16(%sp),%sp
    rts

    ROMSEC
    DRAMSEC
| cl_post_ui(t): what a load owes the UI side (never from the tick) -- cl_postmask(1 << t).
cl_post_ui:
    moveq   #1,%d0
    move.l  4(%sp),%d1
    lsl.l   %d1,%d0
    move.l  %d0,-(%sp)
    bsr.w   cl_postmask
    addq.l  #4,%sp
    rts

| ================================================================ the group's tabs
| cl_tabhook: replaces `jsr 0x40044804` at 0x40052238 (every pass, after the tabs' lower half 0x4004bd48 and upper
| half 0x4003fed8 -- the status mark painter, the last): it, then -- with a Clyps group (cl_gmask) -- a one-pixel
| outline of the tab's own edge on every member but the active track, unfilled inside (the user, 2026-11-06);
| the active track's tab is stock's filled one (cl_act3 / cl_act4 light only it). The tab of column slot k spans
| y 61 - 15k (top) .. 47 - 15k (bottom) on the main surface 0x400bf10a, x 0..8 (left, tracks 1-4) / 119..127
| (right): outline = the top and bottom rows x 1..7, the outer column x 0, y 48..60 (the corners rounded, the
| inner side is the window's border). Pixels SET (mode 1): a pass that does not repaint the tab cannot toggle
| them. A change of the group, the active track or the side resets both painters' side caches, so their next
| pass repaints every tab (they skip a tab whose state they think unchanged: stale marks, CL16 on hardware).
| Drawing as the painters do (RECT); never a kernel / notify call here (CLAUDE.md, 0x40052200).
    .equ TABSURF,     0x400bf10a
cl_tabhook:
    jsr     0x40044804
    move.l  cl_gmask,%d0                | the signature: 0 = no group, else the members | active << 20 | side
    beq.b   th_sig
    moveq   #0,%d1
    move.b  CUR_TRACK,%d1
    lsl.l   #8,%d1
    lsl.l   #8,%d1
    lsl.l   #4,%d1
    or.l    %d1,%d0
    tst.l   MIDI_MODE
    beq.b   th_sig
    ori.l   #0x08000000,%d0
th_sig:
    cmp.l   cl_tabsig,%d0
    beq.b   th_same
    move.l  %d0,cl_tabsig
    moveq   #-1,%d1
    move.l  %d1,0x400c0c50              | the painters' side-mode caches made invalid
    move.l  %d1,0x400c0c94
th_same:
    tst.l   %d0
    beq.w   th_out
    lea     -24(%sp),%sp
    movem.l %d2-%d7,(%sp)
    move.l  cl_gmask,%d6                | d6 = the shown side's members ...
    tst.l   MIDI_MODE
    beq.b   th_ms
    lsr.l   #8,%d6
th_ms:
    andi.l  #0xff,%d6
    moveq   #0,%d0
    move.b  CUR_TRACK,%d0
    bclr    %d0,%d6                     | ... but the active track (stock's filled tab)
    moveq   #0,%d7                      | d7 = t 0..7 on that side
th_lp:
    btst    %d7,%d6
    beq.b   th_nx
    moveq   #3,%d2
    and.l   %d7,%d2
    moveq   #-15,%d1
    muls.l  %d1,%d2                     | d2 = -15k
    moveq   #0,%d3                      | d3 = 0: the left side, else 127 (x mirrored: 127 - x)
    btst    #2,%d7
    beq.b   th_l
    moveq   #127,%d3
th_l:
    moveq   #61,%d4                     | the top row
    add.l   %d2,%d4
    move.l  %d4,%d5
    moveq   #1,%d0
    moveq   #7,%d1
    bsr.b   th_r
    moveq   #47,%d4                     | the bottom row
    add.l   %d2,%d4
    move.l  %d4,%d5
    moveq   #1,%d0
    moveq   #7,%d1
    bsr.b   th_r
    moveq   #48,%d4                     | the outer column
    add.l   %d2,%d4
    moveq   #60,%d5
    add.l   %d2,%d5
    moveq   #0,%d0
    moveq   #0,%d1
    bsr.b   th_r
th_nx:
    addq.l  #1,%d7
    moveq   #8,%d0
    cmp.l   %d0,%d7
    bne.b   th_lp
    movem.l (%sp),%d2-%d7
    lea     24(%sp),%sp
th_out:
    rts
th_r:                                   | RECT(surf, x0, y0, x1, y1, 1): x d0..d1 (the left side's), y d4..d5;
    pea     1                           | mirrored when d3 = 127 (x0 = 127 - d1, x1 = 127 - d0)
    move.l  %d5,-(%sp)
    tst.l   %d3
    bne.b   th_rm
    move.l  %d1,-(%sp)
    move.l  %d4,-(%sp)
    move.l  %d0,-(%sp)
    bra.b   th_rd
th_rm:
    neg.l   %d0
    add.l   %d3,%d0
    neg.l   %d1
    add.l   %d3,%d1
    move.l  %d0,-(%sp)
    move.l  %d4,-(%sp)
    move.l  %d1,-(%sp)
th_rd:
    pea     TABSURF
    jsr     RECT
    lea     24(%sp),%sp
    rts

| cl_ptnswitch (UI task): a pattern reload from the card finished (cl_ptngo = 0x80 | N, clyps_reload.s):
| the OT goes to pattern N of the job's bank (rq_jbk; CL41: the bank Clyps showed at the chord -- the cue
| 0x400a1030(bank, N) is the one stock's [BANK] + bank + trig makes, 0x4007b36e, with the same refreshes)
| (the user, 2026-11-06), as stock's [PTN] + trig does
| (0x40056b2c, without its window teardown, PTN_CONSUMED -- which would close Clyps -- or chain bits):
| the chain off (0x4009a404), the cue 0x400a1030(bank, N) -- running: a pending change, so DIRECT JUMP
| (on) jumps at its landing point and stock (off) switches at CHAIN AFTER / the pattern end; stopped: at
| once -- then stock's page refreshes. Your own pattern: nothing (it already plays what was reloaded).
cl_ptnswitch:
    move.l  %d2,-(%sp)
    moveq   #0,%d2
    move.b  rq_jbk,%d2
    lsl.l   #8,%d2
    move.b  cl_ptngo,%d2
    clr.b   cl_ptngo
    andi.l  #0x0f0f,%d2                 | d2 = bank << 8 | N
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d2,%d0
    beq.b   pw_out
    move.w  %d2,cl_prwt                 | C2-V: this pattern's Part was rewritten under the engine (cl_fdirty)
pw_cue:
    jsr     0x4009a404                  | the chain off
    moveq   #15,%d0
    and.l   %d2,%d0
    move.l  %d0,-(%sp)
    lsr.l   #8,%d2
    move.l  %d2,-(%sp)
    jsr     0x400a1030                  | the cue
    jsr     0x400418e0                  | stock's refreshes after it (0x40056b6e..0x40056b8c)
    pea     -1
    jsr     0x40083bc0
    jsr     0x40032208
    jsr     0x400486cc
    jsr     0x4004b528
    jsr     0x4004b08c
    lea     12(%sp),%sp
pw_out:
    move.l  (%sp)+,%d2
    rts

| cl_ptncancel (UI task): the pattern you are on is reloaded while another one is cued -- that cue goes,
| by stock's own cue of the playing pattern (as [PTN] + its trig does; the user, 2026-11-09, hardware).
cl_ptncancel:
    move.b  PEND_PAT,%d0
    cmp.b   ACT_PAT,%d0
    bne.b   pk_go
    move.b  PEND_BANK,%d0
    cmp.b   PLAY_BANK,%d0
    beq.b   pk_out
pk_go:
    move.l  %d2,-(%sp)
    moveq   #0,%d2
    move.b  PLAY_BANK,%d2
    lsl.l   #8,%d2
    move.b  ACT_PAT,%d2
    bra.w   pw_cue
pk_out:
    rts

| cl_togarm(src = SRC_CARD / SRC_ORIG) (UI task): the pattern you are on comes back as that source has it --
| every track whose sequence or slice differs, its trailer and the rest of its Part -- landing together on
| the first step its tracks share, in phase (cl_togland). A change of the pattern's own rate (trailer
| +0x8e50..55) re-phases every track and the master; a changed Part link lands every track. Stopped: at once.
cl_togarm:
    lea     -12(%sp),%sp
    movem.l %d2-%d3/%a2,(%sp)
    move.l  16(%sp),%d3                 | d3 = src
    move.b  %d3,cl_togs
    clr.w   cl_tog
    clr.b   cl_togr
    jsr     cl_togsrc
    movea.l %a0,%a2
    adda.l  #TRAILER,%a2                | a2 = the source trailer
    jsr     cl_live
    adda.l  #TRAILER,%a0                | a0 = the live one
    moveq   #0,%d2
ta_r:
    move.b  (%a0,%d2.l),%d0
    cmp.b   (%a2,%d2.l),%d0
    bne.b   ta_rate
    addq.l  #1,%d2
    cmpi.l  #6,%d2
    bne.b   ta_r
    bra.b   ta_lk
ta_rate:
    moveq   #1,%d0
    move.b  %d0,cl_togr
    move.b  %d0,cl_noskip               | every track re-phases: all of them land together
ta_lk:
    move.b  7(%a0),%d0
    cmp.b   7(%a2),%d0
    beq.b   ta_p
    moveq   #1,%d0
    move.b  %d0,cl_noskip
    move.b  %d0,cl_lnkp                 | the engine's own current Part follows once all is out (cl_uitail)
ta_p:
    moveq   #1,%d0
    move.b  %d0,cl_togp
    move.b  %d0,cl_pwhole
    tst.l   RUNNING
    bne.b   ta_run
    jsr     cl_togpre                   | stopped: the trailer first, the master's scale, then every track
    jsr     cl_live
    jsr     cl_mrate
    move.b  %d2,SCALE_IX
ta_run:
    jsr     cl_bbeg
    moveq   #0,%d2
ta_l:
    pea     1
    move.l  %d3,%d0
    lsl.l   #8,%d0
    ori.l   #0x10000,%d0
    move.l  %d0,-(%sp)
    move.l  %d2,-(%sp)
    jsr     cl_cueload
    lea     12(%sp),%sp
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   ta_l
    jsr     cl_bend
    clr.b   cl_noskip
    tst.l   RUNNING                     | stopped: every track landed above
    bne.b   ta_lr
    clr.b   cl_lnkon
ta_lr:
    cmpi.l  #SRC_CARD,%d3               | the card's names for every track it did not need to land (a
    bne.b   ta_nn                       | landing brings its own, cl_nload)
    moveq   #0,%d2
ta_nl:
    move.l  %d2,%d0
    jsr     cl_cardname
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   ta_nl
ta_nn:
    tst.l   RUNNING
    beq.b   ta_rest
    moveq   #0,%d2                      | the members: every track now cued from this source
    moveq   #0,%d1
    lea     cl_cue,%a0
ta_m:
    move.b  (%a0)+,%d0
    addq.l  #1,%a0
    cmp.b   %d3,%d0
    bne.b   ta_mn
    bset    %d2,%d1
ta_mn:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   ta_m
    move.w  %d1,cl_tog
    bne.b   ta_out
    clr.b   cl_togr                     | nothing differs (no rate, no link change): only the Part's rest --
    jsr     cl_togpre                   | CL43 (H3): and the trailer (CHAIN AFTER +6, +8..+0xb; the rate and the
    jsr     cl_trlui                    | link already equal), into the engine's slab now and the UI's mirror
ta_rest:
    tst.b   cl_pwhole                   | the rest of the Part when no FULL landing took it: now (data)
    beq.b   ta_t
    clr.b   cl_pwhole
    jsr     cl_togpart                  | a0 = the source Part
    move.l  %a0,-(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin
    move.l  %a0,-(%sp)
    clr.l   -(%sp)
    jsr     cl_slrest
    lea     12(%sp),%sp
    moveq   #1,%d0
    move.b  %d0,cl_wpart
ta_t:
    cmpi.l  #SRC_CARD,%d3               | CL43 (the user, G13): the card's toast now -- stopped (it landed) or
    bne.b   ta_out                      | running with nothing to land, as when something differs
    moveq   #1,%d0
    move.b  %d0,cl_ctoast
ta_out:
    movem.l (%sp),%d2-%d3/%a2
    lea     12(%sp),%sp
    rts

| cl_cardname (d0 = t): the card's staged name of t -> the playing pattern's, unless t's card landing is still
| pending (it brings the name itself). Uses d0-d1/a0-a1.
cl_cardname:
    move.l  %d0,%d1
    add.l   %d1,%d1
    lea     cl_cue,%a0
    move.b  (%a0,%d1.l),%d1
    cmpi.b  #SRC_CARD,%d1
    beq.b   cn2_out
    tst.b   cl_namesok
    beq.b   cn2_out
    move.l  %d0,-(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #4,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    add.l   %d1,%d0
    lsl.l   #4,%d0
    add.l   (%sp),%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #NAMES,%a1
    adda.l  %d0,%a1
    move.l  (%sp)+,%d0
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    lea     rq_nst,%a0
    adda.l  %d0,%a0
    moveq   #NAME_W,%d0
cn2_l:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d0
    bne.b   cn2_l
cn2_out:
    rts

| cl_togpart -> a0 = the together landing's source Part (the card's, or the playing pattern's as loaded).
cl_togpart:
    move.b  cl_togs,%d0
    cmpi.b  #SRC_ORIG,%d0
    beq.b   tq_orig
    movea.l #RQ_PART,%a0
    rts
tq_orig:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #SNAPB,%a1
    jmp     cl_partin

| cl_pshow: an arrow moved the arrows -- into the track's record (a Multi with [CUE] held: every member's). Uses d0.
cl_pshow:
    tst.b   cl_cuh                      | [CUE] held with a group: every member's arrows to this slot (the
    beq.b   ps3_one                     | user, 2026-11-06: one slot for all, as before -- best of both; C2-W: [CUE]
    tst.w   cl_grp                      | again, the author 2026-11-28 -- C2-T's [FUNC] + arrows gone)
    beq.b   ps3_one
    move.l  %d2,-(%sp)
    moveq   #0,%d2
ps3_l:
    move.w  cl_grp,%d0
    btst    %d2,%d0
    beq.b   ps3_n
    move.l  %d2,%d0
    jsr     cl_psave
ps3_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   ps3_l
    move.l  (%sp)+,%d2
    rts
ps3_one:
    jsr     cl_trk                      | [CUE] up: the active track's record only (each member its own)
    jmp     cl_psave

| cl_pre[16] (the user, 2026-11-06): per track, its arrows: 0x8000 = held | bank << 8 | slot (0: none yet, cl_boxhome).
| What the screen shows is the active track's (cl_sbank / cl_cur); a track change saves the one
| left (cl_psave) and loads the new one (cl_pload). A later "execute every track's pre-select" reads them.
| cl_psave (d0 = track): the screen's arrows -> its record. Uses d0-d1/a0.
cl_psave:
    lea     cl_pre,%a0
    add.l   %d0,%d0
    adda.l  %d0,%a0
    moveq   #0,%d1
    move.b  cl_sbank,%d1
    lsl.l   #8,%d1
    move.b  cl_cur,%d1
    ori.l   #0x8000,%d1
    move.w  %d1,(%a0)
    rts
| cl_pload (d0 = track) -> d0 = 1: its record shows arrows -- they are the screen's now, in the bank shown (CL41,
| the user 2026-11-21: a track change keeps the view; the arrows follow it, cl_pfollow); 0: none. Uses d0-d1/a0.
cl_pload:
    lea     cl_pre,%a0
    add.l   %d0,%d0
    moveq   #0,%d1
    move.w  (%a0,%d0.l),%d1
    btst    #15,%d1
    beq.b   pl2_no
    move.b  %d1,%d0
    andi.l  #15,%d0
    move.b  %d0,cl_cur
    jsr     cl_pfollow
    moveq   #1,%d0
    rts
pl2_no:
    moveq   #0,%d0
    rts
| The arrows are always shown (CLYPS 2, the author: nothing hides them) and no load or reload moves them; a track
| change swaps them (cl_psave / cl_pload), a project load clears the records.

| cl_bbeg / cl_bend: a batch of loads (a group, ORIG, ORIG PTN+PART, a temp chord on several tracks):
| the immediate (stopped) loads inside it note their tracks (cl_batm) and cl_bend serves them in one
| cl_postmask -- not one 36 KB mirror pass a track. Not nested. cl_bend keeps d2-d7/a2-a6.
cl_bbeg:
    moveq   #1,%d0
    move.b  %d0,cl_bat
    clr.l   cl_batm
    rts
cl_bend:
    clr.b   cl_bat
    move.l  cl_batm,%d0
    beq.b   be_out
    clr.l   cl_batm
    move.l  %d0,-(%sp)
    jsr     cl_postmask
    addq.l  #4,%sp
be_out:
    rts

| cl_postmask(mask: bit t, MIDI 8..15): what the loads of those tracks owe the UI side, each shared
| piece ONCE (the user, 2026-11-04: an ORIG PTN+PART landing did all of it 16 times -- with DIRECT
| JUMP on it lands inside the 0.5 s flash and the flash crawled), and no more than changed: the SRAM
| mirror (the UI bank only; battery NVRAM on the external bus) gets those tracks' records and the
| pattern trailer (2.2-2.3 KB + 136 B a track, not the 36 KB slab), the whole slab only after a NORMAL
| -> PER TRACK conversion (cl_wslab: it rewrites every record's length / scale); stock's dirty flags +
| refresh (the undo-restore's own 0x40029b9c) once per audio index (it does t and t + 8); the Part's
| share once (cl_postpart).
cl_postmask:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    move.l  24(%sp),%d4                 | d4 = the mask
    move.l  %d4,%d5                     | d5 = the tracks to mark dirty (cl_wdiff: those that differ)
    move.b  PLAY_BANK,%d0
    cmp.b   UI_BANK,%d0
    bne.w   pu_dirty
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    movea.l %a0,%a2                     | a2 = the live slab
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  #PATSTRIDE,%d1
    muls.l  %d1,%d0
    addi.l  #SRAM_PAT,%d0
    move.l  %d0,%d3                     | d3 = its mirror
    tst.b   cl_wslab
    beq.b   pu_recs
    pea     PATSTRIDE
    move.l  %a2,-(%sp)
    move.l  %d3,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    bra.w   pu_dirty
pu_recs:
    moveq   #0,%d2
pu_rl:
    btst    %d2,%d4
    beq.b   pu_rn
    move.l  %d2,-(%sp)
    jsr     cl_toff                     | d0 = the record's offset, d1 = its length
    addq.l  #4,%sp
    tst.b   cl_wdiff
    beq.b   pu_cp
    lea     -8(%sp),%sp                 | a whole-pattern restore: only a record that differs from the
    movem.l %d0-%d1,(%sp)               | mirror is written, and only it is marked dirty
    lea     (%a2,%d0.l),%a0
    movea.l %d3,%a1
    adda.l  %d0,%a1
    move.l  %d1,%d0
    jsr     cl_cmpw
    tst.l   %d0
    movem.l (%sp),%d0-%d1
    lea     8(%sp),%sp
    bne.b   pu_cp
    bclr    %d2,%d5
    bra.b   pu_rn
pu_cp:
    move.l  %d1,-(%sp)
    move.l  %a2,%d1
    add.l   %d0,%d1
    move.l  %d1,-(%sp)
    add.l   %d3,%d0
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
pu_rn:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   pu_rl
    tst.b   cl_wdiff                    | the trailer (length / scale / mode / Part link): in diff mode only
    beq.b   pu_tr                       | when it differs
    movea.l %a2,%a0
    adda.l  #TRAILER,%a0
    movea.l %d3,%a1
    adda.l  #TRAILER,%a1
    move.l  #PATSTRIDE-TRAILER,%d0
    jsr     cl_cmpw
    tst.l   %d0
    beq.b   pu_dirty
pu_tr:
    pea     PATSTRIDE-TRAILER
    move.l  %a2,%d0
    addi.l  #TRAILER,%d0
    move.l  %d0,-(%sp)
    move.l  %d3,%d0
    addi.l  #TRAILER,%d0
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
pu_dirty:
    clr.b   cl_wslab
    moveq   #0,%d2
pu_l:
    move.l  %d5,%d0
    move.l  %d0,%d1
    lsr.l   #8,%d1
    or.l    %d1,%d0
    btst    %d2,%d0
    beq.b   pu_n
    move.l  %d2,-(%sp)
    jsr     SEQ_DIRTY
    addq.l  #4,%sp
pu_n:
    addq.l  #1,%d2
    cmpi.l  #8,%d2
    bne.b   pu_l
    move.l  %d4,-(%sp)
    jsr     cl_postpart
    addq.l  #4,%sp
    clr.b   cl_wdiff
    movem.l (%sp),%d2-%d5/%a2
    lea     20(%sp),%sp
    rts

| cl_pmark (d3 = Part index, a2 = that Part, of the playing bank; cl_pmarkb: d0 = the bank, CL41): stock's Part-edited mark follows
| "differs from its SAVE PART copy" (bank +0x9504a + part * PARTSZ, valid when +0x9b312 + part != 0, the
| test stock's PART RELOAD makes); the Part's SRAM copy when the playing bank is the UI's -- d4 in = the
| tracks whose slice changed (only those slices are copied), 0 = the whole Part; the bank marked changed.
| -> d4 = 1: the playing bank is the UI's. Data only (UI task or the card worker). Keeps d2, d3, a2.
cl_pmark:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
cl_pmarkb:
    move.l  %d5,-(%sp)
    move.l  %d0,-(%sp)                  | 0(sp) = the bank
|   d5 = 1: the Part now equals its SAVE PART copy (the user, 2026-10-30: then it is not edited,
|   as after stock's own PART RELOAD, 0x4004ab46): the "saved" flag set (bank +0x9b312 + part, the
|   test stock's PART RELOAD makes) and the bytes equal (bank +0x9504a + part * PARTSZ)
    moveq   #0,%d5
    move.l  #BANKSTRIDE,%d1
    muls.l  %d1,%d0
    movea.l #BLOB,%a1
    adda.l  %d0,%a1
    movea.l %a1,%a0
    adda.l  #PSAVED,%a0
    tst.b   (%a0,%d3.l)
    beq.b   pm_neq
    move.l  #PARTSZ,%d0
    muls.l  %d3,%d0
    adda.l  #PSAVECPY,%a1
    adda.l  %d0,%a1                     | a1 = the SAVE PART copy
    movea.l %a2,%a0
    move.l  #PARTSZ,%d0
    jsr     cl_cmpw
    tst.l   %d0
    bne.b   pm_neq
    moveq   #1,%d5
pm_neq:
    move.l  %d4,%d1                     | d1 = the slices that changed (0: the whole Part)
    moveq   #0,%d4                      | d4 = 1: the UI bank
    move.l  (%sp),%d0
    cmp.b   UI_BANK,%d0
    bne.b   pm_flags
    moveq   #1,%d4
    move.l  #PARTSZ,%d0
    muls.l  %d3,%d0
    addi.l  #SRAM_PART,%d0              | d0 = its mirror
    tst.l   %d1
    bne.b   pm_slm
    pea     PARTSZ
    move.l  %a2,-(%sp)
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
    bra.b   pm_mk
pm_slm:                                 | only those tracks' slices (cl_slice: 0.2-1 KB each, not 6.3 KB)
    lea     -12(%sp),%sp
    movem.l %d6-%d7/%a3,(%sp)
    move.l  %d1,%d6
    movea.l %d0,%a3
    moveq   #0,%d7
pm_sl:
    btst    %d7,%d6
    beq.b   pm_sn
    move.l  %a2,-(%sp)                  | src: the live Part
    move.l  %a3,-(%sp)                  | dst: its mirror
    move.l  %d7,-(%sp)
    jsr     cl_slice
    lea     12(%sp),%sp
pm_sn:
    addq.l  #1,%d7
    cmpi.l  #16,%d7
    bne.b   pm_sl
    movem.l (%sp),%d6-%d7/%a3
    lea     12(%sp),%sp
pm_mk:
    bset    %d3,PEDIT_S
    tst.l   %d5
    beq.b   pm_flags
    bclr    %d3,PEDIT_S
pm_flags:
    move.l  (%sp),%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d1,%d0
    movea.l #BLOB,%a0
    adda.l  %d0,%a0
    movea.l %a0,%a1
    adda.l  #PEDIT,%a0
    bset    %d3,(%a0)                   | a byte: bset, never or.l (the REPITCH lesson, S119)
    tst.l   %d5
    beq.b   pm_fl2
    bclr    %d3,(%a0)                   | equal to the SAVE PART copy: not edited
pm_fl2:
    adda.l  #BDIRTY,%a1
    moveq   #1,%d0
    move.l  %d0,(%a1)
    move.l  %d0,DIRTY2
    addq.l  #4,%sp
    move.l  (%sp)+,%d5
    rts

| cl_postpart(t): what a FULL landing of t owes the UI side, as stock's TRACK PASTE does it
| (0x4002b554..0x4002b59a): the Part in the SRAM mirror (the UI bank only), the Part-edited and
| bank-changed flags, then -- for a new audio machine -- stock's PICKUP setup, and the page redraw
| of stock's Part reload (0x4005e0a8). Nothing if no FULL landing is owed.
cl_postpart:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    move.l  24(%sp),%d5                 | d5 = the mask
    moveq   #0,%d4                      | d4 = the tracks of it owing their Part's share (cl_postf)
    moveq   #0,%d2                      | d2 = 1: ... and an audio one changed machine (cl_postm)
    moveq   #0,%d3
    lea     cl_postf,%a0
    lea     cl_postm,%a1
pq_l:
    btst    %d3,%d5
    beq.b   pq_n
    tst.b   (%a0,%d3.l)
    beq.b   pq_n
    clr.b   (%a0,%d3.l)
    bset    %d3,%d4                     | d4 = the tracks whose slice changed
    cmpi.l  #8,%d3
    bcc.b   pq_n
    tst.b   (%a1,%d3.l)
    beq.b   pq_n
    moveq   #1,%d2
pq_n:
    addq.l  #1,%d3
    cmpi.l  #16,%d3
    bne.b   pq_l
    tst.l   %d4
    beq.w   pp_out2
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    movea.l #BLOB,%a1
    jsr     cl_partin
    movea.l %a0,%a2                     | a2 = the Part
    move.l  %d0,%d3                     | d3 = its index
    tst.b   cl_wpart
    beq.b   pq_sl
    clr.b   cl_wpart
    moveq   #0,%d4                      | the rest of the Part changed too: the whole Part
    tst.b   cl_wdiff                    | ... unless a whole-pattern restore finds it equal to its mirror:
    beq.b   pq_sl                       | then no byte goes there (a slice mask without slices), the
    move.b  PLAY_BANK,%d0               | edited mark still follows
    cmp.b   UI_BANK,%d0
    bne.b   pq_sl
    movea.l %a2,%a0
    move.l  #PARTSZ,%d0
    muls.l  %d3,%d0
    addi.l  #SRAM_PART,%d0
    movea.l %d0,%a1
    move.l  #PARTSZ,%d0
    jsr     cl_cmpw
    tst.l   %d0
    bne.b   pq_sl
    move.l  #0x10000,%d4
pq_sl:
    jsr     cl_pmark                    | its mirror (d4: those slices) and stock's edited mark; d4 = 1: the UI bank
    tst.l   %d4
    beq.b   pp_out2                     | another bank than the UI's: nothing on screen to redraw
    tst.l   %d2
    beq.b   pp_ref
    lea     cl_postm,%a0                | the mask's audio tracks: their machine change is served
    moveq   #0,%d0
pq_m:
    btst    %d0,%d5
    beq.b   pq_mn
    clr.b   (%a0,%d0.l)
pq_mn:
    addq.l  #1,%d0
    cmpi.l  #8,%d0
    bne.b   pq_m
    jsr     PICKUP_SET                  | a new machine: stock's PICKUP setup (it reads the UI bank), once
pp_ref:
    moveq   #1,%d0
    move.l  %d0,RDRAW
    pea     -1
    jsr     PR_A
    jsr     PR_B
    jsr     PR_C
    jsr     PR_D
    jsr     PR_E
    jsr     PR_F
    jsr     PR_G
    addq.l  #4,%sp
pp_out2:
    movem.l (%sp),%d2-%d5/%a2
    lea     20(%sp),%sp
pp_out:
    rts

    ROMSEC
| ================================================================ the landing (sequencer tick)
| Measured rule (scope §3.4), stated in what each hook sees:
|  * MASTER WRAP (or a stock pattern change): stock's wrap body, entry 0x400a43a0 in phase G
|    (cl_wrap). A stock change landing there drops every cue (O8); a plain wrap lands every cue,
|    copy only -- the wrap body re-homes every track right after (the A1/A2 oracle).
|  * CHAIN AFTER point mid-pattern: phase D, 0x400a1f72 (cl_land, replaces `move.b 0x80006687,%d0`,
|    6 B; stock's ble.w follows on those flags, so the replay comes LAST). Phase G of the previous
|    tick has already advanced the master: TICK_CTR == 0 means this is the first tick of master
|    step s = MASTER_STEP; CHAIN AFTER N > 0 and s % N == 0 arms every cue. An armed track lands on the
|    first tick that is a window start for its old AND new rate, phase-continuous:
|    t0 = (MASTER_STEP - 1) * tps_M + TICK_CTR,  STEP = (t0 / tps + 1) mod len,  TICKS = t0 mod tps
|    (the A4..A8 oracles: t0 66 -> step 23 at 2x, t0 114 -> step 20).
cl_land:
.ifdef DJ_LAND
|   KYOTI (scope §1.10): this site is shared with DIRECT JUMP, whose hook dj_land (`jsr`, the same
|   6 B) runs first. It keeps every register and replays the displaced move itself; ours replays
|   it again at la_out (the same byte: Clyps never writes 0x80006687).
    jsr     DJ_LAND
.endif
    tst.l   RUNNING                     | d0 is dead here: la_out's displaced move writes it
    bne.b   la_run
    clr.l   cl_T                        | stopped: the running-tick count starts again at PLAY
    clr.l   cl_Tres                     | CL33: STOP's COND_RESET(-1) noted its last count; PLAY never resets
    clr.w   cl_cdm
    clr.w   cl_fxm                      | ... and stock's start sets every track's reload itself
    bra.w   la_out
la_run:
    move.l  cl_T,%d0
    addq.l  #1,%d0
    move.l  %d0,cl_T                    | CL25: running ticks (cl_creset notes the trig conditions' resets)
    moveq   #0,%d0                      | C2-Q: the playing pattern changed to the one Clyps' own pattern reload
    move.b  PLAY_BANK,%d0               | cued (cl_prwt, C2-V) and Clyps published sounds itself since the
    lsl.l   #8,%d0                      | project load (cl_fdirty): those tracks get the new pattern's Part at
    move.b  ACT_PAT,%d0                 | their first trig (cl_spdo -> cl_parmall)
    cmp.w   cl_spat,%d0
    beq.b   la_nd
    move.w  %d0,cl_spat
    cmp.w   cl_prwt,%d0                 | C2-V: a stock pick, a DIRECT JUMP jump, a chain: stock's own switch is
    bne.b   la_nprw                     | right for them (a FULL load wrote the Part; the republish, a TRK_APPLY at
    tst.w   cl_fdirty                   | the sequencer's tick, ran ~900 samples ahead of the audio's switch, under
    beq.b   la_nprw                     | the outgoing sample -- the author's switch bug, 2026-11-28)
    moveq   #1,%d0
    move.b  %d0,cl_parm
    move.b  %d0,cl_spn
la_nprw:
    moveq   #-1,%d0
    move.w  %d0,cl_prwt                 | any pattern change ends the wait
la_nd:
    tst.b   cl_nq
    bne.b   la_any
    tst.b   cl_spn
    bne.b   la_any
    tst.w   cl_fxm
    bne.b   la_any
    tst.w   cl_cdm
    beq.w   la_out                      | nothing cued, published or owed
la_any:
|   mid-function in stock's tick handler: every register may be live -- save them all
    lea     -60(%sp),%sp
    movem.l %d0-%d7/%a0-%a6,(%sp)
    tst.w   cl_fxm
    beq.b   la_nofx
    jsr     cl_fixup                    | the tick after a landing: the reload a never-switched track holds
la_nofx:
    tst.b   cl_nq
    bne.b   la_cues
    tst.w   cl_cdm
    beq.w   la_done                     | only a publish is pending
la_cues:
.ifdef DJ_STATE
|   DIRECT JUMP lands on this tick (dj_land just committed: state LANDING): stock re-lands the
|   whole sequencer right after us, so every pending cue is dropped (scope §1.10, O8's rule)
    move.b  DJ_STATE,%d0
    cmpi.b  #2,%d0                      | DJ's ST_LANDING
    bne.b   la_nodj
    jsr     cl_dropall
    clr.w   cl_cdm                      | (its hand-off starts every track's conditions again)
    bra.w   la_done
la_nodj:
.endif
|   tps_M and t0 (SIGNED since CL25: in the master cycle's last step, before the wrap's first tick,
|   MASTER_STEP reads 0 and t0 is -tps_M + tick -- the user's CL24 hunt, 2026-11-11)
    moveq   #0,%d0
    move.b  SCALE_IX,%d0
    jsr     cl_tps
    move.l  %d0,%d5                     | d5 = tps_M
    moveq   #0,%d3
    move.w  MASTER_STEP,%d3             | d3 = s
    moveq   #0,%d1
    move.b  TICK_CTR,%d1
    move.l  %d3,%d0
    subq.l  #1,%d0
    muls.l  %d5,%d0
    add.l   %d1,%d0
    move.l  %d0,%d7                     | d7 = t0
    tst.l   %d1
    bne.w   la_tracks                   | not the first tick of a master step
    tst.l   %d3
    beq.w   la_tracks
|   the playing pattern's CHAIN AFTER
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    adda.l  #TRAILER,%a0
    move.b  6(%a0),%d0                  | +0x8e56: CHAIN AFTER index (signed), < 0 = project default
    extb.l  %d0
    bpl.b   la_q
    moveq   #0,%d0
    move.b  PROJ_QUANT,%d0
la_q:
    cmpi.l  #16,%d0
    bhi.w   la_tracks
    lea     QUANT_TBL,%a1
    move.l  (%a1,%d0.l*4),%d1           | N
.ifdef CL_DJMODE
|   DIRECT JUMP on (scope §1.5a / §1.10): a cue made while it was off lands at the end of this master
|   step (CL25: one made while it is on is armed at the request, cl_cueload)
    tst.l   DJ_MODE
    beq.b   la_qn
    moveq   #1,%d1
la_qn:
    tst.l   %d1                         | the flags of N again for the ble below
.endif
    ble.w   la_tracks                   | CHAIN AFTER at its default: only the master wrap lands (cl_wrap)
    move.l  %d3,%d0
    remu.l  %d1,%d2:%d0                 | d2 = s mod N
    tst.l   %d2
    bne.w   la_tracks
|   a stock change cued for this same point lands it at the wrap body: leave that to cl_wrap
    move.b  PEND_PAT,%d0
    cmp.b   ACT_PAT,%d0
    bne.w   la_tracks
    move.b  PEND_BANK,%d0
    cmp.b   PLAY_BANK,%d0
    bne.w   la_tracks
|   arm every cue: it lands at the end of this master step, the point (t' = s * tps_M)
    lea     cl_cue,%a0
    lea     cl_arm,%a1
    moveq   #0,%d0
la_arml:
    move.w  (%a0)+,%d1
    cmpi.w  #-1,%d1
    beq.b   la_armn
    moveq   #1,%d1
    move.b  %d1,(%a1,%d0.l)
la_armn:
    addq.l  #1,%d0
    cmpi.l  #16,%d0
    bne.b   la_arml

| CL25: every armed track lands as stock's landing (and DIRECT JUMP's) lands a track: the step that sounds at
| the next boundary of its old AND its new rate (DIRECT JUMP on: and the master's) is built from the NEW record
| and fired for that boundary (cl_ffland). Until CL24 the copy came at the boundary with stock's one-step
| look-ahead: the step there had been built from the OLD sequence, so the new one was heard a step after a
| DIRECT JUMP jump (the user's report). CL26 (the user's CL25 report, 2026-11-12): one tick BEFORE the
| boundary -- at the boundary itself the old event's fire time and the sample clock are a frame apart on the
| unit, so the purge sometimes left it (that step played old, with the new slice already published).
la_tracks:
.ifdef CL_GATE
    moveq   #0,%d0                      | 2026-12-04: the waiting loads with their sound asked again first
    jsr     cl_wguard
.endif
    addq.l  #2,%d7                      | d7 = t' of the NEXT tick (signed): the boundary a landing now aims at
    tst.w   cl_cdm
    beq.b   la_ncd
    jsr     cl_cdo                      | the wrap's landings: their trig conditions now
la_ncd:
    tst.w   cl_tog                      | a together landing first (d5 = tps_M, d7 = t')
    beq.b   la_ntog
    jsr     cl_togland
la_ntog:
    moveq   #0,%d6                      | d6 = track
la_tl:
    lea     cl_arm,%a0
    tst.b   (%a0,%d6.l)
    beq.w   la_tn
    move.w  cl_tog,%d0                  | a member of the together landing: not on its own
    btst    %d6,%d0
    bne.w   la_tn
|   the cue must still aim at the playing pattern
    move.l  %d6,%d0
    add.l   %d0,%d0
    lea     cl_cueh,%a0
    move.w  (%a0,%d0.l),%d1
    moveq   #0,%d2
    move.b  PLAY_BANK,%d2
    lsl.l   #8,%d2
    move.b  ACT_PAT,%d2
    cmp.w   %d2,%d1
    beq.b   la_aimed
    jsr     cl_dropone                  | d6 = track
    bra.w   la_tn
la_aimed:
    move.l  %d6,%d0
    jsr     cl_ffok                     | t' >= 0, no landing of stock's own pending for the track
    tst.l   %d0
    beq.w   la_tn
|   old rate
    lea     TSCALE_ARR,%a0
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0
    jsr     cl_tps                      | d0 -> ticks per step
    movea.l %d0,%a2                     | a2 = tps_old
    move.l  %d7,%d1
    remu.l  %d0,%d2:%d1
    tst.l   %d2
    bne.w   la_tn                       | not the end of an old step: wait
|   new rate: the source record's (after the copy's NORMAL/PER TRACK rule -- peek it first)
    move.l  %d6,%d0
    add.l   %d0,%d0
    lea     cl_cue,%a0
    moveq   #0,%d1
    move.w  (%a0,%d0.l),%d1
    move.l  %d1,%d0
    andi.l  #0xff,%d0
    move.l  %d0,-(%sp)                  | spat
    lsr.l   #8,%d1
    move.l  %d1,-(%sp)                  | sbank
    move.l  %d6,-(%sp)
    jsr     cl_newrate                  | d0 = new tps, d1 = new len, d2 = new scale index
    lea     12(%sp),%sp
    tst.l   %d0
    bne.b   la_rate
    jsr     cl_dropone                  | nothing to land any more
    bra.w   la_tn
la_rate:
    move.l  %d0,%a3                     | a3 = tps_new
    move.l  %d1,%a4                     | a4 = len_new
    move.l  %d2,%a5                     | a5 = scale_new
    move.l  %d7,%d1
    remu.l  %d0,%d2:%d1
    tst.l   %d2
    bne.w   la_tn                       | not the end of a new step: wait
    lea     cl_inst,%a0
    moveq   #0,%d4
    move.b  (%a0,%d6.l),%d4             | d4 = the kind (cl_cueload)
    cmpi.l  #2,%d4
    bne.b   la_kind
    move.l  %d7,%d1                     | DIRECT JUMP on: the next MASTER step, as its jumps land
    remu.l  %d5,%d2:%d1
    tst.l   %d2
    bne.w   la_tn
la_kind:
    jsr     cl_landone                  | d6 = track: copy + clear the cue
    jsr     cl_ffland                   | its counters, fired at once (d6, d7, a2-a5, d5)
    jsr     cl_cond                     | its trig conditions (d6, d4 = the kind, d7, a3, a4, d5)
la_tn:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.w   la_tl
la_done:
    jsr     cl_spdo                     | the slices due now reach the engine
    movem.l (%sp),%d0-%d7/%a0-%a6
    lea     60(%sp),%sp
la_out:
    move.b  0x80006687,%d0              | displaced; stock's ble.w follows on these flags
    jmp     LAND_RESUME

| Phase G, the wrap body's entry 0x400a43a0 (replaces `move.l (a2),d0 ; moveq #1,d2 ;
| or.l d2,d0`, 6 B). Reached at a master wrap and when a stock pattern change lands.
cl_wrap:
    tst.b   cl_nq
    beq.w   wr_out
    lea     -60(%sp),%sp
    movem.l %d0-%d7/%a0-%a6,(%sp)
    move.b  PEND_PAT,%d0
    cmp.b   ACT_PAT,%d0
    bne.w   wr_drop
    move.b  PEND_BANK,%d0
    cmp.b   PLAY_BANK,%d0
    bne.w   wr_drop
.ifdef CL_GATE
    moveq   #1,%d0                      | 2026-12-04: the waiting loads with their sound asked again first
    jsr     cl_wguard
.endif
    tst.w   cl_tog                      | a together landing at the wrap: its trailer first
    beq.b   wr_nt
    jsr     cl_togpre
wr_nt:
    moveq   #0,%d6                      | a plain wrap: every cue lands, copy only
wr_l:
    move.l  %d6,%d0
    add.l   %d0,%d0
    lea     cl_cue,%a0
    move.w  (%a0,%d0.l),%d1
    cmpi.w  #-1,%d1
    beq.b   wr_n
    lea     cl_cueh,%a0
    move.w  (%a0,%d0.l),%d1
    moveq   #0,%d2
    move.b  PLAY_BANK,%d2
    lsl.l   #8,%d2
    move.b  ACT_PAT,%d2
    cmp.w   %d2,%d1
    beq.b   wr_land
    jsr     cl_dropone                  | aimed at a pattern no longer playing
    bra.b   wr_n
wr_land:
    lea     cl_inst,%a0
    moveq   #0,%d4
    move.b  (%a0,%d6.l),%d4             | d4 = the kind (cl_cueload)
    jsr     cl_landone
    jsr     cl_wrcond                   | its trig conditions: the cycle starts with it (stock re-homes it)
wr_n:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.b   wr_l
    tst.b   cl_togr                     | the pattern's rate changed: the master's scale cache (stock
    beq.b   wr_tc                       | re-homes every track after the wrap body)
    jsr     cl_live
    jsr     cl_mrate
    move.b  %d2,SCALE_IX
wr_tc:
    clr.b   cl_lnkon
    clr.w   cl_tog
    clr.b   cl_togr
    bra.b   wr_done
wr_drop:
    jsr     cl_dropall                  | the pattern is changing: the cues' destination goes
wr_done:
    movem.l (%sp),%d0-%d7/%a0-%a6
    lea     60(%sp),%sp
wr_out:
    move.l  (%a2),%d0                   | displaced
    moveq   #1,%d2
    or.l    %d2,%d0
    jmp     WRAP_RESUME

| ---------------------------------------------------------------- the together landing (2026-11-09)
| The user's rule: restoring what the pattern you are on IS lands in place on the next step, in phase. A
| pattern (its card copy, ORIG PTN+PRT) lands all its changed tracks on the first tick that starts a step of
| each at its old AND new rate; a landing that changes the pattern's own rate (cl_togr: a pattern's trailer
| +0x8e50..55, or a NORMAL pattern's length / scale from a track reload) waits for a tick that starts a step
| of EVERY track and the master, old and new, and re-phases them all to where the new pattern would be had
| it played since this master cycle began (RELOAD's rt3_all / rl_rephase, oracle-proven there).
| cl_togland (d5 = tps_M, d7 = t0; the sequencer tick, every register saved by cl_land). Keeps d5 / d7.
cl_togland:
    lea     -40(%sp),%sp
    movem.l %d2-%d6/%a2-%a6,(%sp)
    tst.l   %d7
    bmi.w   tl_wait                     | t' < 0: the cycle's last master step (stock's deferred landings)
    moveq   #0,%d6
tl_chk:
    move.w  cl_tog,%d0
    btst    %d6,%d0
    bne.b   tl_mem
    tst.b   cl_togr
    beq.b   tl_cn                       | another track, no rate change: not concerned
    bsr.w   tl_ready
    tst.l   %d0
    beq.w   tl_wait
    bsr.w   cl_togsrc                   | its rate under the new trailer (its own record, the new mode)
    move.l  %d6,%d0
    bsr.w   cl_trate
    bra.b   tl_new
tl_mem:
    bsr.w   tl_ready
    tst.l   %d0
    beq.w   tl_wait
    move.l  %d6,%d0                     | a member: its cue's source
    add.l   %d0,%d0
    lea     cl_cue,%a0
    moveq   #0,%d1
    move.w  (%a0,%d0.l),%d1
    move.l  %d1,%d0
    andi.l  #0xff,%d0
    move.l  %d0,-(%sp)
    lsr.l   #8,%d1
    move.l  %d1,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_newrate
    lea     12(%sp),%sp
tl_new:
    tst.l   %d0
    beq.b   tl_cn                       | no source any more: it lands nothing
    move.l  %d7,%d1
    remu.l  %d0,%d2:%d1
    tst.l   %d2
    bne.w   tl_wait
tl_cn:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.b   tl_chk
    tst.b   cl_togr                     | a rate change: the master too, old and new
    beq.b   tl_go
    move.l  %d7,%d1
    remu.l  %d5,%d2:%d1
    tst.l   %d2
    bne.w   tl_wait
    bsr.w   cl_togsrc
    jsr     cl_mrate
    move.l  %d7,%d1
    remu.l  %d0,%d2:%d1
    tst.l   %d2
    bne.w   tl_wait
tl_go:
    move.w  cl_tog,%d3                  | d3 = the members
    move.b  cl_togr,%d0
    move.b  %d0,cl_tgr2                 | cl_tgr2 = rate change
    jsr     cl_togpre                   | a whole pattern: its trailer first (the Part link, the rates)
    moveq   #0,%d6
tl_l:
    btst    %d6,%d3
    beq.b   tl_ln
    jsr     cl_landone                  | d6 = t: copy (+ slice), the cue goes
tl_ln:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.b   tl_l
    clr.b   cl_lnkon
    clr.w   cl_tog
    clr.b   cl_togr
    tst.b   cl_tgr2
    beq.b   tl_m0
    jsr     cl_live                     | a rate change: the reloads below count from the new master's rate
    jsr     cl_mrate
    move.l  %d0,%d5
tl_m0:
    moveq   #0,%d6                      | counters at the new rates, fired at once: the members, and on a rate
tl_c:                                   | change every track whose rate or place moves (and the master)
    btst    %d6,%d3
    bne.b   tl_cc
    tst.b   cl_tgr2
    beq.b   tl_cnx
tl_cc:
    bsr.w   tl_ff
    btst    %d6,%d3
    beq.b   tl_cnx
    moveq   #1,%d4                      | a member: in place
    jsr     cl_cond
tl_cnx:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.b   tl_c
    tst.b   cl_tgr2
    beq.b   tl_wait
    jsr     cl_mreph
tl_wait:
    movem.l (%sp),%d2-%d6/%a2-%a6
    lea     40(%sp),%sp
    rts
tl_ready:                               | d6 = t -> d0 = 1 when t may land now: no stock landing pending for
    lea     CNTDN_ARR,%a0               | it, and t' ends a step of its old rate
    tst.b   (%a0,%d6.l)
    bpl.b   tr_no
    lea     TSCALE_ARR,%a0
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0
    jsr     cl_tps
    move.l  %d7,%d1
    remu.l  %d0,%d2:%d1
    tst.l   %d2
    bne.b   tr_no
    moveq   #1,%d0
    rts
tr_no:
    moveq   #0,%d0
    rts
tl_ff:                                  | d6 = t (d3 = members, d5 = tps_M, d7 = the boundary): its counters at its rate in the
                                        | playing pattern after the landing, through cl_ffland -- unless t is
    lea     TSCALE_ARR,%a0              | no member and keeps its rate and its place (its built step is right)
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0
    jsr     cl_tps
    movea.l %d0,%a2                     | a2 = tps_old
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_srcrec                   | d0 = len, d1 = scale (resolved: NORMAL the pattern's)
    lea     12(%sp),%sp
    tst.l   %d0
    bne.b   tf_len
    moveq   #16,%d0                     | never divide by a zero length
tf_len:
    movea.l %d0,%a4                     | a4 = len
    movea.l %d1,%a5                     | a5 = scale
    move.l  %d1,%d0
    jsr     cl_tps
    movea.l %d0,%a3                     | a3 = tps_new
    btst    %d6,%d3
    bne.b   tf_go
    cmpa.l  %a2,%a3
    bne.b   tf_go
    move.l  %d7,%d0                     | the same rate: the step it would sound next?
    move.l  %a3,%d1
    divu.l  %d1,%d0
    move.l  %a4,%d1
    remu.l  %d1,%d2:%d0
    lea     STEP_ARR,%a0
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0
    cmp.l   %d0,%d2
    beq.b   tf_out                      | yes: nothing to do
tf_go:
    jsr     cl_ffland
tf_out:
    rts

| cl_togsrc -> a0 = the together landing's source slab (the card's staged copy, or the playing pattern as
| loaded). Uses d0-d1/a0-a1.
cl_togsrc:
    move.b  cl_togs,%d0
    cmpi.b  #SRC_ORIG,%d0
    beq.b   ts_orig
    movea.l #RQ_SLAB,%a0
    rts
ts_orig:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    jmp     cl_snapslab

| cl_live -> a0 = the playing pattern's slab. Uses d0-d1/a0.
cl_live:
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    rts

| cl_togpre: a whole pattern lands -- its trailer (+0x8e50..5b: the master's and the pattern's length /
| scale / mode, CHAIN AFTER, the Part link) from the source first, so the tracks' landings that follow
| copy their slices into the Part it links to; the UI's current Part follows the link. Uses d0-d1/a0-a1.
cl_togpre:
    tst.b   cl_togp
    beq.b   tp2_out
    clr.b   cl_togp
    bsr.w   cl_togsrc
    movea.l %a0,%a1
    adda.l  #TRAILER,%a1
    move.l  %a1,-(%sp)
    bsr.w   cl_live
    adda.l  #TRAILER,%a0
    movea.l (%sp)+,%a1
    move.b  7(%a0),%d0                  | the link that sounds until now ...
    andi.l  #3,%d0
    move.b  %d0,cl_oldlnk
    move.b  7(%a1),%d1                  | ... and whether this landing changes it (the machine test, cl_fullone)
    andi.l  #3,%d1
    cmp.l   %d0,%d1
    sne     %d0
    move.b  %d0,cl_lnkon
    moveq   #12,%d0
tp2_l:
    move.b  (%a1)+,(%a0)+
    subq.l  #1,%d0
    bne.b   tp2_l
    move.b  -5(%a0),%d0                 | +0x8e57: the Part link
    andi.l  #3,%d0
    move.b  %d0,0x80000003              | the playing pattern's Part (mirror, as stock's pattern change)
tp2_out:
    rts
| cl_trlui (CL43): the playing pattern's trailer -> its SRAM mirror (the UI bank only), the bank changed, a
| redraw -- the UI side of cl_togpre when no track lands to carry it (cl_postmask). Uses d0-d1/a0-a1.
cl_trlui:
    move.b  PLAY_BANK,%d0
    cmp.b   UI_BANK,%d0
    bne.b   tu_d
    bsr.w   cl_live
    adda.l  #TRAILER,%a0
    move.l  %a0,%a1
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  #PATSTRIDE,%d1
    muls.l  %d1,%d0
    addi.l  #SRAM_PAT+TRAILER,%d0
    pea     PATSTRIDE-TRAILER
    move.l  %a1,-(%sp)
    move.l  %d0,-(%sp)
    jsr     MEMCPY
    lea     12(%sp),%sp
tu_d:
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  #BANKSTRIDE,%d1
    muls.l  %d1,%d0
    movea.l #BLOB+BDIRTY,%a0
    adda.l  %d0,%a0
    moveq   #1,%d0
    move.l  %d0,(%a0)
    move.l  %d0,DIRTY2
    move.l  %d0,RDRAW
    rts

| cl_mrate (a0 = a slab) -> d0 = the master's ticks per step, d1 = the master length (0 = INF), d2 = its
| scale: NORMAL the pattern's length / scale, PER TRACK the master's (+0x8e50 u16, 0xffff = INF / +0x8e52).
| Uses a0-a1 (RELOAD's rl_mrate).
cl_mrate:
    movea.l %a0,%a1
    adda.l  #TRAILER,%a1
    tst.b   T_SMODE(%a1)
    bne.b   mr3_pt
    moveq   #0,%d1
    move.b  T_LEN(%a1),%d1
    moveq   #0,%d2
    move.b  T_SCALE(%a1),%d2
    bra.b   mr3_t
mr3_pt:
    moveq   #0,%d1
    move.w  (%a1),%d1
    cmpi.l  #0xffff,%d1
    bne.b   mr3_l
    moveq   #0,%d1
mr3_l:
    moveq   #0,%d2
    move.b  2(%a1),%d2
mr3_t:
    move.l  %d2,%d0
    jmp     cl_tps

| cl_trate (a0 = a slab, d0 = t) -> d0 = t's ticks per step there (its record's bytes in PER TRACK, the
| pattern's in NORMAL). Uses d0-d2/a0-a1.
cl_trate:
    movea.l %a0,%a1
    adda.l  #TRAILER,%a1
    tst.b   T_SMODE(%a1)
    bne.b   tr2_pt
    moveq   #0,%d0
    move.b  T_SCALE(%a1),%d0
    jmp     cl_tps
tr2_pt:
    move.l  %d0,%d2
    move.l  %a0,-(%sp)
    move.l  %d2,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    movea.l (%sp)+,%a0
    adda.l  %d0,%a0
    moveq   #0x51,%d1
    cmpi.l  #8,%d2
    bcs.b   tr2_a
    moveq   #0x29,%d1
tr2_a:
    moveq   #0,%d0
    move.b  (%a0,%d1.l),%d0
    jmp     cl_tps

    DRAMSEC                 | CL25: landing-time only (the standalone cave is full)
| cl_mreph (d7 = the boundary's t', 0 mod the new tps_M; the tick before it): the pattern's own rate changed --
| the master goes where the new pattern would be had it played since this master cycle began: step = (t' /
| tps_M) mod its length, its tick tps_M - 2 (phase G advances it here and wraps it on the boundary tick), the
| master scale cache. Uses d0-d2/a0-a1.
cl_mreph:
    jsr     cl_live
    jsr     cl_mrate                    | d0 = tps_M, d1 = length (0 = INF), d2 = scale
    move.b  %d2,SCALE_IX
    move.l  %d0,-(%sp)
    move.l  %d7,%d2
    divu.l  %d0,%d2                     | master steps since the cycle began
    tst.l   %d1
    beq.b   mp_inf
    remu.l  %d1,%d0:%d2
    move.l  %d0,%d2
mp_inf:
    move.w  %d2,MASTER_STEP
    move.l  (%sp)+,%d0
    subq.l  #2,%d0
    move.b  %d0,TICK_CTR
    rts

    ROMSEC
    DRAMSEC                 | (only while a publish is pending; the standalone cave is full)
| C2-Q (the author's Multi FULL report, 2026-11-27): after Clyps publishes a track's sound itself (TRK_APPLY /
| cl_mapply: FULL loads, ORIG FULL, temp and card FULL reloads, an undo), stock's pattern change no longer refreshes
| that track's engine parameters -- measured (lock DM, 2026-11-28): at the landing of A03 after a Multi's FULL loads,
| T1-T4's engine blocks (0x80000100 + 0x40 t, its twin at +0x200, 0x800005xx, 0x800008xx, 0x80000axx) still held the
| FULL sounds while the Part was A03's; a non-FULL control and a run with no loads hold A03's. Those tracks get the
| new pattern's Part published by Clyps too, the way a FULL load's sound lands: at the track's first trig (cl_spd
| 0xffff, cl_ftrig / cl_spwait), its machine restarted only when it differs from the one Clyps last published --
| never stock's whole-Part apply (C2-L / C2-M: the author's timing regression).
| cl_fdmark (d6 = t): the mark. Uses d1.
cl_fdmark:
    move.w  cl_fdirty,%d1
    bset    %d6,%d1
    move.w  %d1,cl_fdirty
    rts



| cl_parmall (cl_spdo, a pattern change Clyps' own pattern reload cued, cl_prwt): every marked track gets the new
| pattern's Part. C2-AA (the author's switch glitch, 2026-11-29; the unit's C2-Z3 counters: this publish, a TRK_APPLY
| at the track's first trig on the sequencer's tick, ~900 samples ahead of the audio, put the new Part on the ringing
| sample): an audio track's voice forgets its bank / Part instead -- 0x8000182a / 0x80001832 + t (voice start
| 0x4000bf3a: the full re-read from the Part, 0x4000c0b4) and 0x8000183a / 0x80001842 + t (0x4000c9fe: its setup,
| 0x4000ca30) -- so stock's own voice code reloads it at its next trig, as at any switch to another Part, on stock's
| timing (a reload can rewrite the very Part that plays: stock would never re-read it). A MIDI track: published at its
| first trig as before (cl_mapply). Keeps d2-d7.
cl_parmall:
    lea     -8(%sp),%sp
    movem.l %d2-%d3,(%sp)
    jsr     cl_live
    move.l  #TRAILER+7,%d0
    moveq   #0,%d3
    move.b  (%a0,%d0.l),%d3
    andi.l  #3,%d3                      | d3 = the playing pattern's Part
    moveq   #0,%d2
pa_l:
    move.w  cl_fdirty,%d0
    btst    %d2,%d0
    beq.b   pa_n
    cmpi.l  #8,%d2
    bcc.b   pa_m
    moveq   #-1,%d0                     | audio: the voice's bank / Part forgotten (stock re-reads at its trig)
    lea     0x8000182a,%a0
    move.b  %d0,(%a0,%d2.l)
    lea     0x80001832,%a0
    move.b  %d0,(%a0,%d2.l)
    lea     0x8000183a,%a0
    move.b  %d0,(%a0,%d2.l)
    lea     0x80001842,%a0
    move.b  %d0,(%a0,%d2.l)
    bra.b   pa_n
pa_m:
    move.l  %d2,%d1
    add.l   %d1,%d1
    lea     cl_spd,%a0
    tst.w   (%a0,%d1.l)
    bne.b   pa_n                        | a publish of its own on the way already
    moveq   #-1,%d0
    move.w  %d0,(%a0,%d1.l)             | armed: its first trig (cl_spdo)
    lea     cl_spp,%a0
    move.b  %d3,(%a0,%d2.l)
    lea     cl_spb,%a0
    move.b  PLAY_BANK,%d0
    move.b  %d0,(%a0,%d2.l)
    moveq   #1,%d0
    move.b  %d0,cl_spn
pa_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   pa_l
    movem.l (%sp),%d2-%d3
    addq.l  #8,%sp
    rts

| cl_spdo (the sequencer tick, phase D's end; every register saved): a landed slice reaches the engine when the
| new sequence first TRIGGERS its sample (the user, 2026-11-12: the incoming settings must never be heard on
| what is being left -- the old sample rings on until the new sequence's first trig). A word count per track,
| one per tick; at 0 TRK_APPLY / cl_mapply and a new machine's restart. Set at a tick landing by cl_ffland; a
| wrap landing's (0xffff, armed at the wrap body) here: its new cycle's step 0 sounds a step later, then its
| first trig (cl_ftrig).
cl_spdo:
    tst.b   cl_spn
    beq.w   sd_out
    tst.b   cl_parm                     | C2-Q: a pattern change: the marked tracks' publishes armed first
    beq.b   sd_np
    clr.b   cl_parm
    jsr     cl_parmall
sd_np:
    moveq   #0,%d6
    moveq   #0,%d3                      | d3 = one is still pending
sd_l:
    move.l  %d6,%d1
    add.l   %d1,%d1                     | d1 = word index
    lea     cl_spd,%a0
    moveq   #0,%d0
    move.w  (%a0,%d1.l),%d0
    beq.b   sd_n
    cmpi.l  #0xfffe,%d0
    beq.b   sd_wt
    cmpi.l  #0xffff,%d0
    bne.b   sd_dec
    moveq   #0,%d0
    jsr     cl_ftrig                    | a sample trig anywhere in the new sequence?
    tst.l   %d0
    bmi.b   sd_wnt
    jsr     cl_spwait                   | yes: wait for the first one that sounds
    moveq   #1,%d3
    bra.b   sd_n
sd_wnt:
    lea     TSCALE_ARR,%a1              | none: when its new cycle's step 0 sounds, a step of its rate later
    moveq   #0,%d0
    move.b  (%a1,%d6.l),%d0
    jsr     cl_tps
    move.l  %d6,%d1
    add.l   %d1,%d1
    lea     cl_spd,%a0
    move.w  %d0,(%a0,%d1.l)
    moveq   #1,%d3
    bra.b   sd_n
sd_wt:
    jsr     cl_sptrig                   | a sounding trig of the new sequence fires within half a tick?
    tst.l   %d0
    bne.b   sd_gt
    moveq   #1,%d3
    bra.b   sd_n
sd_gt:
    moveq   #1,%d0                      | C2-AE: published for that trig -- an audio track's voice re-reads at it
    move.b  %d0,cl_sptg
    bsr.b   cl_sppub
    clr.b   cl_sptg
    bra.b   sd_n
sd_dec:
    subq.l  #1,%d0
    move.w  %d0,(%a0,%d1.l)
    beq.b   sd_go
    moveq   #1,%d3
    bra.b   sd_n
sd_go:
    bsr.b   cl_sppub
sd_n:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.w   sd_l
    move.b  %d3,cl_spn
sd_out:
    rts

| cl_sppub (d6 = t): its pending slice to the engine now (and a new machine's restart) -- unless that Part no
| longer sounds (a pattern change or DIRECT JUMP landed within the step: its Part is the engine's now; the
| RELOAD session's parity point, 2026-11-09). Keeps d2-d7.
cl_sppub:
    lea     cl_spd,%a0
    move.l  %d6,%d0
    add.l   %d0,%d0
    clr.w   (%a0,%d0.l)
    lea     cl_spb,%a0
    move.b  (%a0,%d6.l),%d0
    cmp.b   PLAY_BANK,%d0
    bne.b   sp_drop
    jsr     cl_live
    move.l  #TRAILER+7,%d0
    move.b  (%a0,%d0.l),%d0             | the playing pattern's Part link
    andi.l  #3,%d0
    lea     cl_spp,%a0
    move.b  (%a0,%d6.l),%d1
    andi.l  #3,%d1
    cmp.l   %d1,%d0
    beq.b   sp_go
sp_drop:
    cmpi.l  #8,%d6
    bcc.b   sp_dx
    move.b  cl_spr,%d0
    bclr    %d6,%d0
    move.b  %d0,cl_spr
sp_dx:
    rts
sp_go:
    cmpi.l  #8,%d6
    bcc.b   sp_m
    move.b  cl_spr,%d0
    btst    %d6,%d0
    beq.b   sp_nr
    bclr    %d6,%d0
    move.b  %d0,cl_spr
    moveq   #1,%d0
    lsl.l   %d6,%d0
    move.b  ENG_RESTART,%d1
    or.l    %d1,%d0
    move.b  %d0,ENG_RESTART
    bra.b   sp_a                        | a new machine: its restart and the apply, as before
sp_nr:
|   C2-AE (the author, 2026-11-30: the C2-AA switch glitch on undo / redo): published for the new sequence's first
|   sounding trig (cl_sptg), an audio track does not get TRK_APPLY on this tick -- the sequencer runs ~900 samples ahead
|   of the audio (the unit's C2-Z3 counters), so the new Part was heard on the outgoing tail. Its voice forgets its bank
|   / Part instead (as cl_parmall, C2-AA): stock's voice start re-reads the Part (written at the landing) at that trig,
|   on the audio's timing. Every legato FULL landing comes here: a FULL slot load, ORIG FULL, a temp reload, a card FULL
|   reload, an undo / redo, a together landing. Without a sounding trig (a count, cl_spd) or stopped: TRK_APPLY.
    tst.b   cl_sptg
    beq.b   sp_a
    moveq   #-1,%d0
    lea     0x8000182a,%a0
    move.b  %d0,(%a0,%d6.l)
    lea     0x80001832,%a0
    move.b  %d0,(%a0,%d6.l)
    lea     0x8000183a,%a0
    move.b  %d0,(%a0,%d6.l)
    lea     0x80001842,%a0
    move.b  %d0,(%a0,%d6.l)
    jmp     cl_fdmark
sp_a:
    move.l  %d6,-(%sp)
    lea     cl_spp,%a0
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0
    move.l  %d0,-(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     TRK_APPLY
    lea     12(%sp),%sp
    jmp     cl_fdmark                   | C2-Q: a sound Clyps published itself
sp_m:
    move.l  %d6,%d0
    subq.l  #8,%d0
    move.l  %d0,-(%sp)
    lea     cl_spp,%a0
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0
    move.l  %d0,-(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_mapply
    lea     12(%sp),%sp
    jmp     cl_fdmark                   | C2-Q: a sound Clyps published itself

    ROMSEC
    DRAMSEC                 | (the UI task; the standalone cave is full)
| cl_spflush (UI task, the transport stopped): every pending slice to the engine at once.
cl_spflush:
    move.l  %d6,-(%sp)
    moveq   #0,%d6
sf_l:
    lea     cl_spd,%a0
    move.l  %d6,%d0
    add.l   %d0,%d0
    tst.w   (%a0,%d0.l)
    beq.b   sf_n
    jsr     cl_sppub
sf_n:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.b   sf_l
    clr.b   cl_spn
    move.l  (%sp)+,%d6
    rts
    ROMSEC

| d0 = scale index -> d0 = ticks per step (out-of-range scale reads as 1x, as DIRECT JUMP does)
cl_tps:
    cmpi.l  #6,%d0
    bls.b   tp_ok
    moveq   #2,%d0
tp_ok:
    lea     LEN_TBL,%a0
    move.l  (%a0,%d0.l*4),%d0
    rts

| cl_newrate(t, sbank, spat) -> d0 = tps, d1 = len, d2 = scale index the track will have after
| cl_apply (the source's resolved length / scale, cl_srcrec); d0 = 0: there is no source (no saved
| sequence / original any more).
cl_newrate:
    move.l  12(%sp),-(%sp)              | spat
    move.l  12(%sp),-(%sp)              | sbank
    move.l  12(%sp),-(%sp)              | t
    jsr     cl_srcrec
    lea     12(%sp),%sp
    move.l  %a0,%d2
    beq.b   nr_none
    move.l  %d1,%d2                     | scale
    move.l  %d0,%d1                     | len
    move.l  %d1,-(%sp)
    move.l  %d2,%d0
    jsr     cl_tps
    move.l  (%sp)+,%d1
    tst.l   %d1
    bne.b   nr_out
    moveq   #16,%d1                     | never divide by a zero length
nr_out:
    rts
nr_none:
    moveq   #0,%d0
    rts

| cl_landone (d6 = track): copy the cue onto the playing pattern, clear it, owe the UI follow-up
cl_landone:
    lea     cl_cuef,%a0
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0
    move.l  %d0,-(%sp)                  | full
    move.l  %d6,%d0
    add.l   %d0,%d0
    lea     cl_cue,%a0
    moveq   #0,%d1
    move.w  (%a0,%d0.l),%d1
    move.l  %d1,%d0
    andi.l  #0xff,%d0
    move.l  %d0,-(%sp)
    lsr.l   #8,%d1
    move.l  %d1,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_apply
    lea     16(%sp),%sp
    move.l  %d6,%d0
    add.l   %d0,%d0
    lea     cl_cue,%a0
    move.b  (%a0,%d0.l),%d0
    cmpi.b  #SRC_CARD,%d0
    bne.b   lo1_nc
    moveq   #1,%d0
    move.b  %d0,cl_ctoast               | the card's toast at the landing (the user, 2026-11-08)
lo1_nc:
    jsr     cl_dropone
    move.w  cl_post,%d0
    moveq   #1,%d1
    lsl.l   %d6,%d1
    or.l    %d1,%d0
    move.w  %d0,cl_post                 | the UI side writes the SRAM mirror + dirty flags
    rts

| ---------------------------------------------------------------- CL25: one track lands as stock lands it
| Stock's landing (phase D 0x400a1f72..0x400a222e, the one DIRECT JUMP drives) lands on the tick that ENDS a
| step and fires the next step at once: reload 0x800065d3[t] = tps - 1 and the first-fire bit 0x80006624 make
| (Clyps since CL26: a tick earlier with reload tps - 2, ahead 2 -- the same fire time, see la_tracks)
| phase E's builder (0x400a2d44 / MIDI 0x400a399e) take ahead = tps - reload = 1, then ticks = reload; phase F
| wraps it to 0 and the step after is built on the next tick as usual. The pending event of the old sequence
| for that boundary goes (DIRECT JUMP's primacy purge, one track), and the next tick the reload goes back to
| what a never-switched track holds (DIRECT JUMP's dl_fixup rule).

    DRAMSEC                 | CL25: landing-time only (the standalone cave is full)
| cl_ffok (d0 = t, d7 = the boundary's t') -> d0 = 1 when t may land on this tick: t' >= 0 (not inside the
| cycle's last master step: stock's own deferred landings run there) and no stock landing pending for t
| (CNTDN 0x800065c3[t] < 0). Uses d0-d1/a0.
cl_ffok:
    tst.l   %d7
    bmi.b   fo_no
    lea     CNTDN_ARR,%a0
    tst.b   (%a0,%d0.l)
    bpl.b   fo_no
    moveq   #1,%d0
    rts
fo_no:
    moveq   #0,%d0
    rts

| cl_ffland (d6 = t, d7 = the boundary's t' >= 0, 0 mod tps_new; a2 = tps_old, a3 = tps_new, a4 = len_new,
| a5 = scale_new, d5 = tps_M), the tick before that boundary: STEP = (t' / tps_new) mod len, STEP-1, TICKS 0
| (phase E builds it now), the scale cache, reload tps - 2 with the first-fire bit (ahead = 2: it fires on the
| boundary, where the old one would have), no held advance; t's pending events at or after now purged (the old
| boundary event is a tick away: no race with the sample clock); its fix-up for the next tick; a landed slice
| is published on the boundary tick (cl_spdo). Keeps every register but d0-d2/a0-a1.
cl_ffland:
    move.l  %d7,%d0
    move.l  %a3,%d1
    divu.l  %d1,%d0                     | t' / tps
    move.l  %a4,%d1
    remu.l  %d1,%d2:%d0                 | d2 = STEP
    lea     STEP_ARR,%a0
    move.b  %d2,(%a0,%d6.l)
    add.l   %d1,%d2
    subq.l  #1,%d2
    remu.l  %d1,%d0:%d2                 | d0 = (STEP + len - 1) mod len
    lea     STEPM1_ARR,%a0
    move.b  %d0,(%a0,%d6.l)
    lea     TICKS_ARR,%a0
    clr.b   (%a0,%d6.l)
    move.l  %a5,%d0
    lea     TSCALE_ARR,%a0
    move.b  %d0,(%a0,%d6.l)
|   the reload a never-switched track holds at its rate: max(0, tps - tps_M) once the master has wrapped since
|   START, 0 before (DIRECT JUMP's dl_fixup). Unchanged rate: the one it had; a slower track holding 0 is in
|   its first cycle: 0 again.
    lea     RELOAD_ARR,%a0
    moveq   #0,%d0
    move.b  (%a0,%d6.l),%d0             | d0 = its reload until now
    cmpa.l  %a2,%a3
    beq.b   ff_fx                       | the same rate: keep it
    tst.l   %d0
    bne.b   ff_post
    cmpa.l  %d5,%a2
    bls.b   ff_post                     | (a2 > tps_M with reload 0: before the first wrap)
    moveq   #0,%d0
    bra.b   ff_fx
ff_post:
    move.l  %a3,%d0
    sub.l   %d5,%d0
    bpl.b   ff_fx
    moveq   #0,%d0
ff_fx:
    lea     cl_fxv,%a1
    move.b  %d0,(%a1,%d6.l)
    move.l  %a3,%d0
    subq.l  #2,%d0
    move.b  %d0,(%a0,%d6.l)             | reload = tps - 2: this tick's build fires on the next tick
    moveq   #1,%d1
    lsl.l   %d6,%d1
    move.w  cl_fxm,%d0
    or.l    %d1,%d0
    move.w  %d0,cl_fxm
    move.w  FFIRE,%d0
    or.l    %d1,%d0
    move.w  %d0,FFIRE
    not.l   %d1
    move.w  HOLD_MASK,%d0
    and.l   %d1,%d0
    move.w  %d0,HOLD_MASK
    jsr     cl_tpurge
    lea     cl_spd,%a0
    move.l  %d6,%d1
    add.l   %d1,%d1
    moveq   #0,%d0
    move.w  (%a0,%d1.l),%d0
    cmpi.l  #0xffff,%d0
    bne.b   ff_out
    lea     STEP_ARR,%a1                | armed by the copy: it waits for the new sequence's first trig that
    moveq   #0,%d0                      | SOUNDS (cl_spdo); a sequence without any sample trig: the boundary
    move.b  (%a1,%d6.l),%d0             | tick (2)
    jsr     cl_ftrig
    tst.l   %d0
    bmi.b   ff_bnd
    jsr     cl_spwait
    bra.b   ff_out
ff_bnd:
    moveq   #2,%d0
    lea     cl_spd,%a0
    move.l  %d6,%d1
    add.l   %d1,%d1
    move.w  %d0,(%a0,%d1.l)
ff_out:
    rts

| ---------------------------------------------------------------- CL29: the Parts as they were before Clyps
| (the user, 2026-11-12: OT DEMO A01 T3, FULL slot 7 (Part 2), then FULL slot 2 (Part 1) -> T3 kept Part 2's
| sample: A01 and A02 SHARE Part 1, and the first load had written Part 2's T3 into it, so slot 2's "Part 1"
| was already that). Before a FULL load first overwrites track t's slice of (bank, Part), the slice as it was
| goes to SHADOW (a Part-shaped buffer per bank and Part) and its bit to cl_shok; a FULL load from any slot
| whose Part has t's bit reads t's slice from there; the bit goes once the live slice equals it again, and on a
| load of the bank.
| cl_shsrc(t, bank, Part, the live Part) -> d0 = the Part to read t's slice from. Keeps d1-d7/a1-a6.
cl_shsrc:
    lea     -12(%sp),%sp
    movem.l %d1-%d2/%a1,(%sp)
    move.l  16(%sp),%d2                 | t
    move.l  20(%sp),%d0                 | bank
    move.l  24(%sp),%d1                 | Part
    bsr.b   sh_idx
    move.l  %d0,%d1
    lsr.l   #3,%d1
    lea     cl_shok,%a1
    move.b  (%a1,%d1.l),%d1
    andi.l  #7,%d0
    btst    %d0,%d1
    bne.b   ss2_sh
    move.l  28(%sp),%d0                 | not kept: the live Part
    bra.b   ss2_out
ss2_sh:
    move.l  %a0,%d0
ss2_out:
    movem.l (%sp),%d1-%d2/%a1
    lea     12(%sp),%sp
    rts
sh_idx:                                 | d0 = bank, d1 = Part, d2 = t -> d0 = bit index, a0 = shadow Part
    lsl.l   #2,%d0
    add.l   %d1,%d0
    move.l  %d0,%d1
    move.l  %d2,-(%sp)
    move.l  #PARTSZ,%d2
    muls.l  %d2,%d1
    move.l  (%sp)+,%d2
    movea.l #SHADOW,%a0
    adda.l  %d1,%a0
    lsl.l   #4,%d0
    add.l   %d2,%d0
    rts

| cl_shkeep (d6 = t, a2 = the playing Part, d4 = its index; cl_fullone): not kept yet -> t's slice of it into
| its shadow, the bit set. Keeps every register.
cl_shkeep:
    lea     -20(%sp),%sp
    movem.l %d0-%d2/%a0-%a1,(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  %d4,%d1
    move.l  %d6,%d2
    bsr.b   sh_idx
    move.l  %d0,%d1
    lsr.l   #3,%d1
    lea     cl_shok,%a1
    adda.l  %d1,%a1
    andi.l  #7,%d0
    move.b  (%a1),%d1
    bset    %d0,%d1
    bne.b   sk2_out                     | kept already: it holds the slice from before the first load
    move.b  %d1,(%a1)
    move.l  %a2,-(%sp)
    move.l  %a0,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_slice                    | shadow <- live
    lea     12(%sp),%sp
sk2_out:
    movem.l (%sp),%d0-%d2/%a0-%a1
    lea     20(%sp),%sp
    rts

| cl_shdrop (d6 = t, a2 = the playing Part, d4 = its index; after the copy): its slice equals the kept one again
| -> the bit goes. Keeps every register.
cl_shdrop:
    lea     -24(%sp),%sp
    movem.l %d0-%d2/%a0-%a2,(%sp)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  %d4,%d1
    move.l  %d6,%d2
    bsr.b   sh_idx
    move.l  %d0,%d2                     | d2 = the bit index
    move.l  %a0,-(%sp)
    move.l  %a2,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_slcmp
    lea     12(%sp),%sp
    tst.l   %d0
    bne.b   sd2_out
    move.l  %d2,%d1
    lsr.l   #3,%d1
    lea     cl_shok,%a1
    adda.l  %d1,%a1
    andi.l  #7,%d2
    move.b  (%a1),%d1
    bclr    %d2,%d1
    move.b  %d1,(%a1)
sd2_out:
    movem.l (%sp),%d0-%d2/%a0-%a2
    lea     24(%sp),%sp
    rts

| cl_spwait (d6 = t): t's landed slice waits for the new sequence's first trig that SOUNDS (the user, 2026-11-12:
| its micro-timing and trig conditions honoured -- a trig whose condition fails is never built): state 0xfffe,
| and the clock at the landing (nothing pending of t is older: the landing purged it). Keeps d1-d7/a1-a6.
cl_spwait:
    move.l  %d1,-(%sp)
    move.l  %d6,%d1
    add.l   %d1,%d1
    lea     cl_spd,%a0
    move.w  #0xfffe,%d0
    move.w  %d0,(%a0,%d1.l)
    move.l  SCLK,%d0
    cmpi.l  #8,%d6
    bcs.b   sw_a
    move.l  MCLK,%d0
sw_a:
    add.l   %d1,%d1
    lea     cl_sptm,%a0
    move.l  %d0,(%a0,%d1.l)
    move.l  (%sp)+,%d1
    rts

| cl_sptrig (d6 = t, waiting) -> d0 = 1 when one of t's pending events is a sounding trig (record bit 2: the
| builder's 29 / 61 -- a sample / note trig; 25 is a trigless trig, 1 an empty step) of the new sequence (fire
| time at or after the landing's clock) that fires before half a tick from now: the slice is published at the
| tick nearest its sound. Audio: the primary table vs the sample clock (a tick 0x285ff0); MIDI: its table vs
| the MIDI clock (a tick 16800). Keeps d1-d7/a2-a6.
cl_sptrig:
    lea     -28(%sp),%sp
    movem.l %d1-%d5/%a2-%a3,(%sp)
    move.l  %d6,%d0
    lsl.l   #2,%d0
    lea     cl_sptm,%a0
    move.l  (%a0,%d0.l),%d4             | d4 = the landing's clock
    move.l  %d6,%d3                     | d3 = t's index in its table
    cmpi.l  #8,%d6
    bcc.b   st_m
    move.l  SCLK,%d2                    | d2 = now
    move.l  #0x142ff8,%d5               | d5 = half a tick
    movea.l #0x46c7fe44,%a2             | a2 = slot masks, a0 = fire times, a1 = records
    movea.l #0x80001904,%a0
    movea.l #0x46c7e998,%a1
    bra.b   st_go
st_m:
    subq.l  #8,%d3
    move.l  MCLK,%d2
    move.l  #8400,%d5
    movea.l #0x46c77be2,%a2
    movea.l #0x46c76a26,%a0
    movea.l #0x46c769c0,%a1
st_go:
    moveq   #0,%d1                      | d1 = slot
st_l:
    moveq   #0,%d0
    move.b  (%a2,%d3.l),%d0
    btst    %d1,%d0
    beq.b   st_n                        | nothing pending in it
    move.l  %d1,%d0
    lsl.l   #3,%d0
    add.l   %d3,%d0
    movea.l %d0,%a3                     | a3 = idx = track + slot * 8
    move.l  (%a1,%d0.l*4),%d0
    btst    #2,%d0
    beq.b   st_n                        | not a sounding trig
    move.l  %a3,%d0
    move.l  (%a0,%d0.l*4),%d0           | its fire time
    move.l  %d0,%a3
    sub.l   %d4,%d0
    bmi.b   st_n                        | older than the landing: not the new sequence's
    move.l  %a3,%d0
    sub.l   %d2,%d0                     | fire time - now
    cmp.l   %d5,%d0
    blt.b   st_yes                      | within half a tick (or past: a negative micro)
st_n:
    addq.l  #1,%d1
    cmpi.l  #3,%d1
    bne.b   st_l
    moveq   #0,%d0
    bra.b   st_out
st_yes:
    moveq   #1,%d0
st_out:
    movem.l (%sp),%d1-%d5/%a2-%a3
    lea     28(%sp),%sp
    rts

| cl_ftrig (d6 = t, d0 = a step k): d0 = the steps from k (0 = k itself) to t's first sample trig in the playing
| pattern, its length wrapping; -1 without any (nothing will ever trigger). The note / sample trig layer is the record's
| first 8 bytes, a big-endian 64-bit mask, bit s = step s (the builder 0x4009d1e8: steps 0..31 in +4, 32..63 in
| +0). Keeps d1-d7/a2-a6.
cl_ftrig:
    lea     -20(%sp),%sp
    movem.l %d1-%d4/%a2,(%sp)
    move.l  %d0,%d4                     | d4 = k
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_srcrec                   | d0 = len, a0 = t's record
    lea     12(%sp),%sp
    movea.l %a0,%a2
    move.l  %d0,%d3                     | d3 = len
    beq.b   ft_none
    moveq   #0,%d2                      | d2 = d
ft_l:
    move.l  %d4,%d0
    add.l   %d2,%d0
    remu.l  %d3,%d1:%d0                 | d1 = (k + d) mod len
    cmpi.l  #32,%d1
    bcc.b   ft_hi
    move.l  4(%a2),%d0
    bra.b   ft_t
ft_hi:
    subi.l  #32,%d1
    move.l  (%a2),%d0
ft_t:
    btst    %d1,%d0
    bne.b   ft_got
    addq.l  #1,%d2
    cmp.l   %d3,%d2
    bcs.b   ft_l
ft_none:
    moveq   #-1,%d2
ft_got:
    move.l  %d2,%d0
    movem.l (%sp),%d1-%d4/%a2
    lea     20(%sp),%sp
    rts

| cl_tpurge (d6 = t): t's still-pending events (fire time >= now) cancelled the way stock cancels them (record
| long and slot bit cleared, the time left: 0x400a43b6..0x400a4464; DIRECT JUMP's pg_table for one track).
| Audio: both tables against the sample clock; MIDI: its table against the MIDI clock. Keeps d2-d7/a2-a6.
cl_tpurge:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    cmpi.l  #8,%d6
    bcc.b   pu_midi
    move.l  SCLK,%d5
    move.l  %d6,%d3
    movea.l #0x80001904,%a0
    movea.l #0x46c7e998,%a1
    movea.l #0x46c7fe44,%a2
    bsr.b   pu_tab
    movea.l #0x80001984,%a0
    movea.l #0x46c7faa4,%a1
    movea.l #0x46c7fe8c,%a2
    bsr.b   pu_tab
    bra.b   pu_out
pu_midi:
    move.l  MCLK,%d5
    move.l  %d6,%d3
    subq.l  #8,%d3
    movea.l #0x46c76a26,%a0
    movea.l #0x46c769c0,%a1
    movea.l #0x46c77be2,%a2
    bsr.b   pu_tab
pu_out:
    movem.l (%sp),%d2-%d5/%a2
    lea     20(%sp),%sp
    rts
pu_tab:                                 | d3 = the table's track index, d5 = now; uses d0-d2/d4
    moveq   #0,%d4                      | slot
pu_sl:
    moveq   #0,%d0
    move.b  (%a2,%d3.l),%d0
    btst    %d4,%d0
    beq.b   pg1_n
    move.l  %d4,%d1
    lsl.l   #3,%d1
    add.l   %d3,%d1                     | idx = track + slot * 8
    move.l  (%a0,%d1.l*4),%d2
    sub.l   %d5,%d2
    bmi.b   pg1_n                        | already due: stock's boundary rule leaves it
    clr.l   (%a1,%d1.l*4)
    bclr    %d4,%d0
    move.b  %d0,(%a2,%d3.l)
pg1_n:
    addq.l  #1,%d4
    cmpi.l  #3,%d4
    bne.b   pu_sl
    rts

| cl_wrcond (d6 = t, d4 = the kind): a landing at the wrap body. Stock's re-home that follows counts t's pass
| start, so its trig conditions are set on the next tick, in phase D (cl_cdo). Uses d0-d1/a0.
cl_wrcond:
    lea     cl_cdk,%a0
    move.b  %d4,(%a0,%d6.l)
    moveq   #1,%d0
    lsl.l   %d6,%d0
    move.w  cl_cdm,%d1
    or.l    %d0,%d1
    move.w  %d1,cl_cdm
    rts

| cl_cdo (phase D, d7 = the next tick's t', d5 = tps_M): the deferred trig conditions of the wrap's landings.
| Uses d0-d4/d6/a0-a4.
cl_cdo:
    move.w  cl_cdm,%d3
    clr.w   cl_cdm
    moveq   #0,%d6
cdo_l:
    btst    %d6,%d3
    beq.b   cdo_n
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    move.l  %d6,-(%sp)
    jsr     cl_srcrec                   | d0 = len, d1 = scale (its rate in the playing pattern)
    lea     12(%sp),%sp
    tst.l   %d0
    bne.b   cdo_len
    moveq   #16,%d0
cdo_len:
    movea.l %d0,%a4
    move.l  %d1,%d0
    jsr     cl_tps
    movea.l %d0,%a3
    lea     cl_cdk,%a0
    moveq   #0,%d4
    move.b  (%a0,%d6.l),%d4
    jsr     cl_cond
cdo_n:
    addq.l  #1,%d6
    cmpi.l  #16,%d6
    bne.b   cdo_l
    rts

| cl_cond (d6 = t, d4 = the kind, d7 = the next tick's t' (signed), a3 = t's tps, a4 = its length): t's trig
| conditions after its landing (the user, 2026-11-11). Cued (0): they start again, as a stock pattern change
| starts them (COND_RESET(t)). Instant (1 in place, 2 DIRECT JUMP on): its A:B pass counter becomes the passes
| it would have begun since the pattern's conditions last started again (cl_Tres) had it played there all
| along. A track's pass starts (measured, M1-M3 2026-11-11, every track every tick): its own wraps (stock's
| 0x400a536c when STEP goes len -> 0: t' = j * len * tps - tps) and the master's restart (the wrap body at
| t' = C - tps_M), once when they coincide. F(x) below counts them before tick x; the counter is
| F(now) - F(cl_Tres). Keeps d2-d7/a2-a6.
cl_cond:
    tst.l   %d4
    bne.b   cd_inst
    move.l  %d6,-(%sp)
    jsr     COND_RESET
    addq.l  #4,%sp
    rts
cd_inst:
    lea     -44(%sp),%sp
    movem.l %d2-%d7/%a2-%a6,(%sp)
    move.l  %a4,%d0
    move.l  %a3,%d1
    muls.l  %d1,%d0
    movea.l %d0,%a5                     | a5 = c = len * tps (one pass)
    jsr     cl_live
    jsr     cl_mrate                    | d0 = tps_M, d1 = the master length (0 = INF)
    move.l  %d0,%d5                     | d5 = tps_M
    muls.l  %d1,%d0
    movea.l %d0,%a6                     | a6 = C (0 = INF)
    move.l  cl_T,%d0
    addq.l  #1,%d0
    sub.l   %d7,%d0
    movea.l %d0,%a2                     | a2 = B: this master cycle's first tick (d7 is the next tick's t')
    move.l  cl_T,%d0
    bsr.b   cd_F
    move.l  %d0,%d3                     | F(now)
    move.l  cl_Tres,%d0
    bsr.b   cd_F
    sub.l   %d0,%d3
    bpl.b   cd_set
    moveq   #0,%d3
cd_set:
    lea     COND_CNT,%a0
    move.l  %d3,(%a0,%d6.l*4)
    lea     COND_PRE,%a0                | CL34 (the user, 2026-11-13): PRE = 1, as COND_RESET sets it -- the incoming
    adda.l  %d6,%a0                     | sequence's own last result is unknown (a % trig), and nothing is carried
    moveq   #1,%d0                      | from the outgoing one; FILL (a performer's press) is kept
    move.b  %d0,(%a0)
    movem.l (%sp),%d2-%d7/%a2-%a6
    lea     44(%sp),%sp
    rts
cd_F:                                   | d0 = tick x -> d0 = F(x) (a2 = B, a3 = tps, a5 = c, a6 = C, d5 = tps_M);
    sub.l   %a2,%d0                     | uses d1-d2/d4/d7/a0-a1. d0 = x - B
    move.l  %a6,%d1
    beq.w   cd_inf
    move.l  %d0,%d2
    divs.l  %d1,%d2                     | q, toward 0
    move.l  %d2,%d4
    muls.l  %d1,%d4
    move.l  %d0,%d7
    sub.l   %d4,%d7                     | u = x - B - q * C
    bpl.b   cd_q
    subq.l  #1,%d2                      | floor
    add.l   %d1,%d7
cd_q:
    movea.l %d2,%a0                     | a0 = q
    movea.l %d7,%a1                     | a1 = u, in [0, C)
    move.l  %a6,%d0
    sub.l   %d5,%d0
    add.l   %a3,%d0                     | C - tps_M + tps
    move.l  %a5,%d1
    move.l  %d0,%d4
    divu.l  %d1,%d4                     | d4 = J: own wraps up to the wrap body
    remu.l  %d1,%d2:%d0                 | d2 != 0: the master's restart is a pass start of its own
    move.l  %d4,%d7
    tst.l   %d2
    beq.b   cd_k
    addq.l  #1,%d7                      | d7 = K: pass starts per master cycle
cd_k:
    move.l  %a0,%d0
    muls.l  %d7,%d0
    movea.l %d0,%a0                     | a0 = q * K
    move.l  %a1,%d0
    add.l   %a3,%d0
    subq.l  #1,%d0
    divu.l  %d1,%d0                     | own wraps before u
    cmp.l   %d4,%d0
    bls.b   cd_j
    move.l  %d4,%d0
cd_j:
    tst.l   %d2
    beq.b   cd_f
    move.l  %a6,%d1
    sub.l   %d5,%d1                     | the wrap body's t'
    cmpa.l  %d1,%a1
    bls.b   cd_f
    addq.l  #1,%d0                      | ... before u
cd_f:
    add.l   %a0,%d0
    rts
cd_inf:                                 | INF: no master restarts
    add.l   %a3,%d0
    subq.l  #1,%d0
    move.l  %a5,%d1
    move.l  %d0,%d2
    divs.l  %d1,%d2
    move.l  %d2,%d4
    muls.l  %d1,%d4
    cmp.l   %d4,%d0
    bge.b   cd_i
    subq.l  #1,%d2                      | floor
cd_i:
    move.l  %d2,%d0
    rts

    ROMSEC
| cl_creset: detour at COND_RESET 0x400a539c (replaces `lea -12(sp),sp ; movem.l d2/a2-a3,(sp)`, 8 B). A reset
| of every track (an argument above 15: -1) is the moment the pattern's A:B passes start again -- PLAY, stock's
| pattern switch, a DIRECT JUMP jump: its running tick. d0-d1 are the caller's scratch. Then stock's body.
cl_creset:
    move.l  4(%sp),%d0
    moveq   #15,%d1
    cmp.l   %d0,%d1
    bcc.b   cr_go                       | one track (stock's own test: 15 >= t unsigned)
    move.l  cl_T,%d0
    move.l  (%sp),%d1
    cmpi.l  #0x400a4856,%d1             | stock's switch (phase G, after its tick's passes): from the next tick
    bne.b   cr_t
    addq.l  #1,%d0
cr_t:
    move.l  %d0,cl_Tres
cr_go:
    lea     -12(%sp),%sp
    movem.l %d2/%a2-%a3,(%sp)
    jmp     0x400a53a4

| cl_fixup (the tick after landings): their reloads back to the never-switched value. Uses d0-d2/a0-a1.
cl_fixup:
    move.w  cl_fxm,%d1
    clr.w   cl_fxm
    lea     cl_fxv,%a0
    lea     RELOAD_ARR,%a1
    moveq   #0,%d0
fx_l:
    btst    %d0,%d1
    beq.b   fx_n
    move.b  (%a0,%d0.l),%d2
    move.b  %d2,(%a1,%d0.l)
fx_n:
    addq.l  #1,%d0
    cmpi.l  #16,%d0
    bne.b   fx_l
    rts

| cl_dropone (d6 = track): forget its cue (and its place in a together landing)
cl_dropone:
    move.w  cl_tog,%d0
    bclr    %d6,%d0
    move.w  %d0,cl_tog
    bne.b   do_tg
    clr.b   cl_togr
do_tg:
    move.l  %d6,%d0
    add.l   %d0,%d0
    lea     cl_cue,%a0
    moveq   #-1,%d1
    move.w  %d1,(%a0,%d0.l)
    lea     cl_arm,%a0
    clr.b   (%a0,%d6.l)
    bra.w   cl_count

cl_dropall:
    clr.b   cl_lnkp
    clr.b   cl_lnkon
    clr.w   cl_tog                      | no together landing either
    clr.b   cl_togr
    clr.b   cl_togp
    lea     cl_cue,%a0
    moveq   #-1,%d1
    moveq   #16,%d0
da_l:
    move.w  %d1,(%a0)+
    subq.l  #1,%d0
    bne.b   da_l
    lea     cl_arm,%a0
    moveq   #16,%d0
da_l2:
    clr.b   (%a0)+
    subq.l  #1,%d0
    bne.b   da_l2
| cl_nq = number of cues pending (the tick's one-byte fast path)
cl_count:                               | uses d0, d1, a0, a1 only
    lea     cl_cue,%a0
    lea     cl_cue+32,%a1
    moveq   #0,%d0
cn_l:
    move.w  (%a0)+,%d1
    cmpi.w  #-1,%d1
    beq.b   cn_n
    addq.l  #1,%d0
cn_n:
    cmpa.l  %a1,%a0
    bne.b   cn_l
    move.b  %d0,cl_nq
    rts

    DRAMSEC
| ================================================================ the UI tail
| The UI task's message loop, common tail 0x40062d1c (replaces `tst.l 0x46c7c72c`, 6 B; stock's
| beq.w follows on those flags). Runs after every UI message. Does what a landing owes the UI.
cl_uitail:
.ifdef BP_UITAIL
    jsr     BP_UITAIL                   | KYOTI V1.8BC: BLACKPYRAMIDS_303's net first (the site is ours: SUPERSEDE)
.endif
.ifdef CL_GATE
    jsr     cl_mcwait                   | 2026-12-04: a waiting load with its sound the Part can no longer take
.endif
    clr.b   cl_dpend                    | CL39c: the UI tick may post again
    jsr     cl_hrel                     | CL47 (the user, 2026-11-24): a chord let go ends its toast and header
    jsr     cl_pkt                      | CL39b: what the UI tick asked for, drawn here in the sys task: a peek's
    tst.b   cl_drq                      | deferred return, the blink / flash phases (cl_dreq)
    beq.b   ut_ndq
    clr.b   cl_drq
    jsr     cl_draw                     | (Clyps closed meanwhile: cl_draw draws nothing)
ut_ndq:
    tst.b   cl_lrq                      | CLYPS 2: the blink clock changed phase -- the grid follows
    beq.b   ut_nlq
    clr.b   cl_lrq
    tst.b   cl_open
    beq.b   ut_nlq
    clr.l   -(%sp)
    jsr     LED_PAINT
    addq.l  #4,%sp
ut_nlq:
    tst.b   cl_rfq                      | CLYPS 2: a card landing -- the view refreshed (its slot classes)
    beq.b   ut_nrf
    clr.b   cl_rfq
    tst.b   cl_open
    beq.b   ut_nrf
    jsr     cl_refresh
ut_nrf:
    jsr     cl_ucommit                  | CLYPS 2: a load that changed something: its undo
    tst.b   cl_undop                    | CLYPS 2: an undo's landing is out -- the provenance as it was
    beq.b   ut_nup
    tst.w   cl_tog
    bne.b   ut_nup
    clr.b   cl_undop
    movea.l cl_upset,%a0
    jsr     cl_uprov
    moveq   #1,%d0
    move.b  %d0,cl_drq
ut_nup:
    tst.b   cl_ptngo                    | a pattern reload from the card finished: go to that pattern
    beq.b   ut_ng
    jsr     cl_ptnswitch
ut_ng:
    tst.b   cl_ctoast                   | a card reload landed: its toast (the user, 2026-11-08)
    beq.b   ut_nct
    clr.b   cl_ctoast
    jsr     cl_rqtoast
ut_nct:
    tst.b   cl_lnkp                     | a landing changed the playing pattern's Part link: once it has
    beq.b   ut_nlk                      | landed and every slice is out, stock's whole-Part apply -- it
    tst.w   cl_tog                      | also moves the engine's own current bank / Part (0x80001828/29,
    bne.b   ut_nlk                      | read throughout the engine); per-track applies do not (the
    tst.b   cl_spn                      | RELOAD session's finding, checked at 0x400090aa, 2026-11-09)
    bne.b   ut_nlk
    clr.b   cl_lnkp
    jsr     cl_live
    move.l  #TRAILER+7,%d0
    moveq   #0,%d1
    move.b  (%a0,%d0.l),%d1
    andi.l  #3,%d1
    move.l  %d1,-(%sp)                  | the playing pattern's Part (its link, landed)
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     RL_PARTAPP                  | 0x40009094(bank, part)
    addq.l  #8,%sp
ut_nlk:
    jsr     cl_rqidle                   | a card generation with nothing left pending is over
    tst.l   RUNNING
    bne.b   ut_run
    tst.b   cl_spn                      | stopped with a slice still on its way: now
    beq.b   ut_nsp
    jsr     cl_spflush
ut_nsp:
ut_run:
    moveq   #0,%d0                      | the pattern you are on changed (any way, Clyps open or not)
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.w   cl_lasth,%d0
    beq.b   ut_run2
    move.w  %d0,cl_lasth
    cmp.w   cl_uexp,%d0                 | C2-AB: the switch of a Clyps pattern load, or of its undo / redo, landed
    bne.b   ut_urst
    jsr     cl_uland
    bra.b   ut_run2
ut_urst:
    clr.b   cl_uok                      | CLYPS 2 (the author): any other pattern change resets the undo and redo --
    clr.b   cl_unew                     | a new load makes the next undo point (C2-AB: option b, the author)
    clr.b   cl_uredo
    clr.b   cl_uswp
    jsr     cl_uwqoff
ut_run2:
    tst.b   cl_open
    bne.b   ut_op
    clr.b   cl_pclose
    bra.w   ut_post
ut_op:
|   a project load closes Clyps (the user, 2026-11-07; cl_projload asks). A pattern picked the stock way inside
|   Clyps -- [PTN] + trig, SELECT PATTERN, a [BANK] + trig bank then a trig -- no longer closes it (the user,
|   2026-11-07; scope §1.0 step 2 superseded): the highlight follows the pattern change, the view stays (ut_pm, CL42)
    tst.b   cl_pclose
    beq.b   ut_box
    clr.b   cl_pclose
    jsr     cl_close
    bra.w   ut_post
ut_box:
    jsr     cl_hstate                   | [BANK] / [PTN] held flags change after their handlers: the
    cmp.b   cl_hdrst,%d0                | header (BANK box, ORIG PTN/PART) and page LED follow here
    beq.b   ut_pat
    moveq   #0,%d1
    move.b  cl_hdrst,%d1
    or.l    %d0,%d1
    move.l  %d1,-(%sp)
    jsr     cl_draw
    move.l  (%sp)+,%d1
    btst    #3,%d1                      | CLYPS 2: [FUNC]+[PTN] began or ended -- the grid too (no layer change
    beq.b   ut_pat                      | repaints it when [FUNC] came first)
    clr.l   -(%sp)
    jsr     LED_PAINT
    addq.l  #4,%sp
ut_pat:
    move.l  %d2,-(%sp)                  | a group, [CUE] up: the active track must be a member (cl_gtail)
    tst.b   cl_cuh
    bne.b   ut_gh
    jsr     cl_gtail
    bra.b   ut_gd
ut_gh:
    jsr     cl_gmark                    | [CUE] held: no move, the member you are on remembered
ut_gd:
    move.l  (%sp)+,%d2
ut_pm:
    jsr     cl_trk                      | the active track changed under Clyps -- the [MIDI] key
    cmp.b   cl_lastt,%d0                | (audio <-> MIDI side) is not ours: the view and grid follow
    bne.b   ut_refr
    moveq   #0,%d0                      | the pattern you are on changed: the highlight follows
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.w   cl_lastp,%d0
    beq.b   ut_post
    move.w  %d0,cl_lastp                | (CL42, the user: the view stays -- it moves only when you page or open
                                        | Clyps, never to a landing)
ut_refr:
    jsr     cl_refresh
ut_post:
    move.w  cl_post,%d0
    beq.b   ut_out
    clr.w   cl_post
    move.l  %d0,-(%sp)                  | every track that landed, each shared piece once
    jsr     cl_postmask
    addq.l  #4,%sp
    tst.b   cl_open
    beq.b   ut_out
    jsr     cl_refresh                  | a landing: the slot labels and the grid follow
ut_out:
    tst.l   RDRAW                       | displaced; stock's beq.w follows on these flags
    jmp     UIT_RESUME

    ROMSEC
| NORMAL -> PER TRACK, preserving every other track (scope §4.6). a2 = slab; d3 = this record's
| len-byte offset (its own len/scale are already written and are kept).
cl_convert:
    lea     -24(%sp),%sp
    movem.l %d2-%d5/%a2-%a3,(%sp)
    moveq   #1,%d0
    move.b  %d0,cl_wslab                | every record's length / scale: the mirror owes the whole slab
    jsr     cl_cvmark                   | CL25: what it overwrites is kept (cl_cvsave, before the copy)
    movea.l %a2,%a3
    adda.l  #TRAILER,%a3                | a3 -> trailer
    move.b  (%a2,%d3.l),%d4             | this track's own len / scale, kept
    move.b  1(%a2,%d3.l),%d5
    moveq   #0,%d0
    move.b  T_LEN(%a3),%d0
    move.w  %d0,T_MLEN(%a3)             | master length = the pattern length (u16)
    move.b  T_SCALE(%a3),%d1
    move.b  %d1,T_MSCALE(%a3)           | master scale = the pattern scale
    moveq   #0,%d2                      | every audio track
cv_a:
    move.l  %d2,%d1
    move.l  #TRAC_A,%d0
    muls.l  %d0,%d1
    move.b  T_LEN(%a3),%d0
    move.b  %d0,0x50(%a2,%d1.l)
    move.b  T_SCALE(%a3),%d0
    move.b  %d0,0x51(%a2,%d1.l)
    addq.l  #1,%d2
    moveq   #8,%d0
    cmp.l   %d2,%d0
    bne.b   cv_a
    moveq   #0,%d2                      | every MIDI track
cv_m:
    move.l  %d2,%d1
    move.l  #TRAC_M,%d0
    muls.l  %d0,%d1
    addi.l  #MIDI_BASE,%d1
    move.b  T_LEN(%a3),%d0
    move.b  %d0,0x28(%a2,%d1.l)
    move.b  T_SCALE(%a3),%d0
    move.b  %d0,0x29(%a2,%d1.l)
    addq.l  #1,%d2
    moveq   #8,%d0
    cmp.l   %d2,%d0
    bne.b   cv_m
    move.b  %d4,(%a2,%d3.l)             | this track's own length and scale back
    move.b  %d5,1(%a2,%d3.l)
    moveq   #1,%d0
    move.b  %d0,T_SMODE(%a3)            | PER TRACK
    movem.l (%sp),%d2-%d5/%a2-%a3
    lea     24(%sp),%sp
    rts

| The four `jsr 0x4000fd34` sites (every bank to defaults: a new project, the start of a load) ->
| here. The reset may be the last thing to write the banks (measured in the emulator: a reload
| whose loader pass came BEFORE the reset), so the originals are retaken after it: whatever wrote
| the banks last defines them. In ROM because 0x4001fb1e may run before the boot loader has put
| the DRAM part in place: the snapshot is only taken once cl_magic says it is there.
| the LED layer's tick (stock calls it every CL_BLINK ticks from 0x4007e940, inside FUN_40052200 --
| the context of the QLREC crash: LED bits only, CLAUDE.md; ROM, as tick-path code): the active track's cued slot, if it is shown and is not the pattern you are on,
| alternates yellow / off
cl_blink:
    clr.b   cl_bt                       | CLYPS 2 (the author, 2026-11-26): the clock's on edge is stock's own LED
    rts                                 | tick for slot 0 -- the period, and the phase, of stock's locked-trig flash
                                        | (0x400340e4: the same counter 0x460e7698, CL_BLINK = 30 ticks ~ 0.5 s). A byte
                                        | only: this is the LED tick's context (CLAUDE.md); cl_cblink does the rest

| the UI task's 1/60 s tick (0x40056c28, the toast countdown, called once per tick message from
| task 0x40056c40; replaces `move.l 0x460d1e6c,%d0`, 6 B: stock's beq follows on its flags) drives
| the load confirmation flash (cl_flashtick). ROM: the tick runs from boot, before the DRAM part is
| in place; cl_magic says when it is (as cl_rstall).
    .global cl_uitick
cl_uitick:
    move.l  cl_magic,%d0
    cmpi.l  #CL_MAGIC,%d0
    bne.b   uk_out
    tst.b   cl_cuh                      | C2-T: how long [CUE] is held (its tap toggles the Multi, cl_k_cue)
    beq.b   uk_ncu
    moveq   #0,%d0
    move.b  cl_cuht,%d0
    cmpi.l  #250,%d0
    bcc.b   uk_ncu
    addq.l  #1,%d0
    move.b  %d0,cl_cuht
uk_ncu:
    jsr     cl_cblink                   | CL34: a cued load blinks (CL40: its box)
    tst.b   cl_pkw                      | CL36: a peek's deferred return -- CL39b: shown by the sys task (cl_uitail
    beq.b   uk_npk                      | -> cl_pkt: window, layers, redraw), this task only asks -- CL39c: once
    moveq   #14,%d0                     | stock's double-tap window is past (cl_pkt's own test)
    cmp.l   0x460d5de0,%d0
    bge.b   uk_npk
    jsr     cl_dpost
uk_npk:
    tst.b   cl_hov                      | CL45: the execution header's time (a toast's)
    beq.b   uk_nh
    jsr     cl_hovtick
uk_nh:
    tst.b   cl_flk
    beq.b   uk_out
    jsr     cl_flashtick
uk_out:
    move.l  TOAST_T,%d0                 | displaced; stock's beq follows on these flags
    jmp     UITICK_RES

| The active-track test of stock's track sidebars -- the tab's upper half, the machine glyph
| (0x4003fed8, its track in d4), and its lower half, the play-status glyph (0x4004bd48: d4 on the MIDI
| side, d3 on the audio side; CLYPT missed these two: half tabs on hardware), the status mark beside
| the glyph (0x40044804, audio, d4; CLYPV missed it: a stray "!") -- and of the track LED painter
| (0x40083eb0, LED slot 6, its track in d5: the active colours), nine sites of
| `mvzb 0x80000000,%d0` -> jsr here (scope §1.9). With a Clyps group (cl_gmask: [CUE] held, or
| members picked): the LED painter (cl_act5) gets d0 = the track itself when it is a member, -1 otherwise,
| so every member gets the colours; the tab sites (cl_act3 / cl_act4) get the active track when it is a
| member, else -1 -- only its tab is filled, cl_tabhook outlines the others (the user, 2026-11-06). Else
| stock's byte. Keeps all but d0.
| ROM: both painters run before the DRAM part exists (cl_magic).
cl_act3:
    move.l  %d3,%d0
    bra.b   ct_go
cl_act4:
    move.l  %d4,%d0
ct_go:                                  | the tabs (the user, 2026-11-06): in a group only the active track's
    move.l  %d1,-(%sp)                  | tab is the filled one, when it is a member (the other members: an
    move.l  cl_magic,%d1                | outline, cl_tabhook); the LEDs (cl_act5) still light every member
    cmpi.l  #CL_MAGIC,%d1
    bne.b   ca_stock
    move.l  cl_gmask,%d1
    beq.b   ca_stock
    tst.l   MIDI_MODE
    beq.b   ct_side
    lsr.l   #8,%d1
ct_side:
    moveq   #0,%d0
    move.b  CUR_TRACK,%d0
    btst    %d0,%d1
    bne.b   ca_out
    moveq   #-1,%d0
    bra.b   ca_out
cl_act5:
    move.l  %d5,%d0
ca_go:
    move.l  %d1,-(%sp)
    move.l  cl_magic,%d1
    cmpi.l  #CL_MAGIC,%d1
    bne.b   ca_stock
    move.l  cl_gmask,%d1
    beq.b   ca_stock
    tst.l   MIDI_MODE
    beq.b   ca_side
    lsr.l   #8,%d1                      | the MIDI side: members 8..15
ca_side:
    btst    %d0,%d1
    bne.b   ca_out                      | a member: its own index
    moveq   #-1,%d0
    bra.b   ca_out
ca_stock:
    moveq   #0,%d0
    move.b  CUR_TRACK,%d0
ca_out:
    move.l  (%sp)+,%d1
    rts

    .ifdef CL_OCTABAM
| 0x400909e2 `jsr 0x40025848` (a new project, right after its reset 0x4000fd34, whose call STORE holds) -> here:
| the originals retaken (as cl_rstall after the reset), then that call
cl_np:
    move.l  cl_magic,%d0
    cmpi.l  #CL_MAGIC,%d0
    bne.b   np_go
    jsr     cl_npnew                    | C2-AG: a clean slate, no temp saves
np_go:
    jmp     0x40025848                  | returns to 0x400909e8
    .endif
cl_rstall:
    move.l  4(%sp),-(%sp)
    jsr     RESET_BANKS
    addq.l  #4,%sp
    move.l  cl_magic,%d0
    cmpi.l  #CL_MAGIC,%d0
    bne.b   rs_skip
    jmp     cl_rsdram                   | returns to our caller (C2-AG: a new project's reset: no temp saves)
rs_skip:
    rts

    DRAMSEC
| ================================================================ the Clyps view
| text(x, y, str) in the small font onto the window surface (a4); keeps d2-d7/a2-a6
cl_text:
    move.l  12(%sp),-(%sp)              | str
    pea     -1                          | mode
    move.l  16(%sp),-(%sp)              | y
    move.l  16(%sp),-(%sp)              | x
    move.l  %a4,-(%sp)
    pea     FONT_S
    jsr     TEXT
    lea     24(%sp),%sp
    rts

| xor(x0, y0, x1, y1) on the window surface (a4)
cl_xor:
    pea     -1
    move.l  20(%sp),-(%sp)              | y1
    move.l  20(%sp),-(%sp)              | x1
    move.l  20(%sp),-(%sp)              | y0
    move.l  20(%sp),-(%sp)              | x0
    move.l  %a4,-(%sp)
    jsr     RECT
    lea     24(%sp),%sp
    rts

| set(x0, y0, x1, y1) on the window surface (a4): the same as cl_xor, mode 1 (set: stock's
| 0x40012254 ORs for mode bit 0, XORs for mode < 0, clears otherwise)
cl_set:
    pea     1
    move.l  20(%sp),-(%sp)              | y1
    move.l  20(%sp),-(%sp)              | x1
    move.l  20(%sp),-(%sp)              | y0
    move.l  20(%sp),-(%sp)              | x0
    move.l  %a4,-(%sp)
    jsr     RECT
    lea     24(%sp),%sp
    rts

| cl_cell (d2 = slot) -> a3 = its column's cl_colx entry, d3 = its 2-digit number field's x, d4 = its
| text row y. Uses d0.
cl_cell:
    lea     cl_colx,%a3
    cmpi.l  #8,%d2
    bcs.b   cc_c
    addq.l  #8,%a3
cc_c:
    moveq   #0,%d3
    move.w  (%a3),%d3
    move.l  %d2,%d4
    andi.l  #7,%d4
    moveq   #ROW_PITCH,%d0
    muls.l  %d0,%d4
    moveq   #ROW0_Y,%d0
    sub.l   %d4,%d0
    move.l  %d0,%d4
    rts

| cl_bary (d4 = text y) -> d0 = the bar's y0 (y - 1), d1 = its y1 (y + 5), clipped to 1..BODY_TOP
cl_bary:
    move.l  %d4,%d0
    subq.l  #1,%d0
    bgt.b   by_lo
    moveq   #1,%d0
by_lo:
    move.l  %d4,%d1
    addq.l  #5,%d1
    cmpi.l  #BODY_TOP,%d1
    ble.b   by_hi
    moveq   #BODY_TOP,%d1
by_hi:
    rts

| the select box's horizontal edge at y = d4 + d0, x d5..d6; its vertical edge at x = d0, y d4..d4+4
| cd_glyph: the pre-select box (the user, 2026-11-06): an arrowhead at each side of the cell (d5 / d6 its x,
| d4 its y), pointing in at the text, centred in the row's 7 px (y - 1 .. y + 5): on the box border, 3 px
| (y + 1 .. y + 3); one in from it, 1 px (y + 2) -- a pixel clear of the text (which starts / ends 2 px in).
| d3 = 0 set, 1 inverted (over the highlight bar). Keeps d2-d7.
cd_glyph:
    move.l  %d5,%d0
    moveq   #1,%d1
    bsr.b   gl_side
    move.l  %d6,%d0
    moveq   #-1,%d1
gl_side:                                | d0 = the border's x, d1 = inwards
    lea     -8(%sp),%sp
    movem.l %d0-%d1,(%sp)
    move.l  %d4,%d1
    addq.l  #3,%d1
    move.l  %d1,-(%sp)                  | the 3 px: (x, y + 1) .. (x, y + 3)
    move.l  %d0,-(%sp)
    subq.l  #2,%d1
    move.l  %d1,-(%sp)
    move.l  %d0,-(%sp)
    bsr.b   gl_px
    lea     16(%sp),%sp
    move.l  (%sp),%d0
    add.l   4(%sp),%d0                  | the point: (x +/- 1, y + 2)
    move.l  %d4,%d1
    addq.l  #2,%d1
    move.l  %d1,-(%sp)
    move.l  %d0,-(%sp)
    move.l  %d1,-(%sp)
    move.l  %d0,-(%sp)
    bsr.b   gl_px
    lea     16(%sp),%sp
    lea     8(%sp),%sp
    rts
gl_px:                                  | (x0, y0, x1, y1) set or inverted by d3
    tst.l   %d3
    bne.w   gl_inv
    move.l  16(%sp),-(%sp)
    move.l  16(%sp),-(%sp)
    move.l  16(%sp),-(%sp)
    move.l  16(%sp),-(%sp)
    bsr.w   cl_set
    lea     16(%sp),%sp
    rts
gl_inv:
    move.l  16(%sp),-(%sp)
    move.l  16(%sp),-(%sp)
    move.l  16(%sp),-(%sp)
    move.l  16(%sp),-(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
    rts

| cd_frame: a cell's full 1 px frame (d5 / d6 its x, d4 its y): top (y + 5) -- not on the top row, where the
| band stands for it -- and bottom (y - 1), not on the bottom row (the frame); left and right, y .. y + 4.
| d3 = 0 set, 1 inverted (CL40: a cue's frame on the highlight bar). Keeps d2-d7.
cd_frame:
    move.l  %d4,%d0
    addq.l  #5,%d0
    cmpi.l  #BODY_TOP,%d0
    bgt.b   cf2_nt
    moveq   #5,%d0
    bsr.w   cd_hline
cf2_nt:
    move.l  %d4,%d0
    subq.l  #1,%d0
    ble.b   cf2_nb
    moveq   #-1,%d0
    bsr.w   cd_hline
cf2_nb:
    move.l  %d5,%d0
    bsr.w   cd_vline
    move.l  %d6,%d0
    bra.w   cd_vline

cd_hline:
    add.l   %d4,%d0
    move.l  %d0,-(%sp)
    move.l  %d6,-(%sp)
    move.l  %d0,-(%sp)
    move.l  %d5,-(%sp)
    bsr.w   gl_px
    lea     16(%sp),%sp
    rts

cd_vline:
    move.l  %d4,%d1
    addq.l  #4,%d1
    move.l  %d1,-(%sp)
    move.l  %d0,-(%sp)
    move.l  %d4,-(%sp)
    move.l  %d0,-(%sp)
    bsr.w   gl_px
    lea     16(%sp),%sp
    rts

| cd_notch: the select box's vertical edge at x = d0 cleared at y = d4 and y + 4 -- the pixels just past the
| ends of an arrow's column (y + 1 .. y + 3) on it. Keeps d2-d7.
cd_notch:
    move.l  %d4,%d1
    bsr.b   cn_px
    move.l  %d4,%d1
    addq.l  #4,%d1
cn_px:
    move.l  %d0,-(%sp)
    clr.l   -(%sp)                      | mode 0 = clear
    move.l  %d1,-(%sp)
    move.l  %d0,-(%sp)
    move.l  %d1,-(%sp)
    move.l  %d0,-(%sp)
    move.l  %a4,-(%sp)
    jsr     RECT
    lea     24(%sp),%sp
    move.l  (%sp)+,%d0
    rts

cl_draw:
    tst.b   cl_open
    beq.w   cd_out
    lea     -36(%sp),%sp
    movem.l %d2-%d7/%a2-%a4,(%sp)
    movea.l cl_win,%a4
    lea     0x24(%a4),%a4               | a4 = the window's surface
|   clear, then a 1 px border (xor on a cleared surface = set)
    clr.l   -(%sp)
    pea     WIN_H-1
    pea     WIN_W-1
    clr.l   -(%sp)
    clr.l   -(%sp)
    move.l  %a4,-(%sp)
    jsr     RECT
    lea     24(%sp),%sp
    pea     WIN_H-1                     | top
    pea     WIN_W-1
    pea     WIN_H-1
    clr.l   -(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
    clr.l   -(%sp)                      | bottom
    pea     WIN_W-1
    clr.l   -(%sp)
    clr.l   -(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
    pea     WIN_H-2                     | left
    clr.l   -(%sp)
    pea     1
    clr.l   -(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
    pea     WIN_H-2                     | right
    pea     WIN_W-1
    pea     1
    pea     WIN_W-1
    bsr.w   cl_xor
    lea     16(%sp),%sp
|   header (the user, 2026-11-02 / 11-04): "T6 LOAD: <label> BNK A" -- the track at x 3, then "LOAD: " and the
|   label in a dark box, "BNK A" right-aligned to x 107 (boxed while [BANK] alone is held); a group or the
|   [PTN]+[BANK] chord: "MULTI LOAD: <label> BNK A" / "PTN LOAD: <label> BNK A".
|   Labels: TRK SEQ / TRK FULL ([FUNC]), the MIDI side the same; the box on your own pattern's slot (it has an
|   original): ORIG TRK SEQ / ORIG TRK FULL; a group: TRK SEQS / TRKS FULL / ORIG SEQS / ORIGS FULL; the
|   [PTN]+[BANK] chord held: ORIG PTN+PART. Each label's [FUNC] form is the next string (cl_s_* pairs).
|   Widths at runtime (cl_textw); the longest label's box ends at x 86, "BNK A"'s box starts at 88.
    jsr     cl_hstate
    move.b  %d0,cl_hdrst
    move.l  %d0,%d7                     | d7 = header state (free until the cells)
    jsr     cl_trk
    move.l  %d0,%d6                     | d6 >= 8: the MIDI side
    tst.b   cl_hov                      | CL44b (the user, 2026-11-22): an execution's header (cl_hov); CL45: for a
    beq.w   cd_nov                      | toast's time (cl_hovtick); CL47: a key pressed or let go ends it (cl_hrel)
    moveq   #0,%d0
    move.b  cl_hov,%d0
    cmpi.l  #HOV_ORIG,%d0
    beq.w   cd_nov                      | ORIG TRK SEQ / FULL: the usual label, forced (cd_r1)
    cmpi.l  #HOV_TOAST,%d0
    beq.w   cd_nov
    lea     cl_s_ttrk,%a2               | C2-AE: a temp save -- the reload's labels, "SAVE:" (cd_mh / cd_one)
    cmpi.l  #HOV_TSAVE,%d0
    beq.b   cd_ovt
    lea     cl_s_pptn,%a2
    cmpi.l  #HOV_PPTN,%d0
    beq.b   cd_ov1
    lea     cl_s_currp,%a2
    subq.l  #1,%d0
    bne.b   cd_ov2
cd_ov1:
    moveq   #4,%d0                      | HOV_CURRP: "PTN LOAD: CURR PTN+PRT", the [PTN]-alone header (CL42);
    or.l    %d0,%d7                     | HOV_PPTN: "PTN LOAD: PROJ PTN"
    bra.w   cd_rl
cd_ov2:
    lea     cl_s_ttrk,%a2               | HOV_TEMP "TEMP TRK" (30 px), HOV_PSEQ "PROJ TRK SEQ" (45),
    subq.l  #1,%d0                      | HOV_PFULL "PROJ TRK FULL" (49: its box ends at x 85, as ORIG TRK FULL's)
    bne.b   cd_ov4
cd_ovt:
    tst.b   cl_hovt                     | CL45 (the user): several tracks, "MULTI LOAD: TEMP TRKS" (34 px: its box
    bpl.b   cd_ov3                      | ends at x 82)
    lea     cl_s_ttrks,%a2
    bra.b   cd_ov3
cd_ov4:
    lea     cl_s_pseq,%a2
    subq.l  #1,%d0
    beq.b   cd_ov3
    lea     cl_s_pfull,%a2
cd_ov3:
    movea.l %a2,%a0
    jsr     cl_textw
    move.l  %d0,%d5                     | d5 = the label's width
    moveq   #0,%d6
    move.b  cl_hovt,%d6                 | the track it reloaded ("Tn" / "Mn"); 0xff: several, "MULTI LOAD:"
    cmpi.l  #16,%d6
    bcs.w   cd_one
    moveq   #0,%d7                      | (MULTI, not PTN)
    bra.w   cd_mh
cd_nov:
    lea     cl_s_currp,%a2              | CL42 (the user, 2026-11-21): [PTN] alone held, "PTN LOAD: CURR PTN+PRT"
    btst    #2,%d7                      | (46 px, as ORIG PTN+PRT: its box ends at x 86)
    bne.b   cd_rl
    lea     cl_s_origp,%a2              | CLYPS 2: [FUNC]+[PTN] held, "PTN LOAD: ORIGINAL"
    btst    #3,%d7
    bne.b   cd_rl
    btst    #1,%d7
    beq.b   cd_r1
    lea     cl_s_pptn,%a2               | CLYPS 2: the chord held, "PTN LOAD: PROJECT" (its trig: the card)
    bra.b   cd_rl
cd_r1:
    jsr     cl_onorig
    move.l  %d0,%d4                     | d4 = the box is on the original (your own pattern's slot)
    moveq   #0,%d0                      | CL32: an ORIG load's flash reads ORIG wherever the arrows are; CL45: for
    move.b  cl_hov,%d0                  | a toast's time (HOV_ORIG)
    cmpi.l  #HOV_ORIG,%d0
    bne.b   cd_r1o
    moveq   #1,%d4
cd_r1o:
    jsr     cl_ismulti
    tst.l   %d0
    beq.b   cd_r1s
    lea     cl_s_gseq,%a2
    tst.l   %d4
    beq.b   cd_rf
    lea     cl_s_gorig,%a2
    bra.b   cd_rf
cd_r1s:
    lea     cl_s_seqb,%a2
    tst.l   %d4
    beq.b   cd_rf
    lea     cl_s_origs,%a2
cd_rf:
    tst.b   cl_fn
    beq.b   cd_rl
cd_rskip:                               | [FUNC]: the FULL form, the next string
    tst.b   (%a2)+
    bne.b   cd_rskip
cd_rl:
    tst.b   cl_hov                      | C2-X (the author, 2026-11-28): the Multi up, no member yet -- "MULTI LOAD:
    bne.b   cd_rl2                      | ADD TRKS" until the first one is added
    move.l  cl_gmask,%d0
    cmpi.l  #0x10000,%d0
    bne.b   cd_rl2
    moveq   #14,%d0
    and.l   %d7,%d0
    bne.b   cd_rl2
    lea     cl_s_addt,%a2
cd_rl2:
    movea.l %a2,%a0
    jsr     cl_textw
    move.l  %d0,%d5                     | d5 = the label's width
|   a group ("MULTI LOAD:") or the [PTN]+[BANK] chord held ("PTN LOAD:", the user 2026-11-05) at x 3 and the
|   label 2 dark columns after it -- "PTN LOAD: ORIG PTN+PRT"'s box ends at x 86
    moveq   #14,%d0                     | the chord, [PTN] alone (CL42), or [FUNC]+[PTN] (CLYPS 2)
    and.l   %d7,%d0
    bne.b   cd_mh
    jsr     cl_ismulti
    tst.l   %d0
    beq.b   cd_one
cd_mh:
    lea     cl_s_multi,%a0              | a group: "MULTI LOAD:"
    moveq   #0,%d0
    move.b  cl_hov,%d0
    cmpi.l  #HOV_TSAVE,%d0
    bne.b   cd_mhl
    lea     cl_s_msave,%a0              | C2-AE: a temp save, "MULTI SAVE:"
cd_mhl:
    moveq   #14,%d0
    and.l   %d7,%d0
    beq.b   cd_mh2
    lea     cl_s_ptnld,%a0              | the chord: "PTN LOAD:" (the user, 2026-11-05)
cd_mh2:
    move.l  %a0,-(%sp)
    pea     HDR_Y
    pea     3
    bsr.w   cl_text
    lea     8(%sp),%sp
    movea.l (%sp)+,%a0
    jsr     cl_textw
    move.l  %d0,%d3
    addq.l  #7,%d3                      | d3 = the label's x: 3 + the width + 4 (as after "LOAD:")
    bra.w   cd_lab
cd_one:
|   one track: "T6 " / "M6 " at x 3, then "LOAD:"
    move.l  %d6,%d0
    moveq   #'T',%d1
    cmpi.l  #8,%d0
    bcs.b   cd_ta
    moveq   #'M',%d1
    subq.l  #8,%d0
cd_ta:
    addq.l  #1,%d0
    move.l  %d0,-(%sp)
    move.l  %d1,-(%sp)
    pea     cl_fmt_hdrt                 | "%c%d "
    pea     cl_buf
    jsr     SPRINTF
    lea     16(%sp),%sp
    pea     cl_buf
    pea     HDR_Y
    pea     3
    bsr.w   cl_text
    lea     12(%sp),%sp
    lea     cl_buf,%a0
    jsr     cl_textw
    move.l  %d0,%d3
    addq.l  #4,%d3                      | d3 = "LOAD: "'s x (3 + the width + 1)
    lea     cl_s_load,%a0
    moveq   #0,%d0
    move.b  cl_hov,%d0
    cmpi.l  #HOV_TSAVE,%d0
    bne.b   cd_wd
    lea     cl_s_save,%a0               | C2-AE: a temp save, "SAVE:"
cd_wd:
    move.l  %a0,-(%sp)                  | (kept)
    move.l  %a0,-(%sp)
    pea     HDR_Y
    move.l  %d3,-(%sp)
    bsr.w   cl_text
    lea     12(%sp),%sp
    addi.l  #LOADP_A,%d3                | d3 = the label's x
    movea.l (%sp)+,%a0
    cmpa.l  #cl_s_load,%a0
    beq.b   cd_lab
    jsr     cl_textw                    | "SAVE:": its own width, "LOAD:"'s gap
    add.l   %d0,%d3
    lea     cl_s_load,%a0
    jsr     cl_textw
    sub.l   %d0,%d3
cd_lab:
    move.l  %a2,-(%sp)
    pea     HDR_Y
    move.l  %d3,-(%sp)
    bsr.w   cl_text
    lea     12(%sp),%sp
|   right: "BNK A", ending at x 107
    moveq   #0,%d2
    move.b  cl_bank,%d2
    addi.l  #'A',%d2
    move.l  %d2,-(%sp)
    pea     cl_fmt_hdrb                 | "BNK %c"
    pea     cl_buf
    jsr     SPRINTF
    lea     12(%sp),%sp
    lea     cl_buf,%a0
    jsr     cl_textw
    moveq   #108,%d2
    sub.l   %d0,%d2                     | d2 = its x
    pea     cl_buf
    pea     HDR_Y
    move.l  %d2,-(%sp)
    bsr.w   cl_text
    lea     12(%sp),%sp
cd_band:
    pea     WIN_H-2                     | the band, inverted with its text
    pea     WIN_W-2
    pea     HDR_Y-2
    pea     1
    bsr.w   cl_xor
    lea     16(%sp),%sp
    pea     WIN_H-2                     | the label: a dark box, lit letters, one lit row below
    move.l  %d3,%d0                     | (the band's) and one above (the border); 2 dark columns
    add.l   %d5,%d0                     | each side of the text
    addq.l  #1,%d0
    move.l  %d0,-(%sp)
    pea     HDR_Y-1
    move.l  %d3,%d0
    subq.l  #2,%d0
    move.l  %d0,-(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
    btst    #0,%d7
    beq.b   cd_nobk
    pea     WIN_H-2                     | [BANK] alone held: "BNK A" in a dark box
    pea     BOX_R
    pea     HDR_Y-1
    subq.l  #2,%d2
    move.l  %d2,-(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
cd_nobk:
|   round the two top corners (a card): clear (0,63) (1,63) (0,62) and their mirror images
    lea     cl_corners,%a2
    moveq   #6,%d2
cd_corner:
    clr.l   -(%sp)                      | mode 0 = clear
    move.w  (%a2)+,%d0
    ext.l   %d0
    move.w  (%a2)+,%d1
    ext.l   %d1
    move.l  %d1,-(%sp)                  | y1 = y
    move.l  %d0,-(%sp)                  | x1 = x
    move.l  %d1,-(%sp)                  | y0
    move.l  %d0,-(%sp)                  | x0
    move.l  %a4,-(%sp)
    jsr     RECT
    lea     24(%sp),%sp
    subq.l  #1,%d2
    bne.b   cd_corner
|   the 16 cells (bars XORed with their text; the select box after them, cd_box)
    jsr     cl_cueslot                  | CL46: the cues whose slot's text blinks (cd_sum): the active track's
    move.l  %d0,cl_cq                   | load (-1: none) and stock's pattern cue
    jsr     cl_pcue
    move.l  %d0,cl_pq
    jsr     cl_trk
    move.l  %d0,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d7                     | d7 = record offset
    moveq   #0,%d2                      | d2 = slot 0..15
cd_cell:
    bsr.w   cl_cell                     | a3 = the column's entry, d3 = its number field, d4 = y
|   the slot number, right-aligned by position (a space is narrower than a digit)
    move.l  %d2,%d0
    addq.l  #1,%d0
    move.l  %d0,-(%sp)
    pea     cl_fmt_num
    pea     cl_buf
    jsr     SPRINTF
    lea     12(%sp),%sp
    move.l  %d3,%d0
    cmpi.l  #9,%d2
    bcc.b   cd_two
    addq.l  #DIGIT_W,%d0                | one digit: start one digit in
cd_two:
    pea     cl_buf
    move.l  %d4,-(%sp)
    move.l  %d0,-(%sp)
    bsr.w   cl_text
    lea     12(%sp),%sp
|   the "edited" mark: this SEQUENCE differs from its original -- the sequence only, never its Part (the user,
|   2026-10-27 / 2026-11-05: Parts are shared, stock marks them in the Parts menu)
    moveq   #0,%d0
    move.b  cl_bank,%d0
    move.l  %d2,%d1
    jsr     cl_edited
    tst.l   %d0
    beq.w   cd_noed
    lea     cl_xpix,%a2                 | five (dx, dy) pixels
    moveq   #5,%d5
cd_edp:
    moveq   #0,%d6
    move.w  6(%a3),%d6                  | the x's x
    move.b  (%a2)+,%d0
    extb.l  %d0
    add.l   %d0,%d6                     | x
    move.b  (%a2)+,%d0
    extb.l  %d0
    add.l   %d4,%d0                     | y
    move.l  %d0,-(%sp)
    move.l  %d6,-(%sp)
    move.l  %d0,-(%sp)
    move.l  %d6,-(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
    subq.l  #1,%d5
    bne.b   cd_edp
cd_noed:
|   a named sequence shows its name; else the summary: "A01 15 TR" / "LOCKS" / "---"; on the
|   highlighted slot (the pattern you are on), while the track plays a sequence Clyps put there
|   unedited: its source, "B14 06 TR" / "SAVED SEQ"
    tst.b   cl_namesok
    beq.b   cd_noname
    moveq   #0,%d0
    move.b  cl_bank,%d0
    move.l  %d2,%d1
    jsr     cl_nidx
    jsr     cl_nptr
    tst.b   (%a0)
    bne.w   cd_sum                      | the name
cd_noname:
    move.b  cl_bank,%d0
    cmp.b   PLAY_BANK,%d0
    bne.b   cd_plain
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d2,%d0
    bne.b   cd_plain
    jsr     cl_srclbl
    move.l  %a0,%d0
    bne.w   cd_sum
cd_plain:
    lea     cl_cls,%a0
    moveq   #0,%d0
    move.b  (%a0,%d2.l),%d0
    beq.w   cd_empty
    subq.l  #1,%d0
    beq.b   cd_half
    move.l  %d2,-(%sp)
    moveq   #0,%d0
    move.b  cl_bank,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    adda.l  %d7,%a0
    moveq   #0,%d1
    move.l  4(%a0),-(%sp)
    move.l  (%a0),%d0
    bsr.w   cl_popc
    move.l  (%sp)+,%d0
    bsr.w   cl_popc
    move.l  %d1,-(%sp)                  | trigs
    move.l  %d2,%d0
    addq.l  #1,%d0
    move.l  %d0,-(%sp)                  | the slot's pattern 1..16
    moveq   #0,%d0
    move.b  cl_bank,%d0
    addi.l  #'A',%d0
    move.l  %d0,-(%sp)                  | its bank
    pea     cl_fmt_trg
    pea     cl_buf
    jsr     SPRINTF
    lea     20(%sp),%sp
    lea     cl_buf,%a0
    bra.b   cd_sum
cd_half:                                | data but no sample / note trigs: "A01 07 LK", its locks (the user,
    move.l  %d2,-(%sp)                  | 2026-11-06: the trig label's convention, not "LOCKS")
    moveq   #0,%d0
    move.b  cl_bank,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    adda.l  %d7,%a0
    jsr     cl_trk
    jsr     cl_nlocks
    move.l  %d0,-(%sp)                  | locks
    move.l  %d2,%d0
    addq.l  #1,%d0
    move.l  %d0,-(%sp)
    moveq   #0,%d0
    move.b  cl_bank,%d0
    addi.l  #'A',%d0
    move.l  %d0,-(%sp)
    pea     cl_fmt_lk
    pea     cl_buf
    jsr     SPRINTF
    lea     20(%sp),%sp
    lea     cl_buf,%a0
    bra.b   cd_sum
cd_empty:
    lea     cl_s_emp,%a0
cd_sum:
    tst.b   cl_cph                      | CL46 (the user, 2026-11-23): a cued slot's text (name / summary / ---)
    bne.b   cd_tx                       | blinks: not drawn in the off phase; the number and the "x" stay; the
    moveq   #0,%d0                      | highlight's bar shows it inverted. Not while the execute flash runs on
    move.b  cl_bank,%d0                 | that cell (the flash first, then the blink)
    lsl.l   #8,%d0
    or.l    %d2,%d0
    cmp.l   cl_cq,%d0
    beq.b   cd_tq
    cmp.l   cl_pq,%d0
    bne.b   cd_tx
cd_tq:
    tst.b   cl_flk
    beq.b   cd_thide
    cmp.w   cl_fcode,%d0
    beq.b   cd_tx                       | the flash is on this cell
cd_thide:
    bra.b   cd_trect
cd_tx:
    move.l  %a0,-(%sp)
    move.l  %d4,-(%sp)
    move.l  %d3,%d0
    addi.l  #2*DIGIT_W+SUM_GAP,%d0
    lea     cl_s_emp,%a1
    cmpa.l  %a1,%a0
    bne.b   cd_sx
    addi.l  #EMP_DX,%d0                 | an empty slot: "---" centred in the 9 places (4..6)
cd_sx:
    move.l  %d0,-(%sp)
    bsr.w   cl_text
    lea     12(%sp),%sp
cd_trect:
|   the cell's rectangle: x d5..d6, y d4-1 .. d4+5 (one row above and below the text)
    moveq   #0,%d5
    move.w  2(%a3),%d5
    moveq   #0,%d6
    move.w  4(%a3),%d6
|   the highlight: an inverted bar over the pattern you are on (only in its bank)
    move.b  cl_bank,%d0
    cmp.b   PLAY_BANK,%d0
    bne.b   cd_next
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d2,%d0
    bne.b   cd_next
    bsr.w   cl_bary                     | d0 = y0, d1 = y1, clipped to the field 1..54
    move.l  %d1,-(%sp)                  | y1
    move.l  %d6,-(%sp)                  | x1
    move.l  %d0,-(%sp)                  | y0
    move.l  %d5,-(%sp)                  | x0
    bsr.w   cl_xor
    lea     16(%sp),%sp
cd_next:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.w   cd_cell
|   the boxes (the user, 2026-11-05 / 06), SET after every bar -- a box in the row next to the highlight shares
|   a pixel row with its bar, where an XOR would cancel. The select box and the arrows: none while the [PTN]+[BANK]
|   chord is held (CL40: the confirmation and the cued boxes show then too).
|   * the select box, a full 1 px frame: where the track's playing sequence was loaded from (cl_srccode; the
|     grid's red / yellow blink); not moved by the keys; not shown on the playing slot (an original, a card
|     reload, SAVED TRK)
|   * the pre-select box, two arrowheads pointing in at the slot's text (cd_glyph): the box the arrows move
|     (cl_sbank / cl_cur, the grid's yellow), always shown (CLYPS 2);
|     over the highlight bar they are inverted
|   * a load confirmation (cl_fph) inverts the box's cell, phase by phase (the user, 2026-10-30)
    jsr     cl_srccode
    move.l  %d0,%d7                     | d7 = the select box: (bank << 8) | slot
|   the load confirmation: the loaded slot (cl_fcode; an ORIG track load: its own slot, CL34)
    tst.b   cl_fph
    beq.b   cd_nlf
    move.b  cl_bank,%d0
    cmp.b   cl_fcode,%d0                | the loaded slot's bank (cl_fcode: bank << 8 | slot)
    bne.b   cd_nlf
    moveq   #0,%d2
    move.b  cl_fcode+1,%d2
    andi.l  #15,%d2
    bsr.w   cl_cell
    moveq   #0,%d5
    move.w  2(%a3),%d5
    moveq   #0,%d6
    move.w  4(%a3),%d6
    bsr.w   cl_bary
    move.l  %d1,-(%sp)
    move.l  %d6,-(%sp)
    move.l  %d0,-(%sp)
    move.l  %d5,-(%sp)
    bsr.w   cl_xor
    lea     16(%sp),%sp
cd_nlf:
|   CL46 (the user, 2026-11-23): no cue frames (CL40's cd_cbox) -- a cued slot's text blinks instead (cd_sum)
|   CL47 (the user, 2026-11-24): the [PTN]+[BANK] chord held no longer hides the select box and the arrows
|   the select box
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d7,%d0
    beq.b   cd_nosel                    | the playing slot: none (CL46: a cue there no longer blinks the box)
    move.l  %d7,%d0
    lsr.l   #8,%d0
    cmp.b   cl_bank,%d0
    bne.b   cd_nosel
    moveq   #15,%d2
    and.l   %d7,%d2
    bsr.w   cl_cell
    moveq   #0,%d5
    move.w  2(%a3),%d5
    moveq   #0,%d6
    move.w  4(%a3),%d6
    moveq   #0,%d3                      | set
    bsr.w   cd_frame
cd_nosel:
|   the arrows: the cursor, the one set of arrows in the window (CL40), always shown (CLYPS 2, the author)
    moveq   #0,%d2
    move.b  cl_cur,%d2
    andi.l  #15,%d2
    bsr.w   cd_arrows
    bra.w   cd_boxed
| cd_arrows (d2 = a slot of the shown bank, d7 = the select box): the two arrowheads on it. Uses d0-d1/d3/d5-d6/a0-a1/a3.
cd_arrows:
    bsr.w   cl_cell
    moveq   #0,%d5
    move.w  2(%a3),%d5
    moveq   #0,%d6
    move.w  4(%a3),%d6
    moveq   #0,%d3                      | d3 = 0: set
    move.b  cl_bank,%d0
    cmp.b   PLAY_BANK,%d0
    bne.b   cd_pg
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d2,%d0
    bne.b   cd_pg
    moveq   #1,%d3                      | on the highlight bar: inverted
cd_pg:
    bsr.w   cd_glyph
    tst.l   %d3                         | on the select box (set, not the highlight): its frame's pixel beside
    bne.b   ca2_out                     | each end of each arrow's column off, so the arrows stand out (the
    moveq   #0,%d0                      | user, 2026-11-07)
    move.b  cl_bank,%d0
    lsl.l   #8,%d0
    or.l    %d2,%d0
    cmp.l   %d7,%d0
    bne.b   ca2_out
    move.l  %d5,%d0
    bsr.w   cd_notch
    move.l  %d6,%d0
    bsr.w   cd_notch
ca2_out:
    rts
cd_boxed:
    moveq   #1,%d0
    move.l  %d0,RDRAW
    pea     7
    jsr     LED_PAINT                   | the page LEDs (stock's) follow the view
    clr.l   (%sp)
    jsr     LED_PAINT                   | and the grid (the chord's pattern view comes and goes)
    addq.l  #4,%sp
    movem.l (%sp),%d2-%d7/%a2-%a4
    lea     36(%sp),%sp
cd_out:
    rts

| cl_nidx (d0 = bank, d1 = pattern) -> d0 = the name index of (bank, pattern, the active track).
| Keeps d2-d7/a2-a6.
cl_nidx:
    lsl.l   #4,%d0
    add.l   %d1,%d0
    lsl.l   #4,%d0
    move.l  %d0,-(%sp)
    jsr     cl_trk
    add.l   (%sp)+,%d0
    rts

| ================================================================ CLYPS 2: names follow stock copy / paste / clear
| (the author, 2026-11-25; scope §10.3). Stock's TRACK and PATTERN COPY / PASTE / CLEAR ([FUNC] + REC / STOP / PLAY: in
| GRID REC the track, else the pattern) act on the UI bank 0x80000002, pattern 0x100b14d0, track 0x100b14cc (the MIDI
| routines: + 8). Stock's clipboard 0x460c8122 keeps no source, so cl_nclip keeps the names it holds (taken at COPY);
| cl_nund the names its undo buffer 0x460bf218 puts back (taken at the paste / clear: stock's own snapshot is taken in
| the same handler; a failed paste never reaches the success sites). Paste UNDO brings the old names back; CLEAR clears
| them (the author: ORIG and card loads bring their own back). Sites and stacks: the RE of 2026-11-25 (NOTES). UI task,
| long after the DRAM part is in place. Every register kept.
    .global cl_ncpt, cl_ncpm, cl_npst, cl_npsm, cl_nunt, cl_nunm, cl_nclt, cl_nclm, cl_nuct, cl_nucm
    .global cl_ncpp, cl_npsp, cl_nunp, cl_nclp
    .macro NSAVE
    lea     -16(%sp),%sp
    movem.l %d0-%d1/%a0-%a1,(%sp)
    .endm
    .macro NREST
    movem.l (%sp),%d0-%d1/%a0-%a1
    lea     16(%sp),%sp
    .endm
| nm_at (d0 = pattern, d1 = track 0..15) -> a0 = that name, in the UI bank. Uses d0-d1/a0.
nm_at:
    move.l  %d1,-(%sp)
    moveq   #0,%d1
    move.b  UI_BANK,%d1
    lsl.l   #4,%d1
    add.l   %d0,%d1
    lsl.l   #4,%d1
    add.l   (%sp)+,%d1
    move.l  %d1,%d0
    jmp     cl_nptr
| nm_cp (a0 = from, a1 = to, d0 = bytes). Uses d0/a0-a1.
nm_cp:
    move.b  (%a0)+,(%a1)+
    subq.l  #1,%d0
    bne.b   nm_cp
    rts
| cl_stkrst (a key handler's first call; 12(sp) = the event): CLYPS 2 (the author, 2026-11-27) -- a Clyps action
| press ends stock's undo of its last CLEAR / PASTE (the next [FUNC] + PLAY clears again, not "UNDO PATTERN"), as stock's
| own edits do: its record 0x460c80f4 and last op 0x460c80f0 cleared, as its undo itself clears them (0x4002ba82). Uses d0.
cl_stkrst:
    moveq   #1,%d0
    cmp.l   12(%sp),%d0
    bne.b   sr_out
    clr.l   0x460c80f4
    clr.l   0x460c80f0
    move.b  %d0,cl_cuact                | C2-T: a press while [CUE] is held: no Multi toggle at its release
sr_out:
    rts
| nm_edit: stock pasted / cleared / undid (the author, 2026-11-27, on C2-J): the view refreshed at the UI tail when open
| -- its slot classes too (cl_rfq: a cleared slot reads "---" at once, not a stale "00 TR") -- and Clyps' undo / redo
| ends ([FUNC]+[NO]: NOTHING TO UNDO; its sets are of before the edit, as after a pattern switch). Uses d0.
nm_edit:
    moveq   #1,%d0
    move.b  %d0,cl_drq
    move.b  %d0,cl_rfq
    clr.b   cl_uok
    clr.b   cl_unew
    clr.b   cl_uredo
    clr.b   cl_uswp
    jmp     cl_uwqoff
| COPY TRACK (0x4002994e audio / 0x40029742 MIDI, jsr over `clr.l 0x460c80f4`; 4(sp) the clipboard, 8 pattern, 12
| track): its name -> cl_nclip
cl_ncpm:
    clr.l   0x460c80f4
    NSAVE
    moveq   #8,%d1
    bra.b   ncp_go
cl_ncpt:
    clr.l   0x460c80f4
    NSAVE
    moveq   #0,%d1
ncp_go:
    tst.b   cl_namesok
    beq.b   ncp_out
    add.l   28(%sp),%d1
    move.l  24(%sp),%d0
    bsr.w   nm_at
    lea     cl_nclip,%a1
    moveq   #NAME_W,%d0
    bsr.w   nm_cp
ncp_out:
    NREST
    rts
| PASTE TRACK, success (0x4002b9a8 audio / 0x4002b64c MIDI, jmp over `moveq #1,d0; lea 12(sp),sp; rts`; 0(sp) the
| clipboard, 4 pattern, 8 track): the old name -> cl_nund, cl_nclip's -> the track
cl_npsm:
    NSAVE
    moveq   #8,%d1
    bra.b   nps_go
cl_npst:
    NSAVE
    moveq   #0,%d1
nps_go:
    tst.b   cl_namesok
    beq.b   nps_out
    add.l   24(%sp),%d1
    move.l  20(%sp),%d0
    bsr.w   nm_at
    move.l  %a0,-(%sp)
    lea     cl_nund,%a1
    moveq   #NAME_W,%d0
    bsr.w   nm_cp
    movea.l (%sp)+,%a1
    lea     cl_nclip,%a0
    moveq   #NAME_W,%d0
    bsr.w   nm_cp
    bsr.w   nm_edit
nps_out:
    NREST
    moveq   #1,%d0
    lea     12(%sp),%sp
    rts
| UNDO of a track paste (0x4002b96c audio / 0x4002b610 MIDI, jsr over `clr.l 0x460c80f4`; 8(sp) pattern, 12 track) and
| of a track clear (0x4002b450 / 0x4002b392: 56(sp) pattern, 60 track): cl_nund -> the track
cl_nunm:
    clr.l   0x460c80f4
    NSAVE
    moveq   #8,%d1
    bra.b   nun_go
cl_nunt:
    clr.l   0x460c80f4
    NSAVE
    moveq   #0,%d1
nun_go:
    move.l  24(%sp),%d0
    add.l   28(%sp),%d1
    bra.b   nun_do
cl_nucm:
    clr.l   0x460c80f4
    NSAVE
    moveq   #8,%d1
    bra.b   nuc_go
cl_nuct:
    clr.l   0x460c80f4
    NSAVE
    moveq   #0,%d1
nuc_go:
    move.l  72(%sp),%d0
    add.l   76(%sp),%d1
nun_do:
    tst.b   cl_namesok
    beq.b   nun_out
    bsr.w   nm_at
    movea.l %a0,%a1
    lea     cl_nund,%a0
    moveq   #NAME_W,%d0
    bsr.w   nm_cp
    bsr.w   nm_edit
nun_out:
    NREST
    rts
| CLEAR TRACK (0x4005f128 audio / 0x4005f0ac MIDI, jsr over `jsr 0x40039df4` / `jsr 0x40039b00`; 4(sp) pattern, 8
| track, 12 flags: 0xf the whole sequence, 1 its TRACK TRIGS variant -- names stay then): the name -> cl_nund, cleared;
| then stock's clear (a tail call: its arguments and our return in place)
cl_nclm:
    NSAVE
    moveq   #8,%d1
    pea     0x40039b00
    bra.b   ncl_go
cl_nclt:
    NSAVE
    moveq   #0,%d1
    pea     0x40039df4
ncl_go:
    tst.b   cl_namesok
    beq.b   ncl_out
    moveq   #0xf,%d0
    cmp.l   32(%sp),%d0
    bne.b   ncl_out
    add.l   28(%sp),%d1
    move.l  24(%sp),%d0
    bsr.w   nm_at
    move.l  %a0,-(%sp)
    lea     cl_nund,%a1
    moveq   #NAME_W,%d0
    bsr.w   nm_cp
    movea.l (%sp)+,%a0
    moveq   #NAME_W,%d0
ncl_z:
    clr.b   (%a0)+
    subq.l  #1,%d0
    bne.b   ncl_z
    bsr.w   nm_edit
ncl_out:
    movea.l (%sp)+,%a1                  | stock's clear
    move.l  %a1,cl_ntail
    NREST
    move.l  cl_ntail,-(%sp)
    rts                                 | -> stock's clear, returning to the site + 6
| COPY PATTERN (0x40026edc, jsr over `clr.l 0x460c80f4`; 20(sp) the pattern): its 16 names -> cl_nclip
cl_ncpp:
    clr.l   0x460c80f4
    NSAVE
    tst.b   cl_namesok
    beq.b   ncpp_out
    move.l  36(%sp),%d0
    moveq   #0,%d1
    bsr.w   nm_at
    lea     cl_nclip,%a1
    move.l  #16*NAME_W,%d0
    bsr.w   nm_cp
ncpp_out:
    NREST
    rts
| PASTE PATTERN, success (0x4002bab8, jmp over `moveq #1,d0; addq.l #8,sp; rts`; 4(sp) the pattern): its 16 names ->
| cl_nund, cl_nclip's -> the pattern
cl_npsp:
    NSAVE
    tst.b   cl_namesok
    beq.b   npsp_out
    move.l  20(%sp),%d0
    moveq   #0,%d1
    bsr.w   nm_at
    move.l  %a0,-(%sp)
    lea     cl_nund,%a1
    move.l  #16*NAME_W,%d0
    bsr.w   nm_cp
    movea.l (%sp)+,%a1
    lea     cl_nclip,%a0
    move.l  #16*NAME_W,%d0
    bsr.w   nm_cp
    bsr.w   nm_edit
npsp_out:
    NREST
    moveq   #1,%d0
    addq.l  #8,%sp
    rts
| UNDO of a pattern paste / clear (0x4002ba82, jsr over `clr.l 0x460c80f4`; 8(sp) the pattern): cl_nund -> its 16 names
cl_nunp:
    clr.l   0x460c80f4
    NSAVE
    tst.b   cl_namesok
    beq.b   nunp_out
    move.l  24(%sp),%d0
    moveq   #0,%d1
    bsr.w   nm_at
    movea.l %a0,%a1
    lea     cl_nund,%a0
    move.l  #16*NAME_W,%d0
    bsr.w   nm_cp
    bsr.w   nm_edit
nunp_out:
    NREST
    rts
| CLEAR PATTERN (0x40060e52, jsr over `jsr 0x4003a244`; 4(sp) the pattern): its 16 names -> cl_nund, cleared; then
| stock's clear (a tail call)
cl_nclp:
    NSAVE
    tst.b   cl_namesok
    beq.b   nclp_out
    move.l  20(%sp),%d0
    moveq   #0,%d1
    bsr.w   nm_at
    move.l  %a0,-(%sp)
    lea     cl_nund,%a1
    move.l  #16*NAME_W,%d0
    bsr.w   nm_cp
    movea.l (%sp)+,%a0
    move.l  #16*NAME_W,%d0
nclp_z:
    clr.b   (%a0)+
    subq.l  #1,%d0
    bne.b   nclp_z
    bsr.w   nm_edit
nclp_out:
    NREST
    jmp     0x4003a244

| cl_nptr (d0 = a name index) -> a0 = that name (NAME_W bytes, NUL-terminated; "" = none). d0-d1/a0.
cl_nptr:
    moveq   #NAME_W,%d1
    muls.l  %d1,%d0
    movea.l #NAMES,%a0
    adda.l  %d0,%a0
    rts

| cl_edited (d0 = bank, d1 = pattern) -> d0 = 1 when the active track's sequence there differs from
| its original (the load snapshot): the record (its length / scale bytes aside), or its EFFECTIVE
| length / scale (the record's own in PER TRACK, the pattern's in NORMAL -- so a NORMAL -> PER
| TRACK conversion does not mark the untouched tracks). 0 = original, or no snapshot. Keeps
| d2-d7/a2-a6.
cl_edited:
    lea     -28(%sp),%sp
    movem.l %d2-%d6/%a2-%a3,(%sp)
    move.l  %d0,%d2                     | d2 = bank
    move.l  %d1,%d3                     | d3 = pattern
    moveq   #0,%d0
    move.w  cl_snapok,%d0
    btst    %d2,%d0
    beq.b   ed_no
    jsr     cl_trk
    move.l  %d0,%d4                     | d4 = track
    move.l  %d4,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d5                     | d5 = record offset
    move.l  %d3,-(%sp)
    move.l  %d2,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    movea.l %a0,%a2                     | a2 = the slab now
    move.l  %d2,%d0
    move.l  %d3,%d1
    jsr     cl_snapslab
    movea.l %a0,%a3                     | a3 = the slab as loaded
    lea     (%a2,%d5.l),%a0
    lea     (%a3,%d5.l),%a1
    move.l  %d4,%d0
    jsr     cl_same
    tst.l   %d0
    bne.b   ed_yes
    movea.l %a2,%a0
    bsr.b   cl_efflen
    move.l  %d0,%d6
    movea.l %a3,%a0
    bsr.b   cl_efflen
    cmp.l   %d6,%d0
    bne.b   ed_yes
ed_no:
    moveq   #0,%d0
    bra.b   ed_out
ed_yes:
    moveq   #1,%d0
ed_out:
    movem.l (%sp),%d2-%d6/%a2-%a3
    lea     28(%sp),%sp
    rts

| cl_efflen (a0 = a slab, d5 = the record's offset, d4 = its track) -> d0 = length << 8 | scale as
| it plays: the record's own in PER TRACK, the pattern's in NORMAL. Uses d0-d1/a1.
cl_efflen:
    movea.l %a0,%a1
    adda.l  #TRAILER,%a1
    tst.b   T_SMODE(%a1)
    bne.b   ef_rec
    moveq   #0,%d0
    move.b  T_LEN(%a1),%d0
    lsl.l   #8,%d0
    move.b  T_SCALE(%a1),%d0
    rts
ef_rec:
    moveq   #0x50,%d1
    cmpi.l  #8,%d4
    bcs.b   ef_a
    moveq   #0x28,%d1
ef_a:
    add.l   %d5,%d1
    moveq   #0,%d0
    move.b  (%a0,%d1.l),%d0
    lsl.l   #8,%d0
    move.b  1(%a0,%d1.l),%d0
    rts

| cl_srclbl -> a0 = the label for the highlighted slot when the active track plays a sequence
| Clyps put on this pattern and it is unedited (length / scale bytes aside): "A14 6 TRG",
| "A14 LOCKS", "A14 ---" (in cl_buf) or "SAVED"; else a0 = 0. Keeps d2-d7/a2-a6.
cl_srclbl:
    lea     -20(%sp),%sp
    movem.l %d2-%d5/%a2,(%sp)
    jsr     cl_trk
    move.l  %d0,%d2                     | d2 = track
    jsr     cl_playt
    move.l  %d0,%d3                     | d3 = what plays: bank << 8 | pattern
    moveq   #0,%d0
    move.b  PLAY_BANK,%d0
    lsl.l   #8,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d3,%d0
    beq.w   sl_none                     | its own sequence
    move.l  %d2,-(%sp)
    jsr     cl_toff
    addq.l  #4,%sp
    move.l  %d0,%d4                     | d4 = record offset
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    move.l  %d0,-(%sp)
    move.b  PLAY_BANK,%d0
    move.l  %d0,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    adda.l  %d4,%a0
    movea.l %a0,%a2                     | a2 = the playing record
    move.l  %d3,%d5
    lsr.l   #8,%d5                      | d5 = source bank (or SRC_SAVED)
    cmpi.l  #SRC_SAVED,%d5
    beq.w   sl_saved
    cmpi.l  #16,%d5
    bcc.w   sl_none
    move.l  %d3,%d0
    andi.l  #0xff,%d0
    move.l  %d0,-(%sp)
    move.l  %d5,-(%sp)
    jsr     cl_slab
    addq.l  #8,%sp
    adda.l  %d4,%a0
    movea.l %a0,%a1                     | a1 = the source record
    movea.l %a2,%a0
    move.l  %d2,%d0
    jsr     cl_same
    tst.l   %d0
    bne.w   sl_none                     | edited since: the plain summary
    moveq   #0,%d0
    cmpi.l  #8,%d2
    scc     %d0
    move.l  %d0,-(%sp)
    move.l  %a2,-(%sp)
    jsr     cl_classify
    addq.l  #8,%sp
    move.l  %d3,%d1
    andi.l  #0xff,%d1
    addq.l  #1,%d1                      | slot number
    addi.l  #'A',%d5                    | bank letter
    subq.l  #1,%d0
    beq.b   sl_lck
    bcs.b   sl_emp
    moveq   #0,%d1
    move.l  4(%a2),-(%sp)
    move.l  (%a2),%d0
    bsr.w   cl_popc
    move.l  (%sp)+,%d0
    bsr.w   cl_popc
    move.l  %d1,-(%sp)                  | trig count
    move.l  %d3,%d1
    andi.l  #0xff,%d1
    addq.l  #1,%d1
    move.l  %d1,-(%sp)
    move.l  %d5,-(%sp)
    pea     cl_fmt_srct
    bra.b   sl_fmt
sl_lck:
    move.l  %d1,-(%sp)
    movea.l %a2,%a0
    move.l  %d2,%d0
    jsr     cl_nlocks                   | its locks
    move.l  (%sp)+,%d1
    move.l  %d0,-(%sp)
    move.l  %d1,-(%sp)
    move.l  %d5,-(%sp)
    pea     cl_fmt_srcl
    bra.b   sl_fmt
sl_emp:
    clr.l   -(%sp)
    move.l  %d1,-(%sp)
    move.l  %d5,-(%sp)
    pea     cl_fmt_srce
sl_fmt:
    pea     cl_buf
    jsr     SPRINTF
    lea     20(%sp),%sp
    lea     cl_buf,%a0
    bra.b   sl_out
sl_saved:
    move.l  %d2,%d0
    move.l  #TRAC_A,%d1
    muls.l  %d1,%d0
    movea.l #SAVED_BASE,%a1
    adda.l  %d0,%a1                     | a1 = the saved sequence
    movea.l %a2,%a0
    move.l  %d2,%d0
    jsr     cl_same
    tst.l   %d0
    bne.b   sl_none
    lea     cl_s_ttrk,%a0               | "TEMP TRK" (the author, 2026-11-26; was TEMP SAVE, SAVED TRK)
    bra.b   sl_out
sl_none:
    suba.l  %a0,%a0
sl_out:
    movem.l (%sp),%d2-%d5/%a2
    lea     20(%sp),%sp
    rts

| cl_same (a0, a1 = two records of track d0) -> d0 = 0 when equal, their length / scale bytes
| aside (a load writes the resolved ones). Uses d1/a0/a1; keeps d2-d7/a2-a6.
cl_same:
    lea     -8(%sp),%sp
    movem.l %d2-%d3,(%sp)
    cmpi.l  #8,%d0
    bcc.b   cs_m
|   audio: the record but its length / scale bytes (+0x50) and +0x899, the one byte the bank file never holds
|   (TRAC 0x922 - 9 = 2329 B on the card, 0x91a = 2330 in RAM): not sequence data, written at run time on the
|   unit (the user, 2026-11-05: a card reload of a saved pattern kept its "x")
    moveq   #0x50,%d0
    jsr     cl_cmpw
    tst.l   %d0
    bne.b   cs_out
    addq.l  #2,%a0
    addq.l  #2,%a1
    move.l  #0x898-0x52,%d0
    jsr     cl_cmpw
    tst.l   %d0
    bne.b   cs_out
    move.b  (%a0),%d0
    cmp.b   (%a1),%d0
    bne.b   cs_ne
    addq.l  #2,%a0                      | +0x898 compared, +0x899 skipped
    addq.l  #2,%a1
    move.l  #TRAC_A-0x89a,%d0
    jsr     cl_cmpw
    bra.b   cs_out
cs_ne:
    moveq   #1,%d0
    bra.b   cs_out
cs_m:
    move.l  #TRAC_M,%d3                 | MIDI: every byte is on the card (MTRA 0x8b9 - 9 = 0x8b0)
    moveq   #0x28,%d2
    move.l  %d2,%d0
    jsr     cl_cmpw
    tst.l   %d0
    bne.b   cs_out
    addq.l  #2,%a0
    addq.l  #2,%a1
    move.l  %d3,%d0
    sub.l   %d2,%d0
    subq.l  #2,%d0
    jsr     cl_cmpw
cs_out:
    movem.l (%sp),%d2-%d3
    lea     8(%sp),%sp
    rts

| d1 += number of set bits in d0 (uses d0, a1)
cl_popc:
    tst.l   %d0
    beq.b   pc_out
    movea.l %d0,%a1
    subq.l  #1,%d0
    move.l  %a1,-(%sp)
    and.l   (%sp)+,%d0                  | clear the lowest set bit
    addq.l  #1,%d1
    bra.b   cl_popc
pc_out:
    rts

| ================================================================ the Clyps grid (LED slot 0)
| no args: stock calls it from 0x4007e998 / its rebuilds. Per slot of the shown bank, first match
| (the user, 2026-11-04):
|   yellow, flashing   the active track's cued sequence (cl_blink: off half of every period)
|   red / yellow       the arrows on the highlight or on the select box (CLYPS 2: red, a 3-tick yellow flick at the on edge)
|   yellow             the arrows elsewhere (always shown, CLYPS 2)
|   red                the pattern you are on (it wins over the select box, CLYPS 2)
|   dim red            the select box: where what the track plays was loaded from (cl_srccode; CLYPS 2: steady, level 7)
|   green 15 / 7       a slot with sample/note trigs / other data only; off = empty
cl_paint:
    lea     -36(%sp),%sp
    movem.l %d2-%d6/%a2-%a5,(%sp)
    lea     LED_BRI,%a3
    lea     LED_ON,%a4
    lea     LED_OFF,%a5
    jsr     cl_hstate
    move.l  %d0,%d6                     | (cp_pview: bit 3 = the originals' view)
    btst    #1,%d0
    bne.w   cp_pview                    | the [PTN]+[BANK] chord held: the pattern view
    btst    #3,%d0
    bne.w   cp_pview                    | CLYPS 2: [FUNC]+[PTN] held -- the same, as the originals have them
    jsr     cl_trk
    add.l   %d0,%d0
    lea     cl_cue,%a0
    moveq   #0,%d1                      | (CL30: d1 -- a moveq #0,%d0 here read track 1's cue for every track, so
    move.w  (%a0,%d0.l),%d1             | on T2-T16 a cued slot was painted green under cl_blink's yellow flash: the
    movea.l %d1,%a2                     | user's red / green) a2 = the active track's cue (0xffff = none)
    jsr     cl_srccode
    move.l  %d0,%d5                     | d5 = its sequence's slot
    moveq   #0,%d6
    move.b  cl_bank,%d6
    lsl.l   #8,%d6
    move.b  cl_cur,%d6                  | d6 = the arrows (always shown, in the bank viewed)
    moveq   #0,%d2
cp_lp:
    lea     LED_TBL,%a0
    move.l  (%a0,%d2.l*4),%d3           | d3 = red die, d4 = green die
    move.l  %d3,%d4
    addq.l  #1,%d4
    pea     15
    move.l  %d3,-(%sp)
    jsr     (%a3)
    move.l  %d4,(%sp)
    jsr     (%a3)                       | full brightness on both (half green is set below)
    addq.l  #8,%sp
    moveq   #0,%d0
    move.b  cl_bank,%d0
    lsl.l   #8,%d0
    or.l    %d2,%d0                     | d0 = this slot
    cmp.l   %a2,%d0
    beq.w   cp_cue                      | cued: yellow / off (the clock's on phase)
    cmp.l   %d6,%d0
    bne.b   cp_nps
    cmp.l   %d5,%d0
    beq.b   cp_ry                       | the arrows on the select box: red / yellow
    move.b  cl_bank,%d1
    cmp.b   PLAY_BANK,%d1
    bne.w   cp_yellow
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    cmp.l   %d2,%d1
    bne.w   cp_yellow                   | elsewhere: solid yellow
cp_ry:
    tst.b   cl_rph                      | ... on the highlight / the select box: red with a yellow flick
    bne.w   cp_yellow
    bra.w   cp_red
cp_nps:
    move.b  cl_bank,%d1                 | the highlight wins over the select box (the author): solid red
    cmp.b   PLAY_BANK,%d1
    bne.b   cp_nhl
    moveq   #0,%d1
    move.b  ACT_PAT,%d1
    cmp.l   %d2,%d1
    beq.w   cp_red
cp_nhl:
    cmp.l   %d5,%d0
    bne.b   cp_nsel
    pea     7                           | the select box: dim red, steady (the trigless locks' dim green level)
    move.l  %d3,-(%sp)
    jsr     (%a3)
    move.l  %d3,(%sp)
    jsr     (%a4)
    move.l  %d4,(%sp)
    jsr     (%a5)
    addq.l  #8,%sp
    bra.w   cp_next
cp_nsel:
    move.b  cl_bank,%d0
    cmp.b   PLAY_BANK,%d0
    bne.b   cp_green
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d2,%d0
    bne.b   cp_green
cp_red:
    move.l  %d3,-(%sp)                  | red: the pattern you are on / the track's sequence
    jsr     (%a4)
    move.l  %d4,(%sp)
    jsr     (%a5)
    addq.l  #4,%sp
    bra.w   cp_next
cp_cue:
    tst.b   cl_cph
    bne.b   cp_yellow
cp_dark:
    move.l  %d3,-(%sp)                  | both dies off (a blink's off phase)
    jsr     (%a5)
    move.l  %d4,(%sp)
    jsr     (%a5)
    addq.l  #4,%sp
    bra.w   cp_next
cp_yellow:
    move.l  %d3,-(%sp)                  | yellow: red + green
    jsr     (%a4)
    move.l  %d4,(%sp)
    jsr     (%a4)
    addq.l  #4,%sp
    bra.w   cp_next
cp_green:
    move.l  %d3,-(%sp)
    jsr     (%a5)                       | red off
    addq.l  #4,%sp
    lea     cl_cls,%a0
    moveq   #0,%d0
    move.b  (%a0,%d2.l),%d0
    beq.b   cp_off
    moveq   #15,%d1
    subq.l  #2,%d0
    beq.b   cp_bri
    moveq   #7,%d1                      | half: stock's dim level
cp_bri:
    move.l  %d1,-(%sp)
    move.l  %d4,-(%sp)
    jsr     (%a3)
    move.l  %d4,(%sp)
    jsr     (%a4)
    addq.l  #8,%sp
    bra.b   cp_next
cp_off:
    move.l  %d4,-(%sp)
    jsr     (%a5)
    addq.l  #4,%sp
cp_next:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.w   cp_lp
cp_done:
    movem.l (%sp),%d2-%d6/%a2-%a5
    lea     36(%sp),%sp
    rts
| the pattern view (the user, 2026-10-30: with [PTN]+[BANK] held, whichever came first; CLYPS 2: [FUNC]+[PTN] too,
| d6 bit 3, with the originals' data -- cl_snaphas): the shown bank's patterns (CL41, the user 2026-11-21: was the playing bank's) as stock's [PTN] view lights them --
| your pattern red, a cued one yellow, those with data green (stock's own test PAT_HASDATA), empty off
cp_pview:
    moveq   #0,%d5
    move.b  cl_bank,%d5                 | d5 = the bank shown
    moveq   #0,%d2
pv_lp:
    lea     LED_TBL,%a0
    move.l  (%a0,%d2.l*4),%d3
    move.l  %d3,%d4
    addq.l  #1,%d4
    pea     15
    move.l  %d3,-(%sp)
    jsr     (%a3)
    move.l  %d4,(%sp)
    jsr     (%a3)
    addq.l  #8,%sp
    moveq   #0,%d0
    move.b  ACT_PAT,%d0
    cmp.l   %d2,%d0
    bne.b   pv_cue
    cmp.b   PLAY_BANK,%d5
    bne.b   pv_cue
    move.l  %d3,-(%sp)                  | red
    jsr     (%a4)
    move.l  %d4,(%sp)
    jsr     (%a5)
    addq.l  #4,%sp
    bra.b   pv_next
pv_cue:
    tst.l   RUNNING
    beq.b   pv_data
    move.b  PEND_BANK,%d0
    cmp.b   %d5,%d0
    bne.b   pv_data
    moveq   #0,%d0
    move.b  PEND_PAT,%d0
    cmp.l   %d2,%d0
    bne.b   pv_data
    lea     (%a4),%a0                   | yellow / off on the clock (CLYPS 2)
    tst.b   cl_cph
    bne.b   pv_y
    lea     (%a5),%a0
pv_y:
    move.l  %a0,-(%sp)
    move.l  %d3,-(%sp)
    jsr     (%a0)
    move.l  %d4,(%sp)
    movea.l 4(%sp),%a0
    jsr     (%a0)
    addq.l  #8,%sp
    bra.b   pv_next
pv_data:
    move.l  %d3,-(%sp)
    jsr     (%a5)                       | red off
    addq.l  #4,%sp
    btst    #3,%d6
    beq.b   pv_live
    move.l  %d5,%d0
    move.l  %d2,%d1
    jsr     cl_snaphas                  | CLYPS 2: the original has trigs
    bra.b   pv_have
pv_live:
    move.l  %d5,-(%sp)
    move.l  %d2,-(%sp)
    jsr     PAT_HASDATA
    addq.l  #8,%sp
pv_have:
    move.l  %d4,-(%sp)
    lea     LED_OFF,%a0
    tst.l   %d0
    beq.b   pv_g
    lea     LED_ON,%a0
pv_g:
    jsr     (%a0)
    addq.l  #4,%sp
pv_next:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.w   pv_lp
    bra.w   cp_done

| ================================================================ names on the card (worker task)
    DRAMSEC
| cl_cpath(dst, n 0..15, ext): "<set>/<project>/clypsNN.ext" into dst
cl_cpath:
    move.l  12(%sp),-(%sp)              | ext
    move.l  12(%sp),%d0
    addq.l  #1,%d0
    move.l  %d0,-(%sp)                  | NN
    clr.l   -(%sp)
    clr.l   -(%sp)
    jsr     PROJDIR
    addq.l  #8,%sp
    move.l  %d0,-(%sp)                  | the project folder
    pea     cl_fmt_cpath
    move.l  20(%sp),-(%sp)              | dst
    jsr     SPRINTF
    lea     20(%sp),%sp
    rts

| cl_nwrite(n): bank n's names -> clypsNN.work (errors ignored)
cl_nwrite:
    lea     -152(%sp),%sp               | 0 handle (24), 24 path (128)
    pea     cl_s_work
    move.l  160(%sp),-(%sp)
    pea     32(%sp)
    jsr     cl_cpath
    lea     12(%sp),%sp
    pea     FBUFSZ
    pea     FBUF
    pea     S_W
    pea     36(%sp)                     | path
    pea     16(%sp)                     | handle
    jsr     FOPEN
    lea     20(%sp),%sp
    tst.l   %d0
    ble.b   nw_out
    pea     8
    pea     cl_nfhdr
    pea     8(%sp)
    jsr     FWRITE
    lea     12(%sp),%sp
    move.l  156(%sp),%d0
    move.l  #256*NAME_W,%d1
    muls.l  %d1,%d0
    addi.l  #NAMES,%d0
    pea     256*NAME_W
    move.l  %d0,-(%sp)
    pea     8(%sp)
    jsr     FWRITE
    lea     12(%sp),%sp
    pea     (%sp)
    jsr     FCLOSE
    addq.l  #4,%sp
nw_out:
    lea     152(%sp),%sp
    rts

| cl_nread(n): clypsNN.work -> bank n's names; missing, the wrong size or a bad header -> none
cl_nread:
    lea     -160(%sp),%sp               | 0 handle (24), 24 path (128), 152 header (8)
    move.l  164(%sp),%d0
    move.l  #256*NAME_W,%d1
    muls.l  %d1,%d0
    addi.l  #NAMES,%d0
    move.l  %d0,-(%sp)                  | the bank's names (kept at 0(sp) below: offsets + 4)
    movea.l %d0,%a0                     | none, until the file says otherwise
    move.l  #256*NAME_W/4,%d0
rd_clr:
    clr.l   (%a0)+
    subq.l  #1,%d0
    bne.b   rd_clr
    pea     cl_s_work
    move.l  172(%sp),-(%sp)
    pea     36(%sp)
    jsr     cl_cpath
    lea     12(%sp),%sp
    pea     FBUFSZ
    pea     FBUF
    pea     S_R
    pea     40(%sp)
    pea     20(%sp)
    jsr     FOPEN
    lea     20(%sp),%sp
    tst.l   %d0
    ble.w   rd_out
    move.l  4(%sp),-(%sp)               | size(fd) must be exactly NF_SIZE
    movea.l FS_SIZE,%a0
    jsr     (%a0)
    addq.l  #4,%sp
    cmpi.l  #NF_SIZE,%d0
    bne.b   rd_close
    pea     8
    pea     160(%sp)
    pea     12(%sp)
    jsr     FREAD
    lea     12(%sp),%sp
    cmpi.l  #1,%d0
    bne.b   rd_close
    move.l  156(%sp),%d0
    cmpi.l  #0x434c5950,%d0             | "CLYP"
    bne.b   rd_close
    move.l  160(%sp),%d0
    cmpi.l  #0x00010100,%d0             | version 1, 256 names
    bne.b   rd_close
    pea     256*NAME_W
    move.l  4(%sp),-(%sp)
    pea     12(%sp)
    jsr     FREAD
    lea     12(%sp),%sp
    cmpi.l  #1,%d0
    beq.b   rd_term
    movea.l (%sp),%a0                   | a short read: none after all
    move.l  #256*NAME_W/4,%d0
rd_clr2:
    clr.l   (%a0)+
    subq.l  #1,%d0
    bne.b   rd_clr2
rd_term:
    movea.l (%sp),%a0                   | every name ends within its 10 bytes
    moveq   #0,%d0
    move.w  #256,%d0
rd_t:
    clr.b   NAME_W-1(%a0)
    lea     NAME_W(%a0),%a0
    subq.l  #1,%d0
    bne.b   rd_t
rd_close:
    pea     4(%sp)
    jsr     FCLOSE
    addq.l  #4,%sp
rd_out:
    lea     164(%sp),%sp
    rts

| cl_ncopy(n, from_ext, to_ext): clypsNN.from -> clypsNN.to; the source missing -> the destination is
| removed too, so .work and .strd stay mirrors of stock's own (errors ignored)
cl_ncopy:
    lea     -256(%sp),%sp               | 0 src path (128), 128 dst path (128)
    move.l  264(%sp),-(%sp)
    move.l  264(%sp),-(%sp)
    pea     8(%sp)
    jsr     cl_cpath                    | src
    lea     12(%sp),%sp
    move.l  268(%sp),-(%sp)
    move.l  264(%sp),-(%sp)
    pea     136(%sp)
    jsr     cl_cpath                    | dst
    lea     12(%sp),%sp
    clr.l   -(%sp)
    pea     4(%sp)
    pea     136(%sp)
    jsr     FCOPY
    lea     12(%sp),%sp
    cmpi.l  #-12,%d0
    bne.b   nc_out
    pea     128(%sp)
    movea.l FS_UNLINK,%a0
    jsr     (%a0)
    addq.l  #4,%sp
nc_out:
    lea     256(%sp),%sp
    rts

| cl_ncopy_mask(mask, from, to)
cl_ncopy_mask:
    move.l  %d2,-(%sp)
    moveq   #0,%d2
cm_l:
    move.l  8(%sp),%d0
    btst    %d2,%d0
    beq.b   cm_n
    move.l  16(%sp),-(%sp)
    move.l  16(%sp),-(%sp)
    move.l  %d2,-(%sp)
    jsr     cl_ncopy
    lea     12(%sp),%sp
cm_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   cm_l
    move.l  (%sp)+,%d2
    rts

| the loader's return (cl_ldexit): the names of the banks just read -- all 16 on a project load (the
| power-on resume reads every bank but the current one from the card; its names come from its
| clypsNN.work too)
cl_nload_all:
    tst.b   cl_namesok
    beq.b   na_out
    move.l  %d2,-(%sp)
    moveq   #0,%d2
na_l:
    moveq   #0,%d0
    move.w  cl_ldmask,%d0
    tst.b   cl_ldproj                   | a project load: all 16 (the power-on resume's current bank comes from the
    bne.b   na_rd                       | SRAM mirror, its names from its file); else (CLYPS 2) only the banks read
    btst    %d2,%d0
    beq.b   na_n
na_rd:
    move.l  %d2,-(%sp)
    jsr     cl_nread
    addq.l  #4,%sp
    move.l  %d2,%d0                     | ... and they are its names as loaded (ORIG restores them; the
    move.l  #256*NAME_W,%d1             | user, 2026-11-06: garbage names after ORIG loads)
    muls.l  %d1,%d0
    pea     256*NAME_W
    movea.l #NAMES,%a0
    pea     (%a0,%d0.l)
    movea.l #NAMESNAP,%a0
    pea     (%a0,%d0.l)
    jsr     MEMCPY
    lea     12(%sp),%sp
na_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   na_l
    move.l  (%sp)+,%d2
na_out:
    rts

| ---- the hooks (each replays what it replaced; its own registers saved around the work)
| 0x400919d6, the bank writer's common exit (`move.l d2,d0 ; movem.l -324(fp),d2-d7/a2-a5`):
| bankNN.work were written for the mask fp@(12) -> clypsNN.work too, unless nothing was written
| (mask 0, d2 -53 outside a project, -7 no project folder)
cl_hwrite:
    lea     -56(%sp),%sp
    movem.l %d0-%d7/%a0-%a5,(%sp)
    tst.b   cl_namesok
    beq.b   hw_done
    cmpi.l  #-53,%d2
    beq.b   hw_done
    cmpi.l  #-7,%d2
    beq.b   hw_done
    moveq   #0,%d3
    move.w  14(%fp),%d3                 | the mask
    beq.b   hw_done
    moveq   #0,%d2
hw_l:
    btst    %d2,%d3
    beq.b   hw_n
    move.l  %d2,-(%sp)
    jsr     cl_nwrite
    addq.l  #4,%sp
hw_n:
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   hw_l
hw_done:
    movem.l (%sp),%d0-%d7/%a0-%a5
    lea     56(%sp),%sp
    move.l  %d2,%d0
    movem.l -324(%fp),%d2-%d7/%a2-%a5
    jmp     0x400919de

| 0x4008f0a2, SAVE PROJECT's .work -> .strd copies (0x4008ee74) done: ours too
cl_hstorep:
    lea     -56(%sp),%sp
    movem.l %d0-%d7/%a0-%a5,(%sp)
    cmpi.l  #-53,%d2
    beq.b   sp_done
    pea     cl_s_strd
    pea     cl_s_work
    pea     0xffff
    jsr     cl_ncopy_mask
    lea     12(%sp),%sp
    jsr     cl_snapall                  | the originals = the project as saved (the user, 2026-11-02)
    jsr     cl_rfpost                   | C2-AI: the view follows
sp_done:
    movem.l (%sp),%d0-%d7/%a0-%a5
    lea     56(%sp),%sp
    move.l  %d2,%d0
    movem.l -560(%fp),%d2-%d7/%a2-%a5
    jmp     0x4008f0aa

| 0x40085078 `jsr 0x4000fa98(0xffff, 0)` in SAVE AS NEW (storage type 8), after all 16 banks went to the new
| project (0x400917c8, names with them: cl_hwrite) -> here: that call, then, while d2 > 0 (no error so far),
| the originals retaken -- the project as saved -- and no temp saves (C2-AH, the author, 2026-12-03)
cl_hsan:
    move.l  8(%sp),-(%sp)
    move.l  8(%sp),-(%sp)
    jsr     0x4000fa98
    addq.l  #8,%sp
    tst.l   %d2
    ble.b   sn_out
    jsr     cl_snapall
    jmp     cl_rfpost                   | C2-AI: the view follows (the x marks go)
sn_out:
    rts

| cl_rfpost (C2-AI, the author's OBCLYPS4 report: after SAVE TO NEW the x marks stayed until a key redrew the view):
| an originals retake on the storage task (SAVE AS NEW, SAVE PROJECT, SAVE BANK) asks the sys task to refresh an open
| Clyps view -- cl_rfq, served at its loop tail (cl_uitail), and one type-0 message there (cl_dpost: a task's kernel
| post, as stock's own 0x400909d8 posts on that queue from this task). Uses d0-d1/a0-a1.
cl_rfpost:
    moveq   #1,%d0
    move.b  %d0,cl_rfq
    jmp     cl_dpost

| 0x4008f3ae, RELOAD PROJECT's .strd -> .work restore (0x4008f180) done: ours too
cl_hrestp:
    lea     -56(%sp),%sp
    movem.l %d0-%d7/%a0-%a5,(%sp)
    cmpi.l  #-53,%d2
    beq.b   rp_done
    pea     cl_s_work
    pea     cl_s_strd
    pea     0xffff
    jsr     cl_ncopy_mask
    lea     12(%sp),%sp
rp_done:
    movem.l (%sp),%d0-%d7/%a0-%a5
    lea     56(%sp),%sp
    move.l  %d2,%d0
    movem.l -560(%fp),%d2-%d7/%a2-%a5
    jmp     0x4008f3b6

| 0x4008ee66, SAVE BANK's copies (0x4008eda4, mask d6) done (`move.l d4,d0 ; movem.l (sp),...`)
cl_hstoreb:
    lea     -56(%sp),%sp
    movem.l %d0-%d7/%a0-%a5,(%sp)
    cmpi.l  #-53,%d4
    beq.b   sb_done
    pea     cl_s_strd
    pea     cl_s_work
    move.l  %d6,-(%sp)
    jsr     cl_ncopy_mask
    lea     12(%sp),%sp
    move.l  %d6,-(%sp)                  | the originals = those banks as saved (the user, 2026-11-02)
    jsr     cl_snapmask
    addq.l  #4,%sp
    jsr     cl_rfpost                   | C2-AI: the view follows
sb_done:
    movem.l (%sp),%d0-%d7/%a0-%a5
    lea     56(%sp),%sp
    move.l  %d4,%d0
    movem.l (%sp),%d2-%d7/%a2-%a6
    jmp     0x4008ee6c

| 0x4008f172, RELOAD BANK's restore (0x4008f0b0, mask d6) done
cl_hrestb:
    lea     -56(%sp),%sp
    movem.l %d0-%d7/%a0-%a5,(%sp)
    cmpi.l  #-53,%d4
    beq.b   rb_done
    pea     cl_s_work
    pea     cl_s_strd
    move.l  %d6,-(%sp)
    jsr     cl_ncopy_mask
    lea     12(%sp),%sp
rb_done:
    movem.l (%sp),%d0-%d7/%a0-%a5
    lea     56(%sp),%sp
    move.l  %d4,%d0
    movem.l (%sp),%d2-%d7/%a2-%a6
    jmp     0x4008f178

| 0x4008ed5e, DELETE PROJECT after its known files, before the folder goes: ours too (with its own
| helper, a1 = its context d5), or the folder would not be empty
cl_hdel:
    lea     -56(%sp),%sp
    movem.l %d0-%d7/%a0-%a5,(%sp)
    moveq   #0,%d2
hd_l:
    moveq   #0,%d3                      | .work, then .strd
hd_e:
    pea     cl_s_work
    tst.l   %d3
    beq.b   hd_w
    addq.l  #4,%sp
    pea     cl_s_strd
hd_w:
    move.l  %d2,%d0
    addq.l  #1,%d0
    move.l  %d0,-(%sp)
    pea     cl_fmt_cname
    pea     cl_tname
    jsr     SPRINTF
    lea     16(%sp),%sp
    pea     cl_tname
    movea.l %d5,%a1
    jsr     DEL_ONE
    addq.l  #4,%sp
    addq.l  #1,%d3
    cmpi.l  #2,%d3
    bne.b   hd_e
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   hd_l
    movem.l (%sp),%d0-%d7/%a0-%a5
    lea     56(%sp),%sp
    move.l  24(%sp),-(%sp)              | displaced
    move.l  32(%sp),-(%sp)
    jmp     0x4008ed66

| 0x400914de, EXPORT TO SET after the arrangements: ours too, not required (a4 set, d7 name, d6 cb)
cl_hexp:
    lea     -56(%sp),%sp
    movem.l %d0-%d7/%a0-%a5,(%sp)
    moveq   #0,%d2
he_l:
    moveq   #0,%d3
he_e:
    pea     cl_s_work
    tst.l   %d3
    beq.b   he_w
    addq.l  #4,%sp
    pea     cl_s_strd
he_w:
    move.l  %d2,%d0
    addq.l  #1,%d0
    move.l  %d0,-(%sp)
    pea     cl_fmt_cname
    pea     cl_tname
    jsr     SPRINTF
    lea     16(%sp),%sp
    move.l  %d6,-(%sp)                  | cb
    clr.l   -(%sp)                      | not required
    move.l  %d7,-(%sp)
    move.l  %a4,-(%sp)
    pea     cl_tname
    pea     cl_tname
    jsr     EXP_ONE
    lea     24(%sp),%sp
    addq.l  #1,%d3
    cmpi.l  #2,%d3
    bne.b   he_e
    addq.l  #1,%d2
    cmpi.l  #16,%d2
    bne.b   he_l
    movem.l (%sp),%d0-%d7/%a0-%a5
    lea     56(%sp),%sp
    move.l  %d6,-(%sp)                  | displaced
    pea     1
    jmp     0x400914e4

    DRAMSEC
    .ifdef CL_OCTABAM
    .include "remix.inc"                | octabam: Linked.include hands over clyps_reload.s's text
    .else
    .include "tools/clyps/clyps_reload.s"
    .endif

| ================================================================ data (both parts run from RAM)
    .align 2
cl_layer:   .long 0, cl_keys, cl_encs, 0, 0     | +16 is written -1 by the push

| key record: code, 0, press, release, hold, sub-map, 4 x 0, hold delay (w), repeat (w)
    .macro KREC code, press, rel, hold, dly=0, rep=0, sub=0
    .byte \code, 0
    .long \press, \rel, \hold, \sub, 0
    .short \dly, \rep
    .endm
cl_keys:
| ⚠️ Every record's hold delay / repeat MUST equal the base keymap's (T1 0x400bfc10) for that key.
| set_key_state appends a key's timer record to the repeat list 0x460d1660 at press when its
| delay is non-zero, and removes it at release only when the record it then holds has a non-zero
| delay. A key pressed under one layer and released under another (the chord's second key: our
| layer goes up inside its press handler) with differing delays leaves a stale entry, and that
| key's next press links the record to itself: the UI task loops forever (measured, emulator).
    .irp c, 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15
    KREC \c, cl_k_trig, 0, 0, 16, 0
    .endr
    .irp c, 0x10,0x11,0x12,0x13,0x14,0x15,0x16,0x17
    KREC \c, cl_k_track, cl_k_track, cl_k_track, 30, 0
    .endr
    KREC 0x33, cl_k_ud, 0, cl_k_ud, 15, 4
    KREC 0x20, cl_k_ud, 0, cl_k_ud, 15, 4
    KREC 0x34, cl_k_lr, 0, 0, 15, 6      | the other column, no repeat (the delay stays non-zero:
    KREC 0x21, cl_k_lr, 0, 0, 15, 6      | the add/remove rule above holds)
    KREC 0x31, cl_k_yes, 0, 0, 0, 0
    KREC 0x32, cl_k_no, 0, 0, 0, 0
    .irp c, 0x22,0x23,0x24,0x25,0x26
    KREC \c, cl_k_peek, cl_k_peek, cl_k_nop, 30, 0 | CL35: PLAYBACK / AMP / LFO / FX1 / FX2 held = a peek (T1's delay)
    .endr
    KREC 0x2e, cl_k_chord, cl_k_chord, cl_k_chord, 30, 0    | holds: stock's tap-eligible re-arm
    KREC 0x2f, cl_k_chord, cl_k_chord, cl_k_chord, 30, 0
    KREC 0x2d, cl_k_func, cl_k_func, 0, 0, 0, cl_fsub
    KREC 0x1b, cl_k_page, 0, 0, 0, 0     | [PAGE]: the original back ([FUNC]+[PAGE]: every track's)
    KREC 0x2a, cl_k_cue, cl_k_cue, 0, 0, 0, cl_csub    | [CUE]: the group (scope §1.9); delay 0 as T1's
    KREC 0x1f, cl_k_nop, 0, 0, 0, 0      | MKII [ARR] (T2 only, delay 0): nothing in Clyps -- its ARRANGER menu is the
                                        | MKI's [FUNC]+[BANK] with the arranger on, which never reaches stock in here
    .byte 0xff, 0
    .align 2
| [CUE]'s sub-map: chained after stock's 0x400bf2a0 (TRACK = cue, [YES], [TEMPO] = metronome, the
| scene keys 0x2b / 0x2c), it wins for the keys it lists. Delays 0, as stock's. The rest stay stock's.
cl_csub:    .long 0, cl_ckeys, 0, 0, 0
cl_ckeys:
    .irp c, 0x10,0x11,0x12,0x13,0x14,0x15,0x16,0x17
    KREC \c, cl_k_cuet, 0, 0, 0, 0       | [CUE]+TRACK: in / out of the group
    .endr
    KREC 0x31, cl_k_yes, 0, 0, 0, 0      | [CUE]+[YES]: the group's load, as [YES] (CL34, the user 2026-11-13; it
                                        | was nothing -- only to keep stock's cue action 0x400402ec out)
    .byte 0xff, 0
    .align 2
| [FUNC]'s sub-map. A key's sub-maps are not overridden by a higher layer but CHAINED: the rebuild
| (0x4003125c) appends each layer's sub-map for the key after the ones below, and the press links
| the chain at the end of the layer list (0x40031766), stock's FUNC sub-map 0x400bfa1e first. So
| ours comes after it and wins for the keys it lists (measured: without it, [FUNC]+[YES] reached
| stock's 0x4005e3d8). Delays as stock's sub-map; a key held across [FUNC]'s release keeps the
| record it was pressed with (0x400312e2). +12 / +16 are written by stock: RAM.
cl_fsub:    .long 0, cl_fkeys, 0, 0, 0
cl_fkeys:
    KREC 0x31, cl_k_yes, 0, 0, 0, 0      | [FUNC]+[YES]: nothing in Clyps
    KREC 0x32, cl_k_no, 0, 0, 0, 0       | [FUNC]+[NO]: nothing in Clyps
    .irp c, 0x22,0x23,0x24,0x25,0x26
    KREC \c, cl_k_fpeek, cl_k_fpeek, cl_k_nop, 30, 0 | CL36: [FUNC] + a page key = SETUP <-> page 1, peeked (stock's delay 30)
    .endr
    KREC 0x2a, cl_k_nop, 0, 0, 0, 0      | [FUNC]+[CUE]: nothing in Clyps (stock's Part reload 0x4005e038; CL34, the user
                                        | 2026-11-13; delay 0 as stock's)
    KREC 0x1b, cl_k_page, 0, 0, 0, 0     | [FUNC]+[PAGE] restore all
    KREC 0x33, cl_k_ud, 0, cl_k_ud, 15, 4
    KREC 0x20, cl_k_ud, 0, cl_k_ud, 15, 4
    KREC 0x34, cl_k_lr, 0, 0, 15, 5
    KREC 0x21, cl_k_lr, 0, 0, 15, 5
    KREC 0x2e, cl_k_chord, cl_k_chord, 0, 0, 0
    KREC 0x2f, cl_k_chord, cl_k_chord, 0, 0, 0
    KREC 0x1f, cl_k_nop, 0, 0, 0, 0      | MKII [FUNC]+[ARR] (0x400bfa32 only): nothing in Clyps -- stock's ARRANGEMENT
                                        | mode toggle 0x40061010 = the MKI's [FUNC]+[PTN], ours above (cl_gate checks the
                                        | arranger only at the open; the user, 2026-11-30)
|   no TRACK keys here: [FUNC]+TRACK is stock's mute (0x40083dfc, its FUNC sub-map), in Clyps too
|   (the user, 2026-10-29). Same delays (0), so a TRACK held across [FUNC] leaves no stale timer.
|   no [MIDI] (0x35) either: [FUNC]+[MIDI] = stock's Parts menu (0x4002e7c8), opening over Clyps
|   (the user, 2026-10-29; PRIO 0).
    .byte 0xff, 0
    .align 2

| encoder records (22 B): id, 0, handler 0 = locked (stock lists do the same)
cl_encs:
    .irp e, 0,1,2,3,4,5,6
    .byte \e, 0
    .long 0, 0, 0, 0, 0
    .endr
    .byte 0xff, 0
    .align 2

| LED layer: {next, records}; record {slot, paint, tick, period, pad}, ended by -1
cl_led:     .long 0, cl_ledrec
cl_ledrec:  .long 0, cl_paint, cl_blink
            .byte CL_BLINK, 0
            .long -1                    | (CL29, the user: the page LEDs are stock's in Clyps too)
            .align 2

cl_win:     .long 0
cl_pq:      .long -1                    | CL46: stock's cued pattern as cl_draw last saw it (cl_pcue, -1: none): its text blinks
cl_pcq:     .short 0xffff               | CL39: stock's cued pattern as cl_cblink last saw it (cl_pcue, 0xffff: none)
cl_dmsg:    .byte 0, 0                  | CL39b: the type-0 sys message (cl_dpost: its tail only)
cl_drq:     .byte 0                     | CL39b: the UI tick asks the sys task for a redraw (cl_dreq -> cl_uitail)
cl_dpend:   .byte 0                     | CL39c: its message is posted, the tail has not run yet
            .short 0
cl_gmask:   .long 0                    | the painters' group test (cl_gupd): 0 = none, else 0x10000 | members
cl_tabsig:  .long 0                     | the tabs' last group / active / side (cl_tabhook)
cl_xc:      .fill 16, 4, 0xffffffff     | cl_exec: each target's code (pass 1), -1 = none
cl_xany:    .byte 0                     | ... one of them loads (not a restore): all cued
            .byte 0
cl_fcode:   .short 0                    | the load confirmation's slot: bank << 8 | slot (cl_exec -> cl_draw)
cl_pclose:  .byte 0                     | a project load: close Clyps at the UI tail
            .byte 0
cl_grp:     .short 0                    | the group's members: bit t, MIDI 8..15 (scope §1.9)
cl_gsave:   .short 0                    | C2-T: the members remembered across hiding / closing Clyps (a project load: 0)
cl_cuon:    .byte 0                     | ... the Multi showed at [CUE]'s press
cl_cuact:   .byte 0                     | ... something was pressed while [CUE] was held
cl_cuht:    .byte 0                     | ... UI ticks it has been held (cl_uitick)
cl_rfq:     .byte 0                     | CLYPS 2: a card landing asks the UI tail for a refresh
cl_rph:     .byte 0                     | CLYPS 2: the blink clock's yellow flick (the arrows' red / yellow: 3 ticks)
cl_nold:    .space NAME_W               | CLYPS 2: cl_nsame's name before
cl_ldproj:  .byte 0                     | CLYPS 2: the bank load running is a project load (cl_projload)
cl_lrq:     .byte 0                     | CLYPS 2: the clock changed phase: the grid repainted at the UI tail
cl_uok:     .byte 0                     | CLYPS 2: an undo is there (set cl_uidx) ...
cl_undop:   .byte 0                     | ... its landing is on its way: the provenance after it (cl_upset)
cl_uidx:    .byte 0                     | ... the committed set (the other is the spare cl_usave fills)
cl_unew:    .byte 0                     | ... the spare holds a candidate
cl_uredo:   .byte 0                     | ... the next [FUNC]+[NO] is a redo (it toggles)
cl_uchg:    .byte 0                     | ... and its load changed something (cl_ucommit)
            .align 2
cl_upset:   .long 0
cl_cuh:     .byte 0                     | [CUE] held (our own press / release record)
cl_gn:      .byte 0                     | cl_gord's entries
cl_gpre:    .byte 0                     | the track (0..15) you were on when the group began
cl_gord:    .space 16                   | the group's members in add order, newest last (cl_k_cuet)
cl_glast:   .byte 0xff, 0xff            | 2026-12-05: the member last active while the Multi showed -- audio, MIDI
                                        | (0xff: none; cl_grest)
cl_open:    .byte 0
cl_sbank:   .byte 0                     | the select box's bank (cl_cur its slot, 16 = ORIG)
cl_bank:    .byte 0
cl_cur:     .byte 0
cl_fn:      .byte 0                     | [FUNC] held (our own press/release record)
cl_lastt:   .byte 0                     | the track (0..15, MIDI 8..15) at the last cl_refresh
cl_flk:     .byte 0                     | the load confirmation: UI ticks left (0 = none)
cl_fph:     .byte 0                     | ... its phase: 1 = inverted
cl_fcnt:    .byte 0                     | ... ticks left in this phase
cl_ptpop:   .byte 0                     | stock's [PTN] overlay taken down for the chord (cl_k_chord)
cl_fptpop:  .byte 0                     | CLYPS 2: ... and for [FUNC]+[PTN] (cl_k_func)
cl_hdrst:   .byte 0                     | the header was drawn for this cl_hstate
cl_bkdef:   .byte 0                     | a [BANK] press outside Clyps was deferred (SELECT BANK on release)
cl_ptfwd:   .byte 0                     | a [PTN] pressed in Clyps: its events go to stock's handler
cl_bkfwd:   .byte 0                     | a [BANK] pressed in Clyps: stock's gesture, ours to finish
cl_bkused:  .byte 0                     | ... the arrows paged during it: no SELECT BANK on release
cl_nproj:   .byte 0                     | project loads seen (the emulator gate reads it)
cl_tsw:     .byte 0                     | C2-AE: TRACK keys (bit = key & 7) whose press a [PTN] / [BANK] reload took
cl_trl:     .byte 0                     | CL44: the TRACK key held was a card reload (its flash outlives the key)
cl_hov:     .byte 0                     | CL44b: the header while the execute flash runs (HOV_*; 0: as usual)
cl_hovt:    .byte 0                     | ... its track (0..15), 0xff: several (MULTI)
cl_hovk:    .byte 0                     | CL45: ... UI ticks left (no toast)
cl_hovb:    .byte 0                     | CL45: ... bound to the toast up (cl_hsetb)
cl_hovh:    .byte 0                     | CL45: ... the keys held when it was set (cl_hkeys)
            .align 2
cl_hovc:    .long 0                     | CL45: ... the bound toast's countdown, as last seen less one
            .align 2
cl_cls:     .space 16
| the valid marks: inside the loaded image, so every boot's depack zeroes them (the buffers they
| describe are not)
cl_lastp:   .short 0xffff               | the pattern you were on at the last redraw (cl_uitail)
cl_lasth:   .short 0                    | CL42: the pattern you were on at the last UI tail (CLYPS 2: the undo's reset)
cl_magic:   .long CL_MAGIC              | the DRAM part is in place (the boot loader put it there)
cl_svalid:  .space 16                   | per track: a saved sequence is held
            .align 2
cl_bxt:     .space 4096                 | CL47: per (bank, pattern, track) the select box's slot (cl_bxrec)
cl_namesok: .byte 0                     | the names are cleared (at the first project load) and usable
            .align 2
cl_nedit:   .long 0                     | the name being edited (its index)
cl_nbuf:    .space NAME_W               | the editor's scratch copy
            .align 2
cl_snapok:  .short 0                    | bit b: bank b's load snapshot (its originals) is valid
cl_cvok:    .space 32                   | bit (bank * 16 + pattern): Clyps converted it NORMAL -> PER TRACK (CVSAVE)
cl_shok:    .space 128                  | bit ((bank * 4 + Part) * 16 + t): t's slice of that Part is kept in SHADOW (CL29)
cl_ldmask:  .short 0                    | the masked loader in progress: its banks
cl_ldret:   .long 0                     | ... and its caller's return address
cl_buf:     .space 32

| the tick's state: in the ROM part, beside the code that writes it
    ROMSEC
    .align 2
cl_src:     .space 32                   | per track: (bank, pattern) the sequence came from
cl_home:    .fill 32, 1, 0xff           | per track: the playing (bank, pattern) at that load
cl_cue:     .fill 16, 2, 0xffff         | per track: the cued (bank<<8 | pattern), 0xffff = none
cl_cueh:    .fill 16, 2, 0xffff         | per track: the playing (bank<<8 | pattern) it aims at
cl_arm:     .space 16                   | per track: the gate has passed; waiting for a window start
cl_cuef:    .space 16                   | per track: the cue is FULL (its machine / FX too)
cl_inst:    .space 16                   | per track: the cue's kind (CL25): 0 cued, 1 in place, 2 DIRECT JUMP on
cl_tgr2:    .byte 0                     | cl_togland: the landing changes the pattern's rate
cl_cdk:     .space 16                   | per track: the kind of a wrap landing whose conditions wait (cl_cdo)
            .align 2
cl_cdm:     .short 0                    | ... the tracks
            .align 2
cl_T:       .long 0                     | running ticks since PLAY (cl_land; 0 while stopped)
cl_Tres:    .long 0                     | ... at the last reset of every track's trig conditions (cl_creset)
            .align 2
cl_fxm:     .short 0                    | tracks whose reload is fixed up on the next tick (cl_fixup)
cl_fxv:     .space 16                   | ... the value
cl_cph:     .byte 0                     | the blink clock's on phase (CLYPS 2: the cued text and the flashing LEDs, cl_cblink)
cl_pk:      .byte 0                     | CL35: the page keys held for a peek (bit k = 0x22 + k)
cl_pkw:     .byte 0                     | CL36: a peek released inside the double-tap window, the return pending
cl_wassu:   .byte 0                     | CL36: SETUP was open when Clyps opened (its WIN_NEW closed it): the peek reopens it
cl_bt:      .byte 0                     | CL34: cl_cblink's tick within its 30-tick (0.5 s) period
            .align 2
cl_pre:     .space 32                   | per track: its pre-select arrows (cl_psave / cl_pload; 0 = none)
cl_cq:      .long -1                    | CL34: the active track's cued slot, as cl_draw last saw it (cl_cueslot)
cl_hidw:    .long 0                     | CL37: the SETUP window hidden under Clyps' (cl_hideunder)
            .align 2
cl_ptngo:   .byte 0                     | 0x80 | N: a pattern reload finished, go to pattern N (cl_ptnswitch)
cl_wpart:   .byte 0                     | the rest of a Part changed (cl_slrest, a card pattern): its whole mirror
cl_wslab:   .byte 0                     | a NORMAL -> PER TRACK conversion: the mirror owes the whole slab
cl_wdiff:   .byte 0                     | a whole-pattern restore: the mirror gets only what differs (cl_postmask)
cl_bat:     .byte 0                     | a batch of loads is running (cl_bbeg / cl_bend): immediate posts wait
    .align 2
cl_batm:    .long 0                     | ... the tracks they owe (cl_postmask at cl_bend)
cl_postf:   .space 16                   | per track: a FULL landing the UI side owes (cl_postpart)
cl_postm:   .space 8                    | per audio track: ... and its machine changed
cl_pwhole:  .byte 0                     | ORIG PTN/PART pending: the first landing copies cl_slR too
            .align 2
cl_post:    .short 0                    | tracks whose landing the UI side has not followed up yet
cl_nq:      .byte 0                     | cues pending (the tick's fast path)
            .align 2
cl_tog:     .short 0                    | tracks landing TOGETHER (a pattern reload / restore of the pattern you
                                        | are on, or a NORMAL track reload changing the pattern's rate)
cl_togr:    .byte 0                     | ... and the landing changes the pattern's own rate: every track and
                                        | the master re-phased (RELOAD's rt3_all / rl_rephase)
cl_togs:    .byte 0                     | ... their source kind (SRC_CARD / SRC_ORIG): its slab has the new trailer
cl_togp:    .byte 0                     | ... a whole pattern: its trailer lands first (cl_togpre)
    .balign 2
cl_ldm:     .short 0                    | C2-AE: the tracks loads changed since cleared (lo_go)
cl_ctoast:  .byte 0                     | a card reload landed: its toast at the UI tail (the user, 2026-11-08)
cl_noskip:  .byte 0                     | arming: load even what already plays (a pattern whose Part link changes)
cl_lnkp:    .byte 0                     | a landing changed the Part link: stock's whole-Part apply owed (cl_uitail)
cl_lnkon:   .byte 0                     | ... and is landing now: machine changes judged against cl_oldlnk's Part
cl_oldlnk:  .byte 0                     | ... the link that was sounding
cl_fsame:   .byte 0                     | cl_fullone: this slice is already the source's (nothing to publish)
cl_sptg:    .byte 0                     | C2-AE: cl_sppub called for a sounding trig (an audio voice re-reads at it)
cl_spn:     .byte 0                     | a landed slice waits for its step (cl_spdo)
cl_parm:    .byte 0                     | C2-Q: a pattern change -- the marked tracks' publishes to arm (cl_parmall)
    .even
cl_fdirty:  .short 0                    | ... the tracks whose sound Clyps published itself (bit t, MIDI 8..15)
cl_cxn:     .long 0                     | C2-AC: cues cl_exec's targets lost to a press of what plays already ...
cl_cxq:     .long 0                     | ... and loads it made
cl_ucm:     .short 0                    | C2-AB: the tracks the undo candidate's load cued (cl_cueload, cl_ucommit)
cl_uwq:     .short 0xffff               | ... a switch load on its way: its pattern (bank << 8 | N; its set is W)
cl_uexp:    .short 0xffff               | ... the pattern change that is ours (a switch load's, an undo / redo's)
cl_uswp:    .byte 0                     | ... an undo's (1) / a redo's (2) switch on its way (its set is W)
cl_usp:     .byte 1                     | ... the spare set (cl_uidx the undo, W the third: cl_uwi)
cl_pwx:     .long 0                     | ... cl_pwrite: the set that keeps the Part it overwrites (once; 0 none)
cl_prwt:    .short 0xffff               | C2-V: the pattern Clyps' own pattern reload cued (bank << 8 | N; 0xffff none)
cl_spat:    .short 0xffff               | ... the playing pattern the tick saw last (bank << 8 | N)
cl_spr:     .byte 0                     | ... audio tracks whose new machine restarts with it
cl_spd:     .space 32                   | per track (word): ticks until its slice reaches the engine (0xffff armed at a
                                        | wrap, 0xfffe waiting for a sounding trig: cl_sptrig; 0 none)
cl_sptm:    .space 64                   | ... (long) the clock at its landing
cl_spp:     .space 16                   | ... its Part index
cl_spb:     .space 16                   | ... and bank (a publish whose Part no longer sounds is dropped)
            .align 2

    DRAMSEC

cl_corners: .short 0,63, 1,63, 0,62, WIN_W-1,63, WIN_W-2,63, WIN_W-1,62
cl_xpix:    .byte 0,1, 2,1, 1,2, 0,3, 2,3   | the "x": corners and centre of a 3 x 3 at rows y + 1..3
            .align 2
cl_colx:    .short 5, 2, 52, 5          | column 1: number field (slots 1-8: one digit, at 9), bar / box 2..52, x 5..7
            .short 62, 55, 109, 58      | column 2: numbers 62..68, bar / box 55..109, its x at 58..60
| (the user, 2026-11-07, "full span") each "x" 1 px before its slot number; the bar / box spans the "x" and the
| arrows, 1 px in from the window's border on the outer side (x 1 / 110 free), 2 px between the columns
| (53, 54); the arrows on the box edges as before: point (x0 + 1) -- 1 px -- the "x" -- 1 px -- the number.
| The widest text -- a 9-character name, 35 px: the editor's set is 4 px at most (0x400a77fe) -- still clears
| the right arrow by 1 px (2026-11-06).
cl_fmt_hdrt:.asciz "%c%d "
cl_s_multi: .asciz "MULTI LOAD:"          | a group (40 px: "ORIGS FULL"'s box ends at x 86)
cl_s_addt:  .asciz "ADD TRKS"             | C2-X: the Multi up, no member yet
cl_s_ptnld: .asciz "PTN LOAD:"            | the [PTN]+[BANK] chord held (32 px: "ORIG PTN+PRT"'s box ends at x 86)
cl_fmt_hdrb:.asciz "BNK %c"
cl_s_gseq:  .asciz "TRK SEQS"
cl_s_gfull: .asciz "TRKS FULL"
cl_s_gorig: .asciz "ORIG SEQS"
cl_s_gorigf:.asciz "ORIGS FULL"
cl_s_load:  .asciz "LOAD:"
cl_s_save:  .asciz "SAVE:"                | C2-AE: a temp save's header
cl_s_msave: .asciz "MULTI SAVE:"
cl_s_seqb:  .asciz "TRK SEQ"
cl_s_seqf:  .asciz "TRK FULL"
cl_fmt_num: .asciz "%d"
cl_fmt_trg: .asciz "%c%02d %02d TR"       | 33 px: "A01 15 TR", as a source label (the user)
cl_fmt_lk:  .asciz "%c%02d %02d LK"       | "A01 07 LK": no sample / note trigs; 7 steps with locks (the user, 2026-11-06)
cl_s_emp:   .asciz "---"
cl_s_origs: .asciz "ORIG TRK SEQ"
cl_s_origf: .asciz "ORIG TRK FULL"
cl_s_origp: .asciz "ORIGINAL"             | CLYPS 2 (the author): was ORIG PTN -- 31 px, its box ends at x 71
cl_s_pptn:  .asciz "PROJECT"              | CLYPS 2 (the author, 2026-11-26): was FROM PROJECT, PROJ PTN -- 27 px
cl_s_currp: .asciz "CURRENT"              | [PTN] alone held (CL42); CLYPS 2 (the author): was CURR PTN -- 27 px
cl_s_ttrk:  .asciz "TEMP TRK"             | CL44b: the execution headers (header font 0x400c246a): 30 px; CLYPS 2: the slot label after a temp reload too
cl_s_ttrks: .asciz "TEMP TRKS"            | CL45: several tracks held, 34 px
cl_s_pseq:  .asciz "PROJ TRK SEQ"         | 45 px
cl_s_pfull: .asciz "PROJ TRK FULL"        | 49 px: after "Tn LOAD:" its box ends at x 85 (BNK's box: 88)
cl_fmt_srct:.asciz "%c%02d %02d TR"       | 33 px: "B14 06 TR" (the user, 2026-10-29)
cl_fmt_srcl:.asciz "%c%02d %02d LK"       | as cl_fmt_lk
cl_fmt_srce:.asciz "%c%02d ---"
cl_s_rename:.asciz "RENAME SEQUENCE"
cl_fmt_cpath:.asciz "%s/clyps%02d.%s"
cl_fmt_cname:.asciz "clyps%02d.%s"
cl_s_work:  .asciz "work"
cl_s_strd:  .asciz "strd"
            .align 2
cl_nfhdr:   .ascii "CLYP"
            .short 1, 256
cl_tname:   .space 16
            .align 2
cl_s_savef2:.asciz "SAVE FIRST!"
cl_s_ttsvs: .asciz "TEMP TRKS SAVED"       | CL45 (the user): several tracks held, 87 px
cl_s_ttrls: .asciz "TEMP TRKS RELOADED"    | 105 px (a toast line holds 113)
cl_fmt_tmp: .asciz "%c%d %s"              | CLYPS 2: "T3 TEMP SAVED" / "M2 TEMP RELOADED" (at most ~98 px)
cl_s_tsv:   .asciz "TEMP SAVED"
cl_s_trl:   .asciz "TEMP RELOADED"
cl_s_undo:  .asciz "UNDO LOAD"
cl_s_nundo: .asciz "NOTHING TO UNDO"
cl_s_cxl1:  .asciz "CUE CANCELLED"        | C2-AB: [FUNC]+[NO] with a cue waiting (cl_cancel)
cl_s_cxln:  .asciz "CUES CANCELLED"
cl_s_redo:  .asciz "REDO LOAD"
            .align 2
cl_ntail:   .long 0                     | CLYPS 2: cl_nclt / cl_nclm's stock clear (its tail call)
cl_nclip:   .space 16*NAME_W            | CLYPS 2: the names stock's clipboard holds (COPY)
cl_nund:    .space 16*NAME_W            | ... and those its undo buffer puts back (PASTE / CLEAR)
cl_tbuf:    .space 24
.ifdef CL_GATE
            .align 2
cl_bpsv:    .space 32                   | cl_bpgate: each audio track's source Part (0: it keeps its own)
cl_bpno:    .byte 0                     | cl_bpgate refused the last load
            .align 2
cl_bpsv2:   .space 32                   | cl_bpgate -3 (the sequencer tick, cl_wguard): its own sources
cl_mcmsg:   .long 0                     | the tick's refusal: its limit's message (cl_mcwait shows it)
cl_wref:    .word 0                     | cl_wguard: the tracks whose waiting loads the tick refused
            .align 2
cl_wlines:  .long 0, 0                  | cl_wmsg's two lines
cl_wl1:     .space 24
cl_s_w1:    .asciz "%c%d LOAD CANCELLED"
cl_s_wn:    .asciz "%d LOADS CANCELLED"
cl_rqdef:   .byte 0                     | a card reload's toast / header / flash wait for its read (cl_dpshow)
cl_rqref:   .byte 0                     | a card reload refused since the press (clyps_reload.s)
cl_dhk:     .byte 0                     | ... its header kind (HOV_PSEQ / HOV_PFULL)
            .align 2
cl_dht:     .long 0                     | ... its header track (-1 several)
cl_dfc:     .word 0xffff                | ... the slot that flashes (0xffff none)
.ifdef BP_CLASH
cl_s_bp1:   .asciz "ONE 303 PER CORE!"      | BLACKPYRAMIDS_303's own message (ot_reject_name), for cl_bpq
            .align 2
.endif
.endif
cl_obuf:    .space 8+PATSTRIDE-0x8e5c    | CLYPS 2: cl_origpat keeps the slab's unserialized live bytes here
    .align 4
| the buffers: past the loaded image, uninitialised (dram.build's bss); read only behind a valid
| mark. The snapshot is every bank as loaded (16 slabs + its Parts each: the Parts are there for
| FULL restores), so every track's original is always there.

    .ifndef CL_OCTABAM
cl_bss:
    .endif
    .equ SNAPB,       cl_bss                    | 16 x BANKSZ: the banks as loaded (the originals)
    .equ SAVED_BASE,  cl_bss + 16*BANKSZ        | 16 x TRAC_A: the saved sequences
    .equ NAMES,       SAVED_BASE + 16*TRAC_A    | 4096 x NAME_W: (bank, pattern, track) -> its name
    .equ SNAMES,      NAMES + 4096*NAME_W       | 16 x NAME_W: the saved sequences' names (right after
                                                | NAMES: one clear covers both)
    .equ NAMESNAP,    SNAMES + 16*NAME_W        | 4096 x NAME_W: the names as loaded (ORIG)
    .equ SAVEPART,    NAMESNAP + 4096*NAME_W    | 16 x PARTSZ: the Part a saved sequence was saved
                                                | with (its slice goes with a FULL reload)
    .equ RQ_SLAB,     SAVEPART + 16*PARTSZ      | the card reload's pattern (clyps_reload.s)
    .equ RQ_PART,     RQ_SLAB + PATSTRIDE       | ... and its Part, both parsed from the .strd (+2: the bss is a multiple of 4)
    .equ CVSAVE,      RQ_PART + PARTSZ + 2      | 256 x CV_W: what a Clyps conversion overwrote (cl_cvsave, CL25)
    .equ CV_W,        40
    .equ SHADOW,      CVSAVE + 256*CV_W         | 64 x PARTSZ: the Parts' slices as they were before Clyps (CL29)
    .equ UNDO_A,      SHADOW + 64*PARTSZ        | CLYPS 2: the undo's two sets (cl_usave: U_SZ each)
    .equ UNDO_B,      UNDO_A + U_SZ
    .equ UNDO_C,      UNDO_B + U_SZ             | C2-AB: the third (W)
    .equ CL_BSS_SIZE, 16*BANKSZ + 16*TRAC_A + 4096*NAME_W + 16*NAME_W + 4096*NAME_W + 16*PARTSZ + PATSTRIDE + PARTSZ + 2 + 256*CV_W + 64*PARTSZ + 3*U_SZ
    .ifdef CL_OCTABAM
    .equ    CL_BSS_OCTABAM, CL_BSS_SIZE + 2*(PARTSZ + 2) | + cl_mcgate's two scratch Parts (MC_SCR, MC_SCR2)
    .global CL_BSS_OCTABAM              | octabam's DramRegion("cl_bss") is this size (its manifest checks)
    .else
    .global CL_BSS_SIZE, cl_bss
    .endif
