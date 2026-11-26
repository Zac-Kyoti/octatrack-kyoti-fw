# Clyps 2 — pattern gestures (scope rev 3, 2026-11-25)

**Status:** built as test images `C2-2` (2026-11-25), not flashed. Worktree `../octatrack-kyoti-fw-clyps2`,
branch `clyps2`, from origin/main `211055b` (CLYPS CL47c FINAL). The promoted CLYPS on `main` is untouched;
this branch replaces it only if the author promotes it.

**History.** Rev 1 and rev 2 (two gesture remaps: [PTN]+[BANK] closing Clyps, [YES]/[NO] = SEQ/FULL, a
[FUNC]+[CUE] undo, Multis by held TRACK keys …) were dropped by the author the same day ("neither of our two
explorations really work"). The problem they were after: **there was no single gesture to jump to a pattern's
original** — you had to change pattern (current or card version) and then restore it (ORIG PTN). Rev 3 adds
that gesture and leaves everything else as CL47c has it.

## 1. The pattern gestures

The modifiers name the source, the last key the target ("trig N" = pattern N of the bank shown, CL41):

| | + trig N | + [YES] |
|---|---|---|
| [PTN] | pick N (as it is now; stock's pattern change) | DIRECT JUMP on / off (unchanged) |
| **[FUNC] + [PTN]** (new) | **jump to N as originally loaded** | **ORIG PTN: the pattern you are on as loaded** (was the chord + [YES]) |
| [PTN] + [BANK] | jump to N from the card (unchanged) | **the pattern you are on from the card** (was ORIG PTN) |

- **[FUNC] + [PTN] + trig N, another pattern:** N's slab, its Part link and that Part are put back from the
  originals, then the OT changes to N: cued (CHAIN AFTER) or DIRECT JUMP's jump, as the card's reload of another
  pattern. Its slot flashes; its text blinks until it lands; picking the pattern you are on cancels it. N stays
  restored if cancelled (as the card's). Its names come back as loaded.
- **The pattern you are on** (its trig, or [YES]): ORIG PTN as before — legato in place, flash, no toast.
- **Either key order** ([FUNC] or [PTN] first). [PTN] first puts up stock's pattern-pick layer (its trigs pick,
  its [YES] is DIRECT JUMP's toggle); [FUNC] takes it down while both are held and puts it back if [FUNC] is
  let go first (as the chord's [BANK] does). Nothing on [PTN]'s release (no SELECT PATTERN).
- **While held:** header `PTN LOAD: ORIG PTN`; the grid = the shown bank's pattern view as the originals have it
  (stock's own "has data" test 0x4009a464 run on the snapshot's slab; red = the pattern you are on, yellow = a cue).
- **The chord** now reads `PTN LOAD: PROJ PTN` (its trig and its [YES] are both the card).
- **No quick gesture from outside** (the author, 2026-11-25, `C2-2`): the chord that opens Clyps only opens it. A
  trig or [YES] while that opening chord is still held acts as the chord pressed inside — and Clyps stays open (CL30's
  "begun outside: reload, then close", `cl_chordout`, is deleted).
- Inside Clyps only: outside, stock's [FUNC] + [PTN] opens a window (0x40061010).
- Not for a bank stock calls unavailable, nor one without originals.

## 2. Mechanism

- `cl_origpat` (UI task) performs the card job's writes for another pattern (`clyps_reload.s` rj_ptn..rj_lv) with the
  originals as source: slab (keeping the bytes the bank file never holds, +0x899 per audio record and the tail
  +0x8e5c..), the Part at the original link (applied with 0x40009094 when it is the one sounding, else marked),
  select-box records and boxes homed on N cleared, SRAM mirror, names from the names snapshot, then
  `cl_ptnswitch`.
- It replaces a pending card generation as a newer card request would (generation bump, landings dropped, switch
  cleared). A card read posted and not started yet is voided (`rq_void`: it runs stale); a running read is stale
  by the generation.

## 3. Gates

- `diag_clyps_ui.py` section **2** (new): both key orders, the pattern you are on, another (paged) bank; slab and
  Part = the originals, no SELECT window, no stock [PTN] layer left. Y and E cover the chord + [YES] card reload,
  [FUNC]+[PTN]+[YES] (both orders, no DIRECT JUMP toggle) and the originals' grid. Every gate that used the chord +
  [YES] for ORIG PTN (ui E N M V Z O, quant O, lock P) uses [FUNC]+[PTN]+[YES] on a CLYPS 2 image (`cl_origpat`
  in the symbols).
