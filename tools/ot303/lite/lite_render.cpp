// SPDX-License-Identifier: MIT
// SPDX-FileCopyrightText: 2026 Zac Kyoti
//
// BLACKPYRAMIDS_303 lite voice (WIP): A/B renders. One scene, one engine, the machine's path end to end: the
// ColdFire's record.c makes the frame's words from the knobs (as tools/ot303/host_probe.cpp drives the bench),
// the host's note rules (a note at its sample, the gate's end, slides into an open gate), the integer twin
// with the body's constants: "cur" = twin.h's Engine as BC_SCIDLE3 runs it, "lite" = tools/ot303/lite/twin_lite.h.
//   lite_render SCENE cur|lite OUT.f32      (mono float, 44.1 kHz; the twin's output word / 2^23)
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <string>
#include <vector>
#include "halfband4x.h"
#include "halfband2x.h"
#include "twin.h"
#include "twin_lite.h"
extern "C" {
#include "params.h"
#include "record.h"
}

struct St { char kind; int dp; bool slide, acc; };        // N note, T tie, R rest; dp semitones from the root
struct Scene {
    std::vector<St> pat; int root; double bpm; double seconds;
    std::function<void(long f, double t, uint8_t* k)> knobs;  // f frame, t seconds: the continuous knobs
    std::function<int(long step)> rootAt;                     // optional: the root per step
};
static const std::vector<St> ACID = {{'N', 0, false, true}, {'T', 0, false, false}, {'N', 12, true, false}, {'N', 0, false, false},
    {'R', 0, false, false}, {'N', 3, true, false}, {'N', 7, false, true}, {'N', 0, false, false},
    {'N', 0, false, true}, {'N', 10, true, false}, {'N', 0, false, false}, {'N', -2, false, false},
    {'N', 0, true, true}, {'N', 12, false, false}, {'N', 0, false, false}, {'N', 5, true, false}};
static const std::vector<St> STAB = {{'N', 0, false, false}, {'R', 0, false, false}, {'R', 0, false, false}, {'R', 0, false, false}};
static const std::vector<St> EIGHTHS = {{'N', 0, false, false}, {'R', 0, false, false}};
static const std::vector<St> HELD = {{'N', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false},
    {'T', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false},
    {'T', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false},
    {'T', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false}, {'T', 0, false, false}};
static const std::vector<St> ACCENTS = {{'N', 0, false, true}, {'N', 0, false, false}, {'N', 12, false, true}, {'N', 0, false, true},
    {'N', 0, false, false}, {'N', 7, false, true}, {'N', 0, false, true}, {'N', 3, false, false}};
static const std::vector<St> SLIDES = {{'N', 0, false, false}, {'N', 12, true, false}, {'N', 24, true, true}, {'N', 0, true, false},
    {'N', -12, true, false}, {'N', 7, true, true}, {'N', 19, true, false}, {'N', 0, true, false}};

static uint8_t clamp7(double v) { return uint8_t(std::max(0.0, std::min(127.0, std::round(v)))); }
static double ramp(double t, double t0, double t1, double a, double b) {
    if (t <= t0) return a; if (t >= t1) return b; return a + (b - a) * (t - t0) / (t1 - t0);
}
// base knobs: PTCH (note) CUT RES ENV DEC ACC WAVE TUNE SLID GATE VOL
static void base(uint8_t* k, int cut, int res, int env, int dec, int acc, int wave, int vol) {
    k[OT_CUT] = uint8_t(cut); k[OT_RES] = uint8_t(res); k[OT_ENV] = uint8_t(env); k[OT_DEC] = uint8_t(dec);
    k[OT_ACC] = uint8_t(acc); k[OT_WAVE] = uint8_t(wave); k[OT_TUNE] = 64; k[OT_SLID] = 38; k[OT_GATE] = 63; k[OT_VOL] = uint8_t(vol);
    k[11] = 0;
}

