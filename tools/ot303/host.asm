; SPDX-License-Identifier: MIT
; SPDX-FileCopyrightText: 2026 Zac Kyoti
; ===========================================================================
; OT-303 machine -- the DSP host (reference/handoffs/OT303_SCOPE.md §12 items 1b, 2). Appended to
; tools/ot303/ot303_engine.asm by tools/ot303/hwprobe_image.py (HOST=1), placed in SPRING REV's
; program words (DARK REV's 35-word helper moved to the region's end by the builder).
;
; The voice runs at the per-track SOURCE seam (octabam ANALOG BD's host; DIAG14 proved it on the
; unit): the stock `move a,x:>$20e` before the source (payload A P:$39c, B P:$1a2) is a jsr to
; sg_entry. An OT-303 track's record is the control record tools/ot303/cf/record.c writes. The
; transport carries each ColdFire long as two 16-bit words (high half first, the DSP word's top 8
; bits not ours); a 24-bit word v rides one long, bits 23-8 in the high half, 7-0 in the low:
;   w0 $3303, w2 $0909  the signature;  w1  the record's number (one more each frame)
;   w3                  bit 0: a note starts at the frame's trig sample (the stock x:$20c);
;                       bit 1: it slides (no retrigger when the gate is still open);
;                       bit 2: a release (MT18, a live note's key-up): an open gate closes at the frame's start

;   w4..w31             14 continuous words, every frame (Open303's setters act at once):
;                       CS ES8 RS BG SC SQ W1 W1 W2 W3 RC1 GD8 L0_16 AG_8 (RC1: the soft attack,
;                       ES8 and L0_16 are targets the engine glides to (MT15),
;                       GD8: the output drive, 0 = none; MT10: from RES and VOL)
;   w32..w53            11 note words, read only with bit 0: C_MEG AG8 AGFM K8 MOFF (M_AMP at the
;                       gate's end) GL (gate samples, $7fffff: held) M_AMP INC_T M48H M48L AMP2
;   w54..w57            a table chunk: its Y address and length, then w58.. its words. The
;                       ColdFire cycles through the voice's Y image (tanh, the coefficient table,
;                       the state block); the DSP takes the chunks in order until the image is
;                       complete, and renders silence until then.
; A record whose number is this track's last one taken or the one before is old: the track's voice
; stopped rendering and both ping-pong slots still hold its last records (a Part change, a hard
; stop). It renders silence and does not refresh the claim, so the voice is freed 2 frames later
; and never replays an old note.
; Any other record returns into the stock source untouched (b, x0, r4 and the CCR changed; the
; stock source loads them before it reads).
; One voice per core (the ColdFire admits one OT-303 per four tracks): the first signed track
; claims it (OWN) and refreshes the claim every frame (LIVE = 2); its own track's first stock
; record frees it at once, and the core's first track ages it each frame (a claim not refreshed
; lapses 2 frames later). Another signed
; track on the same core renders silence. Its frame: 16 samples, L and R, into X:0, and the stock
; code continues after the source (A P:$426, B P:$221): AMP, FX1, FX2 run on the voice.
; Notes: a note's words take effect at its sample; its gate closes GL samples later (M_AMP to the
; release, K8 to 0) unless the next note comes first. A slide into an open gate only moves the
; pitch target and the accent words (Open303 slideToNote); anything else retriggers (triggerNote).
; The saw runs free, as Open303's does (MT7-MT9 restarted it from silence; listening rounds 10-12 and
; MT13's OSC switch on the unit chose free-running).
;
; Rules (both broke the unit): no REP; no dense working data in a DMA's 8K partition: run 1 (the
; engine's X working set and these words) runs at X:$7b24 on both cores, in stock's unreferenced
; $7a92-$7fff; hq_reloc copies it there from SPRING's records (XD above) on the first frame.
; ===========================================================================
XD      equ     $0              ;@LAYOUT the loader's copy is XD words above
NXD     equ     $0              ;@LAYOUT -XD (24 bits)
CONT    equ     $426            ;@LAYOUT the stock code after the source (A $426, B $221)
RAWP    equ     1               ;@LAYOUT 1: this payload's source has the raw path (A: bit 18)

