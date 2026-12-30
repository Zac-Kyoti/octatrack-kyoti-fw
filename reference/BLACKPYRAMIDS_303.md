# BLACKPYRAMIDS_303 — design and voicing

A TB-303 voice as an Octatrack MKI track machine, shown on the unit as **BLKPYRAMD**. It runs on the
DSP56300 in 24-bit fixed point. This document describes the voice as it ships since 2026-12-11, the
**lite voice**: oscillator and filter 2× oversampled (88.2 kHz), light enough for one voice per DSP core
beside the heaviest FX setup. Where the earlier **4× voice** (oversampled at 176.4 kHz, the final voice
from 2026-10-14 to 2026-12-11) differs, the text says so, and [§7](#7-the-4-voice-heavy--what-differs-and-its-record)
collects everything that applies to it alone. `OT303_HEAVY=1` builds the studio **heavy voice**: the 4× voice
with the lite voice's carry-overs, a standalone build only ([§7](#7-the-4-voice-heavy--what-differs-and-its-record)).

Development records:
- **The machine** (test images MT1–MT35, listening rounds 1–17, hardware diagnostics):
  [`handoffs/OT303_SCOPE.md`](handoffs/OT303_SCOPE.md); "OT-303" was the working name.
- **The recalibration** on the TB-303's circuit (2026-10-20/21, rounds B1–B10):
  [`handoffs/OT303_VOICE_CALIBRATION.md`](handoffs/OT303_VOICE_CALIBRATION.md).
- **The lite voice** (2026-12-08..11; A/B images AB_L2–AB_L9, load images BC_LITE1–BC_LITE9):
  `NOTES.md`, the `bp-opt` entries.
- **Open items:** [`BLACKPYRAMIDS_303_BACKLOG.md`](BLACKPYRAMIDS_303_BACKLOG.md).

Builder: [`tools/build_blackpyramids_303.py`](../tools/build_blackpyramids_303.py). Sources:
[`tools/ot303/`](../tools/ot303/): the lite engine and its twin in [`lite/`](../tools/ot303/lite/); the
ColdFire side in [`cf/`](../tools/ot303/cf/); the calibration's tables, generator and checks in
[`body/`](../tools/ot303/body/).

## What is Open303's, and what is new

BLACKPYRAMIDS_303 began as a port of Robin Schmidt's Open303 to the DSP56300. On 2026-10-21 its voice was
recalibrated on the TB-303's own circuit (Roland's service notes, the x0xb0x schematics, Robin Whittle's
notes) and fitted against Din Sync's recordings of a real TB-303, with every choice made by the author's ear.
In short:
- **Open303's:** the filter (the TeeBee ladder), the envelopes, and the oscillator's design (a saw blended
  with a shaped saw for the square).
- **New:** the engine, the oscillator's implementation, most of the values that shape the sound, the accent
  sweep, the output stage and every knob layout.
- **The lite voice** runs the ladder at 2× with coefficients refitted to the 4× ladder's response.

Against the recordings (400 notes at known knob settings, all on C2; lower is closer; the same 303 recorded
twice differs by 1.07 dB):

| voice | dB in tone | dB with level |
|---|---|---|
| the first voice (MT35) | — | 5.86 |
| the recalibrated 4× voice | 1.91 | 2.36 |
| **this voice** | **1.89** | **2.36** |
| OCTA303, another 303 for the Octatrack | — | 2.42 |

The level score is deliberately not lower: loudness against cutoff is steadier than a 303's.

