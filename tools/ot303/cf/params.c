/* SPDX-License-Identifier: MIT
 * SPDX-FileCopyrightText: 2026 Zac Kyoti
 * SPDX-FileCopyrightText: 2009 Robin Schmidt (Open303, MIT: the algorithm and constants ported here; tools/ot303/LICENSE.Open303.txt)
 *
 * OT-303: the knobs -> the engine's host words (params.h). Open303's own formulas (rosic_Open303.cpp:
 * calculateEnvModScalerAndOffset, DecayEnvelope / LeakyIntegrator coefficients, triggerNote's accent
 * switch), evaluated in fixed point; the constants come from tools/ot303/params_check.cpp gen
 * (params_const.h). Held against the double-precision originals by params_check.cpp check.
 * Written for the ColdFire's size: 32-bit divides only (the 5407 has them in hardware), 64-bit
 * multiplies (libgcc's __muldi3), no 64-bit division, no floating point.
 */
#include "params.h"
/* BLACKPYRAMIDS_303 body (the new voice): reference/handoffs/BP_BODY_STUDY.md, tools/ot303/body/gen_body.py */
#include "body_tables.h"
uint32_t ot_body_res_q8 = 0xffffffffu;                      /* record.c: the tapered RES, 8.8, for the next cont */
uint32_t ot_body_acc_q8 = 0xffffffffu;                      /* record.c: the tapered ACCENT, 8.8, for the next note */
#include "params_const.h"
#if defined(OT303_LITE) || defined(OT303_MIXED) || defined(OT303_R4F)
#include "lite_tune.h"
#endif

static ot_w clamp24(int64_t v) {
    return v > 0x7fffff ? 0x7fffff : v < -0x800000 ? -0x800000 : (ot_w)v;
}
/* a Q`q` value -> a Q23 word, rounded half up */
static ot_w q23(int64_t v, unsigned q) {
    return clamp24((v + ((int64_t)1 << (q - 24))) >> (q - 23));
}
/* 2^(a / 2^24) as Q30, a <= 0 (the knob curves only need the falling side): 2^(j/64) from the table
 * times e^u, u = t ln2 / 2^24 < 0.011, to u^3 (relative error < 1e-9) */
static uint32_t exp2q(int32_t a) {
    int32_t i = a >> 24;                       /* floor */
    uint32_t f = (uint32_t)a & 0xffffff, j = f >> 18, t = f & 0x3ffff;
    int64_t u = ((int64_t)t * OT_LN2_Q38) >> 32;            /* Q30 */
    int64_t u2 = (u * u) >> 31;                             /* u^2 / 2 */
    int64_t u3 = (((u2 * u) >> 30) * OT_RCPN[3]) >> 32;     /* u^3 / 6 */
    int64_t v = ((int64_t)OT_EXP2[j] * (((int64_t)1 << 30) + u + u2 + u3) + ((int64_t)1 << 29)) >> 30;
    return -i >= 31 ? 0 : (uint32_t)(v >> -i);
}
/* 1 - e^-x (sign < 0) or e^x - 1 (sign > 0), x >= 0 in Q`q`, the series to x^5 (x < 0.08 here);
 * the 1/n by Q32 reciprocals */
static int64_t expm1q(int64_t x, unsigned q, int sign) {
    int64_t t = x, s = x;
    for (int n = 2; n <= 5; ++n) {
        t = (((t * x) >> q) * OT_RCPN[n]) >> 32;
        s += (sign < 0 && !(n & 1)) ? -t : t;
    }
    return s;
}
#if defined(OT303_LITE) || defined(OT303_MIXED)
/* OT303_MIXED (an A/B test image only): the lite voice on payload A's tracks (5-8), the voice on payload B's (1-4);
 * control.c sets ot_lite_now for the track being made (record.c defines it) */
#ifdef OT303_MIXED
extern unsigned ot_lite_now;
#define LITE_ON (ot_lite_now)
#else
#define LITE_ON 1
#endif
/* the lite voice (tools/ot303/lite/, WIP): its DSP steps the control path once every N = 2^OT303_LITE_LOG2N samples
 * (4, or 8 with -DOT303_LITE_LOG2N=3), so the per-sample coefficients go out raised to the Nth power: c^N, and
 * 1 - (1 - g)^N for the slew (squared LOG2N times, each product rounded, Q23) */