PB      equ     XB-$1c          ; X, 28 words before the engine's block (run 1's start)
; r5 = XM through the wrapper: one-word moves x:(r5+d), -64 <= d <= 63, reach the engine's host
; words below it and the wrapper's words above it. (Address registers take two words either way.)
XM      equ     XB+$40
MSAV    equ     XB-$34          ; m0..m7 on entry: X:$7b0c-$7b13, below run 1 (the copy does not reach it)
WB      equ     XB+$70          ; X, 76 words after the engine's block
RBUF    equ     WB+16           ; 16: the engine's output
CDST    equ     WB+32           ; 12: the continuous X words' addresses (CS .. GD8, in record order)
NDST    equ     WB+44           ; 6: the note words' X addresses (C_MEG AG8 AGFM K8, WB's MOFF, EVC)
OLD1    equ     PB+XD           ; the loader's copy of PB..PB+215 (X run 1)
SIGA    equ     XB-$3c          ; X:$7b04, below run 1 in the unreferenced region: the copy's mark
TRF     equ     XB+$75          ; this frame's event bits (the record's w3); bit 7: an old record (WB+5: x:(r5+d) reaches it)
; The claim and the record numbers live in run 1, in the engine block's gap after XC (XB+$49-$4f), as zeros
; in the loader's copy: RELOC's copy itself frees the voice and clears the numbers.
OWN     equ     XB+$49          ; the core's voice: its track's x:$418 + 1 ($1 $21 $41 $61), 0 = none
LIVE    equ     XB+$4a          ; frames the claim lasts without a refresh
LSEQ    equ     XB+$4b          ; 4: each track's last record number taken (x:$418 / $20)
LSEQ1   equ     XB+$4c
LSEQ2   equ     XB+$4d
LSEQ3   equ     XB+$4e
; Y staging, in the gap between the coefficient table and the state block (the image's zeros:
; written by the chunks only before the voice runs)
CB      equ     YS-$3c          ; 14: the continuous words
NB      equ     CB+14           ; 11: the note words
CHH     equ     NB+11           ; 2: the chunk's address and length
YBEG    equ     TH              ; the Y image: TH .. the state block's end
YEND    equ     YS+172
W_CONT  equ     4               ; record words
W_CHK   equ     54
; displacements from XM (the operand's sign is written out: the assembler wants small numbers)
D_STG   equ     $30             ; +: WB+0..15. 0 the tables arriving, 2 running
D_EXP   equ     $31             ; the next chunk's Y address
D_EVC   equ     $32             ; samples to the gate's end ($7fffff: none)
D_HALF  equ     $33             ; 1: the gate is open
D_MOFF  equ     $34             ; M_AMP for the gate's end
D_TRF   equ     $35             ; TRF (XB+$75 = XM+$35)
D_REM   equ     $3a             ; samples still to render in this call
D_OUTA  equ     $3b             ; the audio block pointer (interleaved L/R)
D_KCNT  equ     $3d             ; this render's sample count
D_TRG   equ     $3f             ; samples to this frame's note ($7fffff: none)
N_MAMP  equ     $34             ; -: XW's host words
N_K8    equ     $33
; Y host words from YS (r4)
E_INCT  equ     0
E_S48H  equ     1
E_S48L  equ     2
E_M48H  equ     3
E_M48L  equ     4
E_AG_8  equ     7
E_AMP2  equ     8

; payload A's raw-path test (RAWP 1). tools/ot303/hwprobe_image.py empties this macro for a payload
; without the raw path (B, RAWP 0), so neither payload tests the constant at run time
RAWCHK  macro
        move    x:(r2+$1e),b
        jset    #18,b1,sg_noring
        endm

; ---- the source seam (jsr from A P:$39c / B P:$1a2)
; The steps that run from one place each (m0-m7 saved and restored, the tables, a note's start, the gate's
; end, RELOC) are written where they run, not called: no bsr/rts, and an early exit branches to the code after.
sg_entry:
        move    a,x:>$20e                       ; the stock instruction the jsr replaced
        move    x:>$418,b
        tst     b
        bne     sg_sig
        move    x:>LIVE,b                       ; the core's first track: the claim ages
        tst     b
        beq     sg_sig
        sub     #<$1,b                          ; x0 is reloaded below before it is read
        move    b1,x:>LIVE
        bne     sg_sig
        move    b1,x:>OWN                       ; b = 0: the voice is free
sg_sig:
        move    x:>$209,r4                      ; this track's record
        move    x:(r4),b
        and     #>$ffff,b
        eor     #>$003303,b                     ; Z on B1 alone (the transport's top bits are not ours)
        bne     sg_stock
        move    x:(r4+$2),b
        and     #>$ffff,b
        eor     #>$000909,b
        beq     sg_ours
sg_stock:
        move    x:>$418,b                       ; the voice's own track now stock (a Part change,
        add     #<$1,b                          ;  the machine changed): free the voice at once, so
        move    x:>OWN,x0                       ;  a later track can claim it this same frame
        eor     x0,b
        bne     sg_sret
        clr     b
        move    b1,x:>OWN
        move    b1,x:>LIVE
sg_sret:
        rts
sg_ours:
        move    x:(r4+$3),b                     ; the event bits
        and     #>$ffff,b
        move    b1,x:>TRF
; ---- m0-m7: saved as found into MSAV, then m0, m1, m2, m4 and m5 linear (m1 first: r1 is the save pointer;
; the engine sets m3, m6 and m7 itself, and the host never addresses through r3, r6 or r7). Before RELOC: it leaves m1 linear for the copy. Uses
; x0 x1 r1.
        move    m1,x0
        move    #>$ffffff,x1
        move    x1,m1
        move    #>MSAV,r1
        move    m0,x:(r1)+
        move    x0,x:(r1)+
        move    m2,x:(r1)+
        move    m3,x:(r1)+
        move    m4,x:(r1)+
        move    m5,x:(r1)+
        move    m6,x:(r1)+
        move    m7,x:(r1)+
        move    x1,m0
        move    x1,m2
        move    x1,m4
        move    x1,m5
; ---- RELOC: the engine's run-1 block (216 words: its X working set and the wrapper's words) runs
; at X:$7b24-$7bfb, in stock's unreferenced X:$7a92-$7fff: a memory partition with no DMA on either
; core. The loader puts the words XD above, in SPRING's records. SIGA (X:$7b04, unused) marks the
; copy done until power-off; the copy also frees the voice (OWN, LIVE) and clears the record numbers. m1 is linear. Uses a, r1, n1.
        move    x:>SIGA,a
        cmp     #>$5a5a5a,a
        beq     hq_rldone
        move    #>NXD,n1
        move    #>OLD1,r1
        do      #216,hq_rla
        move    x:(r1),a
        nop                                     ; one read of the loader's block in four cycles
        move    a,x:(r1+n1)
        nop
        move    (r1)+
