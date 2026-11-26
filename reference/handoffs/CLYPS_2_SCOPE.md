# Clyps 2 — new gestures (scope rev 2, 2026-11-25)

**Status:** scope only, nothing built. Worktree `../octatrack-kyoti-fw-clyps2`, branch `clyps2`, from
origin/main `211055b` (CLYPS CL47c FINAL). The promoted CLYPS on `main` is not touched: this branch edits
`tools/clyps/*` in place and is published only if the author promotes it (it then replaces CLYPS as its
FINAL). Test images get their own version string (`C2-n`, max 10 characters).

Rev 2 replaces rev 1's gesture set (the author's second request, same day). Kept from rev 1: [PTN] +
[BANK] opens AND closes Clyps; the quick gestures with the opening chord held are removed; [YES] / [NO]
held + TRACK = temp save / reload, inside and outside Clyps.

The Clyps model stays (manual §1-§2, scope §1.0-§1.47): slots, loads, originals, card, temp saves, cued vs
legato, landing timing (frozen at CL29), boxes, arrows, cue blink, peeks, names.

## 1. Gestures

| Function | Today (CL47c) | Clyps 2 |
|---|---|---|
| Open / close Clyps | [PTN] + [BANK] / [NO] | [PTN] + [BANK] / [PTN] + [BANK] again |
| Chord held + trig, chord held + [YES] | card pattern reload / ORIG PTN | **removed** |
| Load the aimed slot, SEQ | [YES] | [YES] |
| Load the aimed slot, FULL | [FUNC] + [YES] | **[NO]** |
| ORIG track SEQ / FULL | the active pattern's trig / [FUNC] + it (or [YES] aimed there) | **[FUNC] + [YES] / [FUNC] + [NO]** (the trig ways stay, D9) |
| Card reload of the active track, SEQ / FULL | [PTN] + TRACK / [BANK] + TRACK (any track) | **[CUE] + [YES] / [CUE] + [NO]** (the active track) |
| ORIG pattern N | [PTN] + [BANK] + [YES] (the playing pattern only) | **[FUNC] + [YES] + trig** |
| Card pattern N | [PTN] + [BANK] + trig | **[CUE] + [BANK] + trig** |
| Grid while those two are held | — | the shown bank's patterns as they are in the originals / on the card |
| Undo the last load | — | **[FUNC] + [CUE]** (new) |
| Temp save / reload | TRACK held + [YES] / [NO] | **[YES] / [NO] held + TRACK** |
| Build a Multi / aim all members / dismiss | [CUE] + TRACK / [CUE] + arrows / [NO] | [CUE] + TRACK / [CUE] + arrows / **[CUE] double tap** |
| Multi | slot loads, ORIG | every gesture above that acts on a track acts on every member; pattern gestures don't |

## 2. Conflicts with stock

- **S1. Stock [YES] / [NO] on the main screen arm / disarm one-shot trigs** (`0x4005e4c8` → `0x4005e294`,
  `0x4005e25c` → `0x4005e0e8`; off with PERSONALIZE "DISABLE YES/NO ARM", `0x800000b8`). Outside Clyps the
  [YES] / [NO] of a temp save / reload goes down before the TRACK, so stock has armed / disarmed by then.
- **S2. Stock [NO] + TRACK = erase that track while LIVE RECORDING** ([NO] sub-map `0x400bfa46` → `0x40033be8`,
  acting when `0x460d172a` is set).
- **S3. Stock TRACK + [YES] / [NO] = ARM / DISARM REC TRK** (TRACK sub-map `0x400d1594`), taken over by Clyps in
  CL4; free again with the [YES]-first order.
- **S4. Stock [FUNC] + [CUE] = Part reload** (`0x4005e038`): inside Clyps it becomes undo (disabled today).
  Outside Clyps it stays stock.
- **S5. Stock [CUE] + [YES] = cue the active track** (`0x400402ec`, sets its bit in the cue mask
  `0x80000008`) and **[CUE] + [NO]** reaches stock's [NO] (disarm). Inside Clyps both are ours. They matter
  for RELOAD_FROM_PROJECT (R1). Stock [CUE] + TRACK (track cue) is no longer touched by anything.
- **S6. After the closing chord** both keys are still down: their releases open nothing (`PTN_CONSUMED` /
  `BANK_SEL`, as at the open); a trig pressed while they are held is stock's pattern / bank pick.

