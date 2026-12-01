# Clyps 2 — pattern gestures and the C2 test series (scope rev 3 + handoff, 2026-11-26)

## §0 HANDOFF (2026-11-26) — start here

**PROMOTED FINAL 2026-12-01 (the author's word):** CLYPS 2 = `C2-AE` (`c56f7b5` + the gate fixes) is CLYPS, KYOTI
V1.8C and V1.8BC (pins: V1.8BC `d11cc242…` = the flashed `KY18BCC2AE`, V1.8C `fbe224bc…`, CLYPS `9a2aa761…`), pushed
to main. Gates on C2-AE: the lock set (52 jobs) bar the five known fails (rzb17, rzb17r, dCb17, tCxb17, b17a's slab
check); UI sections U, 3, M, 4, 5, 6, 1, 7 (26/26) and k (MKII [ARR], all three forms) PASS; the Multi engine check 5/0.
Everything below is the history.

**Earlier (2026-11-30):** latest = **C2-AC** (`10fe55a`), KYOTI V1.8BC `out/c2ac/OCTATRACK_KYOTI_V1.8BC.bin` sha256
`a58141c94403368a3790bedc430fe8dce69c8ee56427b392abd04f36a05bd6bd` (`KY18BCC2AC`). The author flashed C2-AB (all its
walk-through passed, 2026-11-30); C2-AC = C2-AB + the cancel toast on a press of what plays already. Items 9-10 below.
Nothing open but the gates on C2-AC and the author's call on promotion.

**State.** Worktree `../octatrack-kyoti-fw-clyps2`, branch `clyps2` (24 commits on origin/main `211055b`, NOT pushed,
NOT promoted; the promoted CLYPS CL47c on main is untouched). Latest test image **C2-G** = KYOTI V1.8BC
`out/c2/OCTATRACK_KYOTI_V1.8BC.bin` sha256 `076599463295a24981d4b0a3397072c9d8936702d20df48c0d84026a6c96d2de` (syx
`d2839f3d…`), OS VERSION `KY18BCC2-G`, NOT flashed. The author last flashed **C2-B**. Standalone RELOAD_FROM_PROJECT
test image: `out/RELOAD_FROM_PROJECT/OCTATRACK_RELOAD_FROM_PROJECT.bin` (`7c465cdb…`, C2-8 toasts).

**Working style (the author):** quick iterative -- hand over the flashable `.bin` (full path + sha256) AS SOON AS it is
built; emulator checks run afterwards in the background. Never run two builds at once (they share `out/KYOTI`).
Build: `KYOTI_ALLOW_WIP=1 KYOTI_VERSTR="KY18BCC2-H" python3 tools/build_kyoti.py --clyps-bp`, then copy
`out/KYOTI/{mainos_kyoti_v1.8bc.bin,OCTATRACK_OS1.40C_KYOTI_V1.8BC.syx,OCTATRACK_KYOTI_V1.8BC.bin}` to `out/c2/`.
Checks: `out/c2/c23_run.sh` (edit its VERSTRs / section lists; builds V1.8C, CLYPS, RELOAD, KYOTI V1.8, extracts the
syms, runs `out/c2/ui_run.sh c|bc|s SECTIONS`); lock set `out/c2/lock_run.sh out/c2/jobs_lock.txt 10`; full set
`out/c2/full_run.sh`. Run long ones with `nohup … &` (the 2 h background limit). Logs: `out/c2/ui/`, `out/c2/ui_re/`.

**Everything new since CL47c (all built, C2-1..C2-G):**
- [FUNC]+[PTN] + trig N = jump to N as originally loaded (cl_origpat); its own trig = ORIG PTN in place (kp_orig).
  [PTN]+[BANK]+[YES] and [FUNC]+[PTN]+[YES] do nothing (removed). The opening chord only opens Clyps (cl_chordout gone).
- Headers `PTN LOAD: CURRENT / ORIGINAL / FROM PROJECT`; the grid shows the originals while [FUNC]+[PTN] is held.
- Multi: temp save / reload and card reloads act on every member (a member's TRACK); several TRACKs per [PTN] / [BANK]
  hold; toasts `T3 SEQ` / `RELOADED FROM PROJ`, `T3 TEMP SAVED`; plural (`TRK SEQS`, `TEMP TRKS ...`, `MULTI LOAD:`)
  only for a Multi or several TRACKs held for temp; no flash when the reloaded track is not the viewed one.
- Undo / redo [FUNC]+[NO] (toggle, UNDO LOAD / REDO LOAD / NOTHING TO UNDO; two sets UNDO_A/B, committed only when a
  load changed something; a pattern switch clears it; refused while a card read runs).
- Names follow stock track / pattern COPY / PASTE / CLEAR and their undo (14 detours, cl_nclip / cl_nund); a same-data
  load still brings the name (cl_nsame); a rename shows at once on every pattern whose box record is that slot.
- Stock's job 5 (bank reload after a PATTERN PASTE, 0x40084d66) is no project load once a project is in place
  (cl_ldproj): it wiped every name / temp save -- this bug is in the promoted CL47c too.
- Arrows always shown (all hiding code deleted); one blink clock (cl_cblink) locked to stock's LED tick (cl_blink
  resets it); grid: cued yellow/off, select box dim red (level 7), highlight solid red (wins), arrows on highlight /
  select box red with a 3-tick yellow flick, elsewhere yellow. A card landing refreshes the view (cl_rfq).
- Temp-reloaded slot label `TEMP SAVE`. Standalone RELOAD toasts name the track asked last.

**Emulator status:** UI sections 2, 3, R, 5 PASS on C2-F (V1.8C; 5 on V1.8BC too); 4 (undo) failed only on the old
"no undo left" expectation -- gate fixed in 401ce06, NOT re-run. ABCDY / V / lock / quant expect removed gestures, the old
arrow / LED rules and the old header texts -- **to update** (Y, E, V sections; lock P / header checks; PPTN/CURRP
constants). Full gate set NOT run on C2-G; the 52-job lock run of 2026-11-25 is invalid (image / syms mismatch).

**Open / next:**
1. Re-run 4, then update ABCDY / V / lock / quant for C2-G's rules and run the full set (`full_run.sh`).
2. The author's hardware checks of C2-C..C2-G (H3 pattern names after paste on the unit; LEDs; undo/redo; names).
3. Walk-through in FLASHING §4 is the C2-7 one -- refresh it for C2-G; manual change list `out/c2/manual_changes.md`
   is stale (rev 3 + everything above) -- refresh before sending to the manual session.
4. RELOAD_FROM_PROJECT standalone / KYOTI V1.8 / octabam `reload-from-project` follow-up PR (after approval).
5. Job-5 fix NOT backported (the author, 2026-11-26: "wait to replace" -- it reaches main when CLYPS 2 replaces CL47c).
6. C2-H (2026-11-26, `1a7a2f6`): KYOTI V1.8BC `out/c2/OCTATRACK_KYOTI_V1.8BC.bin` sha256 `05e231c5…` (`KY18BCC2-H`),
   the blink clock's off-by-one fixed (flick 3 / on 20); gates updated for C2-G's rules; full set running; FLASHING §4 =
   the C2-H walk-through (+ R regression). The author: "very close to, if not final".
7. C2-I (2026-11-26, `8d7b682`): `out/c2i/OCTATRACK_KYOTI_V1.8BC.bin` sha256 `e9c1286a…` (`KY18BCC2-I`), FLASHED? -- the
   author flashed C2-H, ran A-G; asked: TEMP TRK label, PTN LOAD: PROJECT, a Multi's non-member card reload = nothing;
   D3 = one reload per TRACK press (my walk-through was wrong). Full gate set on C2-I (2026-11-27): all UI sections
   (section 3 had been silently skipped since C2-8 -- cl_rqg guard, fixed), quant, lock 48/52; the 4 failing lock jobs
   (rzb17, rzb17r, dCb17, tCxb17) fail identically on CL47 (CLB17): pre-existing op-list / injected-failure checks.
   C2 consequence told the author: ORIG PTN needs its own bank in view (no [YES] form). Waiting: H, I, R, K on the unit.
8. 2026-11-27/28: C2-J [YES] forms back (the playing pattern, any bank view); C2-K stock paste / clear end Clyps' undo,
   a cleared slot reads --- at once, a Clyps action ends stock's CLEAR / PASTE undo toggle; C2-L / C2-M a whole-Part
   apply 0x40009094 at a reloaded pattern's landing for the Multi FULL bug -- it REGRESSED TIMING on the unit (DJ on
   and off), reverted in C2-N (the author: timing fixed); C2-N / C2-O outside gestures tried, then removed: [FUNC]+[PTN]
   = stock's arranger, the opening chord held blocks [YES] / trigs (cl_qopen, cleared by either key's release in
   cl_k_chord / cl_ptn / cl_bankr); C2-O's repeat-to-undo removed in C2-P (the author). C2-Q (8a88cf9): the Multi FULL
   bug = stock's pattern change leaves the engine blocks of tracks Clyps published itself stale (lock DM dumps,
   0x80000100 + 0x40 t and twins); fix = cl_fdirty tracks republished at their first trig on every pattern change
   (cl_parmall, the FULL landing's own path) -- lock set 47/52 clean, the 4 CL47 failures, b17a's 1-byte Part reference
   (gate); ~70 B in sequencer tables 0x46c770f0 / 0x46c771d0 still differ from the control (audible? unknown).
   `out/c2q/OCTATRACK_KYOTI_V1.8BC.bin` sha256 `b8befcce…` (`KY18BCC2-Q`) -- the author flashing it 2026-11-28.
   Undo after temp / card reloads: NOTHING TO UNDO when the reload changed nothing (C2-5 rule); the author: no change.

9. **2026-11-28/29 -- the switch glitch after a live FULL load (OPEN, the last item before final).** Hardware (the author):
   after a Clyps FULL load (slot 11 -> T1, Flex everywhere, LFO AUTO CHANGE off) any Direct Jump / pick A01 -> A05 lets
   the new Part's settings be heard on the ringing T1 sample just before the switch; a SEQ load does not; SAVE PROJECT +
   reload of the same data is clean; a stock TRACK PASTE of the same slice on KYOTI V1.8 is clean. The occasional
   A05 -> A01 pop is Direct Jump's hard cut (also on V1.8 and V1.8C with the saved copy): PARKED as a DJ item after
   final. Tried and still glitching: C2-V (C2-Q's republish only after Clyps' own pattern reloads, cl_prwt -- kept),
   C2-Y1 (stock's per-track re-resolve bit 0x80001902 set at the publish), C2-Y2 (stock's whole-Part apply from the UI
   tail after the landing, as TRACK PASTE's end 0x4002b59a). ot_emu on the author's own project (RIG on
   otdemo_card.img = the OT DEMO export; cl_exec(10) with cl_fn=1 and the active track poked to T1) shows the live FULL
   load and the card-like control BIT-IDENTICAL across the switch; the only state a live FULL leaves (0x80000000..0x2000,
   0x80003c00, 0x46c76000, the Part) is running accumulators (0x80000a8e low byte, 0x80001104.., 0x80003c01..). At a stock
   switch only the light apply 0x40009e00 runs; the UI task's 0x14/0x15 messages trigger no apply. Stock's TRACK PASTE
   never uses TRK_APPLY (it ends with 0x40009094); TRK_APPLY is stock's stopped-machine-change path, the playing one sets
   bit t of 0x80001902 (voice start 0x4000c060: FX types + the same-Part re-read 0x4000c42c; the full resolve with scenes
   0x4000c0b4 needs the voice's stored bank/Part 0x8000182a+t / 0x80001832+t to differ). The DRAM arena (0x40a955e0..
   0x414c45e0, carved from the flex pool: tools/dram/dram.py patches all 23 pool-base sites + the 4 counts) overlaps
   nothing. NEXT: diagnostic C2-Z (`.set DIAG_SX,1` at build; `out/c2z/`, sha256 `c56a4d82…`, `KY18BCC2-Z`): five
   snapshots of T1's engine state around every pattern change sent as SysEx over MIDI OUT; capture with
   tools/clyps/diag_sx_capture.py, compare live FULL vs the saved copy with diag_sx_diff.py (out/c2z/README_C2Z.md).
   Emulator-validated (three sets per run, no hang). Multi UI since C2-T: [CUE] tap toggles the Multi (C2-U tap-only),
   [CUE] held + arrows = members' arrows to one slot (C2-W, pre-C2-T rule), [NO] alone closes Clyps with the Multi hidden
   and remembered (C2-W), header `MULTI LOAD: ADD TRKS` with no member (C2-X). C2-V lock set 52/52 (known failures
   only), UI gates U/3/M PASS on C2-T and C2-W. Two short branches widened for C2-Z (kl_out, lo_out): a plain build is
   now `67a5643e…`, functionally C2-X.

   **CLOSED 2026-11-29 by C2-AA** (`59957ae`): the cause, found with the unit's own SysEx counters (C2-Z3), was C2-Q's
   republish arming TRK_APPLY at every Clyps-reload switch (~900 samples ahead of the audio); fix = forget the voice's
   bank / Part (0x8000182a/32/3a/42 + t) so stock re-reads at its trig. HW: glitch gone, walk-through M passes. The
   diagnostics were removed (`8990cd3`, byte-identical to C2-AA). The A05 -> A01 pop is **DIRECT JUMP's** (2026-11-30:
   KYOTI V1.8 pops A05 <-> A11 on the original project) -- parked: `DJ_POP_SCOPE.md`.

10. **2026-11-30 -- C2-AB / C2-AC (the author's design).** A [BANK]+[NO] entry was built and dropped (76236a1, reverted
   in dc00345): [PTN]+[BANK] stays.
   - The opening chord no longer blocks [YES] / trigs (cl_qopen gone): chord + trig = that card pattern at once.
   - [PTN]+[BANK] + arrows move the box; [BANK] alone pages.
   - [FUNC]+[NO] with a cue waiting that does not land legato (cued slot loads, single / Multi; pattern switches:
     stock's pick, card / original / current loads of another pattern, their undo / redo) = cancel it (CUE / CUES
     CANCELLED; a Multi counts per track), never the undo then; nothing cancellable or DIRECT JUMP on: undo / redo.
     Legato (ORIG / temp / card track loads, a reload of the pattern you are on, an undo / redo landing) never cancelled.
   - A cancelled cue never touches the undo: a cued load becomes the undo only when it lands (cl_ucommit, cl_cxmask).
   - Pattern loads of another pattern (card / original / current, [BANK] pick) are undo points once their switch lands
     (cl_uswl, cl_uland): undo only on that pattern -- back, the pattern (and the Part the load overwrote: U_XP,
     cl_xpsave / cl_xpw) as it was; redo; their cancel restores the same (cl_uxcancel). Any other pattern change resets
     the undo (option b). Three undo sets (W holds a switch on its way: cl_uwi).
   - C2-AC: a press of what plays already (a track's own playing slot; [PTN]+trig / [BANK] pick of your pattern) that
     cancels a cue shows CUE / CUES CANCELLED (cl_cxn / cl_cxq, cl_cxpat).
   Gates: UI section 7 (C2-AB, 22 checks) and 1 (C2-AC) PASS; the full set on C2-AC: `out/c2/c2ac_run.sh` +
   `out/c2ac/ui.sh`. The manual is the manual session's (the author, 2026-11-30).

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