hq_rla:
        move    #>$5a5a5a,a                     ; OWN, LIVE and LSEQ came with the copy, as zeros
        move    a,x:>SIGA
hq_rldone:
; the next track's ring base, as the stock source would leave it (payload A: not on the raw path,
; bit 18 of the track word; an OT-303 track is FLEX, but the stock rule is kept)
        RAWCHK
sg_ring:
        move    x:>$20b,b
        add     #>$80,b                         ; x0 is reloaded below before it is read
        move    b1,x:>$20b
sg_noring:
; the record's number: new, or an old record (silence, no claim)
        move    x:>$418,a
        lsr     #5,a
        move    #>LSEQ,r1
        move    a1,n1
        move    x:(r4+$1),b
        and     #>$ffff,b
        move    b1,x1
        move    x:(r1+n1),x0                    ; the last one taken
        eor     x0,b
        beq     sg_silent                       ; the same
        move    x1,b
        add     #<$1,b
        and     #>$ffff,b
        eor     x0,b
        beq     sg_silent                       ; the one before
        move    x1,x:(r1+n1)
; the claim: this track when the voice is free or already ours
        move    x:>$418,b
        add     #<$1,b
        move    x:>OWN,a
        tst     a
        beq     sg_claim
        cmp     b,a
        bne     sg_silent                       ; another OT-303 on this core has it