## 3. Conflicts inside Clyps

- **C1. [YES] and [NO] become modifiers** ([YES] / [NO] + TRACK, [FUNC] + [YES] + trig). A [YES] or [NO]
  action can only be known once the key is let go without a TRACK / trig, so **every [YES] / [NO] action fires
  on the release** (today: on the press). Loads, ORIG and card reloads fired by [YES] / [NO] come later by the
  time the key is held; it matters most legato (DJK on). Which action = the modifiers held when [YES] / [NO]
  went down ([FUNC] → ORIG, [CUE] → card).
- **C2. [FUNC] changes meaning:** today FULL; now ORIG with [YES] / [NO]. [FUNC] + trig (today FULL slot
  load) and [FUNC] + the active pattern's trig (ORIG FULL) don't fit the new scheme. D9.
- **C3. [FUNC] + [YES] + trig vs [FUNC] + trig:** a trig that beats [YES] by a hair is a [FUNC] + trig. Undo
  covers the slip.
- **C4. [FUNC] + [YES] + TRACK / [NO] + [FUNC] + TRACK:** [FUNC] + TRACK is stock's mute. The held [YES] /
  [NO] must win (temp save / reload, no mute).
- **C5. [CUE] + [BANK]:** [BANK] pressed in Clyps is stock's deferred press today (its overlay: a trig picks
  a bank; a tap's release opens SELECT BANK; held + arrows pages). With [CUE] held (either order) its overlay
  goes, the trigs are card pattern loads, the release opens nothing. [BANK] + arrows keeps paging (the card
  LEDs follow the page).