| part | Open303 | BLACKPYRAMIDS_303 | where the new value comes from |
|---|---|---|---|
| Engine | double-precision floating point, 4× oversampled, a 12th-order elliptic decimator | **24-bit fixed point on the DSP56300**; oscillator and ladder at **2× (88.2 kHz)**, one 43-tap half-band decimator. The control path (envelopes, glides, cutoff, ladder coefficients) steps every 8 samples; the amp envelope runs every sample. An integer twin matches it bit for bit | written for the Octatrack; the 2× rate and the 8-sample control path fit the core budget (2026-12) |
| Oscillator | band-limited mip-mapped wavetables: a saw, and the square as a saw shaped by tanh; blended by WAVE | computed per sample: a polyBLEP saw. The square is that saw shaped by a straight clamp (the 4× voice: Open303's tanh); its falling edge is band-limited after the clamp, its rising edge widened on the top notes. Blended by WAVE, level-matched to the saw, also as RES rises (the 4× voice: the falling edge and the RES term only with `OT303_R4F`, §7) | Open303's shapes; the clamp (AB_L3), the edges and the RES-aware blend level (AB_L4); the WAVE gain (round 14) |
| Filter | the TeeBee ladder (TB_303 mode), Open303's fitted b0 / k formulas | **the same ladder** (Open303's explicit update). At 2× its coefficients come from a table fitted so its response matches the 4× ladder's; the 4× voice holds Open303's formulas in a table | Open303; the 2× fit (2026-12-08) |
| Lowest cutoff | 200 Hz (the cutoff knob's bottom) | the filter closes to **70 Hz** (the real 303 closes below 200 Hz) | fitted |
| Input coupling (before the filter) | 44.5 Hz high-pass | **none** (the 4× voice: 0.7 Hz, the circuit's) | the circuit; dropped in the lite voice, since the loop high-pass, the output coupling and the notch hold the DC |
| Resonance-loop high-pass | 150 Hz | **55 Hz** | the circuit (the low end of its 56–96 Hz spread), by ear (B5) |
| Output coupling (after the filter) | 24 Hz high-pass | **110 Hz** | the circuit (the VCA's input coupling), fitted |
| Resonance amount | Open303's law, make-up gain by its formulas | the same law and formulas, × a fitted curve by cutoff (0.7 at 200 Hz, 1.02 at 1.2 kHz), a fitted ring term, make-up × 1.3 | fitted |
| Accent sweep | a fast cutoff boost (RC 15 ms), decay 200 ms | the boost's RC **8.9 ms**, decay **τ 68 ms**, plus **the 303's accent sweep capacitor** (§2); it conducts above 60 % of the ACCENT pot. Not in Open303 | the circuit; the RC, the threshold and the two amounts fitted |
| Accent loudness | Open303's VCA boost | × 0.83 | fitted |
| VCA decay | τ 1.23 s | **τ 1.35 s** | the circuit |
| Level against cutoff | none | a gentle curve: CUT changes the tone and the level stays usable (a 303 gets ~20 dB quieter from fully open to closed) | the author's choice (B8) |
| Note edges | no soft attack, 1 ms release | **soft attack** (the filter envelope's onset smoothed) **0.5 ms up to F#5**, rising to ~0.67 ms at C6 (the 4× voice: 1 ms); normal release 2 ms; a note's gate lasts at least one cycle of its pitch | by ear (rounds 9, 11; AB_L2, AB_L5, AB_L7) |
| Top notes | — | from F#5 up with RES above 64, the **top-note tamer**: the oscillator lower into the ladder, the output raised after it, growing with pitch and RES. At C6 and RES 127: −2 dB in, +1.3 dB out (a third of the full −6 / +4 dB, which the curve reaches at C7, above the range). The 4× voice: only with `OT303_R4F` | AB_L4, round 5; the +4 dB measured loudness-neutral |
| Range | — | **C0–C6**; a value above C6 plays octaves down | AB_L7 (the author) |
| Output | none | a soft drive on VOL 65–127, up to about +7 dB, ramped in from VOL 65 and handed over click-free at 64 / 65 | by ear (rounds 8–11, 15, B10) |
| Knob jumps | instant | cutoff and env glide (τ 1 ms; the lite voice steps the glide every 8 samples), resonance steps eased (~2 ms) | by ear (round 13) |
| Knobs | the plugin's ranges | every 303 knob covers the real 303's range: CUT evenly in octaves on 0–100 plus an octave beyond on 101–127, RES and ACC spaced evenly by what they do, ENV and DEC the 303's; SLID and GATE default to the 303's (22.7 ms, 3.5 of 6 clocks); PTCH a semitone per detent | the author's (no dead knob travel, nothing past a 303 except CUT's top) |
| Playing it | — | the Octatrack machine: the sequencer, accents and slides as a 303 marks them, ties, Trig Count, live play, chromatic, storage | new |

---

## 1. Using it

- **Choosing it.** BLKPYRAMD is the sixth row of a track's machine list: double-tap the track
  key, or `[FUNC]` + `[SRC]` (SRC SETUP) → MACHINE.
  - **One per DSP core:** one on T1–T4, one on T5–T8. A second one on the same half is refused with the
    toast **ONE 303 PER CORE!**: by the chooser, SRC SETUP, TRACK PASTE and an SRC page paste.
  - **Repair:** anything else that brings two onto one core (a project or bank load, an undo) is repaired.
    The earlier holder keeps the voice; the other goes back to FLEX.
  - The side columns mark the track with a **3**.
- **SRC page (p-lockable, LFO and scene targets):**
  - **PTCH**: C0–C6 (C3 = 36, the default), one semitone per detent, shown as note names; the dial's arc
    ends at C6.
    - **Octave steps:** FUNC + turn, or the knob pushed while turned, steps a whole octave every three
      detents and keeps the note (D#2 → D#3). It does nothing past C0 or C6.
    - **With trigs held**, an octave step moves every held trig's lock by the same octave.
    - **Above C6:** a value from a MIDI CC, an LFO, an older project's knob or lock, or a live note
      transposed up plays and shows octaves down.
  - **CUT**: 0–100 is the real 303's whole cutoff range (a base cutoff of about 206 Hz–1.6 kHz), evenly in
    octaves (0.28 semitone a step); 101–127 goes one octave further (to about 3.2 kHz). The default is 44;
  - **RES**: the real 303's range, spaced so that every step adds the same amount of resonance (the knob's
    middle is about half the boost), at full strength across all of CUT;
  - **ENV**: env mod, the real 303's range;
  - **DEC**: filter-envelope decay, 50 ms–2 s, exponential (default 72 ≈ 400 ms); the real 303's range is
    0–105, above it longer than a 303;
  - **ACC**: the accent scale for the steps you accent (127 = each lock's amount, 0 = no accents; default
    100), spaced so that every step adds the same amount of accent, its top the real 303's full ACCENT; the
    accent sweep comes in from 60 % of it, as the 303's does.
- **SETUP page:**
  - **WAVE**: saw (0) → square (127), a continuous blend at equal loudness;
  - **TUNE**: A4 = 400–480 Hz, 64 = 440 Hz;
  - **SLID**: slide time, 0–198 ms; the default 73 is the 303's slide (τ 22.7 ms: 103.3 kΩ × 0.22 µF);
  - **GATE**: note length, (GATE + 1)/128 of a step; the default 74 is the 303's gate (3.5 of the step's
    6 clocks, Whittle);
  - **VOL**: 0 off, 1–64 clean, 65–127 driven.
    - **Clean (1–64):** −30 dB to full.
    - **Driven (65–127):** a soft clip whose drive rises from 0 dB at 65 to about +5.3 dB at the default 99
      and +7.1 dB at 127 (a plain line, against VOL 64). Crossing 64 / 65, the level and the drive hand over
      in about 4 ms, so there is no click.
    - **Where it can reach full scale:** see §2, "Headroom".
- **Notes:** a trig plays a note with the knobs at that step, so p-lock PTCH for a melody.
  - **Trig Count** ([TRIG] + [UP], LEVEL) plays the note that many times, evenly across its step, each hit
    GATE's share of its slice. The last hit keeps the note's ties and slide.
  - **A note's gate lasts at least one cycle of its pitch** (TUNE included). The oscillator runs free, so a
    shorter gate on a low note could end before the cycle's bright edge and leave the trig near silent.
- **Accent:** p-lock ACC on the step. The lock is that step's amount, scaled by the ACC knob (lock × ACC /
  127; the knob defaults to 100). A note without an ACC lock is never accented. Live MIDI notes with
  velocity above 100 are accented.
- **Slide:** an OT slide trig on a note glides into it from the previous note without
  retriggering. The previous note holds into it.
- **Ties:** trigless locks and/or trigless trigs straight after a note hold it, in any mix.
  A trigless trig still does its stock job (it resets LFOs and FX envelopes) and never
  retriggers the voice. *Trade-off:* a trigless trig placed after a note only to reset an LFO
  also ties that note.
- **Live play (MT18):**
  - The track key (TRACKS, SLOTS and SLICES key modes), the chromatic trig keys and MIDI notes play the voice. MIDI notes
    36–43 trigger the tracks; 72–96 play chromatic around 84.
  - Chromatic and MIDI notes transpose around the track's PTCH. Recorded live, they store the PTCH lock in
    this machine's units, PTCH + semitones (MT19; stock FLEX stores 64 + 5 × semitones).
  - A live note is held while the key or note is down, and its release closes the gate. The DSP
    host's release event (EV bit 2) never starts a note.
  - TRIG + YES previews the held step with its locks, as often as you press it.
  - One-shot trigs play once until re-armed.
  - **Tables at power-on (MT22):** the voice's tables load right after power-on. An idle BLKPYRAMD track
    renders through the silent renderer's hook (`0x400047f0`) until its core has had two chunk passes
    (~82 frames). So the first trigs after the transport starts sound, and so does the first live note.
- **AMP attack (MT20):**
  - **The problem:** stock's AMP (mode RTRG) drops a track's level to near zero at every trig when ATK > 0,
    with no fade. A sample restarts there, but this voice can still be sounding (a long gate, an accent's
    tail, a slide, a held live note), and that was a click.
  - **The fix:** while the voice is estimated to sound (gate + 7 release time constants), the trig frame's
    AMP record (`0x80000110` + 0x200·ping + 64·track, halfword 0x15) is switched to the ANLG twin, so the
    level isn't reset.
  - A note from silence keeps ATK's fade-in. In ot_emu, overlapping notes are sample-identical to ATK 0.
- **Short AMP HOLD / REL (MT21):**
  - **The problem:** the AMP envelope can close while the voice still sounds (its gate outlasts HOLD + REL).
    With ATK 0, the next trig re-opened it in one sample onto a sounding voice, which popped.
  - **The fix:** while the voice sounds, a trig's AMP gets at least ATK 1 for 24 frames: a linear ~5 ms
    fade from wherever the level is (a sample would restart from its start there).
  - **Measured in ot_emu** (GATE 127, HOLD/REL 6): the output step at the trig went from 0 → −0.23…−0.46 FS
    to 0 → −0.001, with no gain jumps. HOLD/REL 127 and notes from silence are sample-identical to MT20.
- **RES steps (MT20):** the resonance words (RS, BG, AG_8) ease to each new value over a few frames (1/6 per frame,
  ~2 ms), set by the ColdFire. The engine glides cutoff and env amount itself.
- **Trig-key modes (MT23):**
  - **CHROMATIC** plays absolute notes over four octaves.
    - `[FUNC]` + `[RIGHT]` / `[LEFT]` steps the octave up / down 0–3, wrapping at the ends (the author's
      choice on the unit; stock toggles 0/1); the page LEDs show it.
    - Trig 1 is C1 / C2 / C3 / C4. `[PAGE]` plays the note above trig 16 on every octave (stock only on its
      first).
    - Live recording stores the same note; a note above C6 plays octaves down.
  - **MIDI's** follow-the-trig-mode path stays a transpose around PTCH. Other tracks keep stock's 0/1
    octave; one coming from a BLKPYRAMD track's 2 or 3 is reset to 0.
  - **SLOTS and SLICES:** their trig LEDs stay dark (stock's own no-slot path) and the trig keys do nothing.
    Before, they played the voice and SLICES recorded CUT locks.
  - Hooks: `0x40044006` (LEDs), `0x4004f8dc` / `0x4004fa54` (the keys), `0x40045918` (the octave),
    `0x40050254` (other tracks), `0x4004fba8` (idx up to 51), `0x40044968` (the full keyboard image),
    `0x4004fde4` (`[PAGE]`); the octave lives at `0x460d16fc`.
- **The track's own pages work as on any track:** AMP (attack/hold/release act on the 303's
  output), FX1, FX2, the three LFOs (PMTR lists PTCH CUT RES ENV DEC ACC), scenes,
  trig conditions and micro-timing.
- **Limits:**
  - SPRING REVERB is removed from the FX menus: its DSP program space holds the voice.
  - **Storage:** the track is stored as FLEX plus a signature. On a stock OS the project opens with the
    track as a FLEX track.
    - FLEX's own settings are kept aside and put back when the track leaves the machine.
    - The machine's own knobs are kept in the same unused NEIGHBOR bytes while the track is another
      machine, so switching away and back keeps them, as with stock machines. SRC SETUP's BLKPYRAMD row
      shows and edits them there (MT35).
  - In KYOTI's combined images, ERASE_EMPTY_TRIGLESS_LOCKS skips these tracks
    (`tools/patch_triglock_bp.s`): an empty trigless lock is a tie here.

## 2. The voice

Open303's TB_303 algorithm (Robin Schmidt, 2009, MIT), ported to the DSP56300's 24-bit fixed point:
- **Since 2026-10-21:** recalibrated on the TB-303's circuit (the values: "What is Open303's, and what is
  new" above).
- **Since 2026-12-11:** the lite engine ([`lite/ot303_engine_lite.asm`](../tools/ot303/lite/ot303_engine_lite.asm)).

```
saw (polyBLEP) ──────────────┬─ blend (WAVE) ─ TeeBee ladder at 2× ─ half-band 2×→1× (43 taps)
square = the saw, clamped ───┘     resonance feedback ─ one-pole HP 55 Hz ┘
  ─ allpass 14 Hz ─ output coupling 110 Hz ─ notch 7.5 Hz ─ VCA (amp envelope, de-clicker)
  ─ top rounding 16 kHz ─ soft drive (VOL 65–127) ─ track

cutoff = base (CUT, ENV's offset) + ENV × filter envelope + accent RC + the accent sweep capacitor
```

- **Filter.**
  - **Source:** the ladder is transcribed from Open303's `rosic_TeeBeeFilter.h`: an explicit update, and no
    resonance ceiling. Open303's TB_303 mode is exactly Zavalishin's linear diode ladder (*The Art of VA
    Filter Design*, eq. 5.18) plus a one-pole high-pass in the resonance loop, checked term by term.
  - **Lite voice:** the ladder runs at 88.2 kHz. Its coefficients (b0, k and the level g) come from a
    54-entry table, 6.5 entries an octave from 70 Hz, linearly interpolated, with terms in RES. The table
    is fitted per cutoff and resonance so that the 2× ladder's response matches the 4× ladder's
    ([`lite/gen_lite_tables.py`](../tools/ot303/lite/gen_lite_tables.py)).
  - **4× voice:** holds Open303's own b0 / k formulas in a 215-entry table (26 an octave, 70 Hz–20 kHz).
- **Oscillator.**
  - **Saw:** polyBLEP, at 2×.
  - **Square:** the saw through Open303's square shaping, with a straight clamp in place of its tanh: 0.7×
    the tanh's slope (LITE3; within ~0.3 dB of the tanh square in every band).
  - **Falling edge:** the clamp of the plain phase plus the BLEP correction. Until AB_L4 the shaper
    re-sharpened the BLEP'd edge, so the square aliased on high notes, in the 4× voice too.
  - **Rising edge:** spread over at least two 2× samples from about A#5 up.
  - **Block oscillator:** the oscillator is computed in 8-sample blocks. A block without an edge is a
    straight line; the samples around an edge take the exact path.
- **Envelopes.**
  - **What:** Open303's main envelope (the filter decay), the accent's RC path, the VCA decay and release,
    the slide (a pitch slew) and the accent switch.
  - **Time constants:** the 303's: the accent decay τ 68 ms, the VCA τ 1.35 s, the accent RC 8.9 ms.
  - **Rate:** in the lite voice the filter-side envelopes, the glides and the cutoff step every 8 samples
    (the ColdFire sends 8th powers of the per-sample coefficients). The amp envelope and its de-clicker
    run every sample.
- **The accent sweep capacitor (not in Open303).**
  - **What it does:** the 303 sends its accent envelope to the cutoff two ways, set by the second gang of
    the RES pot. One path is direct (strongest with RES down). The other goes through a capacitor that
    charges on each accent and drains slowly (strongest with RES up), so accents in a row stack into the
    303's rising "wow". It conducts only above about 60 % of the ACCENT pot.
  - **How it runs here:** the ColdFire runs it a frame at a time ([`cf/record.c`](../tools/ot303/cf/record.c)).
    Charge 85 → 50 ms and discharge 150 → 100 ms with RES (the circuit); the threshold and the two paths'
    amounts are fitted against the recordings. It reads the pot positions the knob values stand for,
    through the fitted laws.
- **Decimation.** One 43-tap half-band, 2× → 1×, then a fixed one-pole top rounding at 16 kHz. Not Open303's
  12th-order elliptic, which won't fit. The 4× voice has a 15-tap half-band before it.
- **Integer twin.** [`lite/twin_lite.h`](../tools/ot303/lite/twin_lite.h) is the contract
  ([`twin.h`](../tools/ot303/twin.h) for the 4× voice). The DSP code matches it bit for bit, on both payloads,
  in every bench.
- **Parameters.**
  - **Per frame:** the ColdFire compiles the knobs into the engine's words ([`cf/params.c`](../tools/ot303/cf/params.c)).
    It uses Open303's own formulas in fixed point (held within 3 LSB of Open303's double-precision values by
    [`params_check.cpp`](../tools/ot303/params_check.cpp), checked on the 4× voice), with the recalibration's
    tables on top
    ([`cf/body_tables.h`](../tools/ot303/cf/body_tables.h), from [`body/gen_body.py`](../tools/ot303/body/gen_body.py)).
  - **Per note** ([`cf/lite_tune.h`](../tools/ot303/cf/lite_tune.h), from
    [`lite/gen_lite_tune.py`](../tools/ot303/lite/gen_lite_tune.py)): the top-note tamer, the soft attack,
    the square's edge and the blend's level.
  - **Y tables:** the drive's tanh table and the ladder table (2,119 Y words with the voice's state) are
    streamed to the DSP in the control record, so the DSP builds none at boot.