sg_claim:
        move    b1,x:>OWN
        move    #>2,x0
        move    x0,x:>LIVE
        move    #>XM,r5
        move    x:(r5+D_STG),a
        cmp     x0,a                            ; x0 is still 2
        beq     sg_voice
; ---- the tables: the record's chunk, when it is the next one (D_EXP); the last one starts the
; voice (STG 2). r5 = XM.
        move    #>CHH,r1
        lua     (r4+W_CHK),r4
        move    #>2,x1
        bsr     hq_unp                          ; r4 -> the chunk's words
        move    #>CHH,r1
        move    x:(r5+D_EXP),x0
        move    y:(r1)+,a
        cmp     x0,a
        bne     sg_silent                        ; not the next one
        move    y:(r1),x1
        move    a1,r1
        add     x1,a
        move    a1,x:(r5+D_EXP)
        bsr     hq_unp
        move    x:(r5+D_EXP),a
        move    #>YEND,x0
        cmp     x0,a
        blt     sg_silent
        move    #>2,x0
        move    x0,x:(r5+D_STG)
sg_silent:
        clr     a
        move    #0,r0
        do      #32,sg_z
        move    a,x:(r0)+
sg_z:
        bra     sg_out
sg_voice:
        move    #>16,x0
        move    x0,x:(r5+D_REM)
        move    #0,x0
        move    x0,x:(r5+D_OUTA)
; the record's words: the continuous ones, then the note's (they follow) when a note starts here.
; r4 still holds the record's address (sg_sig).
        move    #>CB,r1
        lua     (r4+W_CONT),r4
        move    #>14,x1
        bsr     hq_unp
        move    #>$7fffff,a                     ; no note this frame
        move    x:(r5+D_TRF),b
        jclr    #2,b1,sg_noff                   ; a release: the gate's end now (hq_gateoff closes an
                                                ;  open gate, and does nothing to a closed one)
        move    #0,x0
        move    x0,x:(r5+D_EVC)
sg_noff:
        jclr    #0,b1,sg_notrig
        move    #>11,x1                         ; r1 = NB
        bsr     hq_unp
        move    x:>$20c,a                       ; the note's sample in this frame
sg_notrig:
        move    a,x:(r5+D_TRG)
        move    #>CB,r1
        move    #>CDST,r2
        move    #>12,x1
        bsr     hq_copy
        move    #>YS,r4
        move    y:(r1)+,x0
        move    x0,x:>L016T                     ; the cutoff's target (MT15: the engine glides to it)
        move    y:(r1)+,x0
        move    x0,y:(r4+E_AG_8)
