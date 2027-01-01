// SPDX-License-Identifier: MIT
// SPDX-FileCopyrightText: 2026 Zac Kyoti
//
// OT-303 machine host (tools/ot303/host.asm) on dsp56kEmu, entered the way the firmware enters the
// source seam, against the integer twin; the records come from the ColdFire's own code
// (tools/ot303/cf/record.c + params.c, compiled natively).
//   host_probe DIR FRAMES
// DIR holds p1.bin (ORG in p1.org), x.txt ("addr word"), syms.txt ("name hex X|Y"), cont.txt (the
// stock code after the source), rawp.txt.
// Each frame runs one core's four tracks in order, each a seam call (jsr from a stub, as the stock
// `move a,x:>$20e` now is) with its record at x:$209 and its frame offset at x:$20c:
//   $00, $60  stock records (never the signature)
//   $20 (A)   an OT-303 track until 3/4 of the run, then stock
//   $40 (B)   stock, then an OT-303 track from half the run: silent while A holds the voice, then
//             it takes the voice over (the same engine, continuing) in the frame A's record turns stock
// Each OT-303 track plays its own 16-step line (notes, ties, rests, slides into open and into
// closed gates, accents by an ACC lock) at a step of 4,999 samples, so the notes land on every
// frame offset; its knobs move all the time (a CUT sweep, RES/ENV/DEC drifts, WAVE saw ->
// square -> half, SLID, GATE, TUNE). Gates as the ColdFire makes them: ties extend a note by
// whole steps, a note before a slide is held. The transport's top 8 bits carry junk. The tables
// arrive by the record's chunks, A's stream starting mid-cycle. Records ride two ping-pong slots per
// track, as on the unit; for 12 frames A's voice stops rendering and its slots keep their last two
// records (old numbers): silence, its claim lapses, no old note replays.
// A model of the claim (OWN, LIVE) predicts each call. Checks:
//   stock record: returns (rts) with only b, x0, r4 and the CCR changed; X:0 and the ring base kept;
//     the voice's own track's stock record frees the voice
//   OT-303 record: never returns (on at CONT, the return dropped, SP as before the jsr); ring base
//     + $80; m0-m7 as found; x:$20e = a; X:0..31 = the twin's next 16 samples L = R when it holds the
//     voice and the tables are complete, else silence
// the Y image word for word against the twin's tables, Y outside it untouched; cycles
// (host-stepped).
#include <algorithm>
#include <cmath>
#include <cstring>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iterator>
#include <map>
#include <set>
#include <string>
#include <vector>
#include "dsp56kEmu/dsp.h"
#include "dsp56kEmu/memory.h"
#include "dsp56kEmu/peripherals.h"
#include "halfband4x.h"
#include "halfband2x.h"
#include "twin_lite.h"
#include "record.h"
using namespace dsp56k;
struct AllowAll : IMemoryValidator { bool memValidateAccess(EMemArea, TWord, bool) const override { return true; } };
static std::vector<uint32_t> load24(const std::string& p) {
    std::ifstream in(p, std::ios::binary); std::vector<uint8_t> b((std::istreambuf_iterator<char>(in)), {});
    std::vector<uint32_t> w; for (size_t i = 0; i + 2 < b.size(); i += 3) w.push_back(b[i] | (b[i + 1] << 8) | (b[i + 2] << 16));
    return w;
}
static int32_t sx(uint32_t w) { return int32_t(w << 8) >> 8; }
static uint32_t hx(const std::string& s) { return (uint32_t)std::stoul(s, nullptr, 16); }

