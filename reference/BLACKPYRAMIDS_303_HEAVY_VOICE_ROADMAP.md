# BLACKPYRAMIDS_303 — roadmap for a "best of" heavy voice

Written 2026-12-10 at the author's request; updated 2026-12-11.

**The plan (the author, 2026-12-11):**
- The **lite voice** (OT303_LITE: the 2x voice built for core-0 headroom, backlog item 31) becomes the new **main
  final voice**.
- A **heavy voice** is kept as a build people can choose for studio work. It is the current 4x voice (4x ladder,
  tanh square) with the best of the lite work added, and without anything that made the lite voice cheaper at some
  cost to its sound.

This file lists what carries over (A, B), what must not (C), and an order of work (D). Nothing here is scheduled.
Every sound change is decided by ear on the unit, with an on-device A/B. Details and measurements are in NOTES.md:
"2026-12-08 (`bp-opt`, BLACKPYRAMIDS_303)" (rounds 2-5), "Trig Count on BLKPYRAMD tracks" (2026-12-10) and
"2026-12-11 (`bp-opt`): AB_L6 on the unit ...".

## Status (2026-12-11, `bp-opt`): built, WIP, not flashed

`OT303_HEAVY=1` now builds the heavy voice: the 4x voice with `OT303_BEST` (cf/: the C6 range and folds, the minimum
gate, the soft attack by note at the 4x engine's per-sample rate) plus `OT303_ATK05`, `OT303_NO_RESGUARD` and
`OT303_R4F` (items 1, 2, 3, 5, 6, 7, 8; item 4 dropped). It is evolved from this repository's own card-form 4x voice
(ot303_engine.asm, twin.h, cf/), nothing from the Modwerk port. `OT303_BEST=0` still gives the earlier 4x voice for
comparisons until the promotion; then that path goes (the author, 2026-12-11: no way to build the earlier voice).
`OT303_MIXED=1` is now the heavy voice on T1-T4 against the lite final on T5-T8. Results: NOTES "heavy voice".

## Where the code is (read first)

- Since the lite voice's promotion (2026-12-11, on main) the builders build the lite voice by default.
  **`OT303_HEAVY=1`** builds the 4x voice instead (no ATK05, the resonance guard on, the 4x engine): this roadmap's
  starting point, WIP. It already carries everything in control.c that every voice shares: Trig Count, the PTCH
  knob's one-semitone detents, its dial, the rounded pitch read.
- Every switch still takes 0 / 1 by hand (tools/ot303/hwprobe_image.py): `OT303_ATK05`, `OT303_NO_RESGUARD`,
  `OT303_R4F`, `OT303_LITE`, `OT303_MIXED` (A/B images).
- The lite-only conditions to lift for the heavy voice:
  - in record.c, `LITE_REC` (OT303_LITE, or OT303_MIXED's ot_lite_now): the C6 fold and the minimum gate;
  - in params.h / control.c, `#if defined(OT303_LITE) || defined(OT303_MIXED)`: the C6 range of the knob and the folds;
  - in params.c, `LITE_ON` / `lite`: ATK05's pitch-following form.
- Where it ships: KYOTI builds only (its own short README entry, linking its build and this document); never
  octabam or Modwerk (the author, 2026-12-11).

## A. Carry over: sound and range

| # | What it does for the player | Author's verdict | State for the heavy voice | DSP cost |
|---|---|---|---|---|
| 1 | **Faster attack.** The soft attack (the filter envelope smoothed before it moves the cutoff) gets shorter: snappier, brighter note starts on low and middle notes. It follows pitch: 0.5 ms up to F#5, 1 ms at C7, 1.5 ms at C8 (OT_LITE_RC1 by PTCH; round 5). At C6 that is ~0.67 ms. The ramp is needed: at 0 ms (Open303) a ~0.5 ms onset tick returns. On top notes at high RES a flat 0.5 ms removed the onset "ping", which the author missed on AB_L4; the pitch-following form is the answer to that. | KEEP 0.5 ms (AB_L2, 2026-12-09). The pitch-following form has been on the unit since AB_L6; AB_L7 "this is good" (2026-12-11). | Switch `OT303_ATK05`, but params.c applies it only to lite tracks. Lift that condition. **Retable for the 4x engine:** the lite form sends `lite_pow4(OT_LITE_RC1[p])`, which is made for the lite engine's control rate. Also: OT303_R4F + OT303_ATK05 without LITE/MIXED does not compile (an old LITE_ON use in params_cont). | none (ColdFire) |
| 2 | **No resonance guard.** High RES (above 100) is no longer turned down as CUT rises into the extension above the 303's range. Full resonance at the top of CUT. | KEEP (AB_L2) | Switch `OT303_NO_RESGUARD`. In a plain (non-A/B) build it already removes the guard for every track. | none (ColdFire) |
| 3 | **Clean square on high notes.** The square's falling edge was effectively unsmoothed, adding metallic false tones from about C5 up. Fix: shape the plain phase, then add the BLEP correction after the shaper. | KEEP on lite (AB_L4, 2026-12-10: "no grit"). Never heard on heavy. | **Built** behind `OT303_R4F` (hwprobe_image.r4f_engine + twin.h). Bench bit-exact, −1 word. Square aliasing C5..C8 goes from −46..−11 dB to −51..−23 dB. | ~0 (572.9 vs 572.3 cycles/sample) |
| 4 | **Clean square at C8.** A per-note slope on the square's rising edge, so it never spans less than 2 samples. The lite voice reaches −50 dB at C8 this way. | — | **Not built** for heavy (backlog 32). The heavy engine reads S70 as a builder constant; it needs the lite route instead (the record's SQ word → S70 per note, scaled for the tanh). **Not needed if item 8 caps heavy at C6:** item 3 already gives −45..−54 dB up to C7. | a few words, ~0 cycles |
| 5 | **Square and blends as loud as saw.** From RES 32 up, a level boost on square and blends (up to +1.36 dB at WAVE 96, RES 127) keeps loudness even across WAVE. RES 0 is unchanged. | KEEP: "the WAVE loudness balance is a success" (AB_L4). | **Built**. Part of `OT303_R4F` (ot_params_lite_pitch with lite = 0; tables in lite_tune.h, measured on both voices). The need on heavy is measured (2026-12-11, ISO 532-1 against saw): the final voice's blends sit −0.4..−0.7 phon, square −0.77 (to −1.4 at RES 64+). LITE5 is within +0.2 / −0.15. | none (ColdFire) |
| 6 | **Top-note tamer.** From F#5 up at high RES, the oscillator goes into the filter 6 dB lower and the output is raised 4 dB. Result: no internal clipping, less piercing. Nothing changes below F#5. | KEEP: "top notes less piercing" (AB_L4); +4 dB asked for (2026-12-10). | **Built**. Part of `OT303_R4F`. **+4 dB was measured on lite only** (2026-12-11): loudness-neutral where notes remain (A5 +0.17, C6 −0.10 phon), and without the tamer C6 clips inside the ladder. Repeat that measurement on heavy before keeping +4 there. | none (ColdFire) |
| 7 | **Low notes never vanish (minimum gate).** The oscillator runs free, so each trig starts at another point of its cycle. With a short GATE, a low note could end before its cycle's bright edge arrived: trig-to-trig level swings up to ~43 dB at C0, ~28-41 dB at C1, sometimes near silence. A note's gate now lasts at least one cycle of its oscillator (2^22 / inc_t samples, TUNE included). Gates already a cycle or longer, and held notes, are untouched. With it, swings fall to ~1 dB. | YES ("let's try", 2026-12-11); AB_L7 "this is good". | **Built, lite only:** record.c, `if (LITE_REC && gl < OT_GL_HELD ...)`. The heavy voice has the same problem (measured: the final and LITE5 alike), so lift the LITE_REC condition. One cycle with no extra margin tested best (+1 ms: 2.0 dB, +3 ms: 3.3 dB at C0). The heavy bench needs the fix host_probe_lite.cpp got: take the note words and gate from the record, not from the host's knobs, or host_check reports a 1-LSB mismatch. | none (ColdFire) |
| 8 | **Range ends at C6.** The PTCH knob runs C0..C6 (73 values, still one semitone a detent; FUNC / push + turn still steps octaves, and an octave past C6 is not taken). Anything above C6 drops by octaves, in display and sound alike: a CC, an LFO, an old project's knob or lock, a live note transposed up, a chromatic key. | YES to the cap (2026-12-11); the knob change asked for after AB_L7. On the unit as AB_L8 (not yet flashed). | **Built, lite only:** params.h `OT_PTCH_MAX 72` + `ot_ptch_top()`; record.c fold; control.c fold for parked values, chromatic keys, recorded locks and live notes. **Heavy is capped at C6 too (the author, 2026-12-11):** lift the lite-only conditions. | none (ColdFire) |

Notes:
- Items 5 and 6 rely on record.c recomputing the pitch-following words on every PTCH/TUNE change; that is part of round 4.
- `OT303_R4F` currently switches 3, 5 and 6 on together. Split it if the author wants to hear them one at a time.
- **Item 8 decided (the author, 2026-12-11): heavy ends at C6 too.** The same project plays the same on both builds.
  Item 4 is not needed (backlog 32 closes); item 1's C7/C8 ramp and the top-octave clipping (backlog 34) fall away.
- **Does the cap bring heavy into core 0's budget (8 DJ EQ)? Napkin answer (2026-12-11, nothing measured): no.**
  Heavy averages ~435 (saw) / ~572 (square) cycles a sample, against the lite voice's ~281 / ~297 average and
  ~336-352 worst, which is what runs clean. The cap saved lite only its top-octave peaks, because lite's cost depends
  on pitch through its block oscillator; heavy computes every sample at 4x whatever the pitch, so the cap should save
  it close to nothing. Heavy's cost by pitch has not been measured.
- **Left over below C6 (2026-12-11):** held A5-C6 at RES 127, CUT ~80 (mostly square, saw too at CUT 80) still
  clips a little inside the ladder. The tamer is only at 1/6..1/3 strength there. The final voice clips 2-3x more at
  the same settings than lite. It has never been reported by ear. If heavy should be clean there, starting the tamer
  ramp lower is the lever; check it together with the +4 dB re-measure of item 6.
- **303 faithfulness (Din Sync yardstick):**
  - The recordings are back: bp-opt out/dinsync/raw, x0x-reference.zip sha256 f6aaeb33…, measurement only, never
    redistributed.
  - Scores (2026-12-11), lower is closer:

    | Voice | Score (dB) | Tone only |
    |---|---|---|
    | Final (heavy) | 2.362 | 1.911 |
    | LITE5 | 2.359 | 1.894 |
    | The 303 against itself | 1.07 | |
    | OCTA303 (2026-10-20) | 2.42 | |
  - Re-score heavy once items 1-8 are in it. Item 5 is the only change inside the 303's range that the yardstick
    scores (C2 notes). Item 7 touches only gates shorter than one C2 cycle (~15 ms).

## B. Carry over: no change in sound (function, efficiency, housekeeping)

| What | State |
|---|---|
| **Trig Count** (backlog 30): a BLKPYRAMD trig with count N plays N evenly spaced hits, like a stock track (control.c rt_arm / rt_hit; verify_trig_count.py) | 2026-12-10. control.c serves every voice, so heavy already has it (AB_L6's T1-T4 did). Confirmed on the unit (AB_L6). |
| host.asm word reclaim (event-bit tests as jclr/jset, TRF moved): −6 / −5 words, bit-exact | Round 4. Already in both voices (AB_L4's T1-T4 carry it). |
| ColdFire renderer front (cf/machine.s): non-BP tracks skip BP's checks. Frame-ISR p99 overhead over stock +1,200 → +648. | Round 4. Independent of the voice: every form. |
| Four bit-exact voice trims (0f7fe24): saw 450.6 → 435.1, square 590.7 → 572.3 cycles/sample, −11 words | On main. The standalone BLACKPYRAMIDS_303 pin is stale since then (re-pin at the lite promotion). |
| Bench: host_probe_lite.cpp takes the note words and gate from the record (the DSP's view) | 2026-12-11, lite bench only. host_probe.cpp (heavy) needs the same once item 7 is on heavy. |
| verify_ot303.py is not A/B-aware: it holds both DSP cores to one voice's tables and symbols | Found 2026-12-11 on AB_L8. A heavy A/B image (D.1) has two voices too, so teach it per-core voices first, or its Y-image / RC1W-GD8 lines fail for that reason alone. |
| SIDECHAIN idle gate | Not BP. Owned by the "Modwerk issue 2789 sidechain" session. Listed only because the item-31 builds depend on it. |

## C. Leave out: lite only (cycles saved at some cost to sound)

These exist only to fit the lite voice on core 0. Do not apply any of them to the heavy voice.

- **2x ladder** (88.2 kHz instead of 4x; the first half-band filter gone), with coefficients refitted to imitate the 4x
  response. This was the main saving. It is a fit, not the real thing.
- **Control path at 1/8 rate** (envelopes, cutoff and glide every 8 samples, first tried at every 4). The ColdFire sends
  8th powers.
- **Block oscillator** (zcls / zfst / zwrp / zsq2 / zsqx / zedg): a whole block computed as a straight line when no
  edge falls in it. Its top-note bug fix (zcls L/2, round 4) belongs to it and does not apply to the heavy voice.
- **Square as a hard clip** sat(0.7x) instead of the tanh (LITE3). It is within ~0.3 dB of the tanh in every band, but
  it is an approximation; the heavy voice keeps the tanh.
- **Notch as two real one-poles** instead of the biquad, and **no 0.7 Hz pre-high-pass**.
- **Oscillator weights / 4** and the other scalings that only serve the lite engine's number format.
- What the author heard on lite against the final: slightly less "3D", less high end and quieter (AB_L2, on saw too).
  On square, LITE2 was also grainier on long notes and slides; LITE3 fixed that part. The saw difference has no
  explanation in the model; a recording from the unit would settle it. The heavy voice stays the reference for it.

Never apply these either:

Considered for lite and rejected as audible:
- removing the 7.5 Hz notch (−3.8 dB at 32.7 Hz);
- removing the 14 Hz allpass (it flips polarity and shifts the drive);
- a 31-tap second half-band;
- glide per block;
- the square tanh without interpolation;
- envelopes / cutoff every 2nd sample in the heavy voice.

Rejected for any voice:
- **An oscillator restart at the trig.** It would remove the low-note swings and onset lag completely, but the author
  chose the free-running oscillator by ear (MT10), and Open303 and the real 303 (Din Sync: onset scatter sd 4.4 ms =
  one C2 period) run free too. Item 7 is the accepted answer. Do not propose a restart again.
- **A margin on top of item 7's one cycle**: it measured worse.

## D. Suggested order, when the time comes

After the lite promotion, the main final is the lite voice. The heavy voice's A/B is then heavy against that new
final, with the old heavy final as a second reference if wanted.

1. ~~The author decides item 8 for heavy~~: C6 (2026-12-11). Item 4 dropped.
2. Lift the lite-only conditions for items 1, 7 (and 8 if C6); retable item 1 for the 4x engine; fix the heavy bench
   (host_probe.cpp, B); host_check bit-exact on both payloads.
3. Re-measure on heavy (twin): the +4 dB tamer (item 6) and the held A5-C6 clipping, and WAVE loudness with item 5
   (ISO 532-1, the 2026-12-11 method).
4. **Build a heavy A/B image.** Today OT303_MIXED puts lite on one payload. This needs a variant with the 4x voice on
   both payloads: T1-T4 the reference, T5-T8 heavy + items 1, 2, 3, 5, 6, 7 (+8). AB_F4 (2026-12-09, never flashed)
   was close to this but put lite on T5-T8. Teach verify_ot303 per-core voices first (B).
5. The author listens on the unit (at most 10 comparisons), item by item if wanted.
6. (Item 4 dropped with the C6 cap.)
7. Check cycles on core 0 and core 1 under item 31's scenes. Items 1-3 and 5-8 add no DSP cost; item 4 adds very
   little.
8. Re-score Din Sync (A notes).
9. Promote only on the author's word. Update the backlog: items 32 and 34 close (heavy takes C6); 33 and 37 touch
   this list.
