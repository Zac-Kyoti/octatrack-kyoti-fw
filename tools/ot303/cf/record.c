/* SPDX-License-Identifier: MIT
 * SPDX-FileCopyrightText: 2026 Zac Kyoti
 *
 * OT-303: the control record (record.h).
 */
#include "record.h"
#include "body_tables.h"
extern uint32_t ot_body_res_q8, ot_body_acc_q8;
#ifdef OT303_MIXED
unsigned ot_lite_now = 0;                                 /* the A/B test image: this track's voice is the lite one */
#define LITE_REC (ot_lite_now)
#elif defined(OT303_LITE)
#define LITE_REC 1u
#else
#define LITE_REC 0u
#endif
#ifdef OT303_BEST
#define C6_REC 1u                                         /* the heavy voice: the lite voice's range and minimum gate */
#else
#define C6_REC (LITE_REC)
#endif
#ifdef OT303_R4F
#define R4_REC 1u                                         /* round 4 on the 4x voice too (WIP) */
#else
#define R4_REC (LITE_REC)
#endif

ot_w ot_ease(ot_w s, ot_w t) {
    int32_t d = t - s;
    if (d > -8 && d < 8) return t;
    return s + d / 6;
}
/* a * b as the exact 64-bit product. OT303_BASE_RUNTIME (the Modwerk-base runtime only, tools/ot303/base_engine.py;
 * the card builds -- the standalone, KYOTI, octabam -- keep the plain multiply and their bytes): the ColdFire has no
 * 32 x 32 -> 64 multiply and libgcc's __muldi3 is a whole 64 x 64 one, so operands that fit in 32 bits (all of the
 * accent capacitor's but at the extremes) take four 16 x 16 products instead, any other the 64-bit multiply. The
 * same value for every input. */
#ifdef OT303_BASE_RUNTIME
#define OT_IDLE_SKIP 1
#define OT_STEADY 1     /* the steady frame (below): the base form only, for now */
typedef uint32_t __attribute__((may_alias)) ot_u32a;
/* a x b for 32-bit a and b, exact (m64's four products on 32-bit operands: m64 took 91 instructions a call, its
 * 64-bit operands spilled) */
static int64_t __attribute__((noinline)) m32(int32_t a, int32_t b) {
    const uint32_t ua = a < 0 ? 0u - (uint32_t)a : (uint32_t)a, ub = b < 0 ? 0u - (uint32_t)b : (uint32_t)b;
    const uint32_t ah = ua >> 16, al = ua & 0xffffu, bh = ub >> 16, bl = ub & 0xffffu;
    const uint32_t lh = al * bh, hl = ah * bl, lo = ua * ub;           /* the low word: the 32-bit product */
    const uint32_t mid = ((al * bl) >> 16) + (lh & 0xffffu) + (hl & 0xffffu);
    uint32_t hi = ah * bh + (lh >> 16) + (hl >> 16) + (mid >> 16);
    if ((a ^ b) < 0) { hi = ~hi + (lo == 0); return (int64_t)((uint64_t)hi << 32 | (0u - lo)); }
    return (int64_t)((uint64_t)hi << 32 | lo);
}
static int64_t __attribute__((noinline)) m64_any(int64_t a, int64_t b) {   /* one copy: the runtime's size counts */
    if (a != (int32_t)a || b != (int32_t)b) return a * b;
    uint32_t ua = a < 0 ? 0u - (uint32_t)a : (uint32_t)a, ub = b < 0 ? 0u - (uint32_t)b : (uint32_t)b;
    uint32_t al = ua & 0xffffu, ah = ua >> 16, bl = ub & 0xffffu, bh = ub >> 16;
    uint32_t ll = al * bl, lh = al * bh, hl = ah * bl, hh = ah * bh;
    uint32_t mid = (ll >> 16) + (lh & 0xffffu) + (hl & 0xffffu);
    uint64_t p = (uint64_t)(hh + (lh >> 16) + (hl >> 16) + (mid >> 16)) << 32 | (uint32_t)((ll & 0xffffu) | mid << 16);
    return (a < 0) != (b < 0) ? -(int64_t)p : (int64_t)p;
}
/* the sweep's operands fit in 32 bits (the decay, the capacitor and both paths' octaves); any other takes m64_any.
 * (An unsigned m32 beside it, 2027-01-01: inline, a settling frame 790 instructions but 124 code lines against 92; one
 * copy, 906 and 101. Both dearer in code lines, which the MKI pays for more than instructions: not taken.) */