- **C6. [CUE] double tap vs [CUE] gestures.** A double tap = two [CUE] presses within stock's double-tap
  window (~230 ms) with no other key between, so [CUE] + [YES] twice in a row never dismisses. [CUE] held still
  shows the members (today's [CUE]-held state); [NO] no longer dismisses.
- **C7. ORIG pattern now acts on the shown bank's pattern N** (all pattern gestures do since CL41). The
  playing pattern: ORIG PTN as today (legato in place, flash + header, no toast). Another pattern: new — a
  pattern change to it with its originals restored (cued, or legato with DJK; its Part into its bank's linked
  Part), the card pattern reload's path with the originals as source. D5.
- **C8. Header.** Shows what [YES] does under the held modifiers. [NO]'s FULL has no header until it fires. D8.
- **C9. Messages / execution headers end on the release of the starting keys** (CL47b rule): [YES] / [NO]
  for temp, [CUE] for card, [FUNC] + [YES] for ORIG pattern, [CUE] + [BANK] for card pattern.
- **C10. Closing on the chord:** [BANK] held to page + a stray [PTN] closes Clyps. Reopening keeps arrows,
  boxes and cues; the Multi and the undo end.
- **C11. TRACK + [YES] / [NO] (the old order) inside Clyps** would reach stock's ARM / DISARM through the TRACK
  sub-map. D11.

## 4. The new pieces

**Pattern LEDs** (while [FUNC] + [YES] or [CUE] + [BANK] is held), drawn like stock's pattern view: green =
has trigs, red = the pattern you're on (in its bank), off = empty.
- ORIG: stock's "has data" test (`0x4009a464`, the trig masks of the slab) run on the originals' slab.
- Card: a 16-bit "has data" mask per bank, taken when a bank's data equals the card: at the bank loader
  (before power-on's SRAM restore puts back unsaved edits) and at SAVE PROJECT / SAVE BANK. No card read at
  the key press. A bank never saved: nothing lit (a press shows `THIS BANK HAS NEVER BEEN SAVED!`, as now).
  To verify: the power-on order loader → `0x4000fbb4`.

**Undo** ([FUNC] + [CUE], either order): one level, the last load made inside Clyps since it opened; nothing
if there is none. A load = slot loads (SEQ / FULL, one track or a Multi), ORIG (track or pattern), temp reload,
card reloads (track or pattern). Not a load: temp save, pattern picks, DJK on / off, naming.
- It puts back what that load changed: the track records, Part slices (or the whole Part and pattern settings
  for a pattern load), length / scale and Clyps' NORMAL → PER TRACK conversion, names, the box / provenance,
  edited marks. Arrows, view, mutes, DJK, temp saves and originals are not part of a load and stay.
- Lands like a restore: in place, legato, on the next step (FULL's sound by the first-sounding-trig rule);
  stopped: at once. A load still cued is simply cancelled.
- Cost: one pattern slab + one Part + Clyps' marks ≈ 45 KB (two of each, ≈ 90 KB, when a pattern load changes
  bank), in DRAM.
- Open: D2-D4.

## 5. RELOAD_FROM_PROJECT (standalone image, KYOTI V1.8, octabam `reload-from-project`)

- **R1.** Card track SEQ / FULL as [CUE] + [YES] / [CUE] + [NO] (the active track), replacing [PTN] / [BANK] +
  TRACK. On the main screen they take stock's momentary track cue ([CUE] + [YES]) and the [NO] disarm under
  [CUE] (S5). Stock's [CUE] + TRACK stays stock.
- **R2.** Card pattern as [CUE] + [BANK] + trig (with the card LEDs?), replacing [PTN] + [BANK] + trig.
- **R3.** After Clyps 2 is approved (standing rule). octabam module + PR to Sam (pin PR #1105 still open),
  README / FLASHING.

## 6. Decisions for the author (recommendation first)

- **D1 (C1)** every [YES] / [NO] action fires on the release.
- **D2** undo restores the state before the load even if you edited the track by hand after it (those edits
  go too) — or undo refuses when something changed since.
- **D3** undo of a pattern load that changed pattern: cued → cancelled; landed → N's data back and a pattern
  change back to where you were (cued, or legato with DJK).
- **D4** a second [FUNC] + [CUE] does nothing (no redo) — or it redoes.
- **D5 (C7)** [FUNC] + [YES] + trig of a pattern you're not on = a pattern change with its originals.
- **D6** [YES] / [NO] + a member's TRACK in a Multi = every member; a non-member's TRACK = that track alone.
- **D7** [YES] / [NO] held + trig: nothing ([YES] / [NO] release then does nothing).
- **D8 (C8)** header `T1 LOAD: TRK SEQ`; [FUNC] `ORIG TRK SEQ`; [CUE] `PROJ TRK SEQ`; [FUNC] + [YES] held
  `PTN LOAD: ORIG PTN`; [CUE] + [BANK] held `PTN LOAD: PROJ PTN`; Multi `MULTI LOAD: …` forms. [CUE] alone held
  no longer reads `MULTI` until members exist.
- **D9 (C2)** trigs as today (trig = SEQ, the active pattern's trig = ORIG; [FUNC] + trig = FULL, [FUNC] + the
  active pattern's trig = ORIG FULL) — or [FUNC] + trig does nothing, to keep [FUNC] = ORIG.
- **D10 (C6)** [CUE] + trig in a Multi stays "every member loads that slot".
- **D11 (S3 / C11)** TRACK + [YES] / [NO] back to stock ARM / DISARM REC TRK outside Clyps; nothing inside.
- **D12 (S1 / S2)** accept stock's one-shot arm / disarm on temp gestures outside Clyps; [NO] + TRACK while live
  recording stays stock's erase.
- **D13 (R1 / R2)** standalone RELOAD takes [CUE] + [YES] / [NO] and [CUE] + [BANK] + trig as above.

## 7. Work, in order

1. Clyps: keymap ([YES] / [NO] sub-maps for TRACK, deferred [YES] / [NO], [CUE] sub-map: [YES], [NO], [BANK],
   TRACK; [FUNC] sub-map: [YES], [NO], [CUE]), chord close, [CUE] double tap, pattern LEDs (ORIG; card masks at
   the loader / savers), ORIG of another pattern, undo, headers. Delete what goes: `cl_chordout` and the
   chord-held branches (`cl_hstate` bit 1, `kp_pat`, the `kt_` chord path), the [PTN] / [BANK] + TRACK card path,
   [NO]'s close / dismiss, [FUNC] = FULL on [YES], the TRACK sub-map SUBMAP patch in `build_clyps.py`.
2. Gates: `diag_clyps_ui.py` sections using the old gestures rewritten, new ones for undo / LEDs / double
   tap; lock / quant suites: landing ticks identical to CL47c (timing frozen).
3. A test image (KYOTI V1.8BC form) + a FLASHING §4 walk-through.
4. After approval: RELOAD_FROM_PROJECT (R1-R3); manual change list to the manual session; README if needed.