#ifndef OT303_LITE_LOG2N
#define OT303_LITE_LOG2N 2
#endif
static ot_w lite_pow4(int64_t c) {
    for (int i = 0; i < OT303_LITE_LOG2N; i++) c = (c * c + ((int64_t)1 << 22)) >> 23;
    return (ot_w)(c > 0x7fffff ? 0x7fffff : c);
}
static ot_w lite_ctl4(int64_t g) {
    int64_t om = ((int64_t)1 << 23) - g, r;
    if (om > 0x7fffff) om = 0x7fffff;
    r = ((int64_t)1 << 23) - lite_pow4(om);
    return (ot_w)(r > 0x7fffff ? 0x7fffff : r);
}
#endif
/* the main envelope for a decay rate x = 1 / (0.001 tau fs) (Q41): c, and 0.5 / c (Q47, hi/lo) */
static void meg(int64_t x, struct ot_note *n) {
    n->c_meg = q23(((int64_t)1 << 41) - expm1q(x, 41, -1), 41);
#if defined(OT303_LITE) || defined(OT303_MIXED)
    if (LITE_ON) n->c_meg = lite_pow4(n->c_meg);
#endif
    int64_t m = (((int64_t)1 << 41) + expm1q(x, 41, 1)) << 5;     /* 0.5 e^x, Q47 */
    n->m48h = (ot_w)(m >> 24);
    n->m48l = (ot_w)(m & 0xffffff);
}

/* pitch: A4 = 440 + (TUNE - 64) 80 / 127 Hz, f = A4 2^((note - 69) / 12), inc = 2 f / (4 fs):
 * (127 A4) * OT_INC12[s] >> (31 - o), the semitone's 2^(s/12) 2^54 / (127 * 88200) */
static ot_w inc_of(const uint8_t k[12]) {
    int d = (int)ot_note_number(k[OT_PTCH]) - 69;
    int o = d >= 0 ? d / 12 : -((11 - d) / 12), s = d - 12 * o;
    int64_t t127 = 440 * 127 + ((int)k[OT_TUNE] - 64) * 80;
    unsigned sh = (unsigned)(31 - o);
    return clamp24((t127 * (int64_t)OT_INC12[s] + ((int64_t)1 << (sh - 1))) >> sh);
}

void ot_params_cont(const uint8_t k[12], struct ot_cont *c) {
    ot_params_cont_q8(k, (unsigned)k[OT_CUT] << 8, (unsigned)k[OT_ENV] << 8, c);
}

