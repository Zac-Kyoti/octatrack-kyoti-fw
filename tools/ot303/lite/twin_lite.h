// SPDX-License-Identifier: MIT
// SPDX-FileCopyrightText: 2026 Zac Kyoti
// SPDX-FileCopyrightText: 2009 Robin Schmidt (Open303, MIT: the algorithm and constants ported here; tools/ot303/LICENSE.Open303.txt)
//
// BLACKPYRAMIDS_303 lite voice (WIP, BP backlog item 31): the integer twin of tools/ot303/lite/ot303_engine_lite.asm.
// The voice of twin.h's Engine (as the machine runs it: meg48, 24-bit phase, glide on) with these changes:
//   * the oscillator and the TB-303 ladder at 2x (88.2 kHz) instead of 4x; the first half-band (4x -> 2x) is gone,
//     the 43-tap half-band takes the ladder's two outputs directly. The ladder is Open303's explicit update, as
//     before; its coefficients come from lite_tables.h, fitted so the 2x ladder's response matches the 4x one
//     (b0 and k depend on RES there, so the table carries terms in (1-rs), (1-rs)^2 and rs^2; the level from
//     the host's AG_8 / BG words). The feedback HP is redesigned for 88.2 kHz; the 0.7 Hz pre-HP is gone (the
//     feedback HP, the 110 Hz post HP and the notch hold the DC) and the oscillator weights arrive / 4 (params.c,
//     OT303_LITE), so the ladder takes the oscillator word as it is. FBS 4 (feedback peaks 0.05 at FBS 6, RES 127).
//   * the control path at a quarter rate: glide, pitch slew, main envelope, soft attack, accent RC, cutoff and
//     the ladder's coefficients run on the first sample of each render call and every 4th after it, with
//     their per-sample coefficients raised to the 4th power once per call (the host calls the engine at every
//     frame start, note and gate end: call()). The amp envelope and its declicker stay per sample.
//   * the output drive is skipped when GD8 is 0 (identical output).
// Everything else (oscillator law, BLEP, the square's shaper, post filters, top rounding, drive) is Engine's.
#pragma once
#include "twin.h"
#include "lite_tables.h"

namespace twin {

struct Lite : Engine {
    // the 4-sample control set: the per-sample coefficients raised to the 4th power (GL and C2 are constants: the
    // builder writes theirs; CS, C_MEG and RC1 follow the host words, made again at every render call)
    struct Set { W CS = 0, CM = 0, C2 = 0, RC1 = 0, GL = 0; };
    int ph = 0;                                 // the control phase, carried across calls: 0 = the control step
    Set s4;
    W U1 = 0;                                   // per call: 1 - rs
    W INC2 = 0, cB0 = 0, cB2 = 0, cOB2 = 0, cK64 = 0, cG8 = 0;            // held between control steps
    long ctlSteps = 0;
    std::vector<W>* dbgIn = nullptr; std::vector<W>* dbgY4 = nullptr;   // diagnostic taps