int main(int argc, char** argv) {
    if (argc < 3) { std::printf("usage: host_probe DIR FRAMES\n"); return 2; }
    std::string dir = argv[1]; long frames = std::atol(argv[2]);
    auto rd = [&](const char* n) { std::ifstream f(dir + "/" + n); std::string s; f >> s; return hx(s); };
    auto p1 = load24(dir + "/p1.bin");
    uint32_t o1 = rd("p1.org"), cont = rd("cont.txt");
    std::map<std::string, uint32_t> S;
    { std::ifstream f(dir + "/syms.txt"); std::string n, v, sp; while (f >> n >> v >> sp) S[n] = hx(v); }
    auto sym = [&](const char* n) { auto it = S.find(n); if (it == S.end()) { std::printf("no symbol %s\n", n); std::exit(2); } return it->second; };

    AllowAll val; Memory mem(val, 0x080000, 0x800000, 0x200000);
    Peripherals56362 px; Peripherals56367 py; DSP dsp(mem, &px, &py);
    for (size_t i = 0; i < p1.size(); i++) dsp.memWriteP(o1 + TWord(i), p1[i]);
    dsp.memWriteP(cont, 0);
    const uint32_t STUB = 0x100;
    dsp.memWriteP(STUB, 0x0bf080); dsp.memWriteP(STUB + 1, sym("sg_entry")); dsp.memWriteP(STUB + 2, 0);
    { std::ifstream f(dir + "/x.txt"); std::string a, w; while (f >> a >> w) mem.set(MemArea_X, hx(a), hx(w)); }
    for (uint32_t a = 0x795; a < 0x1000; a++) mem.set(MemArea_Y, a, (a * 2654435761u) & 0xffffff);
    // the Modwerk-base form: the base writes the Y claim's initial words at placement (DIR/y.txt, "addr word")
    std::set<uint32_t> yClaim;                                        // the Y words the base form's claims write
    { std::ifstream f(dir + "/y.txt"); std::string ya, yw; while (f >> ya >> yw) { mem.set(MemArea_Y, hx(ya), hx(yw)); yClaim.insert(hx(ya)); } }
    // RELOC's run-time block starts as junk; the Modwerk-base form (DIR/base.txt) has no RELOC: its claim holds it
    if (!std::ifstream(dir + "/base.txt")) for (uint32_t a = sym("SIGA"); a < sym("PB") + 216; a++) mem.set(MemArea_X, a, (a * 2246822519u) & 0xffffff);
    auto& R = dsp.regs();
    const uint32_t MIN[8] = {0xff, 0x3ff, 0x1f, 0x3, 0x7f, 0x5fb, 0xffffff, 0x9};
    dsp.setHostStepped(true);
    auto gx = [&](uint32_t a) { return sx(mem.get(MemArea_X, a)); };
    auto gyy = [&](uint32_t a) { return sx(mem.get(MemArea_Y, a)); };

    const uint32_t REC = 0x2a00, TRKW = 0x3100;
    long calls = 0;
    // OT_PCPROF=FILE: every executed instruction's cycles summed by its address, written as "pc cycles count"
    // lines at the end (a profiling aid; the checks below do not use it)
    const char* pcprof = std::getenv("OT_PCPROF");
    std::map<uint32_t, std::pair<uint64_t, uint64_t>> prof;
    bool oscTrace = false; uint32_t ZOSC = 0, PPY = 0; std::vector<int32_t> dspOsc, twinOsc;   // (OT_TRACEF: a diagnostic)
    auto run = [&](uint64_t& cyc) -> uint32_t {
        dsp.setPC(STUB);
        cyc = 0; unsigned steps = 0;
        for (;;) {
            uint32_t pc = dsp.getPC().toWord();
            if (pc == STUB + 2 || pc == cont) break;
            if (oscTrace && pc == ZOSC) { dspOsc.push_back(sx(mem.get(MemArea_Y, PPY))); dspOsc.push_back(sx(mem.get(MemArea_Y, PPY + 7))); }
            if (steps++ > 3000000) { std::printf("call %ld: runaway (pc %06x)\n", calls, pc); std::exit(1); }
            uint64_t c0 = dsp.getInstructionCounter();
            uint32_t cy = dsp.calcOpcodeCycles(pc);
            dsp.execInterpreter();
            uint64_t n = dsp.getInstructionCounter() - c0;
            // a step that ran more than one instruction (a DO and its loop's first): the extra one is
            // the instruction after this one, at pc + this one's length (pc + 1 decoded a DO's
            // loop-address operand as an opcode, which made the cost depend on where the loop ends)
            if (n > 1) cy += uint32_t(n - 1) * dsp.calcOpcodeCycles(pc + dsp.opcodes().getOpcodeLength(mem.get(MemArea_P, pc)));
            cyc += cy;
            if (pcprof) { auto& e = prof[pc]; e.first += cy; e.second += 1; }
            dsp.doLoopEnd();
        }
        calls++;
        return dsp.getPC().toWord();
    };
    enum Want { STOCK, SILENT, VOICE };
    uint64_t lastVoiceCyc = 0, stockCyc = 0, stockCalls = 0, silentWorst = 0;
    // one seam call; X:0..31 after it are returned through `out` for a VOICE call
    auto seam = [&](uint32_t t, bool sig, int trig, int offset, Want want) {
        mem.set(MemArea_X, 0x418, t);
        mem.set(MemArea_X, 0x209, REC);
        mem.set(MemArea_X, 0x20c, offset);
        if (!sig) {                                                 // a stock-looking record
            for (int i = 0; i < 24; i++) mem.set(MemArea_X, REC + i, (0x4100 + 0x11 * i + t) & 0xffff);
            mem.set(MemArea_X, REC, 0x0000);                        // stock w0: the high half of a source count
        }
        (void)trig;
        mem.set(MemArea_X, TRKW + 0x1e, 0x000300);
        const uint32_t rb = 0x1e00 + t * 4;
        mem.set(MemArea_X, 0x20b, rb);
        for (int i = 0; i < 32; i++) mem.set(MemArea_X, i, 0x5a0000 + i);
        const uint32_t A1 = 0x123456 ^ t;
        const int64_t AV = ((int64_t(A1) << 24) | 0x000777) << 8;   // dsp56kEmu keeps accumulators left-aligned
        R.a.var = AV; R.r[2].var = TRKW;
        for (int k = 0; k < 8; k++) { R.m[k].var = MIN[k]; if (k != 2) R.r[k].var = 0x111 * (k + 1); R.n[k].var = 0x222 + k; }
        R.x.var = 0x0abcde0fedcbull; R.y.var = 0x0135790246800ull;
        const uint32_t sp0 = R.sp.var;
        uint64_t cyc;
        uint32_t at = run(cyc);
        auto fail = [&](const char* what) { std::printf("seam %ld (track $%02x, %s): %s\n", calls, t, want == STOCK ? "stock" : want == SILENT ? "silent" : "voice", what); std::exit(1); };
        if ((mem.get(MemArea_X, 0x20e) & 0xffffff) != A1) fail("x:$20e is not a");
        if (R.sp.var != sp0) fail("SP moved");
        for (int m = 0; m < 8; m++) if ((R.m[m].var & 0xffffff) != MIN[m]) fail("m register changed");
        if (want == STOCK) {
            if (at != STUB + 2) fail("did not return to the stock source");
            if ((R.r[2].var & 0xffffff) != TRKW || R.a.var != AV) fail("r2/a not kept");
            if ((mem.get(MemArea_X, 0x20b) & 0xffffff) != rb) fail("ring base moved");
            for (int i = 0; i < 32; i++) if ((mem.get(MemArea_X, i) & 0xffffff) != 0x5a0000u + i) fail("X:0 touched");
            if ((R.x.var & 0xffffff000000ull) != (0x0abcde0fedcbull & 0xffffff000000ull) || R.y.var != 0x0135790246800ull) fail("x1/y not kept");
            for (int k = 0; k < 8; k++) {
                if (k != 2 && k != 4 && (R.r[k].var & 0xffffff) != 0x111u * (k + 1)) fail("an r register changed");
                if ((R.n[k].var & 0xffffff) != 0x222u + k) fail("an n register changed");
            }
            stockCyc += cyc; stockCalls++;
            return;
        }
        if (at != cont) fail("returned to the stock source");
        if ((mem.get(MemArea_X, 0x20b) & 0xffffff) != rb + 0x80) fail("ring base not advanced");
        if (want == SILENT) {
            for (int i = 0; i < 32; i++) if (mem.get(MemArea_X, i) & 0xffffff) fail("not silent");
            silentWorst = std::max(silentWorst, cyc);
        } else lastVoiceCyc = cyc;
    };

    twin::Lite e;                                   // the lite voice (tools/ot303/lite/twin_lite.h)
    e.init(HB2_43_16, 22, 16000.0, HB1_15_18, 8);
    e.meg48 = true; e.inc48 = false; e.initLite();
    const long BIG = 0x7fffff;
    // the DSP host's note state, modelled
    long evc = BIG; int half = 0; twin::W moff = 0;
    // the new voice's resonance law (DIR/kp.txt: "Hz m" points; tools/ot303/body/bp_render.cpp kpMult): the twin's
    // kp table x m(fc), computed here on its own, so the table check holds the ColdFire's stream to it
    { std::ifstream f(dir + "/lt.txt"); double base, spo; if (f >> base >> spo) twin::set_lt(base, spo); }   // the body table
    {
        std::ifstream f(dir + "/kp.txt"); std::vector<double> kf, km; double a, b;
        while (f >> a >> b) { kf.push_back(a); km.push_back(b); }
        if (!kf.empty()) {
            auto mult = [&](double hz) {
                double l = std::log(hz);
                if (l <= std::log(kf.front())) return km.front();
                if (l >= std::log(kf.back())) return km.back();
                for (size_t i = 1; i < kf.size(); i++)
                    if (l <= std::log(kf[i])) {
                        double u = std::log(kf[i - 1]), v = std::log(kf[i]);
                        return km[i - 1] + (km[i] - km[i - 1]) * (l - u) / (v - u);
                    }
                return 1.0;
            };
            for (int i = 0; i <= twin::LT_N; i++) {
                double v = twin::T.kp[i] * mult(twin::LT_BASE * std::pow(2.0, (double)i / twin::LT_SPO));
                v = std::min(std::max(v, -8388608.0), 8388607.0);
                twin::T.kp[i] = twin::W(std::lround(v));
            }
            for (int i = 0; i < twin::LT_N; i++) twin::T.dkp[i] = twin::T.kp[i + 1] - twin::T.kp[i];
            twin::T.dkp[twin::LT_N] = 0;
        }
    }
    const uint32_t YB = sym("YBEG"), YE = sym("YEND");
    if (YE - YB != ot_ylen || YB != ot_ybeg) { std::printf("the Y image's bounds differ from ytab.c\n"); return 1; }

    // ---- the two lines: kind N note, T tie, R rest; slide on a note slides into it
    struct St { char kind; int ptch; bool slide, acc; };
    const St LA[16] = {{'N', 64, false, true}, {'T', 0, false, false}, {'N', 76, true, false}, {'N', 64, false, false},
                       {'R', 0, false, false}, {'N', 67, true, false}, {'N', 71, false, true}, {'T', 0, false, false},
                       {'T', 0, false, false}, {'N', 74, true, true}, {'N', 62, false, false}, {'N', 64, true, false},
                       {'N', 76, false, true}, {'R', 0, false, false}, {'N', 64, false, false}, {'N', 69, true, false}};
    const St LB[16] = {{'N', 60, false, false}, {'N', 72, true, true}, {'N', 60, true, false}, {'T', 0, false, false},
                       {'N', 63, false, true}, {'R', 0, false, false}, {'R', 0, false, false}, {'N', 58, true, false},
                       {'N', 70, false, false}, {'T', 0, false, false}, {'N', 60, true, true}, {'N', 65, true, false},
                       {'N', 53, false, false}, {'N', 60, false, true}, {'T', 0, false, false}, {'R', 0, false, false}};
    const long STEPS = 4999;
    static const int PSHIFT = std::getenv("OT_PSHIFT") ? std::atoi(std::getenv("OT_PSHIFT")) : 0;
    auto knobs = [&](const St* L, long f, int step, uint8_t k[12]) {
        long ph = f % 6000; int tri = int(ph < 3000 ? ph * 127 / 3000 : (6000 - ph) * 127 / 3000);
        const St& s = L[step & 15];
        k[OT_PTCH] = uint8_t((s.kind == 'N' ? s.ptch : 64) - PSHIFT);  // OT_PSHIFT: the lines transposed down (cycle studies)
        k[OT_CUT] = uint8_t(tri);
        k[OT_RES] = uint8_t(40 + (f / 700) % 88);
        k[OT_ENV] = uint8_t((f / 450) % 128);
        k[OT_DEC] = uint8_t((f / 1300 * 37) % 128);
        k[OT_ACC] = uint8_t(s.acc ? 90 + (f / 2000) % 38 : 0);
        k[OT_WAVE] = uint8_t(f < frames / 3 ? 0 : f < frames * 2 / 3 ? 127 : 64);
        k[OT_TUNE] = uint8_t(f < frames / 2 ? 64 : 70);
        k[OT_SLID] = uint8_t((f / 2500) & 1 ? 100 : 38);
        k[OT_GATE] = uint8_t(((f / 1800) * 41 + 20) % 128);
        k[OT_VOL] = uint8_t(119 - (f / 5000) % 4 * 30);       // driven (119, 89), clean (59, 29)
        k[11] = 0;
    };
    // the note a step starts (the ColdFire's look-ahead), or 0
    auto stepEvent = [&](const St* L, int s, unsigned gate, uint32_t& gl) -> unsigned {
        if (L[s].kind != 'N') return 0;
        int count = 1, n = s;
        for (int i = 1; i < 16; i++) { n = (n + 1) & 15; if (L[n].kind != 'T') break; count++; }
        bool hold = L[n].kind == 'N' && L[n].slide && n != s;
        uint64_t g = hold ? uint64_t(count + 1) * STEPS : uint64_t(count - 1) * STEPS + ot_gate_samples(gate, STEPS);
        gl = uint32_t(std::min<uint64_t>(std::max<uint64_t>(g, 1), 0x7ffffe));
        return OT_EV_NOTE | (L[s].slide ? OT_EV_SLIDE : 0);     // (OSC SYNC added by the caller)
    };
    ot_voice va{}, vb{};
    va.chunk = 11; vb.chunk = 23;
    uint32_t rec[OT_REC_LONGS];
    uint32_t slots[2][2][OT_REC_LONGS] = {};        // [track A/B][ping]: the transport's ping-pong slots
    uint32_t lseq[4] = {0, 0, 0, 0};                // the host's last record number taken, per track (modelled)
    // A's voice stops rendering for 12 frames right after one of its notes: its slots stay (one holds the note)
    long STALE0 = frames / 4;
    for (long st = frames / 4 * 16 / 4999 + 1;; st++)
        if (LA[st & 15].kind == 'N') { STALE0 = (st * 4999 + 15) / 16 + 1; break; }
    if (std::getenv("OT_NOSTALE")) STALE0 = -1000;                  // no stale records (a comparison across versions)
    const long STALE1 = STALE0 + 12;
    long staleFrames = 0;
    long junk = 1;
    auto putRecord = [&]() {
        for (unsigned i = 0; i < OT_REC_LONGS; i++) {
            junk = junk * 1103515245 + 12345;
            uint32_t j1 = (junk >> 8) & 0xff, j2 = (junk >> 16) & 0xff;
            mem.set(MemArea_X, REC + 2 * i, (j1 << 16) | (rec[i] >> 16));
            mem.set(MemArea_X, REC + 2 * i + 1, (j2 << 16) | (rec[i] & 0xffff));
        }
    };
    bool twinSet = false;
    auto setupTwin = [&]() {
        auto X = [&](const char* n) { return gx(sym(n)); };
        e.C2 = X("C2"); e.C_MEG = X("C_MEG"); e.M_AMP = X("M_AMP"); e.AG8 = X("AG8"); e.AGF = X("AGFM") != 0; e.K8 = X("K8");
        e.MEGS = X("MEGS");                                         // the soft attack's state (RC1, GD8: the record's)
        e.FB_B = X("FBB"); e.FB_A = X("FBA");                       // the machine's feedback high-pass (MT14: 350 Hz)
        //                                                           (the lite voice has no pre-filter high-pass) the amp declicker, from
        e.decl.a1 = X("DA1"); e.decl.a2 = X("DA2"); e.decl.a3 = X("DA3");   // the payload too (the body study changes them)
        e.HP2_B = X("HP2B"); e.HP2_A = X("HP2A");                   // the post-filter high-pass (the new voice: 110 Hz)
        e.glide = true; e.GLD = X("GLD"); e.ES8 = X("ES8"); e.L0_16 = X("L0_16");   // MT15: the glide's state
        e.INC_T = 0;
        moff = gx(sym("XM") + sym("D_MOFF"));
        twinSet = true;
    };
    std::vector<float> wav;
    long sample = 0, aFrames = 0, bFrames = 0, takeover = -1, notesHeard = 0, slidesHeard = 0, retrigSlides = 0, fromSilence = 0, releases = 0;
    uint64_t sawCyc = 0, sawN = 0, sqCyc = 0, sqN = 0, evWorst = 0, evSawWorst = 0, offSawWorst = 0, sawWorst = 0, sqWorst = 0;
    uint32_t own = 0; int live = 0; bool tablesChecked = false, relocated = false; long initFrames = 0;
    // the base form's hold (base_engine.py): OT_DROPS=P drops A's render (stock's silent source in its place, as the
    // Modwerk frame guard does) in runs of 1-3 frames about every P frames; OT_DROPNOTE=1 lets a run cover a note's frame
    // (the base raises the start again in the next frame: here it comes there at sample 0); OT_FREE=1: A's end is a
    // release record (control.c render_free) instead of a stock record
    const long DROPS = std::getenv("OT_DROPS") ? std::atol(std::getenv("OT_DROPS")) : 0;
    const bool DROPNOTE = std::getenv("OT_DROPNOTE") != nullptr, FREEREC = std::getenv("OT_FREE") != nullptr;
    const long DROPMAX = std::getenv("OT_DROPMAX") ? std::atol(std::getenv("OT_DROPMAX")) : 3;   // the longest run
    std::vector<long> heldAt, noteAt;
    int hold = 0; long dropLeft = 0, dropped = 0, heldFrames = 0, droppedNotes = 0, freed = 0; unsigned owedEv = 0; uint32_t owedGl = 0;
    // the base's late-entry wait (OT_SKIPS=P): about every P frames the DSP skips a frame: every track's record is the one
    // it took last frame, and the record made for this frame never reaches it (record.c repeats a note in the next two)
    const long SKIPS = std::getenv("OT_SKIPS") ? std::atol(std::getenv("OT_SKIPS")) : 0;
    uint32_t lastRec[2][OT_REC_LONGS] = {};
    long skipped = 0, skippedNotes = 0, lateNotes = 0, oldHeld = 0; unsigned twNser = 0;
    for (long f = 0; f < frames; f++) {
        const bool sigA = f < frames * 3 / 4, sigB = f >= frames / 2;
        // this frame's notes: a step starts at sample STEPS * s (+ a little, B)
        unsigned evA = 0, evB = 0; uint32_t glA = 0, glB = 0; int offA = int((f * 5) % 16), offB = int((f * 3) % 16);
        uint8_t kA[12], kB[12];
        for (int w = 0; w < 2; w++) {
            const St* L = w ? LB : LA; long shift = w ? 1234 : 0;
            long s0 = f * 16 - shift, step = s0 >= 0 ? (s0 + STEPS - 1) / STEPS : -1;
            long at = step * STEPS + shift;
            uint8_t* k = w ? kB : kA;
            int cur = int(std::max<long>(0, (f * 16 - shift) / STEPS));
            knobs(L, f, cur, k);
            if (step >= 0 && at >= f * 16 && at < f * 16 + 16) {
                knobs(L, f, int(step), k);
                uint32_t gl = 0;
                unsigned ev = stepEvent(L, int(step & 15), k[OT_GATE], gl);
                (w ? evB : evA) = ev; (w ? glB : glA) = gl; (w ? offB : offA) = int(at - f * 16);
            }
        }
        bool late = false;
        if (owedEv) { if (!evA) { evA = owedEv; glA = owedGl; offA = 0; late = true; } owedEv = 0; }   // the base's start, a frame late
        bool dropA = false;
        if (DROPS && sigA && f > frames / 8 && !(f >= STALE0 - 2 && f < STALE1 + 2)) {
            if (!dropLeft && (f * 2654435761u) % uint32_t(DROPS) == 0) dropLeft = 1 + long((f * 40503u >> 7) % uint32_t(DROPMAX));
            if (!dropLeft && DROPNOTE && (evA & 1) && !late && f % 3 != 0) dropLeft = 1 + long((f >> 3) % uint32_t(DROPMAX));   // most notes
            if (dropLeft && (!evA || DROPNOTE)) { dropA = true; dropLeft--; dropped++; if (evA & 1) { owedEv = evA; owedGl = glA; evA = 0; droppedNotes++; } }
            else if (dropLeft && evA) dropLeft = 0;
        }
        // MT18: a live note's release now and then, in a frame with no note (an open gate closes at the
        // frame's start; a closed one is left alone)
        if (!evA && f % 997 == 500) evA = OT_EV_OFF;
        if (!evB && f % 1301 == 650) evB = OT_EV_OFF;
        // OT_SKIPNOTE=1: most of A's note frames skipped too, every third with the frame after it (two in a row)
        static const bool SKIPNOTE = std::getenv("OT_SKIPNOTE") != nullptr;
        static long skipLeft = 0;
        bool skip = SKIPS && f > frames / 8 && !(f >= STALE0 - 4 && f < STALE1 + 4) && (f * 2246822519u) % uint32_t(SKIPS) == 0;
        if (SKIPNOTE && sigA && f > frames / 8 && (evA & 1) && !late && f % 4 != 0) { skip = true; if (f % 3 == 0) skipLeft = 1; }
        else if (skipLeft) { skip = true; skipLeft--; }
        if (skip) { skipped++; if (evA & 1) skippedNotes++; }
        for (uint32_t t : {0x00u, 0x20u, 0x40u, 0x60u}) {
            const bool freeRec = FREEREC && t == 0x20 && f == frames * 3 / 4;
            const bool sig = ((t == 0x20 && sigA && !dropA) || (t == 0x40 && sigB)) || freeRec;
            if (t == 0 && live > 0 && --live == 0) own = 0;
            bool held = false;
#ifdef OT303_BASE_RUNTIME
            if (!sig && own == t + 1) {                                     // a dropped render or a machine change:
                if (++hold <= 2) { live = 2; held = true; heldFrames++; }   // the voice plays on two frames, then is freed
                else { own = 0; live = 0; hold = 0; }
            }
#else
            if (!sig && own == t + 1) { own = 0; live = 0; }                // the owner's own stock record frees it
#endif
            Want want = STOCK;
            bool voice = false;
            const bool isA0 = t == 0x20, isB0 = t == 0x40;
            bool old = false, gapNow = false;
            if (sig) {
                uint32_t* slot = slots[isB0][f & 1];
                if (freeRec) {
#ifdef OT303_BASE_RUNTIME
                    slot[0] = 0x33030000u | (++va.seq & 0xffffu); slot[1] = 0x09090000u | OT_EV_FREE;
#endif
                } else if (!(isA0 && f >= STALE0 && f < STALE1)) {
                    unsigned ev0 = isA0 ? evA : evB; uint32_t gl0 = isA0 ? glA : glB;
                    const uint8_t* kk = isA0 ? kA : kB;                       // MT24: a fraction half the time
                    const unsigned fr = (f >> 11) & 1 ? (f * 37u) & 0xffu : 0u;
                    const unsigned cq = kk[OT_CUT] < 127 ? (kk[OT_CUT] << 8) + fr : 0x7f00u;
                    const unsigned eq = kk[OT_ENV] < 127 ? (kk[OT_ENV] << 8) + fr : 0x7f00u;
                    ot_record(slot, isA0 ? &va : &vb, kk, ev0, gl0, cq, eq);
                } else staleFrames++;
                std::memcpy(rec, skip ? lastRec[isB0] : slot, sizeof rec);   // a skipped frame: last frame's record again
                std::memcpy(lastRec[isB0], rec, sizeof rec);
                putRecord();
                const uint32_t sq = rec[0] & 0xffff, L = lseq[t >> 5];
                old = sq == L || ((sq + 1) & 0xffff) == L;
                gapNow = !old && ((sq - L) & 0xffff) != 1;                 // a record never came (base_engine.py TRF bit 5)
                if (!old) lseq[t >> 5] = sq;
            }
            if (sig && old) {
                if (!relocated) { own = 0; live = 0; relocated = true; }
#ifdef OT303_BASE_RUNTIME
                if (own == t + 1 && ++hold <= 2) { live = 2; held = true; heldFrames++; oldHeld++; }   // base_engine.py sg_rep
#endif
                want = SILENT;
            } else if (freeRec) {
                if (own == t + 1) { own = 0; live = 0; hold = 0; freed++; }
                want = SILENT;
            } else if (sig) {
                if (!relocated) { own = 0; live = 0; relocated = true; }    // the first frame copies run 1 and frees the voice
                if (own == 0 || own == t + 1) {
                    own = t + 1; live = 2;
                    voice = gx(sym("XM") + sym("D_STG")) == 2;
                    if (!voice) initFrames++;
                    else hold = 0;                                          // a record taken
                }
                want = voice ? VOICE : SILENT;
            }
            if (held) { voice = true; want = VOICE; }
            if (voice && !tablesChecked) {
                int bad = 0;
                // the Modwerk-base form keeps the lite table in X at LTX (tools/ot303/base_engine.py): its card-form Y
                // words stay untouched there, and the table is read from X
                const bool ltx = S.count("LTX") != 0;
                const uint32_t LTY = sym("LT"), LTE = LTY + LITE_N * LITE_W;
                for (uint32_t i = 0; i < ot_ylen; i++) {
                    uint32_t a = YB + i, w = ((ot_ytab_pk[i] >> 8) & 0xffff00u) | (ot_ytab_pk[i] & 0xffu);   // unpacked
                    if (a >= sym("CB") && a < sym("CHH") + 2) { bad += w != 0; continue; }   // the host's Y scratch (zeros in the image)
                    if (ltx && a >= LTY && a < LTE) {
                        bad += (mem.get(MemArea_X, sym("LTX") + (a - LTY)) & 0xffffff) != w;
                        bad += (mem.get(MemArea_Y, a) & 0xffffff) != ((a * 2654435761u) & 0xffffff);
                        continue;
                    }
                    if (ltx && !yClaim.count(a)) {                          // outside the claims: zero in the image, untouched
                        bad += w != 0;
                        bad += (mem.get(MemArea_Y, a) & 0xffffff) != ((a * 2654435761u) & 0xffffff);
                        continue;
                    }
                    bad += (mem.get(MemArea_Y, a) & 0xffffff) != w;
                }
                for (int i = 0; i <= 512; i++) { bad += gyy(sym("TH") + 2 * i) != twin::T.th[i]; bad += gyy(sym("TH") + 2 * i + 1) != twin::T.dth[i]; }
                for (int i = 0; i < LITE_N; i++)                           // the lite table, 14 words an entry
                    for (int c = 0; c < LITE_W; c++)
                        bad += (ltx ? gx(sym("LTX") + LITE_W * i + c) : gyy(sym("LT") + LITE_W * i + c)) != LITE_T[i][c];
                for (uint32_t a = 0x795; a < 0x1000; a++)
                    if ((a < YB || a >= YE) && (mem.get(MemArea_Y, a) & 0xffffff) != ((a * 2654435761u) & 0xffffff)) bad++;
                if (bad) {
                    std::printf("tables: %d words differ\n", bad);
                    int shown = 0;                                          // the first few, to say where
                    for (uint32_t a = 0x795; a < 0x1000 && shown < 8; a++) {
                        const uint32_t m = mem.get(MemArea_Y, a) & 0xffffff, junk = (a * 2654435761u) & 0xffffff;
                        uint32_t w = 0; bool in = a >= YB && a < YE;
                        if (in) w = ((ot_ytab_pk[a - YB] >> 8) & 0xffff00u) | (ot_ytab_pk[a - YB] & 0xffu);
                        if (in && !(ltx && a >= LTY && a < LTE) && !(ltx && !yClaim.count(a)) && !(a >= sym("CB") && a < sym("CHH") + 2) && m != w) {
                            std::printf("   Y:%x = %06x, the image %06x%s\n", a, m, w, m == junk ? " (untouched)" : ""); shown++; }
                    }
                    return 1;
                }
                std::printf("tables: the Y image arrived in %ld silent frames (A's stream from chunk 11): equal to the twin's "
                            "tanh, coefficient table and taps; Y outside it untouched\n", initFrames);
                tablesChecked = true;
                setupTwin();
            }
            const bool isA = t == 0x20, isB = t == 0x40;
            unsigned ev = isA ? evA : isB ? evB : 0; uint32_t gl = isA ? glA : glB; int off = isA ? offA : isB ? offB : int((f * 3) % 16);
            const uint8_t* k = isA ? kA : kB;
            if (old || held || freeRec) ev = 0;                             // the old record's bits are not read
#ifdef OT303_BASE_RUNTIME
            else if (sig && (isA || isB)) {                                  // the record's bits, as the DSP reads them
                ev = rec[1] & 0xffffu;
                if (ev & OT_EV_NREP) {                                       // a note's repeat (record.c)
                    if ((ev & 1) && gapNow && (ev & 0xff00u) != twNser) { twNser = ev & 0xff00u; off = 0; lateNotes++; }
                    else ev &= ~3u;
                } else if (ev & 1) twNser = ev & 0xff00u;
            }
#endif
            {   static const long TF = std::getenv("OT_TRACEF") ? std::atol(std::getenv("OT_TRACEF")) : -1;
                oscTrace = f == TF && want == VOICE; if (oscTrace) { ZOSC = sym("zosc"); PPY = sym("PP"); dspOsc.clear(); twinOsc.clear(); e.dbgIn = &twinOsc; } else e.dbgIn = nullptr; }
            seam(t, sig, ev & 1, off, want);
            if (!voice) continue;
            (isA ? aFrames : bFrames)++;
            if (isB && takeover < 0) takeover = f;
            const ot_voice& vv = isA ? va : vb;                              // MT20: the eased resonance words, as sent
            const ot_cont& c = vv.c;                                         // MT24: made with CUT / ENV's fraction
            if (!held) {                                                    // a held frame keeps the last frame's words
            e.CS = c.cs; e.ES8T = c.es8; e.RS = vv.rs; e.BG = vv.bg; e.SQ = c.sq != 0; e.S70H = c.sq;             // (the SQ word is the square's S70H)
            { uint32_t u = rec[2 + 4]; e.SC = sx(((u >> 8) & 0xffff00u) | (u & 0xffu)); }      // the record's level and
            // drive (the new voice trades them over a few frames crossing VOL 64 / 65; else vv.sc and c.gd8)
            e.W1 = c.w1; e.W2 = c.w2; e.W3 = c.w3; e.AG_8 = vv.ag_8;
            { uint32_t u = rec[2 + 12]; e.L016T = sx(((u >> 8) & 0xffff00u) | (u & 0xffu)); }   // the record's cutoff word
            // (the new voice's accent sweep capacitor moves it; else c.l0_16)
            e.RC1 = c.rc1;                                                  // MT10: from RES and VOL, every frame
            { uint32_t u = rec[2 + 11]; e.GD8 = sx(((u >> 8) & 0xffff00u) | (u & 0xffu)); }
            }
            // the note's words and gate as the record carries them (the DSP's): record.c may change both (the lite voice's
            // C6 fold and one-cycle minimum gate), so they are not made again from the host's knobs here
            auto rw = [&](int i) { uint32_t u = rec[i]; return sx(((u >> 8) & 0xffff00u) | (u & 0xffu)); };
            ot_note n{}; long recGl = 0;
            if (ev & 1) {
                n.c_meg = rw(16); n.ag8 = rw(17); n.agf = rw(18); n.k8_on = rw(19); n.m_amp_off = rw(20);
                recGl = long(uint32_t(rw(21)) & 0xffffff); n.m_amp_on = rw(22); n.inc_t = rw(23); n.m48h = rw(24); n.m48l = rw(25); n.amp2 = rw(26);
            }
            (void)k; (void)gl;
            if (held) heldAt.push_back(sample);                            // (held.txt: each held frame's first sample)
            long trg = (ev & 1) ? off : BIG;
            if (ev & OT_EV_OFF) { evc = 0; releases++; }
            bool gateEnded = false;
            for (int j = 0; j < 16; j++) {
                bool boundary = j == 0;                                     // the host's render calls: the frame,
                if (evc == 0) {                                             //  the gate's end, the note
                    boundary = true;
                    gateEnded = true;
                    evc = BIG;
                    if (half) { half = 0; e.K8 = 0; e.M_AMP = moff; }
                }
                if (trg == 0) {
                    boundary = true;
                    trg = BIG; notesHeard++;
                    e.C_MEG = n.c_meg; e.AG8 = n.ag8; e.AGF = n.agf != 0; e.K8 = n.k8_on; moff = n.m_amp_off; evc = recGl;
                    e.INC_T = n.inc_t;
                    if ((ev & 2) && half) slidesHeard++;
                    else {
                        if (ev & 2) retrigSlides++;
                        if (e.AMP2 < 0x400) fromSilence++;                  // the saw runs free
                        e.M_AMP = n.m_amp_on; e.S48 = twin::acc(n.inc_t);
                        e.M48 = (twin::A(n.m48h) << 24) | (uint32_t(n.m48l) & 0xffffff); e.AMP2 = n.amp2; half = 1;
                    }
                }
                if (boundary) e.call();
                static const long TRACEF = std::getenv("OT_TRACEF") ? std::atol(std::getenv("OT_TRACEF")) : -1;
                if (f == TRACEF)                    // (a diagnostic) the twin's oscillator path, per sample
                    std::printf("  trace j %2d call %d P %06x INC2 %06x cls %d edge %d edgeWrp %d qsq %d S70H %06x sqHi %06x sqLo %06x\n", j, int(boundary),
                                unsigned(e.P) & 0xffffff, unsigned(e.INC2) & 0xffffff, int(e.cls), int(e.edge), int(e.edgeWrp), int(e.qsq),
                                unsigned(e.S70H) & 0xffffff, unsigned(e.sqHi) & 0xffffff, unsigned(e.sqLo) & 0xffffff);
                e.tick(); evc--; trg--;
                int32_t want = e.outW;
                int32_t l = gx(2 * j), r = gx(2 * j + 1);
                if (l != want || r != want) {
                    std::printf("MISMATCH frame %ld track $%02x sample %ld: dsp L %06x R %06x want %06x\n", f, t, sample,
                                l & 0xffffff, r & 0xffffff, want & 0xffffff);
                    if (oscTrace)
                        for (size_t i = 0; i < std::max(dspOsc.size(), twinOsc.size()); i++)
                            std::printf("   osc %2zu dsp %06x twin %06x%s\n", i, i < dspOsc.size() ? unsigned(dspOsc[i]) & 0xffffff : 0u,
                                        i < twinOsc.size() ? unsigned(twinOsc[i]) & 0xffffff : 0u,
                                        i < dspOsc.size() && i < twinOsc.size() && dspOsc[i] != twinOsc[i] ? "  <--" : "");
                    {   // the control state, DSP vs twin
                        auto X = [&](const char* n) { return gx(sym(n)) & 0xffffff; };
                        auto W = [](int32_t v) { return unsigned(v) & 0xffffffu; };
                        std::printf("  j %d ph %d | K64 %06x/%06x B0 %06x/%06x B2 %06x/%06x OB2 %06x/%06x G8 %06x/%06x\n", j, e.ph,
                            X("K64"), W(e.cK64), X("B0"), W(e.cB0), X("B2"), W(e.cB2), X("OB2"), W(e.cOB2), X("G8"), W(e.cG8));
                        std::printf("  S48H %06x/%06x M48H %06x/%06x M48L %06x/%06x MEGS %06x/%06x RC2 %06x/%06x L0_16 %06x/%06x ES8 %06x/%06x MEG2W %06x/%06x\n",
                            X("S48H"), W(int32_t(e.S48 >> 24)), X("M48H"), W(int32_t(e.M48 >> 24)), X("M48L"), W(int32_t(e.M48 & 0xffffff)), X("MEGS"), W(e.MEGS),
                            X("RC2"), W(e.RC2), X("L0_16"), W(e.L0_16), X("ES8"), W(e.ES8), X("MEG2W"), W(e.MEG2));
                        std::printf("  CS4 %06x/%06x CM4 %06x/%06x RC14 %06x/%06x U1W %06x/%06x GL4 %06x/%06x C24 %06x/%06x P_R3 %06x INC_T %06x/%06x\n",
                            X("CS4"), W(e.s4.CS), X("CM4"), W(e.s4.CM), X("RC14"), W(e.s4.RC1), X("U1W"), W(e.U1), X("GL4"), W(e.s4.GL), X("C24"), W(e.s4.C2),
                            X("P_R3"), X("INC_T"), W(e.INC_T));
                        std::printf("  LRES"); for (int c = 0; c < 7; c++) std::printf(" %06x", gx(sym("LRES") + c) & 0xffffff); std::printf("\n");
                    }
                    return 1;
                }
                wav.push_back(float(l) / 8388608.0f);
                sample++;
            }
            if (std::getenv("OT_DBGST")) {          // (a diagnostic) the phase and the ladder's states, DSP vs twin, each frame
                static bool said = false;
                int32_t ph = gyy(sym("PH"));
                bool ladder = false;
                for (int b = 0; b < 2 && !ladder; b++)
                    ladder = gyy(sym("PP") + 7 * b + 3) == e.Y1 && gyy(sym("PP") + 7 * b + 4) == e.Y2 && gyy(sym("PP") + 7 * b + 5) == e.Y3 && gyy(sym("PP") + 7 * b + 6) == e.Y4;
                if (!said && (ph != e.P || !ladder)) {
                    said = true;
                    std::printf("  DIVERGE frame %ld track $%02x: PH %06x/%06x ladder %s | INC2 %06x S70H %06x cls %d edge %d edgeWrp %d qsq %d BCLS %06x\n", f, t,
                                unsigned(ph) & 0xffffff, unsigned(e.P) & 0xffffff, ladder ? "same" : "differs", unsigned(e.INC2) & 0xffffff,
                                unsigned(e.S70H) & 0xffffff, int(e.cls), int(e.edge), int(e.edgeWrp), int(e.qsq), unsigned(gx(sym("BCLS"))) & 0xffffff);
                    for (int b = 0; b < 2; b++) { std::printf("   bank %d:", b); for (int i = 0; i < 7; i++) std::printf(" %06x", unsigned(gyy(sym("PP") + 7 * b + i)) & 0xffffff); std::printf("\n"); }
                    std::printf("   twin: fbx %06x fby %06x Y %06x %06x %06x %06x\n", unsigned(e.fbx) & 0xffffff, unsigned(e.fby) & 0xffffff,
                                unsigned(e.Y1) & 0xffffff, unsigned(e.Y2) & 0xffffff, unsigned(e.Y3) & 0xffffff, unsigned(e.Y4) & 0xffffff);
                }
            }
            uint64_t cy = lastVoiceCyc;
            if (c.sq) { sqCyc += cy; sqN++; } else { sawCyc += cy; sawN++; }
            if (ev & 1) (c.sq ? evWorst : evSawWorst) = std::max(c.sq ? evWorst : evSawWorst, cy);
            else if (gateEnded && !c.sq) offSawWorst = std::max(offSawWorst, cy);
            else if (!gateEnded) (c.sq ? sqWorst : sawWorst) = std::max(c.sq ? sqWorst : sawWorst, cy);
            if (std::getenv("OT_WORST") && !(ev & 1) && !gateEnded && cy / 16.0 > std::atof(std::getenv("OT_WORST")))   // (cycle studies)
                std::printf("  worst? frame %ld sq %d cyc/sample %.1f calls? INC2 %06x P %06x cls %d lin %d ev %u\n", f, int(c.sq), cy / 16.0,
                            unsigned(e.INC2) & 0xffffff, unsigned(e.P) & 0xffffff, int(e.cls), int(e.edge), ev);
            if ((mem.get(MemArea_X, sym("OWN")) & 0xffffff) != own || gx(sym("LIVE")) != live) {
                std::printf("frame %ld track $%02x: OWN %06x LIVE %d, the model says %06x %d\n", f, t,
                            mem.get(MemArea_X, sym("OWN")) & 0xffffff, gx(sym("LIVE")), own, live);
                return 1;
            }
        }
    }
    if (!tablesChecked || !aFrames || !bFrames) { std::printf("the voice did not run on both tracks (A %ld, B %ld frames)\n", aFrames, bFrames); return 1; }
    float pk = 0; for (float x : wav) pk = std::max(pk, std::fabs(x));
    if (SKIPS) std::printf("skips: %ld frames the DSP skipped (%ld of them A's note's frame), %ld old records held through, "
                           "%ld notes started a frame late from a repeat\n", skipped, skippedNotes, oldHeld, lateNotes);
    if (DROPS || FREEREC) std::printf("drops: %ld of A's renders dropped (%ld of them a note's frame, started a frame late), %ld frames held "
                                     "through, the voice freed by a release record %ld times\n", dropped, droppedNotes, heldFrames, freed);
    std::printf("claims: A ($20) voiced %ld frames (silent for its %ld old records, its claim lapsed); B ($40) silent beside it, "
                "then took the voice at frame %ld (A stopped at %ld) and voiced %ld; $00/$60 always stock\n", aFrames, staleFrames,
                takeover, frames * 3 / 4, bFrames);
    std::printf("BIT-EXACT: %ld samples, %ld notes (%ld slides into an open gate, %ld slides into a closed one retriggered, "
                "%ld from silence, the saw running free; cutoff and env amount gliding; %ld releases); peak %.3f = %.1f dBFS\n", sample, notesHeard, slidesHeard, retrigSlides,
                fromSilence, releases, pk, 20 * std::log10(pk));
    std::printf("cycles/sample: saw %.1f (worst plain frame %.1f, note %.1f, gate end %.1f), square %.1f (worst plain %.1f, note %.1f); "
                "stock records %.1f cycles/call; a silent frame at most %.1f\n",
                double(sawCyc) / std::max<uint64_t>(sawN * 16, 1), sawWorst / 16.0, evSawWorst / 16.0, offSawWorst / 16.0,
                double(sqCyc) / std::max<uint64_t>(sqN * 16, 1), sqWorst / 16.0, evWorst / 16.0,
                double(stockCyc) / std::max<uint64_t>(stockCalls, 1), silentWorst / 16.0);
    if (pcprof) {
        std::ofstream pf(pcprof);
        for (auto& [pc, e] : prof) pf << std::hex << pc << std::dec << ' ' << e.first << ' ' << e.second << '\n';
    }
    { std::ofstream h(dir + "/held.txt"); for (long a : heldAt) h << a << '\n'; }
    std::ofstream o(dir + "/host_out.f32", std::ios::binary);
    o.write(reinterpret_cast<const char*>(wav.data()), std::streamsize(wav.size() * sizeof(float)));
    return 0;
}