static Scene scene(const std::string& n) {
    Scene s; s.root = 36; s.bpm = 130; s.seconds = 9.0; s.pat = ACID;
    // ---- A: the filter's top and its resonance
    if (n == "sweep_res_saw" || n == "sweep_res_sq" || n == "sweep_mid_saw") {
        // a held note, CUT 0 -> 127 -> 0 over the clip, RES high, ENV 0 (the ladder's response across the range)
        int res = n == "sweep_mid_saw" ? 96 : 127, wave = n == "sweep_res_sq" ? 127 : 0;
        s.pat = HELD; s.root = 36; s.seconds = 10.0;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 0, res, 0, 60, 0, wave, 64);
            k[OT_CUT] = clamp7(t < 5 ? t / 5 * 127 : (10 - t) / 5 * 127); };
    } else if (n == "open_saw" || n == "open_sq") {
        // the filter open (CUT 127, RES 0 then RES 64), an acid line: the oscillator's top octave and the open ladder
        int wave = n == "open_sq" ? 127 : 0;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 127, t < 4.5 ? 0 : 64, 30, 60, 0, wave, 64); };
    } else if (n == "high_notes_saw" || n == "high_notes_sq") {
        // two octaves up, CUT high: aliasing of the oscillator at 2x
        int wave = n == "high_notes_sq" ? 127 : 0;
        s.root = 60; s.pat = ACID;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 110, 40, 40, 60, 90, wave, 64); };
        s.rootAt = [](long step) { return 60 + int((step / 16) % 2) * 12; };
    } else if (n == "squelch_top") {
        // the acid line with ENV and ACCENT driving the cutoff into the top octaves at high RES
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 70, 118, 110, 70, 127, 0, 64); };
    // ---- B: movement (the control path at a quarter rate), the bass, the drive
    } else if (n == "acid_classic") {
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 45, 100, 80, 50, 100, 0, 99); };
    } else if (n == "acid_square") {
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 50, 105, 85, 55, 100, 127, 99); };
    } else if (n == "fast_env") {
        // shortest decay, full ENV, accents: the fastest cutoff moves
        s.pat = ACCENTS;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 20, 110, 127, 0, 127, 0, 64); };
    } else if (n == "slides") {
        // long slides across octaves (the pitch slew)
        s.pat = SLIDES; s.bpm = 100;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 60, 90, 60, 60, 80, 0, 64); k[OT_SLID] = 127; };
    } else if (n == "knob_jumps") {
        // CUT and ENV jumping every step (p-locks): the glide on the cutoff
        s.pat = EIGHTHS;
        s.knobs = [=](long f, double t, uint8_t* k) { base(k, 0, 100, 0, 80, 0, 0, 64);
            long st = long(t * s.bpm / 15.0);
            static const int CUTS[8] = {10, 100, 30, 120, 0, 80, 50, 127};
            static const int ENVS[8] = {0, 127, 60, 20, 127, 0, 90, 40};
            k[OT_CUT] = uint8_t(CUTS[st & 7]); k[OT_ENV] = uint8_t(ENVS[(st / 2) & 7]); };
    } else if (n == "bass_res") {
        // low notes, low cutoff, RES up: the bottom end (feedback HP, post filters)
        s.root = 24; s.pat = ACID; s.bpm = 120;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 15, 120, 40, 90, 60, 0, 99); };
    } else if (n == "driven") {
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 55, 110, 90, 60, 110, 0, 127); };
    } else if (n == "stabs_attack") {
        // short plucked notes, the soft attack's range (RES 90 for 4.5 s, then RES 108 where it fades out): onset clicks
        s.pat = EIGHTHS; s.bpm = 120;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 45, t < 4.5 ? 90 : 108, 95, 25, 0, 0, 64); k[OT_GATE] = 30; };
    } else if (n == "top_res") {
        // the acid line high in the CUT extension at high RES: where the resonance guard eases RES (CUT 118, RES 125)
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 118, 125, 30, 60, 80, 0, 64); };
    } else if (n == "res_sweep_line") {
        // the acid line with RES rising 0 -> 127 (the resonance law across the range, k from the new table)
        s.seconds = 10.0;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 60, 0, 60, 60, 80, 0, 64); k[OT_RES] = clamp7(t / 9.0 * 127); };
    } else if (n == "cut_sweep_line") {
        // the acid line with CUT rising 0 -> 127 at RES 100 (every cutoff, moving, with notes)
        s.seconds = 10.0;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 0, 100, 50, 60, 80, 0, 64); k[OT_CUT] = clamp7(t / 9.0 * 127); };
    } else if (n == "extreme_sq" || n == "extreme_saw") {
        // headroom check: RES 127, CUT sweeping the whole range, ENV and ACCENT full, VOL 127
        int wave = n == "extreme_sq" ? 127 : 0; s.seconds = 10.0; s.pat = ACCENTS;
        s.knobs = [=](long, double t, uint8_t* k) { base(k, 0, 127, 127, 30, 127, wave, 127); k[OT_CUT] = clamp7(t < 5 ? t / 5 * 127 : (10 - t) / 5 * 127); };
    } else if (n.rfind("acidx_", 0) == 0) {
        // a sweep point (clipping checks): the acid line at acidx_CUT_RES_ENV_DEC_ACC_WAVE_VOL
        int cut = 60, res = 0, env = 60, dec = 60, acc = 127, wave = 0, vol = 64;
        std::sscanf(n.c_str(), "acidx_%d_%d_%d_%d_%d_%d_%d", &cut, &res, &env, &dec, &acc, &wave, &vol);
        s.seconds = 4.0;
        s.knobs = [=](long, double, uint8_t* k) { base(k, cut, res, env, dec, acc, wave, vol); };
    } else if (n.rfind("static_sq_", 0) == 0) {
        // diagnostic: a held square note static_sq_NOTE_CUT (RES 0, ENV 0): aliasing
        int note = 72, cut = 127; std::sscanf(n.c_str(), "static_sq_%d_%d", &note, &cut);
        s.pat = HELD; s.root = note; s.seconds = 3.0;
        s.knobs = [=](long, double, uint8_t* k) { base(k, cut, 0, 0, 127, 0, 127, 64); };
    } else if (n.rfind("static_", 0) == 0) {
        // diagnostic: a held note, fixed knobs static_CUT_RES_ENV
        int cut = 15, res = 120, env = 0; std::sscanf(n.c_str(), "static_%d_%d_%d", &cut, &res, &env);
        s.pat = HELD; s.root = 24; s.seconds = 4.0;
        s.knobs = [=](long, double, uint8_t* k) { base(k, cut, res, env, 90, 0, 0, 64); };
    } else { std::fprintf(stderr, "unknown scene %s\n", n.c_str()); std::exit(2); }
    return s;
}

