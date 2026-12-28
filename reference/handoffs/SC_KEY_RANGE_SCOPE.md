# SIDECHAIN_COMPRESSOR: KEY RANGE (scope, 2026-12-27)

Status: scoped, not started. Agreed with the author as the next SIDECHAIN_COMPRESSOR round, after the
sc_norm drop (`sc-norm-drop`, NOTES 2026-12-27) is on hardware.

## The idea

KEY's descriptor range goes back to stock's 128. 0 = OFF and 1..8 = T1..T8 stay as they are; every
value above 8 reads as OFF wherever KEY is read. Nothing rewrites stored bytes any more.

Why: every SC load-time and per-frame fix so far (sc_norm, the KEY-8 rule, sc_key127, Modwerk's
precheck, #3216) treats the stored KEY byte, because the DSP takes any KEY as a track number and
the range of 9 makes stock's Part validator clamp a stock COMPRESSOR's 127 to 8 = T8. With range 128
nothing clamps, and a KEY above 8 is harmless however it arrives: stock-saved projects, the Part
apply window below, an unknown path, another module writing an FX page.

Known window this closes: stock's whole-Part apply 0x40009094 writes each track's lane page 2
(0x40009272) about 170 instructions before its live FX id (0x4000938e). A track going COMPRESSOR ->
another effect shows that effect's bytes under COMPRESSOR's id meanwhile (tools/diag_sc_norm_drop.py).

## The pieces

Shared source (standalone, KYOTI, octabam, Modwerk):

| piece | change |
|---|---|
| DSP `scdet` (tools/patch_sc_dsp3.asm) | KEY > 8 -> 0 right after `move b1,a`, before the KEY declick (~3-4 words) |
| `key_fmt` | > 8 prints OFF (today: "T127") |
| `key_step` | starts from 0 when > 8; keeps the result on 0..8 (stock would clamp to 0..127) |
| `sw9_widget` (tools/ui_switch.s) | > 8 draws the OFF position (today: nothing) |
| KEY's range | 9 -> 128: builder SLOTS, octabam `Param(count=128)`, Modwerk manifest and descriptor recipe |
| `sc_key127` | removed: it hooks the validator's clamp, and range 128 has none |

Other readers of KEY:

- MUTE_MODES `p1_key` (KYOTI, octabam and Modwerk copies): range check. Today `bset Dn,Dn` takes the
  bit number modulo 32, so a junk KEY of 33..40, 65..72, 97..104 ... names T1..T8 for that frame.
  Fits now: the KYOTI CAVE has 224 B free since the sc_norm drop. Own MUTE_MODES promotion.
- Modwerk base `sc_mute_keep` (stock_hook_controllers.py, the base's): the same `bset`, same check.
- `sc_mutekey` (MUTED SC KEY): already range-checks (cmp #7 / bhi). No change.

## Costs and open points

- V1.9BC core A has 0 spare DSP words (BP lite voice; one went to MUTED SC KEY). The guard needs room
  first: the pinned SC short-branch reclaim (612 -> 566 words, measured 2026-11-03,
  memory ot-sc-word-reclaim-pin) or words from BP. Coordinate with the BP session. Standalone, V1.9,
  V1.9C and octabam (142 words spare in run 1) have room.
- octabam's schema wants one label per value (tools/remix/schema.py: `len(labels) == count`), so KEY's
  labels (OFF, T1..T8) go; key_fmt still prints them. Check what gen_pages / the Modwerk app showed
  from them.
- A stock COMPRESSOR keeps stock's KGN 0 (-64) / KBAS 0 (OFF) / KWID 0 (0.5) under KEY OFF; a musician
  who then picks a key starts from a quiet key. A reset in key_step when KEY leaves a value above 8
  needs the page slot from key_step's context: not sized.
- Saved projects: 0..8 unchanged. A KEY already turned into 8 by an older build (pre-2026-12-10 KYOTI,
  Modwerk 0.1-0.2.2) still reads T8, as today.

## Modwerk 0.2.4: two routes for Jannik (#3216)

| | Jannik's route (`sc_key127`) | KEY RANGE |
|---|---|---|
| base | validator hook, install pass, drop the precheck | resident DSP text re-reviewed (resident_dsp.py REVIEWED), `sc_mute_keep` range check, drop the precheck |
| module | sc_key127, drop the KEY-8 rule and sc_norm | guard, key_fmt / key_step / sw9_widget, range 128, drop sc_norm |
| a KEY above 8 (window, unknown paths) | still reaches the DSP | reads OFF |

Either way the module source comes from this repository; base pieces are Jannik's or our PRs into
base/octatrack-next on his word.

## Order of work

1. DSP room on V1.9BC (short-branch reclaim, bit-exact against the FINAL), its own worktree.
2. The shared pieces, WIP; tools/diag_sc_norm_drop.py's lane watch: no window should count any more.
3. MUTE_MODES range check, all three forms.
4. Emulator: emu_sc_dsp3 (a KEY of 9..255 = OFF), emu_sc_key127 retired or turned into "range 128,
   no clamp", diag_sc_norm_drop on every KYOTI image, the octabam remix.
5. Hardware: stock project loads OFF, hand-set T8 kept, Part changes COMPRESSOR <-> other effect,
   Mute Modes with a key track, KEY switch drawing.
6. Modwerk after Jannik picks a route.
