# Clyps 2 — new gestures (scope, 2026-11-25)

**Status:** scope only, nothing built. Worktree `../octatrack-kyoti-fw-clyps2`, branch `clyps2`, from
origin/main `211055b` (CLYPS CL47c FINAL). The promoted CLYPS on `main` is not touched: this branch edits
`tools/clyps/*` in place and is published only if the author promotes it (it then replaces CLYPS as its
FINAL, as any update to a final feature does). Test images get their own version string (`C2-n`, max 10
characters), so they can't be mistaken for the final.

The Clyps model stays as it is (manual §1-§2, scope §1.0-§1.47): slots, loads, originals, card, temp
saves, cued vs legato, landing timing (frozen at CL29), boxes, arrows, cue blink, peeks, names. Only the
gestures below change, and the header / messages follow them.

## 1. The author's request (2026-11-25)

| Function | Today (CL47c) | Clyps 2 |
|---|---|---|
| Open Clyps | [PTN] + [BANK] | same |
| Close Clyps | [NO] | [PTN] + [BANK] again; [NO] no longer closes |
| Quick gestures with the opening chord held (+ trig: card pattern reload; + [YES]: ORIG PTN; both close) | yes | **removed** |
| ORIG PTN (pattern as originally loaded) | [PTN] + [BANK] + [YES] (the playing pattern) | **[FUNC] + trig** (pattern N) |
| PROJ PTN (pattern from the card) | [PTN] + [BANK] + trig | **[CUE] + trig** |
| Temp save | TRACK held + [YES] | **[YES] held + TRACK** (inside and outside Clyps) |
| Temp reload | TRACK held + [NO] | **[NO] held + TRACK** (inside and outside Clyps) |
| Card track reload, SEQ | [PTN] + TRACK | **[CUE] + TRACK** |
| Card track reload, FULL | [BANK] + TRACK | **[CUE] + [FUNC] + TRACK** |
| Build a Multi | [CUE] + TRACK (toggle) | **hold a TRACK, press others**; the active track stays |
| Dismiss a Multi | [NO] | [NO] |
| Multi: all members aimed at one slot | [CUE] + arrows | **[FUNC] + arrows** |
| Multi: every member loads one slot | [CUE] + trig | gone (aim all with [FUNC] + arrows, then [YES]) |
| Multi: track actions | slot loads, ORIG | every track-specific action (slot loads, ORIG, temp save/reload, card track reloads); never the pattern ones |

## 2. Conflicts with stock

- **S1. Stock [YES] / [NO] on the main screen arm / disarm one-shot trigs** (`0x4005e4c8` → `0x4005e294`;
  `0x4005e25c` → `0x4005e0e8`; off when PERSONALIZE "DISABLE YES/NO ARM" is set, `0x800000b8`). Outside
  Clyps the [YES] / [NO] of a temp save / reload goes down first, so stock arms / disarms before the
  TRACK press tells us it was a temp gesture. Inside Clyps [YES] / [NO] are ours: no effect.
- **S2. Stock [NO] + TRACK = erase that track while LIVE RECORDING** (the [NO] sub-map `0x400bfa46`, TRACK
  → `0x40033be8`, acts when `0x460d172a`, LIVE REC, is set). [NO] held + TRACK as temp reload takes it.
- **S3. Stock TRACK + [YES] / [NO] = ARM / DISARM REC TRK** (TRACK sub-map `0x400d1594`). Clyps took it
  over in CL4 (stock's kept only with Recording Setup open). With temp save on [YES]-first it is free again.
- **S4. Stock [CUE] + TRACK = cue the track** (`0x40083dc4`). Inside Clyps it was already ours (Multi).
  Clyps images keep stock's outside Clyps (card reloads are Clyps-only there). RELOAD_FROM_PROJECT would
  take it on the main screen (R1).
- **S5. Stock [FUNC] then [CUE] = Part reload** (`0x4005e038`, fires on the [CUE] press). Inside Clyps it
  is already disabled, so [CUE] + [FUNC] + TRACK works in either order. Outside Clyps (R1) [CUE] must go
  down first.
- **S6. Stock selects a track on the TRACK release.** Building a Multi must swallow the releases so the
  active track stays.
- **S7. After the closing chord** both keys are still down: their releases open nothing (as at the open:
  `PTN_CONSUMED` / `BANK_SEL`); a trig pressed while they are still held is stock's (pattern / bank pick).

## 3. Conflicts inside Clyps (the old gesture each replaces)

- **C1. [FUNC] + trig was the FULL slot load**, and [FUNC] + the active pattern's trig was ORIG FULL. Both
  go: a FULL slot load or ORIG FULL is then only "aim, [FUNC] + [YES]". "[FUNC] = FULL" holds for [YES] only.
- **C2. [YES] becomes a modifier.** [YES] fires on the press today; [YES] held + TRACK must not fire. The
  load has to wait for the [YES] release (fires only if no TRACK went down meanwhile), so loads and ORIG by
  [YES] land from the release, later than now by the time the key is held. Matters most legato (DJK on).
- **C3. [NO] becomes a modifier.** With a Multi, [NO] dismisses it on the press today; it moves to the
  release (only if no TRACK went down). No timing cost. Without a Multi [NO] does nothing.
- **C4. ORIG PTN now acts on the shown bank's pattern N** (like every other pattern gesture since CL41),
  not "the playing pattern wherever you look". New: ORIG of a pattern you're NOT on = a pattern change to
  it with its originals restored: cued (CHAIN AFTER) or legato with DJK, its Part into that bank's linked
  Part — the card pattern reload's path with the originals as source (no card read). The playing pattern:
  ORIG PTN as today (legato in place, no toast, flash + header).
- **C5. Multi.** CUE's group code goes (`cl_k_cue`, `cl_k_cuet`, `cl_csub`, `cl_cuh`, the [CUE]-held header,
  `cl_gview`: the view no longer follows the newest member). New: a TRACK pressed while another is held,
  with no [YES] / [NO] / [CUE] / [FUNC] held, adds both. Open points: D4-D6.