static void setup(twin::Engine& e) {
    e.init(HB2_43_16, 22, 16000.0, HB1_15_18, 8);
    e.meg48 = true; e.inc48 = false; e.FBS = 4;
    double x = std::exp(-2.0 * M_PI * 55.027386384460456 / 176400.0);   // the body's constants (hwprobe_image.use_body)
    e.FB_B = twin::q23(0.5 * (1 + x)); e.FB_A = twin::q23(x);
    x = std::exp(-2.0 * M_PI * 0.7 / 176400.0); e.HP1_B = twin::q23(0.5 * (1 + x)); e.HP1_A = twin::q23(x);
    x = std::exp(-2.0 * M_PI * 110.0 / 44100.0); e.HP2_B = twin::q23(0.5 * (1 + x)); e.HP2_A = twin::q23(x);
    e.C2 = twin::q23(std::exp(-1.0 / (8.875739644970412 * 44.1)));
    e.glide = true; e.GLD = twin::q23(1.0 - std::exp(-1.0 / 44.1));
}
static void bodyTable() {
    twin::set_lt(70.0, 26.0);
    static const double KF[4] = {200, 500, 1200, 3000}, KM[4] = {0.7, 1.0, 1.0199999999999998, 1.0};
    auto mult = [&](double hz) {
        double l = std::log(hz);
        if (l <= std::log(KF[0])) return KM[0];
        if (l >= std::log(KF[3])) return KM[3];
        for (int i = 1; i < 4; i++) if (l <= std::log(KF[i])) { double u = std::log(KF[i - 1]), v = std::log(KF[i]); return KM[i - 1] + (KM[i] - KM[i - 1]) * (l - u) / (v - u); }
        return 1.0;
    };
    for (int i = 0; i <= twin::LT_N; i++) {
        double v = twin::T.kp[i] * mult(twin::LT_BASE * std::pow(2.0, (double)i / twin::LT_SPO));
        twin::T.kp[i] = twin::W(std::lround(std::min(std::max(v, -8388608.0), 8388607.0)));
    }
    for (int i = 0; i < twin::LT_N; i++) twin::T.dkp[i] = twin::T.kp[i + 1] - twin::T.kp[i];
    twin::T.dkp[twin::LT_N] = 0;
}