    static W one_minus(W x) { return W(0x800000 - x); }                   // 0 < x <= 1 (exact)
    static W lim(W x) { return x > 0x7FFFFF ? 0x7FFFFF : x; }             // a store's limit (x >= 0 here)
    static W pow4(W c) { W c2 = str(mpy(c, c)); return str(mpy(c2, c2)); }
    static W ctl4(W g) { return lim(0x800000 - pow4(lim(0x800000 - g))); } // 1 - (1-g)^4, both differences stored
    // the notch's band part as two real one-poles (twin.h notch: the bilinear SVF band s'/(s'^2 + k s' + 1), k > 2, is
    // [s'/(s' + p2)] [1/(s' + p1)] with p1 p2 = 1, p1 + p2 = k: the same transfer function, two cheap sections)
    W NHB = 0, NHA = 0, NLC = 0, NLA = 0;       // high-pass at p2 (b, a), low-pass at p1 (c, a')
    W nhx = 0, nhy = 0, nlx = 0, nly = 0;
    static void notchPoles(double& hb, double& ha, double& lc, double& la) {
        const double fb = 44100.0, f0 = 7.5164, w = 2 * M_PI * f0 / fb;
        const double k = 2.0 * std::sinh(0.5 * std::log(2.0) * 4.7 * w / std::sin(w)), g = std::tan(M_PI * f0 / fb);
        const double r = std::sqrt(k * k - 4.0), p1 = 0.5 * (k + r), p2 = 0.5 * (k - r);
        hb = 1.0 / (1.0 + g * p2); ha = (1.0 - g * p2) / (1.0 + g * p2);
        lc = g / (1.0 + g * p1); la = (1.0 - g * p1) / (1.0 + g * p1);
    }
    W post(W x) {
        apy = str(mpy(AP_B, x) + acc(apx) + mpy(AP_A, apy), "ap"); apx = x; x = apy;   // Open303's 14 Hz allpass
        h2y = str(mpy(HP2_B, x) - mpy(HP2_B, h2x) + mpy(HP2_A, h2y), "hp2"); h2x = x; x = h2y;
        W hp = str(mpy(NHB, x) - mpy(NHB, nhx) + mpy(NHA, nhy), "nh"); nhx = x; nhy = hp;
        W lp = str(mpy(NLC, hp) + mpy(NLC, nlx) + mpy(NLA, nly), "nl"); nlx = hp; nly = lp;
        return st(acc(x) - sh(mpy(notch.kk, lp), notch.sk), "notch");
    }

    void initLite() {
        { double hb, ha, lc, la; notchPoles(hb, ha, lc, la); NHB = q23(hb); NHA = q23(ha); NLC = q23(lc); NLA = q23(la); }
        FBS = 4;
        const double fo = 88200.0;
        double x = std::exp(-2.0 * M_PI * 55.027386384460456 / fo);         // the body's feedback HP, 2x
        FB_B = q23(0.5 * (1 + x)); FB_A = q23(x);
    }
    // a render call starts (frame start, a note, the gate's end): the per-call words. The control phase runs on across
    // calls: a note's pitch and cutoff reach the engine at the next control step (at most 3 samples on), its amp at once
    void call(int = 0) {
        // CS, C_MEG and RC1 arrive raised to the 4th power (tools/ot303/cf/params.c, OT303_LITE); GL4 and C24 are
        // the builder's constants (the same integer steps as ctl4 / pow4 here)
        s4.CS = CS; s4.GL = ctl4(GLD); s4.CM = C_MEG; s4.C2 = pow4(C2); s4.RC1 = RC1;
        U1 = st(acc(0x7FFFFF) - acc(RS), nullptr);
    }
    void control(const Set& K) {
        ctlSteps++;
        if (glide) {
            W d = st(acc(ES8) - acc(ES8T), nullptr); ES8 = str(acc(ES8) - mpy(d, K.GL), nullptr);
            d = st(acc(L0_16) - acc(L016T), nullptr); L0_16 = str(acc(L0_16) - mpy(d, K.GL), nullptr);
        }
        // the pitch slew; the block's increment is its average: the per-sample slew's four values S1..S4 average
        // (S0 + S4 + (S4 - S0)/4) / 2 for a straight line, and the 2x step is twice that
        W s0 = (W)(S48 >> 24);
        S48 += mpy(K.CS, INC_T - s0);
        W s1 = (W)(S48 >> 24);
        INC2 = st(acc(s0) + acc(s1) + sh(acc(s1 - s0), -2), "inc2");
        { W hi = (W)(M48 >> 24); A lo = M48 & 0xFFFFFF;
          M48 = mpy(K.CM, hi) + ((((A)K.CM * lo) << 1) >> 24); MEG2 = (W)(M48 >> 24); }
        MEGS = str(acc(MEG2) + mpy(K.RC1, MEGS - MEG2), nullptr);
        W in2 = AGF ? MEG2 : 0;
        RC2 = str(acc(in2) + mpy(K.C2, RC2 - in2), "rc2");
        coefs();
    }
    // the cutoff and the ladder's coefficients from the control state
    void coefs() {
        A l = acc(L0_16) + mpy(ES8, MEGS) + mpy(AG8, RC2);
        W L16 = st(l, "L16");
        const W LMAX = q23(LT_TOP * (LT_SPO / LT_STEPS) / 16.0);
        if (L16 < 0) L16 = 0;
        if (L16 > LMAX) L16 = LMAX;
        int i = L16 >> 16;                                                    // 6.5 entries an octave
        W f = (L16 & 0xFFFF) << 7;
        auto col = [&](int c) { return st(acc(LITE_T[i][2 * c]) + mpy(LITE_T[i][2 * c + 1], f), nullptr); };
        W bA = col(0), bB = col(1), bC = col(2), kA = col(3), kB = col(4), gA = col(5), gB = col(6);
        cB0 = st(acc(bA) + mpy(U1, st(acc(bB) + mpy(U1, bC), nullptr)), "b0");     // bA + U1 (bB + U1 bC)
        cB2 = cB0 * 2;
        cOB2 = one_minus(cB2);
        cK64 = st(mpy(RS, st(acc(kA) + mpy(RS, kB), nullptr)), "k64");            // rs (kA + rs kB)
        cG8 = st((mpy(AG_8, gA) + mpy(BG, gB)) * 2, "g8");
    }

