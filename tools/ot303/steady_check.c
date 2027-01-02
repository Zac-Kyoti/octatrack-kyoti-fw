// SPDX-License-Identifier: MIT
// SPDX-FileCopyrightText: 2026 Zac Kyoti
/* steady_check.c (steady_check.sh): ot_record of the Modwerk-base form on random input streams, two voices interleaved
 * (long busy, quiet, stopped and unaccented stretches, LFOs on CUT and ENV, notes, slides, releases); prints a running
 * hash of every record word and every voice byte up to its memo every 2^20 frames. Built once from an earlier
 * revision of tools/ot303/cf and once from the working tree: the two outputs must be identical. */
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include "record.h"
unsigned ot_lite_now = 0;
#ifndef QUIET_EXIT
#define QUIET_EXIT 300
#endif
static struct ot_voice vv[2];
static uint64_t rs = 0x9e3779b97f4a7c15ull;
static uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (uint32_t)(rs >> 16); }
static int chance(uint32_t per_million) { return rnd() % 1000000u < per_million; }
static uint64_t h = 1469598103934665603ull;
static void mix(const void *p, size_t n) { const uint8_t *b = p; while (n--) { h ^= *b++; h *= 1099511628211ull; } }
struct in { uint8_t k[12]; uint32_t cut, env; int busy, lfo_c, lfo_e, still; };
static struct in st[2];
static uint8_t knobv(void) { return chance(50000) ? (uint8_t)rnd() : (uint8_t)(rnd() % 128u); }
int main(int argc, char **argv) {
    unsigned long frames = argc > 1 ? strtoul(argv[1], 0, 0) : 1ul << 24;
    if (argc > 2) rs ^= strtoull(argv[2], 0, 0);
    unsigned long fast = 0, settling = 0, events = 0;
    for (int t = 0; t < 2; ++t) { for (int i = 0; i < 12; ++i) st[t].k[i] = knobv(); st[t].cut = rnd() % 0x7f01u; st[t].env = rnd() % 0x7f01u; }
    for (unsigned long f = 0; f < frames; ++f)
        for (int t = 0; t < 2; ++t) {
            struct in *s = &st[t];
            if (chance(s->busy ? 400 : QUIET_EXIT)) {                       /* long busy and quiet stretches */
                s->busy ^= 1;
                if (!s->busy) { s->still = chance(300000); if (chance(500000)) s->k[OT_ACC] = 0; }   /* stopped; no accent */
            }
            unsigned ev = 0; uint32_t gl = 0;
            if (s->busy) {
                for (int i = 0; i < 12; ++i) if (chance(15000)) s->k[i] = knobv();
                if (chance(5000)) s->lfo_c ^= 1;
                if (chance(5000)) s->lfo_e ^= 1;
                if (chance(10000)) s->cut = rnd() % 0x7f01u;
                if (chance(10000)) s->env = rnd() % 0x7f01u;
                if (chance(80000)) ev = OT_EV_NOTE | (chance(300000) ? OT_EV_SLIDE : 0);
                else if (chance(20000)) ev = OT_EV_OFF;
                else if (chance(2000)) ev = rnd() & 7u;
            } else {
                if (chance(300)) { unsigned i = rnd() % 12u; if (i != OT_ACC || !chance(500000)) s->k[i] = knobv(); }
                if (chance(300)) s->cut = rnd() % 0x7f01u;
                if (chance(300)) s->env = rnd() % 0x7f01u;
                if (s->still) ;
                else if (chance(2900)) ev = OT_EV_NOTE;                 /* a step a 344 frames */
                else if (chance(200)) ev = OT_EV_OFF;
                s->lfo_c = s->lfo_e = 0;
            }
            if (s->lfo_c) { int32_t c = (int32_t)s->cut + (int32_t)(rnd() % 129u) - 64; s->cut = c < 0 ? 0 : c > 0x7f00 ? 0x7f00 : (uint32_t)c; }
            if (s->lfo_e) { int32_t c = (int32_t)s->env + (int32_t)(rnd() % 129u) - 64; s->env = c < 0 ? 0 : c > 0x7f00 ? 0x7f00 : (uint32_t)c; }
            if (ev & OT_EV_NOTE) { ++events; uint32_t r = rnd(); gl = chance(200000) ? OT_GL_HELD : chance(100000) ? r % 64u : r % 40000u; }
            uint8_t k[12] __attribute__((aligned(4))); for (int i = 0; i < 12; ++i) k[i] = s->k[i];
#ifdef COUNT_STEADY
            {   /* the fast path's own test, from outside: counted, not used */
                const struct ot_voice *v = &vv[t]; const struct ot_cont *c = &v->c; uint32_t kw[3]; memcpy(kw, k, 12);
                const int set = !ev && v->kin_ok && kw[0] == v->kin[0] && kw[1] == v->kin[1] && kw[2] == v->kin[2]
                     && s->cut == v->cut_in && s->env == v->env_in && v->rs == c->rs && v->bg == c->bg
                     && v->ag_8 == c->ag_8 && v->sc == c->sc && v->sco == v->sc && v->split == 1u << 16 && v->drv != 3
                     && (v->drv == 1) == (c->gd8 != 0);
                const int fst = set && v->kin_ok == 1 && !v->wmeg && v->wcap == v->wcap_was;
                fast += fst; settling += set && !fst;
            }
#endif
            uint32_t rec[29];
            for (int i = 0; i < 29; ++i) rec[i] = 0xdeadbeefu;
            ot_record(rec, &vv[t], k, ev, gl, s->cut, s->env);
            mix(rec, sizeof rec);

            /* the voice to the memo's note words: a cache after them (the base form's k_cut ..) is derived, not compared */
            mix(&vv[t], offsetof(struct ot_voice, m) + offsetof(struct ot_memo, note) + sizeof vv[t].m.note);
            if (!((f * 2 + t + 1) & ((1ul << 20) - 1))) printf("%lu %016llx\n", f, (unsigned long long)h);
        }
    printf("final %016llx\n", (unsigned long long)h);
    fprintf(stderr, "frames %lu x2, notes %lu, steady-path calls %lu (%.1f %%), settling %lu (%.1f %%)\n", frames, events, fast,
            100.0 * fast / (2.0 * frames), settling, 100.0 * settling / (2.0 * frames));
    return 0;
}
