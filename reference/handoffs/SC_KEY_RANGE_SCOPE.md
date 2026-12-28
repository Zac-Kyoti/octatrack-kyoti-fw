# SIDECHAIN_COMPRESSOR: KEY RANGE (scope 2026-12-27, built 2026-12-28)

Status: BUILT 2026-12-28 in worktree `sc-norm-drop`, on top of the sc_norm drop, WIP (not flashed,
not promoted). The author: no reason to wait, one hardware round for both (2026-12-28). What was
built and measured: NOTES 2026-12-28. Modwerk is not done: Jannik picks the route (#3216).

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
| `key_step` | starts from 0 when > 8; keeps the result on 0..8 (stock would clamp to 0..127); on that first turn a stock row's KGN 0 / KWID 0 -> 64 / 127 in the working Part, the SRAM bank copy and the lane (found from the encoder handler's a1, gated on its return address) |
| `sw9_widget` (tools/ui_switch.s) | > 8 draws the OFF position (was: the empty cell); only SC's KEY uses it (VARISPEED calls sw9_draw) |
| KEY's range | 9 -> 128: builder SLOTS, octabam `Param(count=128)`, Modwerk manifest and descriptor recipe |
| `sc_key127` | removed: it hooks the validator's clamp, and range 128 has none |

Other readers of KEY:

- MUTE_MODES `p1_key` (KYOTI and octabam; Modwerk's copy waits for the route): range check, done
  as one shared subroutine (+10 B; the unit had 14 B left in its fixed slot). Today `bset Dn,Dn` takes the
  bit number modulo 32, so a junk KEY of 33..40, 65..72, 97..104 ... names T1..T8 for that frame.
  Assembled only with SC_KEY (images that carry SC): the standalone MUTE_MODES image is unchanged.
- Modwerk base `sc_mute_keep` (stock_hook_controllers.py, the base's): the same `bset`, same check.
- `sc_mutekey` (MUTED SC KEY): already range-checks (cmp #7 / bhi). No change.

## Costs and open points

- DSP room: not needed after all. The short-branch reclaim was already in (sc_assemble assembles
  with dsp_xasm's one-word branches). The guard went after the KEY declick, where one check covers
  the new KEY and a kept key in use, and the declick's own range check went: net -2 words
  (697 -> 695 per core), so V1.9BC's core A gains 2.
- octabam's schema wants one label per value (tools/remix/schema.py: `len(labels) == count`), so KEY's
  labels (OFF, T1..T8) go; key_fmt still prints them. Check what gen_pages / the Modwerk app showed
  from them.
- A stock COMPRESSOR keeps stock's KGN 0 (-64) / KBAS 0 (OFF) / KWID 0 (0.5) under KEY OFF; a key
  picked on that row would be nearly silent. Solved in key_step (table above).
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

## Tests

- tools/emu_sc_keyrange.py (replaces emu_sc_key127.py): descriptor, validator vs stock, key_fmt,
  sw9_widget, key_step (both handlers' return addresses, three copies).
- tools/emu_sc_dsp3.py: KEY 9..255 = OFF (128..255 with the -pxword host); the declick cases.
- tools/emu_mm_chains.py case D: KEY 0 / above 8 key no track.
- tools/diag_sc_norm_drop.py: the load paths keep a stock row as saved, power-up applies the SRAM
  copy, step 7 turns KEY through the real handlers; --control = KEY count 9.

## Left

- Hardware (one round with the sc_norm drop).
- Modwerk after Jannik picks a route.