void ot_params_cont_q8(const uint8_t k[12], unsigned cut_q8, unsigned env_q8, struct ot_cont *c) {
    /* slide: the pitch slew limiter, tau = 0.2 * (1.5625 SLID) ms; SLID 0 = no slew.
     * x = 1 / (13.78125 SLID) = 2^39 / (1764 SLID) as Q32, by two 32-bit divides */
    unsigned s = k[OT_SLID];
    if (!s) c->cs = 0x7fffff;
    else {
        uint32_t d = 1764u * s, q1 = 0x80000000u / d, r = 0x80000000u % d;
        int64_t x = ((int64_t)q1 << 8) + (((r << 8) + d / 2) / d);
        c->cs = q23(expm1q(x, 32, -1), 32);
    }
#if defined(OT303_LITE) || defined(OT303_MIXED)
    if (LITE_ON) c->cs = lite_ctl4(c->cs);
#endif
    /* cutoff 200 * 50^f Hz and env mod: Open303's measured mapping (scaler and offset lines), Q28 */
    /* Q24; with an integer knob (cut_q8 = CUT << 8) the same words as before MT24 */
    int64_t fc = (((uint32_t)cut_q8 << 16) + 63) / 127, e = (((uint32_t)env_q8 << 16) + 63) / 127;
    int64_t cc = OT_A0 + ((OT_A1 * fc) >> 24);
    int64_t slo = ((OT_SLOF * e) >> 24) + OT_SLOC, shi = ((OT_SHIF * e) >> 24) + OT_SHIC;
    int64_t sc = slo + (((shi - slo) * cc) >> 28);
    int64_t off = ((OT_OF * cc) >> 28) + OT_OC;
    int64_t l = ((OT_LOG50 * fc) >> 24) - ((sc * off) >> 28);
    c->l0_16 = q23(l, 28 + 4);
    c->es8 = q23(sc, 28 + 3);
    /* body: the cutoff table starts at OT_LT_BASE_HZ, OT_LT_SPO entries an octave (the DSP indexes 1/32 of the word's
     * octave unit): the base moves up by log2(200 / floor) and every cutoff word scales by OT_LT_SPO / 32 */
    c->l0_16 = clamp24((((int64_t)c->l0_16 + OT_LT_OFF_Q23) * OT_LT_SCALE_Q20) >> 20);
    c->es8 = clamp24(((int64_t)c->es8 * OT_LT_SCALE_Q20) >> 20);
    /* resonance: rs = (1 - e^-3r) / (1 - e^-3) */
    /* the 303-matched RES taper, 8.8 (record.c), and the ring law: rs x (1 - ring_d RES/127 (fc / 1 kHz)^q) */
    uint32_t rq8 = ot_body_res_q8 != 0xffffffffu ? ot_body_res_q8 : (uint32_t)k[OT_RES] << 8;
    int64_t y = exp2q(-(int32_t)(((int64_t)rq8 * OT_RES_ARG24) >> 8));
    int64_t rs = ((((int64_t)1 << 30) - y) * OT_RES_K) >> 30;
    {
        unsigned ci = cut_q8 >> 8, cf = cut_q8 & 255u; if (ci > 127) { ci = 127; cf = 256; }
        int64_t rf = OT_RINGF[ci] + (((int64_t)(OT_RINGF[ci + 1] - OT_RINGF[ci]) * cf) >> 8);          /* Q20 */
        uint32_t r16 = (rq8 << 16) / (127u * 256u);          /* RES / 127, Q16 (a 32-bit divide) */
        int64_t m = ((int64_t)1 << 20) - ((((OT_RING_D_Q20 * (int64_t)r16) >> 16) * rf) >> 20);       /* Q20 */
        rs = (rs * m) >> 20;
    }
    if (rs > ((int64_t)1 << 30)) rs = (int64_t)1 << 30;
    c->rs = q23(rs, 30);
    int64_t rs2 = (rs * rs) >> 30;
    c->ag_8 = q23(((int64_t)1 << 30) - rs2, 33);
    int64_t p = (rs * (((int64_t)1 << 30) + rs)) >> 30;    /* rs (1 + rs), Q30 */
    c->bg = q23((p * OT_RCP17X8) >> 32, 30);                /* * 8 / 17 */
    c->bg = clamp24(((int64_t)c->bg * OT_G_MULT_Q20) >> 20);  /* body: the make-up gain x g_mult */
    /* volume: (VOL / 127)^2 */
    /* MT13: VOL 0 silent, 1..64 -30 dB .. the top level, 65..127 the top level driven 0 .. +4.5 dB (the
     * output drive / 8; 0: none, the DSP skips it); the soft attack faded by RES (MT10) */
    c->sc = (ot_w)(((int64_t)OT_SC[k[OT_VOL] & 127] * OT_RTRIM[k[OT_RES] & 127] + 8192) >> 14);   /* MT34: the RES trim */
    {   /* body: the level follows the cutoff, (fc / 1 kHz)^lg_p, and the output runs 4.4 dB lower (no hard clips) */
        unsigned ci = cut_q8 >> 8, cf = cut_q8 & 255u; if (ci > 127) { ci = 127; cf = 256; }
        int64_t lg = OT_LG[ci] + (((int64_t)(OT_LG[ci + 1] - OT_LG[ci]) * cf) >> 8);                   /* Q20 */
        c->sc = clamp24((((int64_t)c->sc * lg) >> 20) * OT_SC_MULT_Q20 >> 20);
        /* more level into the VOL drive (VOL 65..127; ramped from VOL 65, so no jump) */
        if (k[OT_VOL] > 64) c->sc = clamp24(((int64_t)c->sc * OT_DRIVE_Q20[(k[OT_VOL] & 127) - 65]) >> 20);
    }
    c->gd8 = k[OT_VOL] > 64 ? OT_GD8[(k[OT_VOL] & 127) - 65] : 0;
    c->rc1 = k[OT_RES] >= 115 ? 0 : OT_RC1[k[OT_RES] > 100 ? k[OT_RES] - 100 : 0];
    c->rc1b = c->rc1;                                /* (the soft attack before the switches: ot_params_lite_pitch) */
#ifdef OT303_ATK05
    if (LITE_ON) c->rc1 = (ot_w)(((int64_t)c->rc1 * c->rc1 + (1 << 22)) >> 23);     /* listening switch: tau halved (1 -> 0.5 ms) */
#endif
#if defined(OT303_LITE) || defined(OT303_MIXED)
    if (LITE_ON) c->rc1 = lite_pow4(c->rc1);
#endif
    /* waveform: blend b = WAVE / 127; osc/2 = G (-(1 - b)/2 saw + b/4 tanh(..) + b sqDC / 4); MT29: G the WAVE
     * gain (Q14), which holds the saw's loudness across the blend (Open303 has none: the blends sound up to
     * 2-3 dB quieter) */
    uint32_t w = k[OT_WAVE];
    int64_t g = OT_WGAIN[w & 127];
    c->w1 = -(ot_w)(((int64_t)((((127 - w) << 22) + 63) / 127) * g + 8192) >> 14);
    c->w2 = (ot_w)(((int64_t)(((w << 21) + 63) / 127) * g + 8192) >> 14);
    c->w3 = -(ot_w)(((int64_t)((((w * (uint32_t)OT_SQDC4_MAG_Q30 + 63) / 127 + 64) >> 7)) * g + 8192) >> 14);
#if defined(OT303_LITE) || defined(OT303_MIXED)
    /* the lite voice's oscillator words are the ladder's input as they are: the weights a quarter (rounded) */
    if (LITE_ON) {
    c->w1 = (ot_w)(((int32_t)c->w1 + 2) >> 2); c->w2 = (ot_w)(((int32_t)c->w2 + 2) >> 2); c->w3 = (ot_w)(((int32_t)c->w3 + 2) >> 2);
    }
#endif
    c->sq = w ? 1 : 0;
    c->w1b = c->w1; c->w2b = c->w2; c->w3b = c->w3; c->scb = c->sc;     /* (the lite voice's words before ot_params_lite_pitch) */
}