- **C6. Header.** The chord-held `PTN LOAD: ORIG PTN` goes (the chord closes). [CUE] held needs a header;
  [FUNC] held now means two things (trig = ORIG PTN, [YES] = FULL). D3.
- **C7. Messages and headers end on the release of the keys that started the action** (CL47b rule): now
  [CUE] for card reloads, [YES] / [NO] for temp, [FUNC] for ORIG PTN.
- **C8. [PTN] + TRACK and [BANK] + TRACK** stop being card reloads: nothing inside Clyps.
- **C9. Closing on the chord** means [BANK] held to page + a stray [PTN] closes Clyps. Reopening restores
  the view as it closes today (arrows, boxes, cues kept; the Multi ends).

## 4. RELOAD_FROM_PROJECT (standalone image, KYOTI V1.8, octabam `reload-from-project`)

- **R1.** [CUE] + TRACK = SEQ, [CUE] + [FUNC] + TRACK = FULL, replacing [PTN] / [BANK] + TRACK. On the main
  screen this replaces stock's track cue (S4) for everyone using those images; [CUE] must precede [FUNC] (S5).
- **R2.** Pattern reload: [CUE] + trig (matches Clyps; a plain trig in stock, e.g. GRID REC would toggle a
  trig) or keep [PTN] + [BANK] + trig (free there: no Clyps).
- **R3.** After Clyps 2 is approved (standing rule: Clyps first, then RELOAD). octabam module + PR to Sam
  (pin PR #1105 still open: stack on it or wait), README / FLASHING entries.

## 5. Decisions for the author (recommendation first)

- **D1 (C2)** [YES] fires on its release — or keep temp save as TRACK held + [YES] inside Clyps.
- **D2 (S1)** outside Clyps accept stock's one-shot arm / disarm on the temp gestures — or defer stock's
  arm / disarm to the [YES] / [NO] release when no TRACK followed (changes stock's timing).
- **D3 (C6)** headers: [FUNC] held `T1 LOAD: TRK FULL` as now; [CUE] held `PTN LOAD: PROJ PTN`; executions
  `PTN LOAD: ORIG PTN` / `PROJ PTN` / `PROJ TRK SEQ|FULL` / `TEMP TRK(S)` as now.
- **D4 (C5)** the first held track becomes the active member when the second goes down.
- **D5 (C5)** adding only; removing a member = dismiss and rebuild. (Alternative: a held track + a member
  toggles it out.)
- **D6 (C5)** a plain trig in a Multi: the active member takes that slot, the others fire their own aim
  (as today) — or every member takes the trig's slot.
- **D7** YES / NO / CUE + a member's TRACK acts on every member; + a non-member's TRACK on that track alone.
- **D8 (S2)** [NO] + TRACK while live recording stays stock's erase; temp reload otherwise.
- **D9 (S3)** TRACK + [YES] / [NO] back to stock ARM / DISARM REC TRK outside Clyps; nothing inside.
- **D10 (C4)** ORIG of a pattern you're not on = a pattern change with its originals (as described).
- **D11 (R1 / R2)** standalone RELOAD: take stock's track cue — and the pattern reload as [CUE] + trig or
  kept on [PTN] + [BANK] + trig.

## 6. Work, in order

1. Clyps: keymap (YES / NO sub-maps for TRACK, [CUE] sub-map: trigs + TRACK, [FUNC] + [CUE] + TRACK), the
   chord close, deferred [YES] / [NO], Multi by held tracks, [FUNC] + arrows, ORIG / PROJ PTN on [FUNC] /
   [CUE] + trig, ORIG of another pattern, headers. Delete what goes: `cl_chordout`, the chord-held
   branches (`cl_hstate` bit 1, `kp_pat`, `kt_` chord path), the [PTN] / [BANK] + TRACK card path, CUE's
   group code, the TRACK sub-map SUBMAP patch in `build_clyps.py` (stock ARM / DISARM back).
2. Gates: `diag_clyps_ui.py` sections using the old gestures (U, K, I, Z, V, …) rewritten; lock / quant
   suites must show landing ticks identical to CL47c (timing frozen).
3. A test image (KYOTI V1.8BC form, as the author flashes) + a FLASHING §4 walk-through.
4. After approval: RELOAD_FROM_PROJECT (R1-R3); manual change list to the manual session; README if the
   player-facing description changes.