    double tick() {
        if (ph == 0) control(s4);
        ph = (ph + 1) & 3;
        // amp envelope + MEG into the declicker (amp / 16), per sample
        AMP2 = st(mpy(AMP2, M_AMP), "amp");
        W u = st(mpy(AMP2, 0x100000) + mpy(K8, MEG2), "amp16");
        W dv1, AD16;
        decl.tick(u, dv1, AD16, "decl1", "decl2");
        W ADS = st(mpy(AD16, SC), "ads");
        for (int n = 0; n < 2; n++) {
            P = wrap(acc(P) + acc(INC2));
            W saw = blep(P, INC2);
            A o = mpy(W1, saw);
            if (SQ) {
                W s = blep(P >= 0 ? P - 0x800000 : P + 0x800000, INC2);
                long sv = g_sat;
                W x8 = st(sh(mpy(S70, s) + acc(C437), 4), "sqx");
                sqClamp += g_sat - sv; g_sat = sv;
                int ti = (x8 >> 15) + 256;
                W tf = (x8 & 0x7FFF) << 8;
                W th = st(lerp(T.th, T.dth, ti, tf), nullptr);
                o += mpy(W2, th) + acc(W3);
            }
            W osc = st(o, "osc2");          // (the weights arrive / 4: the ladder's input as it is; no pre-HP)
            W fbin = st(sh(mpy(cK64, Y4), 9 - FBS), "fbin");
            fby = str(mpy(FB_B, fbin) - mpy(FB_B, fbx) + mpy(FB_A, fby), "fby");
            fbx = fbin;
            W y0 = st(acc(osc) - sh(acc(fby), FBS - 3), "y0");
            if (dbgIn) dbgIn->push_back(osc);
            Y1 = str(acc(Y1) + mpy(cB2, y0) - mpy(cB2, Y1) + mpy(cB2, Y2), "y1");
            Y2 = str(acc(Y2) + mpy(cB0, Y1) - mpy(cB2, Y2) + mpy(cB0, Y3), "y2");
            Y3 = str(acc(Y3) + mpy(cB0, Y2) - mpy(cB2, Y3) + mpy(cB0, Y4), "y3");
            Y4 = str(acc(Y4) + mpy(cB0, Y3) - mpy(cB2, Y4), "y4");
            if (dbgY4) dbgY4->push_back(Y4);
            W fo = st(sh(mpy(cG8, Y4), 4), "fout");
            hb2.push(fo);
        }
        W x = hb2.out("hb2");
        x = post(x);
        W y = st(sh(mpy(x, ADS), 5), "out4");
        if (topOn) {
            W v = str(mpy(TOP_A, st(acc(y) - acc(tops), "top")), "top");
            W yy = st(acc(v) + acc(tops), "top");
            tops = st(acc(yy) + acc(v), "top");
            y = yy;
        }
        if (GD8) {
            W x8 = st(mpy(y, GD8), nullptr);
            int ti = (x8 >> 15) + 256;
            W tf = (x8 & 0x7FFF) << 8;
            y = st(lerp(T.th, T.dth, ti, tf), nullptr);
        }
        outW = y;
        return f23(y) * 4.0;
    }
};

} // namespace twin
