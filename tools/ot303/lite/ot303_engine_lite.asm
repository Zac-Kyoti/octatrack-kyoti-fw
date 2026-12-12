; SPDX-License-Identifier: MIT
; SPDX-FileCopyrightText: 2026 Zac Kyoti
; SPDX-FileCopyrightText: 2009 Robin Schmidt (Open303, MIT: the algorithm and constants ported here; tools/ot303/LICENSE.Open303.txt)
; ===========================================================================
; BLACKPYRAMIDS_303 lite voice (WIP, BP backlog item 31) -- the DSP engine (DSP56300).
; Contract: tools/ot303/lite/twin_lite.h (twin::Lite), bit for bit. tools/ot303/ot303_engine.asm with:
;   * the oscillator and the ladder at 2x (88.2 kHz), the 15-tap half-band gone: the ladder's two outputs a
;     sample go straight into the 43-tap half-band; the ladder's coefficients from the lite table (tools/ot303/
;     lite/lite_tables.h: 54 entries, 6.5 an octave, 7 x (value, slope)), b0 and k depending on RES; FBS 6
;   * the control path (glide, pitch slew, main envelope, soft attack, accent RC, cutoff, the ladder's
;     coefficients) once every 4 samples from each call's first, with coefficients raised to the block's
;     length (the last block of a call may be 1..3 long); the amp envelope and its declicker every sample
;   * the output drive skipped when GD8 is 0
; ENTRY ot303: renders r7 (>= 1) output samples into x:(r3)+ (one word each), as the 4x engine.
; Clobbers a b x y r0-r7 n0-n7 m3 m6 m7; leaves m0 m1 m2 m4 m5 = $ffffff.
; Registers through the sample loop: r1 XC (ladder constants, modulo 9, n1 5); r2 X walker (XW, modulo 44);
; r3 the control phase (CTLW, modulo 4); r4 / r5 the ladder's state banks (two of 9, modulo 18, n4 9,
; n5 2); r6 Y walker (YW2, modulo 11); r7 the half-band's odd branch (modulo 22); n2 the 2x phase increment
; (from the control step); n3 the amp (ADS); n7 the half-band's even branch.
; ===========================================================================
XB      equ     $1000           ;@LAYOUT X block, 64-aligned, $70 words
YS      equ     $1040           ;@LAYOUT Y state block, 64-aligned, $ab words
LT      equ     $1200           ;@LAYOUT Y lite table, 756 words
TH      equ     $155c           ;@LAYOUT Y tanh table, 1,026 words (the square's and the drive's)
; ---- the X walker's block (r2), per output sample, in reading order
XW      equ     XB              ; 64-aligned
M_AMP   equ     XW+0            ; (the host writes M_AMP and K8 through XM: host N_MAMP $40, N_K8 $3f)
K8      equ     XW+1
MEG2W   equ     XW+2            ; MEG2, written by the control step
DA2     equ     XW+3
DA1     equ     XW+4
DA3     equ     XW+5            ; x 2^8
DA2B    equ     XW+6            ; DA2 again
SC      equ     XW+7
BCLS    equ     XW+8            ; the oscillator path for this 4-sample block (zcls; the call's start for the saw)
W1      equ     XW+9
BOFF    equ     XW+10           ; BLK (the builder's)
HB2C    equ     XW+11           ; 22 odd taps of the 43-tap, REVERSED (oldest first)
APB     equ     XW+33
APA     equ     XW+34
HP2B    equ     XW+35
HP2A    equ     XW+36
NHB     equ     XW+37           ; the notch's band, two real one-poles: high-pass b, a
NHA     equ     XW+38
NLC     equ     XW+39           ;                                        low-pass c, a'
NLA     equ     XW+40
NKK     equ     XW+41           ; k / 8
TOPA    equ     XW+42
GD8     equ     XW+43           ; the output drive's gain / 8 (0: none); per frame
OUTP    equ     XW+44           ; the output pointer (read with (r2), written back with (r2)+)
XWM     equ     44              ; modulo - 1
; ---- the control step's X block (r0 walks it in this order), then the words the coefficients and the host read
XCTL    equ     XB+$2d
GL4     equ     XCTL+0          ; constants (the builder's): 1 - (1 - GLD)^4
ES8T    equ     XCTL+1          ; MT15, the glide: ES8 and L0_16's targets
L016T   equ     XCTL+2
ES8     equ     XCTL+3
CS      equ     XCTL+4          ; the host's words, raised to the 4th power by the ColdFire (params.c, OT303_LITE):
C_MEG   equ     XCTL+5          ;  1 - (1 - CS)^4, C_MEG^4 (a note's), RC1^4 (the soft attack; 0: none)
RC1W    equ     XCTL+6
MEGS    equ     XCTL+7          ; the main envelope smoothed (soft attack, Open303's rc1)
AGFM    equ     XCTL+8          ; 0 or $ffffff: rc2 is fed by the MEG (accent)
C24     equ     XCTL+9          ; constant (the builder's): C2^4
C2      equ     XB+$39
SQ      equ     XB+$37          ; 0: saw only (the host's, per frame)
AG8     equ     XB+$3a
LMAX    equ     XB+$3b
LTBASE  equ     XB+$3c          ; LT
RS      equ     XB+$3d
BG      equ     XB+$3e
U1W     equ     XB+$3f          ; per call: 1 - rs
GLD     equ     XB+$4f          ; the glide's gain a sample (the builder makes GL4 from it)
; ---- the ladder's constants (X, read in this order by r1 every 2x sample)
XC      equ     XB+$40          ; 16-aligned
K64     equ     XC+0            ; per control step
FBB     equ     XC+1            ; constants: the feedback high-pass
FBA     equ     XC+2
B2      equ     XC+3            ; per control step: 2 b0
OB2     equ     XC+4            ;                   $800000 - 2 b0
B0      equ     XC+5            ;                   b0
G8      equ     XC+6            ;                   g / 8
; (XB+$49 .. $4e: the host's claim and record numbers)
BLK     equ     XB+$50          ; a fast block's (zcls) step D and running sum C (48 bits each, high, low), DU, QOFF
                                ; (0: the saw's phase wraps in the block, $800000: the square's; 1: the saw's, and the
                                ; square's edge in the block). An edge block (zedg): D (24 bits), W2, L, U / 2^8, DU
B_QOFF  equ     5               ; QOFF's place in BLK
; ---- the coefficient columns of the last control step
LRES    equ     XB+$58          ; 7: bA bB bC kA kB gA gB at the cutoff
OCB     equ     XB+$60          ; the square path's words (8-aligned), read in this order
S70     equ     OCB+0           ; the slow square path's ring of five (r1, m1 4), in its order of use. S70: S70H, the
C437    equ     OCB+1           ;  record's SQ word (params.c: per note, 0 the saw alone); C437: KC (the builder's)
W2      equ     OCB+2
W1A     equ     OCB+3           ; W1 again
W3      equ     OCB+4
MASKE   equ     OCB+5           ; (unused here: the builder's words)
THMW    equ     OCB+6
PTRS    equ     XB+$68          ; r7, n7, r3 across calls
P_R7    equ     PTRS+0
P_N7    equ     PTRS+1
P_R3    equ     PTRS+2          ; the control phase
SQHIV   equ     $0              ;@LAYOUT the square's clamps (the builder's, from the twin's constants): the least
SQLOV   equ     $0              ;@LAYOUT  shifted phase whose x8 is $7fffff, the greatest whose x8 is -$800000, and
SQTPV   equ     $0              ;@LAYOUT  the shaper's value at each
SQTNV   equ     $0              ;@LAYOUT
LITEM   equ     $0              ;@LAYOUT the control block: N - 1 (r3's modulo), log2 N, log2 2N (the builder's)
LITEL   equ     $0              ;@LAYOUT
LITEA   equ     $0              ;@LAYOUT
; displacements from XC (X) and YS (Y)
N_MEG2W equ     XC-MEG2W
N_OUTP  equ     XC-OUTP
N_AG8   equ     XC-AG8
N_LMAX  equ     XC-LMAX
N_LTB   equ     XC-LTBASE
N_RS    equ     XC-RS
N_BG    equ     XC-BG
N_U1W   equ     XC-U1W
D_B2    equ     B2-XC
D_OB2   equ     OB2-XC
D_B0    equ     B0-XC
D_G8    equ     G8-XC
D_LR    equ     LRES-XC
D_LR1   equ     LRES+1-XC
D_LR2   equ     LRES+2-XC
D_LR3   equ     LRES+3-XC
D_LR4   equ     LRES+4-XC
D_LR5   equ     LRES+5-XC
D_LR6   equ     LRES+6-XC
D_PR7   equ     P_R7-XC
D_PN7   equ     P_N7-XC
D_PR3   equ     P_R3-XC
N_LRE   equ     LRES+7-XC
N_ES8X  equ     XC-ES8
N_MEGSX equ     XC-MEGS
N_SQ    equ     XC-SQ
N_BCLS  equ     XC-BCLS
N_W1    equ     XC-W1
XD_W2   equ     W2-XC
XD_W3   equ     W3-XC
XD_S70  equ     S70-XC
XD_C437 equ     C437-XC
D_BDH   equ     BLK-XC
D_BDL   equ     BLK+1-XC
D_BCH   equ     BLK+2-XC
D_BCL   equ     BLK+3-XC
D_QOFF  equ     BLK+B_QOFF-XC
D_BDU   equ     BLK+4-XC
; ---- the control step's Y block (r3 walks it in this order; the host writes INC_T .. AG_8 at YS+E_*)
L0_16   equ     YS+0
INC_T   equ     YS+1
S48H    equ     YS+2            ; S48, high word (the pitch slew, 48 bits: hi then lo)
S48L    equ     YS+3
M48H    equ     YS+4            ; M48, the main envelope, 48 bits
M48L    equ     YS+5
RC2     equ     YS+6
AG_8    equ     YS+7
E_RC2   equ     RC2-YS
E_L016  equ     L0_16-YS
E_AG8Y  equ     AG_8-YS
E_L016N equ     AG_8-L0_16
E_S48HY equ     S48H-YS
E_M48HY equ     M48H-YS
; ---- the Y walker's block (r6), per output sample (host E_AMP2 $10)
YW2     equ     YS+$10          ; 16-aligned
AMP2    equ     YW2+0
DIC2    equ     YW2+1
DIC1    equ     YW2+2
PH      equ     YW2+3
APX     equ     YW2+4
APY     equ     YW2+5
H2X     equ     YW2+6
H2Y     equ     YW2+7
NHX     equ     YW2+8           ; the notch's one-poles' states
NHY     equ     YW2+9
NLX     equ     YW2+10
NLY     equ     YW2+11
TOPS    equ     YW2+12
YWM     equ     12
; ---- the ladder's state (Y): two banks of 7 (OSC, FBX, FBY, Y1..Y4); bank 0 holds the state between output samples
PP      equ     YS+$40          ; 64-aligned
OSCW    equ     PP+0
FBX     equ     PP+1
FBY     equ     PP+2
YY1     equ     PP+3
YY2     equ     PP+4
YY3     equ     PP+5
YY4     equ     PP+6
PPW     equ     PP+8            ; r5's start: bank 1, past its oscillator word
; ---- the half-band's branches
HB2A    equ     YS+$80          ; Y, 22 (32-aligned): the 43-tap's odd samples
HB2B    equ     YS+$a0          ; Y, 11 (16-aligned): its even samples, the centre = the oldest
; ---- tables (Y)
THM     equ     TH+512          ; TH + 2*256: x = 0
;@Y L0_16 INC_T S48H S48L M48H M48L RC2 AG_8 AMP2 DIC2 DIC1 PH APX APY H2X H2Y NHX NHY NLX NLY TOPS OSCW FBX FBY YY1 YY2 YY3 YY4 PP HB2A HB2B LT TH THM YW2

ODRIVE  macro
; ---- output drive: tanh(G yy) from the tanh table, x8 = (G / 8) yy (x1 = GD8; y0 = yy); GD8 0: yy kept
        move    y0,y1                                           ; yy
        mpy     x1,y0,a
        move    a,x0                                            ; x8
        tfr     x0,a
        asr     #15,a,b                                         ; 2 floor(x8 / 2^15) = (x8 >> 14) & ~1,
        lsl     #1,b                                            ;  on b1 alone (b0 carries nothing into the add)
        add     #>THM,b
        lsl     #9,a                                            ; frac = (x8 & $7fff) << 8:
        lsr     #1,a                                            ;  on a1 alone
        move    b1,r0
        move    a1,y0
        tfr     x1,b            y:(r0)+,x1                      ; b = GD8 ; tanh[i]
        move    y:(r0)+,x0                                      ; slope[i]
        mpy     y0,x0,a
        add     x1,a
        tst     b
        teq     y1,a                                            ; GD8 0: yy
        move    a,y0                                            ; the output
        endm
MLIN    macro
        move    #>$ffffff,x0
        move    x0,m1
        move    x0,m2
        move    x0,m4
        move    x0,m5
        endm

ot303:
; ---- per call (twin_lite.h call()): 1 - rs (CS, C_MEG and RC1 arrive as their 4th powers; GL4, C24 constants)
        move    #>XC,r0
        move    r3,x:(r0-N_OUTP)
        move    r7,n6                           ; the count
        move    x:(r0-N_RS),x0
        move    #>$7fffff,a
        sub     x0,a
        move    a,x:(r0-N_U1W)                  ; 1 - rs
        move    x:(r0+D_PR3),r3                 ; the control phase carries over from the last call
        move    #LITEM,m3
zcall:
        move    x:(r0+D_PR7),r7
        move    x:(r0+D_PN7),n7
        move    #>XW,r2
        move    #XWM,m2
        move    #>YW2,r6
        move    #YWM,m6
        move    #>XC,r1
        move    #6,m1
        move    #>PP,r4
        move    #>PPW,r5
        move    #13,m4
        move    #13,m5
        move    #7,n4
        move    #2,n5
        move    #21,m7
; the call's words (W1 W2 W3 SQ) may have changed: the block in progress classified again (zcls)
        bsr     zcls
zcgo:
        do      n6,zsend
        move    r3,b
        tst     b               (r3)+
        bne     zsmp
; ===== the control step (twin_lite.h control()): r0 walks XCTL, r6 the Y control block (linear here)
        move    #>XCTL,r0
        move    #>YS,r6
        move    #>$ffffff,m6
; ---- glide: ES8 -= GL4 (ES8 - ES8T); L0_16 likewise
        move    x:(r0)+,y0                                      ; GL4
        move    x:(r0)+,x0                                      ; ES8T
        move    x:(r0)+,x1      y:(r6),b                        ; L016T ; L0_16
        move    x:(r0),a                                        ; ES8
        sub     x0,a
        move    a,y1                                            ; ES8 - ES8T
        move    x:(r0),a
        macr    -y1,y0,a
        move    a,x:(r0)+                                       ; ES8'
        tfr     b,a
        sub     x1,a
        move    a,y1                                            ; L0_16 - L016T
        macr    -y1,y0,b
        move    b,y:(r6)+                                       ; L0_16'
; ---- pitch slew: S48 += CS4 (INC_T - s0); the 2x increment = s0 + s1 + (s1 - s0) / 4
        move    x:(r0)+,x1      y:(r6)+,b                       ; CS4 ; INC_T
        move    y:(r6)+,a                                       ; S48 hi
        move    y:(r6)-,a0                                      ; S48 lo
        move    a1,y1                                           ; s0
        sub     y1,b
        move    b,y0                                            ; INC_T - s0
        mac     x1,y0,a
        move    a1,y:(r6)+
        move    a0,y:(r6)+
        move    a1,b
        sub     y1,b            a1,x1                           ; s1 - s0 ; x1 = s1
        asr     #LITEL,b,b                                      ; (s1 - s0) / N
        add     y1,b
        add     x1,b
        move    b,n2                                            ; INC2
; ---- main envelope, 48 bits: M48 = C*hi + (C*lo >> 24)
        move    x:(r0)+,x0      y:(r6)+,y1                      ; CM4 ; M48 hi
        move    y:(r6)-,y0                                      ; M48 lo
        mpysu   x0,y0,a
        asr     #24,a,a
        mac     x0,y1,a
        move    a1,y:(r6)+
        move    a0,y:(r6)+
        move    a1,y0                                           ; MEG2
        move    y0,x:(r2+2)                                     ; MEG2W (r2 = XW)
; ---- soft attack: MEGS = rnd(MEG2 + RC1 (MEGS - MEG2))
        move    x:(r0)+,x0                                      ; RC14
        move    x:(r0),a                                        ; MEGS
        sub     y0,a
        tfr     y0,a            a,x1
        macr    x1,x0,a
        move    a,x:(r0)+                                       ; MEGS'
; ---- accent attack rc2: in = MEG2 & AGFM; RC2 = rnd(in + C2 RC2 - C2 in)
        tfr     y0,b            x:(r0)+,x0                      ; MEG2 ; AGFM
        and     x0,b            x:(r0)+,x1      y:(r6),y1      ; in ; C24 ; RC2
        mac     y1,x1,b         b,y0                            ; + C24 RC2 ; y0 = in
        macr    -x1,y0,b
        move    b,y:(r6)+                                       ; RC2'
; ---- log cutoff L/16 = L0_16 + ES8 MEGS + AG8 RC2, clamped to 0 .. LMAX (twin_lite.h coefs(); r6 at YS+7)
        move    #>XC,r0
        move    b,y0                                            ; RC2'
        move    x:(r0-N_AG8),x0
        mpy     y0,x0,a                                         ; AG8 RC2
        move    x:(r0-N_ES8X),x0
        move    x:(r0-N_MEGSX),y0
        mac     y0,x0,a                                         ; + ES8 MEGS
        move    y:(r6-E_L016N),x0                               ; L0_16
        add     x0,a
        move    a,x1                                            ; (the store's limit)
        clr     b               x1,a
        max     a,b                                             ; max(L, 0)
        move    x:(r0-N_LMAX),x0
        cmp     x0,b
        tgt     x0,b
; the lite table: entry i = L16 >> 16 (14 words each), fraction f = (L16 & $ffff) << 7; r6 walks it
        move    b,x1                                            ; L16
        asl     #7,b,b
        and     #>$7fffff,b
        move    b1,y1                                           ; f
        tfr     x1,a
        asr     #16,a,a
        move    a1,a                                            ; i
        asl     #4,a,b                                          ; 16 i
        asl     a                                               ; 2 i
        sub     a,b                                             ; 14 i
        move    x:(r0-N_LTB),x0
        add     x0,b            y:(r6),x1                       ; ; AG_8 (r6 at YS+7)
        move    x1,n1                                           ; AG_8 (for G8, below)
        move    b1,r6
        lua     (r0+D_LR),r0
; seven (value, slope) pairs: v + slope f, each stored (limited) as twin_lite.h col()
        do      #7,zlrp
        move    y:(r6)+,a
        move    y:(r6)+,x0
        mac     x0,y1,a
        move    a,x:(r0)+
zlrp:
        lua     (r0-N_LRE),r0                                   ; XC again
        move    #>YW2,r6
        move    #YWM,m6
; b0 = bA + U1 (bB + U1 bC); B2 = 2 b0; OB2 = 1 - B2
        move    x:(r0+D_LR1),b
        move    x:(r0-N_U1W),x0
        move    x:(r0+D_LR2),x1
        mac     x1,x0,b
        move    b,x1                                            ; bB + U1 bC (limited)
        move    x:(r0+D_LR),b
        mac     x1,x0,b
        move    b,x:(r0+D_B0)                                   ; B0 (limited)
        move    x:(r0+D_B0),x0
        tfr     x0,b
        asl     b                                               ; B2
        move    b1,x:(r0+D_B2)
        neg     b
        eor     #>$800000,b                                     ; $800000 - B2 (B1)
        move    b1,x:(r0+D_OB2)
; K64 = rs (kA + rs kB)
        move    x:(r0+D_LR3),b
        move    x:(r0-N_RS),x0
        move    x:(r0+D_LR4),x1
        mac     x1,x0,b
        move    b,x1                                            ; kA + rs kB (limited)
        mpy     x1,x0,b
        move    b,x:(r0)                                        ; K64
; G8 = 2 (AG_8 gA + BG gB)
        move    n1,x0
        move    x:(r0+D_LR5),x1
        mpy     x1,x0,b
        move    x:(r0-N_BG),x0
        move    x:(r0+D_LR6),x1
        mac     x1,x0,b
        asl     b
        move    b,x:(r0+D_G8)                                   ; G8
        bsr     zcls                                            ; this block's oscillator path
zsmp:
; ===== the sample: amp envelope + the MEG into the declicker (amp / 16)
        move    x:(r2)+,x0      y:(r6),y0                       ; M_AMP ; AMP2
        mpy     y0,x0,a         x:(r2)+,x1                      ; AMP2 M ; K8
        move    x:(r2)+,y1                                      ; MEG2
        move    a,y0                                            ; AMP2'
        mpy     y0,#3,a                                         ; AMP2'/8
        mac     y1,x1,a         y0,y:(r6)+                      ; + K8 MEG2 = u (unstored) ; AMP2
; declicker SVF (s2 0, s3 8)
        move    x:(r2)+,x0      y:(r6)+,b                       ; DA2 ; ic2
        sub     b,a             y:(r6),y1                       ; u - ic2 ; ic1
        move    a,y0                                            ; v3
        mpy     y0,x0,a         x:(r2)+,x0                      ; DA2 v3 ; DA1
        macr    x0,y1,a         x:(r2)+,x0                      ; v1 ; DA3
        mpy     y0,x0,a         a,x1                            ; DA3 v3 ; x1 = v1
        asr     #8,a,a
        add     a,b             x:(r2)+,x0                      ; ic2 + (DA3 v3 >> 8) ; DA2
        macr    x0,y1,b                                         ; v2
        tfr     x1,a            b,y0                            ; v1 ; y0 = v2
        asl     a
        sub     y1,a                                            ; 2 v1 - ic1
        asl     b               a,y:(r6)-                       ; 2 v2 ; ic1'
        move    y:(r6),y1                                       ; ic2
        sub     y1,b            x:(r2)+,x1                      ; 2 v2 - ic2 ; SC
        mpy     x1,y0,a         b,y:(r6)+                       ; v2 SC ; ic2'
        move    (r6)+
        move    a,n3                                            ; ADS
; ---- oscillator: 2 samples into the state banks' oscillator words (r4, step 9), by the block's path (BCLS)
        move    x:(r2)+,r0                                      ; BCLS
        move    x:(r2)+,x1      y:(r6),a                        ; W1 ; PH
        move    n2,x0                                           ; INC2
        jmp     (r0)
; a block with a wrap (zcls): the wrapping phase q (P, or the square's: QOFF) checked every output sample; within 3
; 2x steps of its wrap, the exact path (zsqx) for this output sample, else as zfst
zwrp:
        move    x:(r2)+,r0                                      ; BLK
        tfr     a,b
        move    x:(r0+B_QOFF),y0
        eor     y0,b
        move    b1,b                                            ; q0
        add     x0,b
        add     x0,b
        add     x0,b
        cmp     #>$7fffff,b
        bgt     zsqx
        jclr    #0,y0,zfs1                                      ; QOFF bit 0: the square's edge in the block
        bra     zed1
; the square's edge (zcls): th = sat(u), u = 0.7 x (the tanh's argument: twin_lite.h usat), linear in the block:
; osc_k = L_k + W2 sat(u_k), L_k = L0 + k D (the saw and W3, 24 bits), u_k = U0 + k DU (U kept / 2^8 in BLK)
zedg:
        move    x:(r2)+,r0                                      ; BOFF = BLK
zed1:
        add     x0,a            x:(r0)+,y1                      ; ; D
        add     x0,a            x:(r0)+,y0                      ; P_2 ; W2
        move    x:(r0)+,b       a,y:(r6)+                       ; L ; PH
        move    x:(r0)+,a                                       ; U / 2^8
        move    x:(r0)-,x0                                      ; DU
        asl     #8,a,a                                          ; U
        add     x0,a
        add     y1,b            a,x1                            ; L_1 ; th_1 = sat(u_1)
        mac     x1,y0,b
        mac     -x1,y0,b        b,y:(r4)+n4                     ; osc_1 ; L_1 again
        add     x0,a
        add     y1,b            a,x1
        mac     x1,y0,b
        mac     -x1,y0,b        b,y:(r4)+n4                     ; osc_2
        asr     #8,a,a
        move    a1,x:(r0)-                                      ; U / 2^8
        move    b1,x:(r0)                                       ; L
        bra     zosc
; a block with no BLEP: th clamped: osc_k = W1 P_k + W2 th_k + W3 = C0 + k D, C running in BLK
zfst:
        move    x:(r2)+,r0                                      ; BOFF = BLK
zfs1:
        add     x0,a
        add     x0,a                                            ; P_2
        move    x:(r0)+,y1
        move    x:(r0)+,y0                                      ; D
        move    x:(r0)+,b
        move    x:(r0)-,b0                                      ; C
        add     y,b             a,y:(r6)+                       ; osc_1 ; PH
        move    b,y:(r4)+n4
        add     y,b
        move    b,y:(r4)+n4                                     ; osc_2
        move    b1,x:(r0)+
        move    b0,x:(r0)                                       ; C
zosc:
; ---- 2x: pre-HP, the TB-303 filter; two outputs into the half-band
        move    y:(r4+6),y1                                     ; YY4 (PP+6): every oscillator path leaves r4 at PP
ZFS     macro
        move    x:(r1)+,x0      y:(r4)+,b                       ; K64 ; osc (the ladder's input as it is)
        mpy     x0,y1,a         x:(r1)+,x0      y:(r4)+,y0     ; k y4 ; FBB ; fbx
        asl     #5,a,a
        move    a,x1                                            ; fbin
        mpy     x1,x0,a         x1,y:(r5)+                      ; FBB fbin ; FBX' = fbin
        mac     -y0,x0,a        x:(r1)+,x0      y:(r4)+,y1     ; - FBB fbx ; FBA ; fby
        macr    x0,y1,a                                         ; fby'
        move    a,y:(r5)+                                       ; FBY'
        asl     a               x:(r1)+,x0      y:(r4)+,y1     ; 2 fby' ; B2 ; Y1
        sub     a,b             x:(r1)+,x1                      ; y0in ; OB2
        mpy     y1,x1,a         b,y0                            ; OB2 Y1 ; y0 = y0in
        mac     y0,x0,a         y:(r4)+,y1                      ; B2 y0in ; Y2
        macr    x0,y1,a         x:(r1)+,x0      y:(r4)+,y0     ; B2 Y2 -> Y1' ; B0 ; Y3
        mpy     y1,x1,b         a,y1                            ; OB2 Y2 ; y1 = Y1'
        mac     y0,x0,b         a,y:(r5)+                       ; B0 Y3 ; Y1'
        macr    x0,y1,b         y:(r4)+,y1                      ; B0 Y1' -> Y2' ; Y4
        mpy     x1,y0,a         b,y0                            ; OB2 Y3 ; y0 = Y2'
        mac     x0,y1,a         b,y:(r5)+                       ; B0 Y4 ; Y2'
        macr    y0,x0,a                                         ; B0 Y2' -> Y3'
        mpy     y1,x1,b         a,y0                            ; OB2 Y4 ; y0 = Y3'
        macr    y0,x0,b         x:(r1)+,x0      a,y:(r5)+      ; B0 Y3' -> Y4' ; G8 ; Y3'
        move    b,y1                                            ; y1 = Y4'
        mpy     x0,y1,a         b,y:(r5)+n5                     ; G8 Y4' ; Y4' (and skip the next bank's oscillator word)
        asl     #4,a,a                                          ; 2 g y4 / 8 (unstored)
        endm
        ZFS
        move    a,n0                                            ; first output (even, for the delay)
        ZFS
        move    a,y:(r7)+                                       ; second output (odd, into the taps)
; ---- the half-band: one output sample
        move    n7,r0
        move    #10,m0
        move    n0,y0
        move    y0,y:(r0)+                                      ; the first output into the delay
        move    y:(r0),a                                        ; the centre: the delay's oldest
        asr     a
        move    r0,n7
        move    x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a         x:(r2)+,x0      y:(r7)+,y0
        mac     y0,x0,a
        move    #>$ffffff,m0
; ---- post: allpass 14 Hz, high-pass, notch 7.5 Hz (x in a, fs 8)
        move    x:(r2)+,x1      a,y0                            ; APB ; y0 = x
        move    y:(r6),b                                        ; apx
        mac     x1,y0,b         x:(r2)+,x1      y0,y:(r6)+     ; apx + APB x ; APA ; APX = x
        move    y:(r6),y1                                       ; apy
        macr    y1,x1,b                                         ; apy'
        move    x:(r2)+,x1      b,y0                            ; HP2B ; y0 = x2
        mpy     x1,y0,a         y0,y:(r6)+                      ; HP2B x2 ; APY
        move    y:(r6),y1                                       ; h2x
        mac     -y1,x1,a        x:(r2)+,x1      y0,y:(r6)+     ; - HP2B h2x ; HP2A ; H2X = x2
        move    y:(r6),y1                                       ; h2y
        macr    y1,x1,a                                         ; x3 = h2y'
        move    a,y0
        move    y0,n0                                           ; x3
        move    x:(r2)+,x1      y0,y:(r6)+                      ; NHB ; H2Y
; the notch: band = low-pass(p1) of high-pass(p2) of x3 (twin_lite.h post); notch = x3 - k band
        mpy     x1,y0,a         y:(r6),y1                       ; NHB x3 ; nhx
        mac     -y1,x1,a        x:(r2)+,x1      y0,y:(r6)+     ; - NHB nhx ; NHA ; NHX = x3
        move    y:(r6),y1                                       ; nhy
        macr    y1,x1,a         x:(r2)+,x1                      ; hp ; NLC
        move    a,y0                                            ; hp
        mpy     x1,y0,a         y0,y:(r6)+                      ; NLC hp ; NHY = hp
        move    y:(r6),y1                                       ; nlx
        mac     y1,x1,a         x:(r2)+,x1      y0,y:(r6)+     ; + NLC nlx ; NLA ; NLX = hp
        move    y:(r6),y1                                       ; nly
        macr    y1,x1,a         x:(r2)+,x1                      ; band ; NKK
        move    a,x0                                            ; band
        mpy     x1,x0,a         x0,y:(r6)+                      ; NKK band ; NLY
        asl     #3,a,a
        move    n0,b                                            ; x3
        sub     a,b                                             ; notch
        move    b,y0
; ---- amp, level, top rounding
        move    n3,x1                                           ; ADS
        mpy     x1,y0,a         y:(r6),y1                       ; ; tops
        asl     #5,a,a                                          ; y (unstored)
        sub     y1,a            x:(r2)+,x1                      ; y - tops ; TOPA
        move    a,y0
        mpyr    x1,y0,a                                         ; v
        move    a,x0
        add     y1,a                                            ; v + tops
        move    a,y0                                            ; yy
        add     x0,a                                            ; yy + v
        move    x:(r2)+,x1      a,y:(r6)+                       ; GD8 ; TOPS
        ODRIVE
        move    x:(r2),r0                                       ; OUTP
        nop
        move    y0,x:(r0)+
        move    r0,x:(r2)+                                      ; OUTP (r2 back at XW)
zsend:
        move    #>XC,r0
        move    r7,x:(r0+D_PR7)
        move    n7,x:(r0+D_PN7)
        move    r3,x:(r0+D_PR3)
        MLIN
        rts

; ---- exact, each 2x sample as twin_lite.h tick, the BLEP only where |p| >= 1 - INC2 (zblep decides there): a whole
; block with both phases wrapping (zsq2), or one output sample at a wrap (zsqx, from zwrp)
zsq2:
        move    (r2)+                                           ; past BOFF
zsqx:
        move    #>$7fffff,b
        sub     x0,b
        add     #<$1,b
        move    b,y1                                            ; 1 - INC2
        move    #>OCB,r1                                        ; S70 C437 W2 W1A W3, a ring
        move    #4,m1
        do      #2,zsqe
        move    y:(r6),a
        add     x0,a
        move    a1,a                                            ; P (wrapped)
        move    a,y:(r6)
        cmpm    y1,a
        blt     zsq3
        bsr     zblep                                           ; the saw's BLEP (b)
        add     b,a
zsq3:
        move    a1,n0
        move    y:(r6),a
        eor     #>$800000,a                                     ; half a cycle on (A1 only:
        move    a1,a                                            ;  re-extend the sign)
        clr     b                                               ; no BLEP
        cmpm    y1,a
        blt     zsq4
        bsr     zblep                                           ; the square's BLEP (b; a = s kept)
; the clip of the plain phase, then the BLEP: the clipped step is full scale, as the phase's (twin_lite.h)
zsq4:
        move    x:(r1)+,x1      a,y0                            ; S70H ; s
        mpy     x1,y0,a         x:(r1)+,y0                      ; S70H s ; KC
        mac     x1,y0,a         x:(r1)+,x1                      ; + S70H KC = u / 2^8 ; W2
        asl     #8,a,a
        move    a,y0                                            ; sat(u)
        add     y0,b
        move    b,y0                                            ; th = sat(u) + BLEP (limited)
        mpy     x1,y0,b         x:(r1)+,x1                      ; W2 th ; W1A
        move    n0,y0
        mac     x1,y0,b         x:(r1)+,x1                      ; + W1 saw ; W3
        add     x1,b
        move    b,y:(r4)+n4
zsqe:
        move    #>XC,r1
        move    #6,m1
; past an exact output sample the block's path and words are made again from here (zcls: the wrap is behind)
        lua     (r6-3),r6                                       ; YW2 (r6 was at PH)
        move    #>XC,r0
        bsr     zcls
        lua     (r6+4),r6
        bra     zosc

; ---- zcls: this block's oscillator path (BCLS) and its words (BLK), the saw alone as the square with W2 = W3 = 0.
; L = (2N+1) INC2 (N = 2^LITEL output samples); c = s0 + L, the square's phase one 2x sample past the block.
;   no wrap: zfst, th_k = thA + (k-1) dth: clamped all through (c <= SQLO, s_1 >= SQHI) thA the clamp, dth 0 (exact);
;     else (the edge) thA = th(s_1), dth = (th(c) - th(s_1)) / 2N
;   the saw wraps (not the square): zwrp, th as the edge, J = -2 W1 (P drops by 2), QOFF 0
;   the square wraps (not the saw), its both sides clamped: zwrp, thA TPV, J = W2 (TNV - TPV), QOFF $800000
;   else (both wrap, or a side not clamped): zsq2. D = W1 INC2 + W2 dth; C0 = W1 P0 + W2 thA + W3 - W2 dth (exact).
; In: r0 = XC (linear), r6 = YW2, n2. Uses a b x0 x1 y0 y1 n0 n1 (twin_lite.h classify).
zcls:
        move    n2,x0
        move    y:(r6+3),a                                      ; P0
        tfr     x0,b
        asl     #LITEA,b,b
        add     x0,b
        move    #>$7fffff,x1
        asr     b
        move    b,y1                                            ; L / 2 (L passes 1 on the top notes: L / 2 fits)
        asl     b                                               ; L
        add     a,b                                             ; the saw's end
        eor     #>$800000,a
        move    a1,a                                            ; s0
        move    #>zfst,n1
        cmp     x1,b
        bgt     zcsw
        move    x:(r0+XD_S70),b                                 ; S70H (the record's SQ word; 0: the saw alone)
        tst     b
        beq     zchi                                            ; the saw alone, no wrap: zfst (th unused)
        tfr     a,b
        add     y1,a
        add     y1,a                                            ; c = s0 + 2 (L / 2)
        add     x0,b                                            ; s_1
        move    #0,y1
        cmp     x1,a
        bgt     zcqw
        cmp     #>SQLOV,a
        ble     zclo
        cmp     #>SQHIV,b
        bge     zchi
        move    #>zedg,n1
; the square's edge (zedg, or zwrp with QOFF 1): L0 and D from zcco with th 0, then U = u(s_0) / 2^8, DU = sat(u'(INC2))
zced:
        sub     x0,b
        move    b,n0                                            ; s_0
        clr     a
        clr     b
        bsr     zcc2                                            ; D = W1 INC2, C = W1 P0 + W3 (n1 -> BCLS)
        move    n0,y0
        move    x:(r0+XD_S70),x1                                ; S70H
        mpy     x1,y0,a                                         ; S70H s_0
        mpy     x1,x0,b                                         ; S70H INC2
        move    x:(r0+XD_C437),y0                               ; KC
        mac     x1,y0,a                                         ; + S70H KC
        move    x:(r0+XD_W2),x1                                 ; W2
        asl     #8,b,b                                          ; DU (limited at the store)
        move    x1,x:(r0+D_BDL)                                 ; W2
        move    a1,x:(r0+D_BCL)                                 ; U / 2^8
        move    b,x:(r0+D_BDU)                                  ; DU
        move    #>1,x1
        move    x1,x:(r0+D_QOFF)                                ; (zwrp: the saw's phase, the edge's path)
        rts
zcsw:
        clr     b
        move    b,x:(r0+D_QOFF)                                 ; the saw's phase is checked
        move    #>zwrp,n1
        move    x:(r0+XD_S70),b                                 ; S70H (the record's SQ word; 0: the saw alone)
        tst     b
        beq     zchi                                            ; the saw alone (th unused)
        tfr     a,b
        add     y1,a
        add     y1,a                                            ; c = s0 + 2 (L / 2)
        add     x0,b                                            ; s_1
        cmp     x1,a
        bgt     zcbl                                            ; both wrap
        cmp     #>SQHIV,b
        bge     zchi                                            ; the edge behind: th clamped
        bra     zced
zcqw:
        cmp     #>SQHIV,b
        blt     zcbl                                            ; the edge and the wrap in one block
        move    #>$800000,x1
        move    x1,x:(r0+D_QOFF)                                ; the square's phase is checked
        move    #>zwrp,n1
        bra     zchi                                            ; th TPV until the wrap
zclo:
        move    #>SQTNV,y0
        bra     zcco
zchi:
        move    #>SQTPV,y0
        move    #0,y1
zcco:
        move    x:(r0+XD_W2),x1
        mpy     y1,x1,b                                         ; W2 dth
        mpy     x1,y0,a                                         ; W2 thA
        sub     b,a
zcc2:
        move    x:(r0-N_W1),x1
        mac     x1,x0,b                                         ; D
        move    b1,x:(r0+D_BDH)
        move    b0,x:(r0+D_BDL)
        move    y:(r6+3),y1                                     ; P0
        mac     y1,x1,a                                         ; + W1 P0
        move    x:(r0+XD_W3),x1
        add     x1,a                                            ; + W3: C0
        move    a1,x:(r0+D_BCH)
        move    a0,x:(r0+D_BCL)
zcst:
        move    n1,x:(r0-N_BCLS)
        rts
zcbl:
        move    #>zsq2,n1
        bra     zcst
; ---- BLEP: a1 = phase p (A0 = 0), x0 = inc  ->  b = the polyBLEP's correction (+-w^2, 0 when none), a kept
zblep:
        tfr     a,b
        add     #>$400000,b
        add     #>$400000,b             ; b = p + 1 (just after the wrap)
        cmp     x0,b
        blt     zbla
        tfr     a,b
        neg     b
        add     #>$400000,b
        add     #>$400000,b             ; b = 1 - p (just before the wrap)
        cmp     x0,b
        ble     zblb
        clr     b
        rts
zbla:
        neg     b
        add     x0,b                    ; inc - (p + 1)
        bsr     zdiv
        mpy     y0,y0,b
        rts
zblb:
        neg     b
        add     x0,b                    ; inc - (1 - p)
        bsr     zdiv
        mpy     -y0,y0,b
        rts
zdiv:                                   ; y0 = b / x0 (24 quotient bits)
        andi    #$fe,ccr
        do      #12,zdve                        ; no REP (above)
        div     x0,b
        div     x0,b
zdve:
        move    b0,y0
        rts