- **Headroom (twin renders of the final voice, 2026-12-11).** "Full scale" means the output word's ceiling.
  - **Clean VOL:** only accented notes at RES 0 with the filter open reach full scale.
    - On the acid line at VOL 64, 74 of the 90 accented RES 0 settings touch it, on 0.3 % of their samples
      (median) and 0.6 % at most.
    - Over every RES (1,080 settings, accented or not), that is 0.02 % of all samples.
    - Nothing clips from RES 8 up, or without an accent.
    - These are the 303's loudest sounds (bright, low-resonance accents). Clean VOL leaves them unrounded,
      the author's choice (round 15).
  - **Driven VOL** (99 and 127, the same 1,080 settings) never reaches full scale: the highest peak is
    −0.01 dBFS.
  - **Inside the voice:** nothing saturates on the acid line at any setting.
    - **One case does:** held top-of-range lines (F5–C6) at RES 127 with CUT 40–80. There the ladder's input
      stage goes up to 8 % past full scale on up to 0.3 % of its samples, mostly on square.
    - The output stays below full scale, and nobody has heard it on the unit. The 4× voice does this two to
      three times as often at the same settings.

## 3. Voicing decisions — what changed from Open303, and why

Every change was picked blind, two to four versions at a time, by the author's ear:
- **Rounds 1–17**, then B1–B10 for the 2026-10-21 recalibration. The A/B pages of rounds 1–17 are
  `tools/ot303/listening_pack*.py`.