static inline int64_t m64(int64_t a, int64_t b) {
    return __builtin_expect(a == (int32_t)a && b == (int32_t)b, 1) ? m32((int32_t)a, (int32_t)b) : m64_any(a, b);
}
#else
#define OT_IDLE_SKIP 0
#define OT_STEADY 0
#define m64(a, b) ((int64_t)(a) * (int64_t)(b))
#endif
static uint32_t pk(ot_w v) {
    uint32_t u = (uint32_t)v & 0xffffffu;
    return ((u & 0xffff00u) << 8) | (u & 0xffu);
}

/* the knobs ot_params_cont reads: only a change in one of these makes the continuous words again
 * (a PTCH lock or LFO changes k every step or frame and leaves them as they were) */
#define OT_CONT_KNOBS ((1u << OT_CUT) | (1u << OT_RES) | (1u << OT_ENV) | (1u << OT_WAVE) | \
                       (1u << OT_SLID) | (1u << OT_VOL))


#ifdef OT303_BASE_RUNTIME
/* The Modwerk-base form: a frame's event bits and note words (words 1, 16-26), out of line: most frames have neither
 * an event nor a repeat, and the ColdFire loads each code line it runs cold (record.h OT_EV_NREP) */
static void __attribute__((noinline, cold)) rec_events(volatile uint32_t *rec, struct ot_voice *v, unsigned ev,
                                                       const struct ot_note *n, uint32_t gl) {
    unsigned evw = ev & 7u;
    if (ev & OT_EV_NOTE) {
        v->nser = (uint8_t)(v->nser + 1u); v->nrep = OT_REPEATS; v->nev = (uint8_t)(ev & 3u); v->orep = 0;
        evw |= (unsigned)v->nser << 8;
        const ot_w nw[11] = {n->c_meg, n->ag8, n->agf, n->k8_on, n->m_amp_off, (ot_w)gl, n->m_amp_on, n->inc_t, n->m48h, n->m48l, n->amp2};
        for (unsigned i = 0; i < 11; ++i) rec[16 + i] = v->nw[i] = pk(nw[i]);
    } else {
        if (ev & OT_EV_OFF) {
            v->orep = OT_REPEATS; v->nrep = 0;       /* (a note the DSP missed is not started after its release) */
        } else if (v->nrep) {
            --v->nrep; evw |= v->nev | OT_EV_NREP | (unsigned)v->nser << 8;
        } else if (v->orep) {
            --v->orep; evw |= OT_EV_OFF;
        }
        if (evw & OT_EV_NREP) for (unsigned i = 0; i < 11; ++i) rec[16 + i] = v->nw[i];
        else for (unsigned i = 0; i < 11; ++i) rec[16 + i] = 0;
    }
    rec[1] = 0x09090000u | evw;
}
#endif
void ot_record(volatile uint32_t *rec, struct ot_voice *v, const uint8_t k_in[12], unsigned ev, uint32_t gl,
               unsigned cut_q8, unsigned env_q8) {
    const struct ot_cont *c = &v->c;
    ot_w sc_out, gd8_out;
    int64_t lw;
#ifdef OT303_BASE_RUNTIME
    static struct ot_note n;                         /* (static: the frame interrupt's stack, backlog 59; never nested) */
#else
    struct ot_note n;
#endif
    uint8_t k[12];
#if OT_STEADY
    /* the steady frame: no event, the same knobs, CUT and ENV as the last frame, and the voice settled after it (the
     * eased words at their targets, the level and the drive settled, no accent charge, the capacitor still: empty, or
     * the few counts an accent leaves, which its discharge no longer moves). The full path below would then change
     * nothing but the gate's countdown and send the words it sent last frame; this sends them without working them out
     * again. The same record and the same voice, every frame (tools/ot303/steady_check.sh).
     * The settling frame: the same inputs and the words settled, but an accent still decaying or its capacitor still
     * draining (after every accented note, for seconds). The knobs' tapers, the words they make and the level's path
     * would come out as last frame's, so only the accent sweep runs. kin_ok: 0 the last frame not quiet (a note, no
     * voice yet), 1 quiet with no accent charge (the steady frame's condition), 2 quiet with one. */
    unsigned still = 0, settle = 0;
    if (!ev) {                                           /* (a note's frame: no bookkeeping) */
        const ot_u32a *kw = (const ot_u32a *)k_in;      /* (4-aligned: control.c) */
        const uint32_t k0 = kw[0], k1 = kw[1], k2 = kw[2];
        settle = v->kin_ok && k0 == v->kin[0] && k1 == v->kin[1] && k2 == v->kin[2] && cut_q8 == v->cut_in
             && env_q8 == v->env_in && v->rs == c->rs && v->bg == c->bg && v->ag_8 == c->ag_8
             && v->sc == c->sc && v->sco == v->sc && v->split == 1u << 16 && v->drv != 3 && (v->drv == 1) == (c->gd8 != 0);
        still = settle && v->kin_ok == 1 && !v->wmeg && v->wcap == v->wcap_was;
        v->kin[0] = k0; v->kin[1] = k1; v->kin[2] = k2; v->cut_in = cut_q8; v->env_in = env_q8;
        v->kin_ok = v->have != 0 ? (v->wmeg ? 2u : 1u) : 0u;
        v->wcap_was = v->wcap;                           /* (did this frame move it) */
    } else v->kin_ok = 0;                                /* the next quiet frame works them out again */
    __asm__("" : "+r"(still), "+r"(settle));            /* (opaque: threading them duplicated the sweep, +816 bytes) */
    if (still) {
        sc_out = v->sc; gd8_out = v->drv == 1 ? c->gd8 : 0; lw = v->lw;
        if (v->wgl != 0x7fffffff) v->wgl = v->wgl > 16 ? v->wgl - 16 : 0;
    } else {
    if (settle) {                                        /* the settling frame: last frame's words and level */
        sc_out = v->sc; gd8_out = v->drv == 1 ? c->gd8 : 0;
    } else {
#endif
    /* body: the RES knob through its taper (evenly spaced by the resonance's boost); params.c reads the 8.8 value, and
     * every other RES use (the level trim, the soft attack) the rounded one */
    /* body: the CUT knob: the real 303's range on knob 0 .. OT_CUT_KNEE, evenly in octaves, then the extension (8.8,
     * the lane's fraction kept) */
    const unsigned cut_knob = cut_q8;
    cut_q8 = cut_q8 <= OT_CUT_KNEE_Q8
        ? OT_CUT_LO_Q8 + (cut_q8 * (OT_CUT_HI_Q8 - OT_CUT_LO_Q8) + OT_CUT_KNEE_Q8 / 2) / OT_CUT_KNEE_Q8
        : OT_CUT_HI_Q8 + ((cut_q8 - OT_CUT_KNEE_Q8) * OT_CUT_EXT_Q8 + (127u * 256u - OT_CUT_KNEE_Q8) / 2) / (127u * 256u - OT_CUT_KNEE_Q8);
    uint32_t rq8 = OT_RES_TAPER_Q8[k_in[OT_RES] & 127];
    /* the resonance guard: in the CUT extension, the RES knob's span above OT_RES_EASE_KNOB eases toward it as CUT
     * rises (x1 at the knee .. x OT_RES_EASE_MIN at CUT 127); RES up to OT_RES_EASE_KNOB and CUT up to the knee as
     * they are */
#if !defined(OT303_NO_RESGUARD) || (defined(OT303_MIXED) && !defined(OT303_BEST))   /* the guard left out (lite; heavy: BEST) */
#if defined(OT303_NO_RESGUARD)
    if (!ot_lite_now && cut_knob > OT_CUT_KNEE_Q8 && (k_in[OT_RES] & 127) > OT_RES_EASE_KNOB) {
#else
    if (cut_knob > OT_CUT_KNEE_Q8 && (k_in[OT_RES] & 127) > OT_RES_EASE_KNOB) {
#endif
        uint32_t base = OT_RES_TAPER_Q8[OT_RES_EASE_KNOB];
        uint32_t f = ((uint32_t)(cut_knob - OT_CUT_KNEE_Q8) << 16) / (127u * 256u - OT_CUT_KNEE_Q8);   /* 0 .. 1, Q16 */
        if (f > 65536u) f = 65536u;
        uint32_t m = 65536u - (((65536u - OT_RES_EASE_MIN_Q16) * f) >> 16);
        rq8 = base + (((rq8 - base) * m) >> 16);
    }
#else
    (void)cut_knob;
#endif
    for (unsigned i = 0; i < 12; ++i) k[i] = k_in[i];
    k[OT_RES] = (uint8_t)((rq8 + 128) >> 8);
    k[OT_CUT] = (uint8_t)((cut_q8 + 128) >> 8);
    ot_body_res_q8 = rq8;
    /* the ACCENT knob (the step's lock x the ACC scale) through its taper the same way (evenly spaced by the lift) */
    uint32_t aq8 = OT_ACC_TAPER_Q8[k_in[OT_ACC] & 127];
    k[OT_ACC] = (uint8_t)(aq8 ? ((aq8 + 128) >> 8 ? (aq8 + 128) >> 8 : 1) : 0);
    ot_body_acc_q8 = aq8;
#ifdef OT303_C6
    /* the lite voice (2026-12-11, the author; the heavy voice too, OT303_BEST): the range ends at C6, a PTCH above it folds down by octaves (every note
     * up to C6 exactly as before); and a note's gate holds at least one cycle of its oscillator, so a short gate cannot
     * end before the cycle's edge arrives (the oscillator runs free: low notes with short gates went near silent on
     * some trigs). 2^22 / inc_t = one cycle in samples (TUNE included); a held or longer gate is left alone. */
    if (C6_REC) k[OT_PTCH] = (uint8_t)ot_ptch_top(k[OT_PTCH]);
#endif
    if (ev & OT_EV_NOTE) {
        ot_params_note_memo(k, &n, &v->m);
#ifdef OT303_C6
        if (C6_REC && gl < OT_GL_HELD && n.inc_t > 0) {
            const uint32_t cyc = ((1u << 22) + (uint32_t)n.inc_t - 1u) / (uint32_t)n.inc_t;
            if (gl < cyc) gl = cyc;
        }
#endif
    }
    unsigned same = v->have != 0 && v->cut_q8 == cut_q8 && v->env_q8 == env_q8, pitch = 0;
    for (unsigned i = 0; i < 12; ++i)
        if (v->k[i] != k[i]) {
            if (OT_CONT_KNOBS & (1u << i)) same = 0;
            if (i == OT_PTCH || i == OT_TUNE) pitch = 1;
            v->k[i] = k[i];
        }
    (void)pitch;
    v->cut_q8 = cut_q8; v->env_q8 = env_q8;
    if (!same) {
        ot_params_cont_memo(k, cut_q8, env_q8, &v->c, &v->m);
#if defined(OT303_LITE) || defined(OT303_MIXED) || defined(OT303_R4F)
        if (R4_REC) ot_params_lite_pitch_memo(k, k_in[OT_RES], &v->c, LITE_REC, &v->m);   /* (round 4: the words that follow the note) */
#endif
        if (!v->have) { v->rs = v->c.rs; v->bg = v->c.bg; v->ag_8 = v->c.ag_8; v->sc = v->c.sc; }
        v->have = 1;
    }
#if defined(OT303_LITE) || defined(OT303_MIXED) || defined(OT303_R4F)
    else if (R4_REC && pitch) ot_params_lite_pitch_memo(k, k_in[OT_RES], &v->c, LITE_REC, &v->m);
#endif
    /* MT20: RES steps (and locks) ease in instead of jumping at the frame: each word moves 1/6 of
     * the way a frame (tau ~2 ms; the engine glides the cutoff and env amount itself, per sample) */
    v->rs = ot_ease(v->rs, c->rs); v->bg = ot_ease(v->bg, c->bg); v->ag_8 = ot_ease(v->ag_8, c->ag_8);
    v->sc = ot_ease(v->sc, c->sc);                       /* MT34: the level follows RES through the trim */
    /* body: crossing VOL 64 / 65 the DSP changes path: the clean output, or the soft drive (GD8) with the level a
     * quarter (the drive's x4 makes it up). Switched in one frame, the engine's output smoothing ahead of the drive
     * still held the old level: a spike through the x4 going up (a pop), a dip going down (a click). Here the two trade
     * over a few frames instead, their product held: the level sent is the target x split, the drive / split, split
     * easing to 1 (going up: from 4, the drive entering at unity; going down: from 1/4, the drive leaving at unity once
     * the level is back). */
    sc_out = v->sc; gd8_out = c->gd8;
    {
        const unsigned want = c->gd8 != 0;
        /* a path change (or a reversal mid-way): the level jumps to its new target and split takes up the difference,
         * so the level sent this frame is last frame's */
        if (want && v->drv != 1) {
            v->sc = c->sc; v->drv = 1;
            v->split = v->sco && c->sc > 0 ? (((uint32_t)v->sco << 8) / ((uint32_t)c->sc >> 8 ? (uint32_t)c->sc >> 8 : 1)) : 1u << 16;
        } else if (!want && v->drv == 1) {
            v->sc = c->sc; v->drv = 3;
            v->split = v->sco && c->sc > 0 ? (((uint32_t)v->sco << 8) / ((uint32_t)c->sc >> 8 ? (uint32_t)c->sc >> 8 : 1)) : 1u << 16;
        }
        if (!v->split) v->split = 1u << 16;
        if (v->split != 1u << 16) {                                     /* eases to 1, a quarter of the way a frame */
            int32_t d = (int32_t)(1u << 16) - (int32_t)v->split;
            v->split = (d > -64 && d < 64) ? 1u << 16 : (uint32_t)((int32_t)v->split + d / 4);
        }
        if (v->drv == 3 && v->split == 1u << 16) v->drv = 0;           /* the level is back: the drive leaves at unity */
        if (v->split == 1u << 16) {                                     /* settled (every frame but a hand-over's) */
            sc_out = v->sc; gd8_out = v->drv == 1 ? c->gd8 : 0;
        } else {
            int64_t so = m64(v->sc, v->split) >> 16;
            sc_out = (ot_w)(so > 0x7fffff ? 0x7fffff : so);
            uint32_t g = v->drv == 1 ? (((uint32_t)c->gd8 << 8) / (v->split >> 8))   /* its gain / split */
                       : (uint32_t)((0x100000u << 8) / (v->split >> 8));                                 /* leaving: unity / split */
            gd8_out = (ot_w)(g > 0x7fffffu ? 0x7fffffu : g);
        }
        v->sco = sc_out;
    }
#if OT_STEADY
    }                                                    /* (the settling frame's skip ends) */
#endif
    /* body: the 303's accent sweep capacitor (Whittle; service notes D24 / R46 / VR4b / C13), a frame at a time: it
     * charges from the accent envelope only above ACCENT's threshold, charge and discharge by RES, and moves the
     * cutoff by the direct path (1 - RES) and the capacitor path (RES) */
    {
        if (!OT_IDLE_SKIP || v->wmeg) v->wmeg = (int32_t)(m64(v->wmeg, OT_WOW_DECAY) >> 30);   /* the base form: 0 stays 0, no call */
        if (OT_IDLE_SKIP && !v->wmeg && (!v->wcap || ((uint32_t)v->wcap < 512u
                && (uint32_t)v->wcap * (uint32_t)OT_WOW_DIS[k_in[OT_RES] & 127] < 1u << 30))) {
            /* no accent charge, and the capacitor empty or holding the few counts an accent leaves: the discharge
             * rounds them away to nothing (count x DIS < 2^30), and below 512 counts the capacitor path's octaves
             * ((OT_WOW_C_Q16 x 511 >> 16) x the pot's position >> 16 < 2048) vanish at oct >> 11: no sweep, and the
             * capacitor kept as it is -- what the full path gives then, to the bit */
            lw = c->l0_16;
        } else {
        int64_t vin = m64(v->wmeg, v->wamt) >> 16;   /* the envelope through the threshold, Q30 */
        /* the split and the timing follow the RES pot's position the engine value stands for (the 303's VR4b gangs with
         * the RES pot), by knob */
        unsigned ri = k_in[OT_RES] & 127;
        if (vin > v->wcap) v->wcap += (int32_t)(m64(vin - v->wcap, OT_WOW_CH[ri]) >> 30);
        v->wcap -= (int32_t)(m64(v->wcap, OT_WOW_DIS[ri]) >> 30);
        int64_t od = m64(OT_WOW_D_Q16, vin) >> 16, oc = m64(OT_WOW_C_Q16, v->wcap) >> 16;   /* octaves, Q30 */
        uint32_t r16 = OT_RES_POT_Q16[ri];                  /* the RES pot's position, Q16 */
        int64_t oct = (m64(od, 65536 - r16) + m64(oc, r16)) >> 16;
        lw = c->l0_16 + (m64(oct >> 11, OT_LT_SCALE_Q20) >> 20);   /* octaves / 16 as a Q23 word, the table's scale */
        }
        if (lw > 0x7fffff) lw = 0x7fffff;
        if (lw < -0x800000) lw = -0x800000;
        if (ev & OT_EV_OFF) v->wgl = 0;
        if (ev & OT_EV_NOTE) {
            if (!(ev & OT_EV_SLIDE) || v->wgl <= 0) {        /* a new accent (a slide into an open gate keeps it) */
                /* the ACCENT pot's position above the threshold, (a - thr) / (1 - thr), Q16; at a note only */
                uint32_t aq = OT_ACC_POS_Q16[k_in[OT_ACC] & 127];    /* the ACCENT pot's position the value stands for */
                v->wamt = aq > (uint32_t)OT_WOW_THR_Q16 ? (int32_t)(((aq - (uint32_t)OT_WOW_THR_Q16) << 15) / ((65536u - (uint32_t)OT_WOW_THR_Q16) >> 1)) : 0;
                if (k[OT_ACC]) v->wmeg = 1 << 30;
            }
            v->wgl = gl >= OT_GL_HELD ? 0x7fffffff : (int32_t)gl;
        }
        if (v->wgl != 0x7fffffff) v->wgl = v->wgl > 16 ? v->wgl - 16 : 0;
    }
#if OT_STEADY
    v->lw = (int32_t)lw;                             /* (the sweep's word, for the steady frame) */
    }
#endif
#ifdef OT303_BASE_RUNTIME
    rec[0] = 0x33030000u | (++v->seq & 0xffffu);
    {   /* the control words, as the card forms' cw below, from a static array (not 56 bytes on the frame interrupt's
         * stack, backlog 59; written one by one, they took 29 more code lines on a note's frame) */
        static ot_w cw[14];
        cw[0] = c->cs; cw[1] = c->es8; cw[2] = v->rs; cw[3] = v->bg; cw[4] = sc_out; cw[5] = c->sq; cw[6] = c->w1;
        cw[7] = c->w1; cw[8] = c->w2; cw[9] = c->w3; cw[10] = c->rc1; cw[11] = gd8_out; cw[12] = (ot_w)lw; cw[13] = v->ag_8;
        for (unsigned i = 0; i < 14; ++i) rec[2 + i] = pk(cw[i]);
    }
    if (__builtin_expect((ev | v->nrep | v->orep) != 0, 0)) rec_events(rec, v, ev, &n, gl);
    else {                                          /* (the common frame: no event, no repeat) */
        rec[1] = 0x09090000u;
        for (unsigned i = 0; i < 11; ++i) rec[16 + i] = 0;
    }
#else
    const ot_w cw[14] = {c->cs, c->es8, v->rs, v->bg, sc_out, c->sq, c->w1, c->w1, c->w2, c->w3, c->rc1, gd8_out, (ot_w)lw, v->ag_8};
    rec[0] = 0x33030000u | (++v->seq & 0xffffu);
    rec[1] = 0x09090000u | (ev & 7u);              /* (a release, OT_EV_FREE, is control.c's own record) */
    for (unsigned i = 0; i < 14; ++i) rec[2 + i] = pk(cw[i]);
    if (ev & OT_EV_NOTE) {
        const ot_w nw[11] = {n.c_meg, n.ag8, n.agf, n.k8_on, n.m_amp_off, (ot_w)gl, n.m_amp_on, n.inc_t, n.m48h, n.m48l, n.amp2};
        for (unsigned i = 0; i < 11; ++i) rec[16 + i] = pk(nw[i]);
    } else {
        for (unsigned i = 0; i < 11; ++i) rec[16 + i] = 0;
    }
#endif
#ifdef OT303_BASE_RUNTIME
    /* the Modwerk-base form: the base writes the Y claim's initial words (the whole Y image) and the X claim's at every
     * placement, and the X claim's say the tables are complete (tools/ot303/base_engine.py), so the DSP never reads a
     * chunk here: none is sent (the copy cost ~3 % of a frame, every frame, on an MKI) */
    rec[27] = 0;
    rec[28] = 0;
#else
#ifdef OT303_MIXED
    const uint32_t ylen = ot_lite_now ? ot_ylen_l : ot_ylen, ybeg = ot_lite_now ? ot_ybeg_l : ot_ybeg;
    const uint32_t *ytab = ot_lite_now ? ot_ytab_pk_l : ot_ytab_pk;
#else
#define ylen ot_ylen
#define ybeg ot_ybeg
#define ytab ot_ytab_pk
#endif
    uint32_t off = v->chunk * OT_CHUNK, cnt = ylen - off;
    if (cnt > OT_CHUNK) cnt = OT_CHUNK;
    rec[27] = pk((ot_w)(ybeg + off));
    rec[28] = pk((ot_w)cnt);
    const uint32_t *src = &ytab[off];                   /* packed at build time: a plain copy */
    volatile uint32_t *dst = &rec[29];
    for (uint32_t i = cnt; i; --i) *dst++ = *src++;
    for (uint32_t i = OT_CHUNK - cnt; i; --i) *dst++ = 0;
    v->chunk = off + cnt >= ylen ? 0 : v->chunk + 1;
#endif
}