template <class E, bool LITE>
static std::vector<float> render(const Scene& s, E& e) {
    const long STEP = long(std::lround(44100.0 * 60.0 / s.bpm / 4.0));
    const long N = long(s.seconds * 44100.0), frames = (N + 15) / 16;
    const int np = int(s.pat.size());
    std::vector<float> out; out.reserve(frames * 16);
    ot_voice v{}; v.chunk = 0;
    uint32_t rec[OT_REC_LONGS];
    long evc = 0x7fffff; int half = 0; twin::W moff = 0; bool first = true;
    auto sx = [](uint32_t u) { int32_t w = int32_t(((u >> 8) & 0xffff00u) | (u & 0xffu)); return (w & 0x800000) ? w - 0x1000000 : w; };
    for (long f = 0; f < frames; f++) {
        const double t = f * 16 / 44100.0;
        uint8_t k[12]; s.knobs(f, t, k);
        long step = (f * 16 + STEP - 1) / STEP; long at = step * STEP;
        int cur = int(std::max<long>(0, (f * 16) / STEP));
        auto ptch = [&](long st) { const St& p = s.pat[st % np]; int r = s.rootAt ? s.rootAt(st) : s.root;
                                   return uint8_t(std::min(96, std::max(0, r + (p.kind == 'N' ? p.dp : 0)))); };
        k[OT_PTCH] = ptch(cur);
        if (s.pat[cur % np].kind == 'N') k[OT_ACC] = s.pat[cur % np].acc ? k[OT_ACC] : 0;
        unsigned ev = 0; uint32_t gl = 0; int off = 0;
        if (at >= f * 16 && at < f * 16 + 16 && at < N) {
            int si = int(step % np);
            const St& p = s.pat[si];
            if (p.kind == 'N') {
                k[OT_PTCH] = ptch(step);
                if (!p.acc) k[OT_ACC] = 0;
                int count = 1, nx = si;
                for (int i = 1; i < np; i++) { nx = (nx + 1) % np; if (s.pat[nx].kind != 'T') break; count++; }
                bool hold = s.pat[nx].kind == 'N' && s.pat[nx].slide && nx != si;
                uint64_t g = hold ? uint64_t(count + 1) * STEP : uint64_t(count - 1) * STEP + ot_gate_samples(k[OT_GATE], STEP);
                gl = uint32_t(std::min<uint64_t>(std::max<uint64_t>(g, 1), 0x7ffffe));
                ev = OT_EV_NOTE | (p.slide ? OT_EV_SLIDE : 0); off = int(at - f * 16);
            }
        }
        ot_record(rec, &v, k, ev, gl, unsigned(k[OT_CUT] < 127 ? k[OT_CUT] << 8 : 0x7f00), unsigned(k[OT_ENV] < 127 ? k[OT_ENV] << 8 : 0x7f00));
        const ot_cont& c = v.c;
        e.CS = c.cs; e.ES8T = c.es8; e.RS = v.rs; e.BG = v.bg; e.SQ = c.sq != 0;
        if constexpr (LITE) e.S70H = c.sq;                       // (the lite voice's SQ word: the square's S70H)
        e.SC = sx(rec[2 + 4]); e.W1 = c.w1; e.W2 = c.w2; e.W3 = c.w3; e.AG_8 = v.ag_8;
        e.L016T = sx(rec[2 + 12]); e.RC1 = c.rc1; e.GD8 = sx(rec[2 + 11]);
        if (first) { e.ES8 = e.ES8T; e.L0_16 = e.L016T; first = false; }
        ot_note nn{}; if (ev & 1) ot_params_note(k, &nn);
        long trg = (ev & 1) ? off : 0x7fffff;
        for (int j = 0; j < 16; j++) {
            bool boundary = j == 0;
            if (evc == 0) { evc = 0x7fffff; boundary = true; if (half) { half = 0; e.K8 = 0; e.M_AMP = moff; } }
            if (trg == 0) {
                trg = 0x7fffff; boundary = true;
                e.C_MEG = nn.c_meg; e.AG8 = nn.ag8; e.AGF = nn.agf != 0; e.K8 = nn.k8_on; moff = nn.m_amp_off; evc = long(gl);
                e.INC_T = nn.inc_t;
                if (!((ev & 2) && half)) {
                    e.M_AMP = nn.m_amp_on; e.S48 = twin::acc(nn.inc_t);
                    e.M48 = (twin::A(nn.m48h) << 24) | (uint32_t(nn.m48l) & 0xffffff); e.AMP2 = nn.amp2; half = 1;
                }
            }
            if constexpr (LITE) {
                if (boundary) {                                       // the host's call: to the frame's end, the note, the gate's end
                    long n = 16 - j;
                    if (trg > 0 && trg < n) n = trg;
                    if (evc > 0 && evc < n) n = evc;
                    e.call(int(n));
                }
            }
            e.tick(); evc--; trg--;
            if constexpr (LITE) { if (std::getenv("DUMP_INC")) { out.push_back(float(e.INC2)); continue; } }
            else { if (std::getenv("DUMP_INC")) { out.push_back(float(2 * (e.S48 >> 24))); continue; } }
            out.push_back(std::getenv("DUMP_P") ? float(e.P) : float(twin::f23(e.outW)));
        }
    }
    out.resize(N);
    return out;
}

int main(int argc, char** argv) {
    if (argc < 4) { std::fprintf(stderr, "usage: lite_render SCENE cur|lite OUT.f32\n"); return 2; }
    Scene s = scene(argv[1]);
    std::vector<float> y;
    // (Engine::init rebuilds the 4x table: the body's table and resonance law go on after it, as host_probe.cpp does)
    if (std::string(argv[2]).rfind("lite", 0) == 0) { twin::Lite e; setup(e); bodyTable(); e.initLite(); 
        y = render<twin::Lite, true>(s, e);
        std::fprintf(stderr, "%s lite: control steps %ld, saturations %ld\n", argv[1], e.ctlSteps, twin::g_sat); }
    else { twin::Engine e; setup(e); bodyTable(); y = render<twin::Engine, false>(s, e); std::fprintf(stderr, "%s cur: saturations %ld\n", argv[1], twin::g_sat); }
    for (auto& [k, p] : twin::g_peak) if (p > 0.0) std::fprintf(stderr, "  peak %-6s %.3f\n", k.c_str(), p);
    FILE* fo = std::fopen(argv[3], "wb"); std::fwrite(y.data(), sizeof(float), y.size(), fo); std::fclose(fo);
    return 0;
}