- **The lite voice:** judged on the unit, the 4× voice on T1–T4 against the lite one on T5–T8.

Open303 is the baseline; anything not listed (here or in "What is Open303's, and what is new") is Open303 as
shipped.

| what | Open303 | here | how it was decided |
|---|---|---|---|
| Filter model | TB_303 ladder | the same | rounds 1–5: a saturating diode ladder (ZDF), stage saturation, a component-level "circuit accent" (Whittle's diode + 47 kΩ values) and an RES ceiling were all tried; Open303 or its linear twin won at normal settings |
| Top end | 12th-order elliptic decimator | half-band decimation with a 16 kHz top rounding | round 6: picked over 13 kHz; ABX against Open303 at chance (Accents 5/10) |
| Lean engine (24-bit, tables, a 15-tap and a 43-tap half-band) | — | the 4× voice | round 7: ABX against the reference voice at chance in all four scenes |
| Lite engine (2× ladder, 8-sample control path, one half-band) | — | **the voice since 2026-12-11** | AB_L2–AB_L9 on the unit (below, "The lite voice") |
| Feedback high-pass | 150 Hz | **55 Hz** (2026-10-21; 350 Hz from round 13 until then) | round 13 (twice) chose 350 Hz to keep bass as RES rose. The recalibration put the input and output couplings where the circuit has them; with those, 55 Hz (the circuit's low end) gave the most body, at a 303's bass loss under high RES (B5) |
| Soft attack (the filter envelope's onset smoothed) | none (`rc1` at 0) | **0.5 ms up to F#5, rising to ~0.67 ms at C6, at every RES** | round 9 picked 1 ms. Round 11 heard clicks on high-resonance material (the smoothed cutoff "rings" the filter), so MT10 faded it out from RES 100 to 115. Since the 2026-10-21 recalibration that fade has never acted: it reads the tapered RES. So the 4× voice ran 1 ms at every RES (backlog 37). AB_L2 picked 0.5 ms (a brighter onset); AB_L5 made it rise above F#5, which brought back the top notes' onset definition. A soft attack is still needed: with none, every note starts with a broadband tick (twin, 2026-12-10) |
| Normal (non-accent) release | 1 ms | **2 ms** | round 9 |
| Output drive | none | **tanh soft clip on VOL's top half; +3 dB more since 2026-10-21, ramped in from VOL 65: about +5.3 dB at the default, +7.1 dB at 127** | rounds 8–11: +4.5 dB picked on Hot, +2.5 dB on Line, none on Locks; the author then put it on the VOL knob. B10: +3 dB more brings typical lines up with no hard clipping anywhere in the engine; +6 dB began to clip the hottest accents |
| Note start | free-running oscillator | **free-running** | rounds 10 and 12 (blind, over a kick), then MT13's FREE/SYNC switch on the unit. A restart measured tighter (attack within ~1 ms of the trig, against up to a cycle late) but lost by ear every time. Low notes therefore swell and dip a little from trig to trig, as on Open303 and the real 303 (Din Sync: onsets scatter over one C2 period); the minimum gate (AB_L7) removes only the near-silent trigs |
| Lock and LFO jumps | instant | **cutoff and env amount glide, τ 1 ms** (per sample in the 4× voice, every 8 samples in the lite) | round 13: 1 ms over 3 ms and over none. The mean click above 3 kHz drops 3 dB (and 5.7 dB above 8 kHz); gliding resonance as well measured no better |
| Square shaper | tanh, 36.9 dB drive | **a straight clamp at 0.7× the tanh's slope** (the 4× voice: Open303's tanh) | round 9: 32 and 28 dB drive lost. LITE3 (AB_L3): the clamp replaced LITE2's smeared edge (grain on long square notes, a 1–8 kHz dip); "good changes" |
| Square's falling edge | band-limited table | **the BLEP correction added after the clamp** (the 4× voice: built behind `OT303_R4F`, not in its default build) | AB_L4: the shaper had re-sharpened the BLEP'd edge, so the square aliased on high notes (−38 dB at C6 in the 4× voice); now −50 dB and below |
| Oscillator grit (saw curve + noise) | — | not added | round 8: indifferent |
| Makeup gain by RES | Open303's formulas | **× 1.3** on Open303's (fitted, 2026-10-21) | round 13: a heavier makeup was "way too heavy"; the fitted one is part of the recalibration |
| WAVE gain | — | **+2.66 dB at WAVE 87, +1.8 dB at 127 (MT29), × a blend gain that rises with RES (up to +1.36 dB at WAVE 96, RES 127; the 4× voice: only with `OT303_R4F`)** | round 14: kept over none in all five blind comparisons. The author still heard the blends quieter than the saw at high RES (AB_L3); the RES term fixed it (AB_L4: "a success") |
| Output stage headroom, driven VOL | hard clip before the drive | **4× headroom into the drive (MT33)** | round 15 (scene 2): bright accents at VOL 65–127 were chopped flat before the soft clip; now the drive rounds them. Clean VOL left linear on purpose (§2, "Headroom"); a knee for it was round 16, not built |
| Level at the bottom of RES | up to ~9 dB louder at RES 0 than from RES ~48 up | **a trim below RES 20 (MT34)**: −1.4 dB at RES 0, −0.8 at 4, −0.5 at 8, −0.1 at 16, none from RES 20 (the knob above untouched), eased with RES | round 17 (RES 0 held 2.8 s, then swept; 10–50 % of the boost): 15 % picked at RES 0, then the author chose this form, ending at RES 20, over the proportional one. Clean clipping in that scene 3,508 → 2,402 samples |
| Resonance in CUT's top octave | — | **full strength** (2026-10-21 to 12-11: eased above RES 100 over CUT 101–127, the "resonance guard") | AB_L2: the guard removed |

### The recalibration (2026-10-21)

The author's goal: the clarity and articulation the voice had, with a real 303's body, low-mid weight,
rubber and squelch, and none of the whistle, excess sub-bass or lost low-note definition. Each behaviour
was built, scored against Din Sync's recordings, and chosen by ear before the whole was judged; the full
record is [`OT303_VOICE_CALIBRATION.md`](handoffs/OT303_VOICE_CALIBRATION.md). The author's decisions:

- **The circuit as the base:** the couplings where the TB-303 has them; the 55 Hz loop over 75 and 95 Hz
  (B5): the most body, at a 303's bass loss under high RES.
- **Level follows the filter** as fitted, and **the ring** (resonance decay) as fitted (B5).
- **No ladder saturation**: the real 303's ladder runs a tiny signal, and the recordings moved further away
  with any (B7).
- **The filter floor** at 70 Hz and **the accent sweep wired to the pots** as the circuit is, its threshold
  fitted at 60 % of ACCENT (B8).
- **The knobs.** The author's rule: the fit judges sound and response only, and the knob layout is a
  separate playability choice.
  - Each knob covers the real 303's range with no dead travel; RES and ACC are spaced evenly by what they do.
  - CUT is even in octaves, with one octave beyond the 303 on 101–127 (B9). The top of RES was eased there
    (the guard, removed in the lite voice).
  - DEC stays 50 ms–2 s (short plucks come from the AMP page).
- **Loudness against cutoff** steadier than a 303's: CUT changes the tone, and the bottom of the knob stays
  usable (B8). The tone and its shape in time are unchanged by it (the tone-only score is the same).
- **The drive:** +3 dB into the existing soft drive at VOL 65–127, ramped in (B10).
  - **The VOL 64 / 65 crossing made click-free:** the level and the drive used to change in different
    frames. The engine's output smoothing, ahead of the drive, then held the old level for a few samples
    (a pop going up, a click going down).

Kept on record, not built:
- the full resonance easing in CUT's extension (every RES value eased to 3/4 by CUT 127);
- running VOL 1–64 through the soft drive too. It would remove the last faint switching residual, at the
  cost of rounding clean VOL's loudest peaks.

### Control decisions (the author's)

- **PTCH:** a semitone per value with note names. C0–C6 since 2026-12-11 (C0–C8 before; earlier still, two
  values per semitone).
  - **One detent is one semitone, the dial ending at C6.** Stock's generic knob step gives every knob the
    same full turn whatever its range, so 73 values took about 1.75 detents a semitone. Stock also picks
    the dial picture by the value out of 128, so C6 sat partway round the arc.
  - **The pitch is read rounded** from stock's slewed 8.8 value. That value stalls a few 1/256 short of a
    higher target until ~58 ms after the last detent. Read truncated, a turn up played the semitone below
    for that long.
  - **Octave steps:** FUNC + turn steps by octaves and keeps the note, three detents an octave (one a detent
    was too quick on the unit). Stock FLEX's FUNC + PTCH jumps to −64 / 0 / +64 instead. PERSONALIZE's
    DISABLE FUNC+ENC turns it off, as on stock. Pushing the knob while turning it (MT28) takes the same
    octave steps.
  - **Held trigs (MT31, 16 Oct 2026):** with several trigs held, FUNC or push + turn moves every held trig's
    PTCH lock by the same octave, from its own value; a trig with no lock yet starts from the knob's value.
    Before, the stock editor's call per held trig made each tally a detent, so only the last trig moved, and
    a new lock's first detent moved a semitone (stock starts a new lock at knob + turn without the handler).
- **DEC:** 50 ms–2 s (MT25, 15 Oct 2026: snappier plucks; the default moved from 38 to 72 so it still
  starts at about 400 ms). Before that it was 200 ms–2 s (MT16, Open303's plugin range), and before
  that 30 ms–3 s, which crowded the audible part into the bottom half of the knob. An accented note
  ignores DEC, as on Open303 and the real 303: its decay is fixed (τ 68 ms since 2026-10-21, the 303's;
  Open303's 200 ms before).
- **CUT and ENV turned by hand (MT24):** when you turn a page-1 knob, the editor slews its base
  value toward the new one by 1/16 a frame, with 8 bits of fraction (`kb/memory-map.md`, "Page 1:
  the base words"). The renderer used only the whole part (`fp >> 8`), so a turn reached the voice as a late
  half-semitone step, after the slew's ~58 ms. CUT and ENV now carry the fraction (`ot_params_cont_q8`), so
  a turn sweeps as on a stock track, and a p-lock still jumps at once onto the 1 ms glide.
- **Push-and-turn (MT26):** a coarse step skips the editor's slew (it writes the base value at once).
  When the knob's live byte moves and the value jumps more than one knob value in that frame, the renderer
  slews it the editor's way (1/16 a frame). LFOs and p-locks never write the live byte, so they're
  untouched.
- **VOL:** clean lower half, driven upper half.
- **Ties:** both trigless kinds.
- **Accent (MT27, 15 Oct 2026):** as on a real 303, accent is marked per step and the ACC knob is a global
  control.
  - **Per step:** a step is accented only by an ACC p-lock. It plays at lock × ACC / 127, so the ACC knob
    scales every accent at once (127: the locks at face value; 0: no accents).
  - **Default 100 (MT30, 16 Oct 2026; MT27 had 127):** a lock is set by turning from the knob's value, so at
    127 a lock could not be turned up, and turning right made none (the likely "ACC lock not working" on
    the unit).
  - **Unlocked notes** are never accented, whatever the knob says, so DEC always applies to them. Before
    MT27, any ACC value above 0 accented a note, so a knob above 0 accented every note.
  - **Live and preview:** a live MIDI note with velocity above 100 is accented at the knob's amount; the
    track and chromatic keys are not. A TRIG + YES preview takes its step's lock.
  - The knob's value is read from the Part, because the live byte and the engine's base value show a
    playing step's lock instead.
- **Trig Count (2026-12-10):** a BLKPYRAMD trig repeats like any other track's (§1, "Notes").
- **Name:** BLKPYRAMD, with a "3" glyph.
- **WAVE (MT29, 15 Oct 2026; round 14: kept in all five blind comparisons).**
  - **What the author heard:** the square end, and more the blends, quieter than the saw.
  - **What was measured:** RMS and K-weighted level read flat (within 0.8 dB). ISO 532-1 loudness
    (`tools/ot303/wave_loudness.py`: every WAVE value, 21 CUT / RES / VOL / register settings) puts the
    blends up to 2.2 phon below the saw on average (WAVE 80–90; −3.1 at worst) and the square −1.5.
  - **The fix:** MT29 scales the oscillator words W1..W3 by a WAVE gain (`OT_WGAIN`, Q14, generated by
    `params_check.cpp` from a fitted curve): +2.66 dB at WAVE 87, +1.8 dB at 127, none at the saw.
    - The average over the settings is within 0.02 phon of the saw at every value. Single settings are
      within ±0.8, except bright driven ones (CUT 80, RES 0, VOL 99: −1.85, from −2.5).
    - ColdFire words only: the DSP and its cycles are unchanged. Open303 has no such gain; `params_check`
      holds the reference with the same table applied.
  - **The RES term (round 4, 2026-12-09):** the balance still drifted with RES (blends 0.6–1.4 phon quiet
    at RES 64–110), which the RES term corrects. With it, from RES 32 up the blends are within ±0.1 phon of
    the saw; at RES 0 they sit 0.3–0.7 phon above it (backlog 33).
    - The 4× voice's default build lacks it: its blends sit −0.4..−0.7 phon and the square −0.77 against the
      saw (to −1.4 at RES 64+; 2026-12-11).

### The lite voice (2026-12-08 .. 12-11)

**Why:** the 4× voice did not fit one voice per core beside the heaviest FX setup (backlog item 31). On the
unit, with BLKPYRAMD and eight DJ EQs on its core:
- the standalone image crackled on core 0;
- KYOTI V1.8BC, whose SIDECHAIN_COMPRESSOR costs each core about 45 cycles more, stopped the sequencer on
  both cores.

The author asked for a voice that is always safe there, with the least change to the sound, and judged
every step on the unit.

- **What was traded for cycles:**
  - **The changes:** the 2× ladder with refitted coefficients; the control path every 8 samples; the block
    oscillator; the square's clamp; the notch as two one-poles; no 0.7 Hz input coupling.
  - **Heard against the 4× voice:** slightly less "3D", a touch quieter, slightly grainier on long notes and
    slides (AB_L2, "within acceptable range").
  - **The grain was the square's:** the edge drawn as a straight line across each block. LITE3's clamp fixed
    it (AB_L3).
  - **The saw** measures the same as the 4× voice's in the twin (0–8 kHz within ±0.4 dB). The "3D"
    difference heard on it is not explained by the model; a recording from the unit was postponed.
  - **Din Sync's yardstick** does not tell the voices apart (1.89 against 1.91 dB in tone).
- **What was gained, to be carried into the heavy voice too:**
  - the faster soft attack that rises with pitch (AB_L2, AB_L5);
  - no resonance guard (AB_L2);
  - the square's band-limited falling edge;
  - the blends as loud as the saw as RES rises (AB_L4);
  - the top-note tamer and its +4 dB (AB_L4, round 5);
  - the one-cycle minimum gate (AB_L7);
  - Trig Count;
  - the PTCH knob (AB_L8, BC_LITE9).
- **The range ends at C6** (AB_L7). The top octaves cost the most, and their loudness depended most on the
  CUT / RES settings: across those settings it spreads 10 dB at C3, 21 dB at C6 and 43 dB at C8. Every note
  up to C6 plays as before.
- **Not changed:** the free-running oscillator (§3 table, "Note start").
- **On the unit (the author's MKI):**
  - **BC_LITE2–BC_LITE4:** the square voice on core 0 beside eight DJ EQs, with no crackle and no crash
    (BC_LITE1's square had crackled and crashed there).
  - **BC_LITE4:** over a long session with many C8 notes, one or two quiet cracks. The C6 range removed
    those notes' heaviest frames.
  - **BC_LITE8:** cyclic cracks were heard once. The emulator found no load difference from BC_LITE4.
  - **BC_LITE9:** they did not reproduce, and all checks passed (2026-12-11).

## 4. Resources

DSP program memory ("words") is the scarce resource, as for effects: both payloads' P memory
is full in stock, so the voice takes **SPRING REVERB's** module space.

| | used | of |
|---|---|---|
| DSP P (each payload) | 924 words (A) / 921 (B), in SPRING REV's module (DARK REV's 35-word helper moved beside it). The 4× voice: 936 / 932 as last shipped, 919 / 916 as it builds now | 1,028 |
| DSP X | 216 working words at `X:$7b24–$7bfb` (stock's unreferenced top, outside the DMA partitions), copied from SPRING's X records at the first frame | — |
| DSP Y | 2,119 words `$7a5–$feb`: the tanh table, the ladder table and the voice's state, streamed from the ColdFire | — |
| ColdFire | a 51,416-byte DRAM runtime (in a 96 KiB, 16-page arena reserve, its loader appended after the OS), 49 detours, 7 pokes, the FLEX renderer slot | — |

**ColdFire time** (ot_emu, the frame interrupt's instruction count):
- **No BLKPYRAMD track:** the image adds about 650 instructions at the 99th percentile (OT DEMO; stock
  23,601). The renderer's front sends other tracks straight to stock's FLEX renderer.
- **BLKPYRAMD on T2 and T6:** the median frame was about 29,100 against stock's 24,100 (2026-12-08, with
  the 4× voice's ColdFire side; not re-measured since).

**DSP cycles per sample** (emulator cycle table, host and engine together; on the chip ×1.16, from the METER
on DIAG8):

| | average | worst frame (a note starting) | ≈ on the chip (worst) |
|---|---|---|---|
| WAVE 0 (saw only) | 281 | 335 | ~389 |
| WAVE > 0 (the square path) | 297 | 352 | ~408 |

- **Source:** `tools/ot303/host_check.py`, the final of 2026-12-11.
- **The 4× voice:** 435 / 473 (saw) and 572 / 617 (square), after bit-exact trims on 2026-12-08. The
  2026-11-03 final read 455 / 598.
- **The lite voice's worst frames** are square notes around G5–G#5 (an edge or a wrap in every block).

**Headroom on the unit.** Each core has about 3,120 usable cycles per sample.
- **Measured with an early 426-cycle build** (DIAG13, 2026-10-11). The heaviest legal setup (DJ EQ in FX1
  and FX2 on all eight tracks, every track playing a sample) left ~528 spare on core 1 (T1–T4) and ~216 on
  core 0 (T5–T8).
- **The 4× voice** costs more than that build, so its square crackled on core 0 under that setup (backlog
  item 31).
- **The lite voice** is about 150 (saw) to 275 (square) cycles per sample lighter than the 4× voice, and
  plays there (§3, "The lite voice").

## 5. Attribution

- **Open303** — © 2009 Robin Schmidt, MIT
  ([github.com/RobinSchmidt/Open303](https://github.com/RobinSchmidt/Open303), pinned `313bf0d9`).
  - **Taken from it:** the voice's algorithms: the oscillator blend and the square's shaping, the TeeBee
    ladder and its fitted coefficient formulas, the envelopes, accent, slide, the voicing filters'
    structure, and the knob-to-parameter formulas.
  - **Changed since:** from 2026-10-21 many of the values those algorithms run with are the circuit's or
    fitted (the table at the top). The lite voice's ladder coefficients are fitted to the response of the
    4× ladder, which uses Open303's formulas.
  - Its licence: [`tools/ot303/LICENSE.Open303.txt`](../tools/ot303/LICENSE.Open303.txt).
- **The TB-303's circuit** — Roland's TB-303 service notes and the x0xb0x schematics: the couplings around
  the filter, the accent sweep circuit and its time constants, the VCA and accent decays, the slide RC
  (103.3 kΩ × 0.22 µF). Values read from them; no schematic is reproduced.
- **Robin Whittle**, the Devil Fish notes and "TB-303 unique" pages: the accent sweep circuit, the gate
  (3.5 of the step's 6 clocks), the slide.
- **Din Sync**, *TB-303 reference recordings for x0xb0x*
  ([dinsync.info](http://www.dinsync.info/2010/02/tb-303-reference-recordings-for-x0xb0x.html)): the
  calibration target, 400 notes of a real TB-303 at known knob positions. Measurement only: the
  recordings are not part of this repository.
- **jc303** — midilab, GPLv3, Open303 in JUCE
  ([github.com/midilab/jc303](https://github.com/midilab/jc303)). **Reference only, no
  code.** It suggested the candidates we A/B-tested:
  - a soft attack on the filter envelope (its SOFT ATTACK exposes Open303's `rc1`);
  - a movable feedback high-pass;
  - a rounder square shaper;
  - an output overdrive.
- **ABL3** — AudioRealism (closed source; its manuals only). The idea of drive reached by
  turning VOL past three quarters, and of gate trim (the release), behind the drive and
  release candidates.
- **ANALOG BD for octabam** — repeat98 (Jannik Aßfalg), MIT. The machine registration
  pattern and the DSP route, ported:
  - a sixth machine row stored as FLEX plus a signature in NEIGHBOR's unused bytes;
  - the per-track source seam.
- **octabam** — sambanks, MIT. The DRAM-runtime pattern (arena reserve and boot loader) and the
  emulators every image was verified on. **SYNTH** (Tim Hastie) was studied for the
  FLEX-renderer approach.
- **Research consulted, no code:**
  - Vadim Zavalishin, *The Art of VA Filter Design* (the ladder's structure);
  - Andy Sloane's measurements of a component-exact x0xb0x
    ([github.com/a1k0n/303](https://github.com/a1k0n/303), facts only);
  - Marko Brajković's OCTA303 (MIT, [braikomarko-hub/acidtrack-modules](https://github.com/braikomarko-hub/acidtrack-modules)),
    another 303 for the Octatrack, also calibrated on Din Sync's recordings: studied as a reference during
    the recalibration. No code, tables or values were taken from it.
- **Test tooling only, not in the image:** the dsp56300 emulator core (GPLv3, via octabam),
  for the DSP benches.
- **Zac Kyoti** — the concept, the sonic direction and the tuning. They set the goals, judged every
  candidate by ear (seventeen listening rounds, ten more for the recalibration, and the lite voice's A/B
  images on the unit), and chose and refined the values. Specifically:
  - **The concept and requirements:** a 303 as a track machine, one per DSP core, no
    degradation of stock, no FX restrictions, the filter design as the priority.
  - **Filter voicing:**
    - kept Open303's linear ladder over saturating, diode-ladder and circuit-accent models;
    - chose the 16 kHz top-end rounding;
    - accepted the lean engine by ABX.
  - **Warmth and body under resonance:**
    - identified the bass loss as RES rises;
    - chose the 350 Hz feedback high-pass over makeup gain and a gentler RES curve, judging how much low
      end survives without the low-RES sound getting heavier;
    - in the recalibration, chose the circuit's 55 Hz loop for body, accepting a 303's bass loss under
      high RES.
  - **Declicking and edges:**
    - asked for Open303's declick measures to be examined;
    - specified the edge timings (soft attack 1 ms, normal release 2 ms);
    - heard the soft attack's clicks at high resonance;
    - picked the 1 ms glide on lock and LFO jumps;
    - in the lite voice, chose the 0.5 ms attack and its rise on the top notes.
  - **"Liquid", "creamy", "weight":**
    - asked for the JC-303 / ABL3 research and the fatness candidates;
    - weighed drive against detail and liquidity across the Line, Hot and Locks scenes;
    - settled the soft clip at +2.5 dB by default and up to +4.5 dB (+3 dB more, ramped, in the
      recalibration);
    - moved it onto VOL's upper half so most of the knob's travel is usable;
    - kept the square's shaper and left out grit.
  - **Saturation:** kept saturation out of the filter (again in the recalibration) and put a single
    output soft clip after the voice, its range chosen by ear.
  - **Timing:** chose the free-running oscillator by ear over a measurably tighter restart, after
    blind rounds and an on-unit FREE/SYNC comparison.
  - **Playability:**
    - the grid mapping: notes, ACC accents, slide trigs, ties on both trigless kinds, with
      trigless trigs keeping their stock reset;
    - PTCH a semitone per detent with note names, C0–C6, the dial ending at C6;
    - DEC 50 ms–2 s, the VOL map, the WAVE loudness check;
    - the name and glyph.
  - **The recalibration (2026-10-21):**
    - set its goals: body, low-mid weight, rubber and squelch with the voice's clarity, none of the whistle
      or excess sub;
    - asked for the circuit and the real 303's recordings to be the reference, and required every
      behaviour built before judging the whole;
    - chose each by ear over ten rounds (B1–B10): the 55 Hz loop, the fitted level and ring, no ladder
      saturation, the filter floor, the accent sweep on the pots;
    - set the knob philosophy: the real 303's ranges, even spacing, no dead travel, one octave of CUT beyond;
    - chose loudness steadier than a 303's across CUT, the extra drive and the click-free VOL crossing.
  - **The lite voice (2026-12):**
    - asked for one voice per core beside the heaviest FX setup, with the least change to the sound;
    - judged each trade by ear on the unit against the 4× voice;
    - chose the square's clamp, the faster pitch-following attack, no resonance guard, the blends' balance,
      and the top-note tamer and its +4 dB;
    - chose the C6 range and the minimum gate (keeping the free-running oscillator), asked for Trig Count,
      and set the PTCH knob's feel.
  - **Hardware testing** on an MKI:
    - 17 test images, 14 diagnostic probes, recordings and METER readings, then the recalibration's eight
      test images. These found the REP and DMA-contention failures, the sequencer races and the VOL 64 / 65
      click.
    - The lite voice's A/B and load images found the square's crackle on core 0, its grain, and the PTCH
      knob's lost detents and stalled pitch.

  The candidates, the DSP assembly, the integer twins, the ColdFire runtime, the benches, the calibration
  tools and the listening packs were written with AI assistance (Claude), under the author's direction.

## 6. Octabam module — status

`octabam-modules/blackpyramids-303/` (see its README). octabam carries it as a submodule of this
repository; its own addition, `Module.dsp_source` (a generic field naming a module's DSP integrate step), was
merged with the first form (sambanks/octabam#779, 16 Oct 2026).

- **ColdFire:** one DRAM unit, `bp_runtime.s`, generated by `tools/ot303/octabam_module.py` from
  `tools/ot303/cf/` (with the build's voice switches).
  - Linked alone at 0x40a955e0 it is the standalone image's runtime byte for byte (its `reference`), for
    `-mcpu=5407` and octabam's `54455`.
  - Making that hold took three things:
    - references that crossed files are written absolute long, or gas relaxes them inside one unit;
    - the C's cross-file tail calls are written as `Bcc.L` words, because gas's 54455 table refuses the
      mnemonic although the chip runs it;
    - ld's tail merge of `""` is kept as a `.set`.
- **The manifest:** the standalone builder's 49 detours and 7 pokes, plus the FLEX renderer `SymbolRef`.
- **DSP:** `bp_image.py` writes `bp_dsp_data.py`'s words: the standalone builder's `dsp_patch.py`, with the
  same asserts.
- **Conflicts:** ANALOG BD, SPRING REV, SYNTH MACHINE, TAPE ECHO, SCALE QUANTIZER and
  SIDECHAIN_COMPRESSOR. The build also refuses any other DSP module.
- **In an octabam image** the runtime is linked at this image's own address, and both payloads'
  voice words are this image's.
  - Differences from this image: octabam's platform plumbing (its loader, arena reserve and
    chooser relocation, and its own DSP payload edits).
  - A Part naming SPRING REV keeps SPRING's page (as with ANALOG BD) rather than the NONE page
    shown here.
- **The lite voice's form:** its octabam test image OCTABAM46 (runtime `1e0ca248…`) passed on the author's
  MKI on 2026-12-12. Regenerated 2026-12-13 (runtime `bf02854b…`): the ColdFire keeps each group of words per knob
  (the same records, bit for bit), not flashed in this form yet. octabam's main still pins the 4× voice (e525f92)
  until the lite pin merges.

- **Why FLEX plus a signature, not a sixth machine type:**
  - **The risk:** the OS knows five machine types. A sixth would have to be taught to the Part validator,
    the project file (a stock OS would reset the track), the page and parameter tables, the DSP's
    per-track sources, the trig-key modes, MIDI and live recording, each one a crash or corruption risk if
    missed.
  - **The pattern:** stored as FLEX with a signature (repeat98's ANALOG BD pattern, proven on hardware),
    the track is valid everywhere and opens on a stock OS.
  - **The cost:** FLEX behaviour leaks wherever it isn't intercepted: AMP resets, the chromatic range,
    SLOTS/SLICES, live-record pitch units. Each needs a hook.

## 7. The 4× voice (heavy) — what differs, and its record

The final voice from 2026-10-14 to 2026-12-11 (KYOTI V1.8BC and the standalone image until then; the
Modwerk form still runs it). Rebuild the shipped finals from the tags `ref/blackpyramids-303-2026-12-05` and
`ref/kyoti-v1.8bc-2026-12-05`. Everything in §1–§6 applies to it except what is listed here.

**The studio heavy voice** (FINAL 2026-12-29, `OT303_HEAVY=1`, the image BLACKPYRAMIDS_303_HEAVY; standalone only,
never octabam, Modwerk or KYOTI) is this 4× engine with `OT303_BEST` (the C6 range and its folds, the minimum gate,
the soft attack by note at the per-sample rate), `OT303_ATK05`, `OT303_NO_RESGUARD` and `OT303_R4F` (the square's
falling edge after the shaper, the blends' level, the top-note tamer): the lite voice's sound and range changes,
none of its savings. `OT303_BEST=0` still builds the earlier 4× voice. About 435 (saw) / 572 (square) cycles a
sample. On the author's MKI, one voice per core: core 1 (T1–T4) plays clean with eight effects of any kind at any
WAVE; core 0 (T5–T8) takes seven at any WAVE, and eight only with WAVE at pure saw (0) and not eight DJ EQs (past
that, loud static until the transport restarts).

Never in the heavy voice, whatever a later change proposes:
- **The lite voice's savings**, each a cost to the sound: the 2× ladder with refitted coefficients; the control
  path at 1/8 rate; the block oscillator (and its zcls top-note fix); the square as a hard clip instead of the tanh;
  the notch as two one-poles and no 0.7 Hz pre-high-pass; the lite number-format scalings.
- **Tried for lite and rejected as audible:** removing the 7.5 Hz notch or the 14 Hz allpass, a 31-tap second
  half-band, glide per block, the square tanh without interpolation, envelopes / cutoff every 2nd sample.
- **For any voice:** an oscillator restart at the trig (the author chose the free-running oscillator by ear, as
  Open303 and the real 303 run; the minimum gate is the answer to low-note swings), and a margin on top of the
  minimum gate's one cycle (measured worse).

**Engine** ([`ot303_engine.asm`](../tools/ot303/ot303_engine.asm), twin [`twin.h`](../tools/ot303/twin.h)):
- **Rates:** oscillator and ladder at 4× (176.4 kHz). The control path (envelopes, glides, cutoff,
  coefficients) runs every sample.
- **Ladder coefficients:** Open303's b0 / k formulas, held in a 215-entry table over log2(cutoff)
  (26 entries an octave from 70 Hz, value and slope, linearly interpolated). The cutoff never leaves the log
  domain: no exp2, no division.
- **Decimation:** a 15-tap half-band 4× → 2×, then the 43-tap half-band 2× → 1×, then the 16 kHz top rounding.
- **Square:** Open303's tanh shaping (36.9 dB drive) from a table, with both edges BLEP'd and computed every
  sample. It is only computed when WAVE is not pure saw (the host selects the loop).
- **Filters around the ladder:** the input coupling at 0.7 Hz (the circuit's) is kept. The 7.5 Hz notch is
  Open303's RBJ band-reject (4.7 octaves wide: −3.8 dB at 32.7 Hz, −1.7 dB at 55 Hz, −0.5 dB at 110 Hz).
- **Soft attack:** 1 ms at every RES. MT10's RES fade has not acted since 2026-10-21 (backlog 37).
- **Resonance guard:** above RES 100, the resonance is eased over CUT 101–127 (at CUT 127, RES 127 acts as
  RES 115).
- **Range:** C0–C8.
  - **As shipped:** stock's generic knob step gave about 1.3 detents a semitone, and the pitch was read
    truncated.
  - **Built today:** the PTCH knob fixes are not lite-only, so a heavy build gets a semitone a detent, the
    dial ending at C8, and the rounded read.
  - **Studio voice:** to be capped at C6 too (roadmap).

**Not in its default build (`OT303_R4F=1`, WIP, never on the unit):**
- the square's falling edge band-limited after the shaper. Square aliasing at RES 0, CUT 127, C5..C8 goes
  from −46..−11 dB to −51..−23 dB; bit-exact bench; −1 word;
- the blend gain by RES;
- the top-note tamer.

**Known on it, measured with the twin:**
- **Square aliasing:** −38 dB at C6, −28 dB at C7 (inharmonic / total, RES 0 CUT 127). The saw is clean.
- **Internal clipping:** in the ladder at RES 118 and above on C7–C8 (gone at RES 110 and below).
- **Held A5–C6 lines at RES 127, CUT ~80:** two to three times the lite voice's small internal overshoot.
- **Blends quieter than the saw** at high RES: −0.4..−0.7 phon, the square −0.77 (to −1.4 at RES 64+).
- **Clean VOL clipping:**
  - **2026-12-09:** 0.024 % of samples over the 480-setting VOL 64 sweep, in 47 settings, all accented at
    RES 0; 0.50 % at worst.
  - **At the 2026-10-21 promotion:** its 4,320-setting sweep counted 87 of 1,440 accented notes touching the
    ceiling at VOL 64.
  - **Before the recalibration (MT33):** 2–4 % of samples at RES ~0 with accents, ≤ 0.2 % at RES ≥ 64.
- **Driven VOL never clips hard** anywhere in the engine (B10; the same sweep at VOL 99).

**Resources:**
- **DSP P words:** 936 / 932 as last shipped (2026-11-03: the host's single-use steps written in place,
  one-word branches, −90 words; NOTES "bp-reclaim"). Since then the bit-exact trims (0f7fe24, 2026-12-08)
  and round 4's host words bring it to 919 / 916 as it builds now.
- **Cycles per sample** (average / worst frame):

  | build | saw | square |
  |---|---|---|
  | since the 2026-12-08 trims | 435 / 473 | 572 / 617 |
  | the 2026-11-03 final | 455 / 496 | 598 / 646 |

  - The 2026-10-21 voice changed only ColdFire and data words; its bench reads 455.1 / 598.0.
  - The 14 Oct build `3624a1e7…` measures 473 / 515 and 620 / 670.
  - The bench's accounting was corrected on 15 Oct: it had priced the instruction a DO runs with by decoding
    the DO's loop address as an opcode. The earlier figures, 471 / 511 and 616 / 666, came from it.
- **The trims of 2026-12-08** (bit-exact): saw −15, square −18, −11 words.
  - Bench model per sample (saw 450.6 / square 590.7): 4× ladder 126, square path 147 (square only), post
    filters 39, half-band 2 34, cutoff and coefficients 33, envelopes 26, half-band 1 26, saw + BLEP 26, amp
    envelope 24, drive 22, glide 20, host ~42.
- **The 15 Oct 2026 optimization pass** (bit-exact against the twin in `engine_check.py` and
  `host_check.py`; about 3.7 % off the voice):
  - the second half-band's 22 taps unrolled, so there is no DO setup a sample;
  - the tanh tables' index and fraction as one-word shifts, with no 2-word masks;
  - the glide's ES8 / L0_16 and the 4× loop's YY4 reached through the walkers, not absolute addresses;
  - GD8 kept in a register instead of read twice;
  - the host's raw-path test folded per payload at build time;
  - the record unpack one instruction a word shorter.
- **ColdFire:** about 1,200 instructions a frame per voice in ot_emu, of ~29,000 for the whole frame (15 Oct
  2026). The 2026-10-21 voice added a little per-frame work (the accent sweep capacitor, the knob tapers,
  the VOL hand-over; 32-bit arithmetic, no 64-bit divides), not re-measured. The runtime was 39.7 KB then.
- **Headroom.** A scaled estimate (not measured) under the heaviest legal setup (§4: DJ EQ in FX1 and FX2
  on all eight tracks):

  | | core 1 spare | core 0 spare |
  |---|---|---|
  | saw | ~360–410 | ~50–95 |
  | square | ~180–240 | about −75 to −130 |

- **On the unit** (2026-11 / 12-08), with BLKPYRAMD and DJ EQs on its core:
  - the standalone image ran clean on core 1 with eight, and crackled a little on core 0 (none with seven);
  - KYOTI V1.8BC (SIDECHAIN_COMPRESSOR's ~+45 cycles a core) stopped the sequencer with the eighth on either
    core.

**Its octabam and Modwerk forms:**
- **octabam:** merged as sambanks/octabam#779 (the 16 Oct form). It was flashed in that form on 19 Oct
  (every check passed). It was regenerated for the recalibrated voice of 21 Oct (runtime 39,736 B,
  `2c430200…`), confirmed on the unit in its standalone and octabam forms (21 Oct: all good). octabam main
  pins e525f92 (2026-11-28).
- **Modwerk:** its port (`tools/ot303/base_engine.py`, the `bp_base_*` files) is generated from this voice.
