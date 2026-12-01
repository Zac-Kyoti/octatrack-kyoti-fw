# DIRECT JUMP: the pop on a jump to another Part (parked research, 2026-11-30)

Parked from the CLYPS 2 session (Thread: trkseq) for its own DIRECT JUMP session. Nothing was built for it.
Any fix is a DIRECT JUMP change: Kyoti main, octabam `direct-jump`, Modwerk follow-ups.

## The bug

DIRECT JUMP on, a jump between patterns on different Parts, the outgoing track's note still ringing: an
occasional audible pop on the switch. OT DEMO: A05 (T1 kick, Part 2) -> A01 (T1 synth after a slot-11 load,
Part 1), and (the author, 2026-11-30, KYOTI V1.8, ORIGINAL project) A05 -> A11. DIRECT JUMP off: no pop.

## Established

- **Not Clyps.** The author: KYOTI V1.8 (no Clyps), the original project, A05 <-> A11 pops the same way. Emulator:
  from the same state, V1.8 and V1.8BC C2-AA give sample-identical audio through every switch (V1.8BC one
  sample later: a fixed offset in its audio chain). A real Clyps FULL load of slot 11 on T1 leaves bank A byte
  for byte equal to a plain copy of A11's T1 record + Part slice (`render_popd.sh`, dumps PDF / PDP).
- **Which jumps pop depends on the sounds**, not on how they got there: the original A05 -> A01 is masked (the
  drum break's first hit), A05 -> A11 / A05 -> slot-11 A01 are not (synth, no attack).

## The hardware recording

`~/Documents/octatrack-kyoti-fw-dj-clyps/out/otemu/hw_pop_v18_savedcopy_A05toA01.wav` (V1.8, the saved copy,
T1 + T8, 48 kHz 24-bit; kicks = A05, synth = A01). Five A05 -> A01 switches, at 7.86, 9.36, 16.36, 18.36,
20.36 s. Plot: `DJ_POP_zooms.png` (beside this file; +-10 ms around each, red line = the biggest step).

At every A05 -> A01 switch, two sample-level discontinuities on T1, ~1-1.5 ms apart:
1. **~1-1.5 ms before the incoming note**, the ringing A05 kick changes level in ONE sample: x1.5 / x1.7 up
   (7.86, 9.36 s), or up then flat ~1 ms (16.36, 18.36, 20.36 s).
2. **At the incoming note**, the kick's remainder is cut instantly (~0.25 FS), no fade.

## Hypotheses (unproven)

- **The level step = the kick's COMPRESSOR going away** (the author, 2026-11-30: there is a compressor on the
  kick track / Part). At the commit the incoming Part's T1 FX replace the compressor; its gain reduction ends in
  one sample: a x1.5-1.7 jump is ~3.5-4.5 dB of reduction released at once. Fits "up then flat" too (the new
  FX's state). First check: the compressor's GR on that kick vs the step size; a jump between Parts with the
  same T1 FX should not step.
- **Alternatively / also**: the incoming Part's other T1 settings (amp, level, filter) applied to the ringing
  voice at the commit, ahead of the audio (the sequencer runs ~1-1.5 ms ahead of the audio here).
- **The cut**: the first trig after a Part change re-reads the voice from the Part (0x4000bf3a compares the
  trig's bank / Part with the voice's 0x8000182a+t / 0x80001832+t; differing -> 0x4000c0b4), which restarts it
  without the short fade an ordinary same-Part retrigger gets. Emulator: 0.45 FS in one sample at the first
  T1 trig after a landing onto the other Part, vs <= 0.05 on ordinary retriggers (`render_pop2.sh`, TOD*).
- **Why DJ off is clean**: the switch lands at the outgoing pattern's end, the kick already decayed.

## Emulator caveat

The emulator does NOT show step 1: the ringing note ignores the new Part until the next trig (O vs S identical
until T1's first trig). Either its FX / dynamics model differs from the unit there (a compressor's gain state
would explain it), or the reading above is incomplete.

## Fix options (to choose in the DJ session)

1. **Fade at the landing**: fade any ringing T1-T8 note whose Part changes over ~1-2 ms before the new
   settings apply. Kills both clicks; a ringing tail no longer carries across a DJ jump.
2. **Hold the new Part's settings for a ringing track until its next trig, fade at that trig.** Closer to a
   normal switch; more work, touches the engine's voice handling (where C2-AA's bug lived).
3. **Fade only at the first trig after the jump.** Smallest; fixes the cut, not the level step.

Suggested first step: a diagnostic image (the new Part's T1 settings / FX applied only at T1's next trig, no
fades) on the saved copy: the level step gone -> (1) or (2).

## Tools (emulator, `~/Documents/octatrack-kyoti-fw-dj-clyps/out/otemu`)

- `render_pop.sh` (V1.8 vs V1.8BC, same poked state), `render_pop2.sh` (V1.8: original O / slot-11 S state, DJ
  on at six landings, no-switch baselines, DJ off), `render_popd.sh` (a real FULL load vs the pokes, bank dumps).
- Note: the RIG plays A05 from the start; A05's pattern end comes after frame 16000 (the DJ-off runs need longer).

## Dead code left in DIRECT JUMP (noted 2026-12-01, not changed: DJ is parked)

Clyps 2's code audit (C2-AE, `a32bd80`) removed Clyps' self-switch (ORIG PTN+PART as a jump to the playing pattern,
inert since CL23), including the vector it handed DIRECT JUMP (`cl_djvec`). Clyps no longer writes `dj_selfvec`, so
in the Clyps images (`build_kyoti.py --clyps` / `--clyps-bp` / `--clyps-standalone`, which still set `dj_selfhook` and
assemble DJ with `DJ_SELFHOOK=1`) DJ's three `.ifdef DJ_SELFHOOK` blocks (`patch_directjump_v7.s`: the arm at the
cue, `dj_selfblob` at the landing, the `[2]` restore before the hand-off) only ever see `dj_selfvec == 0` and skip.
Harmless; a cleanup = drop `dj_selfhook` in build_kyoti.py (and `DJ_SELFVEC` in build_clyps.py), which changes the
DJ unit inside those images, so it waits for the next DJ change and its own hardware check.