#if defined(OT303_LITE) || defined(OT303_MIXED) || defined(OT303_R4F)
/* the words that follow the note (round 4, WIP; lite_tune.h), from c's own: record.c calls it after
 * ot_params_cont and whenever PTCH or TUNE change (they are not continuous knobs). res_knob: the RES knob (not tapered).
 *   the square's slope: S70H (the record's SQ word, the DSP's S70) at most 2^38 / INC2 so its rising edge spans at least
 *     2 2x samples (INC2 = 2 inc; (2^32 / INC2) << 6 by a 32-bit divide), the low notes' S70H at most; 0: the saw alone
 *   the top-note tamer, t = TOPN(PTCH) TOPR(RES) (F#5 .. C7, RES 64 .. 127): the oscillator words x 10^(-6t/20) before
 *     the ladder (no internal clip up top at RES 118+), the level x 10^(+3t/20) after it (the resonant peak 3 dB lower)
 *   the blends' level beside the saw's by RES: x 1 + (RBOOST - 1) WSHAPE (up to +1.4 dB, never down)
 * lite 0: the 4x voice (OT303_R4F): the tamer and the blends' level only (its square's slope is the builder's S70) */
void ot_params_lite_pitch(const uint8_t k[12], unsigned res_knob, struct ot_cont *c, unsigned lite) {
    unsigned p = k[OT_PTCH] > 96 ? 96 : k[OT_PTCH], r = res_knob & 127, w = k[OT_WAVE] & 127;
    unsigned tt = (OT_LITE_TOPN[p] * (unsigned)OT_LITE_TOPR[r] + 128) >> 8, ti = (tt + 2) >> 2;
    int32_t pre = OT_LITE_TPRE[ti];
    c->w1 = (ot_w)(((int64_t)c->w1b * pre + 8192) >> 14);
    c->w2 = (ot_w)(((int64_t)c->w2b * pre + 8192) >> 14);
    c->w3 = (ot_w)(((int64_t)c->w3b * pre + 8192) >> 14);
    int64_t b = 16384 + ((((int64_t)OT_LITE_RBOOST[r] - 16384) * OT_LITE_WSHAPE[w] + 128) >> 8);
    c->sc = clamp24(((((int64_t)c->scb * OT_LITE_TPOST[ti] + 8192) >> 14) * b + 8192) >> 14);
    c->sq = w ? 1 : 0;                          /* (the 4x voice: OT303_R4F) */
#if defined(OT303_ATK05) && (defined(OT303_LITE) || defined(OT303_MIXED))
    /* round 5: the lite voice's soft attack follows the note, 0.5 ms to F#5, 1 ms at C7, 1.5 ms at C8 (OT_LITE_RC1);
     * only the plain 1 ms case (MT10's RES fade reads the tapered RES and never leaves it: backlog 37) */
    if (lite && c->rc1b == OT_RC1[0]) c->rc1 = lite_pow4(OT_LITE_RC1[p]);
#endif
    if (lite && w) {
        uint32_t i2 = 2u * (uint32_t)inc_of(k), q = 0xffffffffu / (i2 ? i2 : 1u);
        uint32_t h = q > ((uint32_t)OT_LITE_S70H >> 6) ? (uint32_t)OT_LITE_S70H : q << 6;
        c->sq = (ot_w)(h < (uint32_t)OT_LITE_S70HMIN ? (uint32_t)OT_LITE_S70HMIN : h);
    }
}
#endif