; render up to each event (the gate's end, the trig), then the event
hq_loop:
        move    x:(r5+D_EVC),a
        tst     a
        bne     hq_noeoff
; ---- the gate's end: the amp envelope releases (MOFF), the declicker's MEG feed stops (K8 0)
        move    #>$7fffff,x0
        move    x0,x:(r5+D_EVC)
        move    x:(r5+D_HALF),a
        tst     a
        beq     hq_noeoff
        clr     a
        move    a,x:(r5+D_HALF)
        move    a,x:(r5-N_K8)
        move    x:(r5+D_MOFF),x0
        move    x0,x:(r5-N_MAMP)
hq_noeoff:
        move    x:(r5+D_TRG),a
        tst     a
        bne     hq_notrg
hq_start:                                       ; (a label only: the note start's first word, for verify_ot303's pcwatch)
; ---- a note at its sample: the words both kinds take, then (unless it slides into an open gate)
; the retrigger: the pitch slew, the main envelope and the amp envelope restart. r5 = XM.
        move    #>$7fffff,x0
        move    x0,x:(r5+D_TRG)
        move    #>NB,r1
        move    #>NDST,r2
        move    #>6,x1
        bsr     hq_copy                         ; C_MEG AG8 AGFM K8, MOFF, GL -> EVC
        move    #>YS,r4
        move    y:(r1)+,x1                      ; M_AMP (the gate open)
        move    y:(r1)+,x0                      ; INC_T
        move    x0,y:(r4+E_INCT)
        move    x:(r5+D_TRF),a
        jclr    #1,a1,hq_trig
        move    x:(r5+D_HALF),b
        tst     b
        bne     hq_notrg                        ; a slide into an open gate
hq_trig:
        move    x1,x:(r5-N_MAMP)
        move    x0,y:(r4+E_S48H)
        clr     a
        move    a,y:(r4+E_S48L)
        move    y:(r1)+,x0
        move    x0,y:(r4+E_M48H)
        move    y:(r1)+,x0
        move    x0,y:(r4+E_M48L)
        move    y:(r1)+,x0
        move    x0,y:(r4+E_AMP2)
        move    #>1,x0
        move    x0,x:(r5+D_HALF)
hq_notrg:
        move    x:(r5+D_REM),b
        move    x:(r5+D_EVC),x1
        cmp     x1,b
        tgt     x1,b
        move    x:(r5+D_TRG),x1
        cmp     x1,b
        tgt     x1,b                            ; b = min(REM, EVC, TRG)
        move    b,x:(r5+D_KCNT)
        move    b1,r7
        move    #>RBUF,r3
        bsr     ot303
        move    #>XM,r5
        move    #>RBUF,r1
        move    x:(r5+D_OUTA),r0
        move    x:(r5+D_KCNT),x0
        do      x0,hq_cpend
        move    x:(r1)+,a
        move    a,x:(r0)+                       ; L
        move    a,x:(r0)+                       ; R
hq_cpend:
        move    r0,x:(r5+D_OUTA)
        move    x:(r5+D_EVC),b
        sub     x0,b
        move    b,x:(r5+D_EVC)
        move    x:(r5+D_TRG),b
        sub     x0,b
        move    b,x:(r5+D_TRG)
        move    x:(r5+D_REM),a
        sub     x0,a
        move    a,x:(r5+D_REM)
        bne     hq_loop
; m0-m7 back as found; drop the seam's return: the stock source is skipped
sg_out:
; ---- m0-m7 back from MSAV (m1..m7 through r0, m0 still linear, m0 last). Uses r0.
        move    #>MSAV,r0
        move    (r0)+
        move    x:(r0)+,m1
        move    x:(r0)+,m2
        move    x:(r0)+,m3
        move    x:(r0)+,m4
        move    x:(r0)+,m5
        move    x:(r0)+,m6
        move    x:(r0)+,m7
        move    x:>MSAV,m0
        move    ssh,x0
        dc      $0c0000+CONT                    ; jmp <CONT: CONT is below $1000 (checked by disassembly)

; ---- x1 record word pairs at r4 -> 24-bit words at y:(r1)+ (the high word's low 16 bits are
; bits 23-8, the low word's low 8 bits are bits 7-0). Uses a b y1; r4, r1 advance.
; The add is the or: a1's low 8 bits are 0 after the shift and b1 <= $ff after the mask (and acts on
; b1 alone; b0 is 0 after the load), so nothing carries into or out of a1, and a1 is stored as it is
; (whatever a2 and b2 hold). y1 is free here: the voice path's engine reloads it, and the code after
; CONT does not read it (that path has always reached CONT with the engine's y1).
hq_unp:
        move    #>$ff,y1
        do      x1,hq_upend
        move    x:(r4)+,a
        asl     #8,a,a
        move    x:(r4)+,b
        and     y1,b
        add     b,a
        move    a1,y:(r1)+
hq_upend:
        rts
; ---- x1 Y words at r1 -> the X addresses listed at r2. Uses r0 x0; r1, r2 advance.
hq_copy:
        do      x1,hq_cyend
        move    x:(r2)+,r0
        move    y:(r1)+,x0
        move    x0,x:(r0)
hq_cyend:
        rts