unsigned ot_note_number(unsigned ptch) {
    return 12 + ot_ptch_top(ptch);                           /* a semitone a value: 0 C0 .. 72 C6 */
}

unsigned ot_note_name(unsigned ptch, char out[4]) {
    static const char nm[12][2] = {{'C', 0}, {'C', '#'}, {'D', 0}, {'D', '#'}, {'E', 0}, {'F', 0},
                                   {'F', '#'}, {'G', 0}, {'G', '#'}, {'A', 0}, {'A', '#'}, {'B', 0}};
    unsigned n = ot_note_number(ptch) - 12, s = n % 12, i = 0;
    out[i++] = nm[s][0];
    if (nm[s][1]) out[i++] = nm[s][1];
    out[i++] = (char)('0' + n / 12);
    out[i] = 0;
    return i;
}

void ot_params_note(const uint8_t k[12], struct ot_note *n) {
    n->inc_t = inc_of(k);
    /* accent: on when ACC > 0, amount ACC / 127 (Open303 triggerNote / slideToNote) */
    uint32_t a = k[OT_ACC];
    if (a) {
        meg(OT_X_ACC_BODY, n);                              /* body: the 303's accent decay (tau 68 ms, service notes) */
        n->m_amp_off = OT_M_AMP_OFF_A;                      /* accent release 50 ms */
        /* body: the tapered ACCENT in 8.8 (record.c), a << 8 when called without it */
        uint32_t aq8 = ot_body_acc_q8 != 0xffffffffu && ot_body_acc_q8 ? ot_body_acc_q8 : a << 8;
        n->ag8 = (ot_w)(((aq8 << 12) + 63) / 127);          /* accentGain / 8 */
        n->ag8 = clamp24(((int64_t)n->ag8 * OT_LT_SCALE_Q20) >> 20);   /* the cutoff table's scale */
        n->agf = 0xffffff;
        n->k8_on = clamp24(OT_K8_BASE + (ot_w)(((aq8 << 14) + 63) / 127));   /* (0.45 + 4 acc) / 8 */
    } else {
        /* decay 50 * 40^f ms (MT25: 50 ms .. 2 s; MT16 had Open303 VST's 200 ms .. 2 s): x = X0 2^(-f log2 40) */
        int64_t e2 = exp2q(-(int32_t)(k[OT_DEC] * OT_DEC_ARG24));
        meg((OT_X0 * e2) >> 30, n);
        n->m_amp_off = OT_M_AMP_OFF_N;                      /* release 2 ms (MT9) */
        n->ag8 = 0;
        n->agf = 0;
        n->k8_on = OT_K8_BASE;                              /* 0.45 / 8 */
    }
    n->m_amp_on = OT_M_AMP_ON_BODY;                         /* body: the 303's VCA decay (tau 1.35 s) */
    n->k8_on = clamp24(((int64_t)n->k8_on * OT_K8_MULT_Q20) >> 20);   /* body: the accent VCA amount */
    n->amp2 = OT_AMP2;
}

uint32_t ot_gate_samples(unsigned gate, uint32_t steplen) {
    return (uint32_t)(((uint64_t)steplen * (gate + 1)) >> 7);
}
