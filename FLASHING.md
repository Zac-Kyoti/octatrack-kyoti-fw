# Safe flashing guide — OT Kyoti FW

How to flash an OT Kyoti FW image onto your Octatrack, with a full safety net.

> **Features are OFF by default.** Straight after flashing, the unit behaves like stock
> apart from the always-on bug fixes. MUTE_MODES lives in PERSONALIZE;
> QUANTIZE_LIVE_REC_TOGGLE, DIRECT_JUMP_KYOTI and RELOAD_FROM_PROJECT are front-panel
> chords that do nothing until you press them (DIRECT_JUMP_KYOTI comes up OFF on every
> power-on); SIDECHAIN_COMPRESSOR only engages on a setting you pick.

> **MKI.** Elektron ships one OS 1.40C image for the MKI and MKII, but all hardware
> testing here is on an MKI.

> **Learn how to recover BEFORE flashing.** A brick here is *soft and recoverable* — the
> Startup Menu (bootloader) lives in a region the OS update doesn't touch, so you can
> always return to a good OS over MIDI. Read §1 first.

---

## 0. What you need

- [ ] An **Octatrack**.
- [ ] A **5-pin MIDI (DIN) interface** between the computer and the Octatrack's MIDI IN.
      ⚠️ **The MIDI upgrade does NOT work over USB** — it has to be MIDI DIN. (Or use the
      CF-card path in §3a, which needs no MIDI.)
- [ ] **SysEx Librarian.app** (Mac) or any tool that sends a raw `.syx`.
- [ ] **The build you want** — the `.syx` (MIDI) or `.bin` (CF card) from `out/`.
- [ ] **The official rescue firmware** (essential!):
      `downloads/extracted/OCTATRACK_OS1.40C.syx`.
- [ ] **Stable power** — don't power from a dubious strip; don't move the unit while
      flashing.

---

## 1. Safety net — the recovery path (READ THIS FIRST)

If something goes wrong (a "Z" screen, won't boot, a hang), **don't panic**:

1. Turn off the Octatrack.
2. Holding **[FUNC]**, turn it on → the **STARTUP MENU**.
3. Press **[TRIG 3]** → **MIDI UPGRADE** → "READY TO RECEIVE MIDI UPGRADE…".
4. From SysEx Librarian, send the **official rescue OS**
   (`downloads/extracted/OCTATRACK_OS1.40C.syx`).
5. Wait for "PREPARING FLASH" → "UPDATING FLASH". **Don't power off.** You're back on the
   factory OS.

This menu works **even if the OS is corrupt** (it's the bootloader), which is why the real
risk of losing the unit is very low.

> **Also:** [TRIG 2] = EMPTY RESET (resets the battery-backed RAM and clears settings,
> **but NOT the CF card**). Rarely needed, but it's there.

---

## 2. Before flashing — backup

Flashing the OS **does not touch the CF card** — your sets, projects and samples stay
intact. Even so:

- [ ] Back up your CF card to the computer (USB DISK MODE and copy everything), or at
      least the projects that matter.
- [ ] Optional: create a **RESTORE POINT** of your active project.

---

## 3a. Flash from the CF card — the fast way (recommended)

Manual §8.5.2. Reads the file off the card instead of trickling it over MIDI, so it takes
seconds rather than minutes.

1. Connect the OT over USB, select **USB DISK MODE**, press **[YES]**. The CF card appears
   as a drive.
2. Copy your build's `.bin` (for example `out/OCTATRACK_MUTE_MODES.bin`) to the **ROOT**
   of the card — not inside any folder.
3. **Eject the card properly**, then leave USB DISK MODE on the OT. Skipping the eject can
   leave the write in cache, and the OT reads a truncated file.
4. **PROJECT → OS UPGRADE → [YES]**, and confirm.

The active project is synced to the card automatically before the upgrade. This needs a
unit that boots; if it doesn't, use §3b.

---

## 3b. Flash over MIDI — for recovery, or if the card path fails

1. **Connect MIDI**: your interface's MIDI OUT → the Octatrack's **MIDI IN** (DIN, not
   USB).
2. **Open SysEx Librarian** and choose your MIDI interface as the destination.
3. **Drag** your build's `.syx` into the SysEx Librarian list.
4. On the Octatrack: turn it off, hold **[FUNC]** and turn it on → **STARTUP MENU**.
5. Press **[TRIG 3]** (MIDI UPGRADE) → **"READY TO RECEIVE MIDI UPGRADE…"**.
6. In SysEx Librarian, select the file and press **Play**. The **[TRIG]** lights turn on
   one by one as it receives. **It takes a while.**
7. When the transfer finishes: **"PREPARING FLASH"**, then **"UPDATING FLASH"**.
   **⚠️ DO NOT POWER OFF OR DISCONNECT** during "…FLASH" — interrupting here corrupts the
   OS (→ "Z" screen).
8. The OT may update the bootstrap afterwards. **Wait** for it to finish or to tell you
   to restart.

> If the OT loses sync, lower SysEx Librarian's send speed in *Preferences* (increase
> "pause between messages", e.g. to 100–300 ms).

---

## 4. Verify the flash

**Power-cycle once** before judging anything (see §6 (a-bis)). Then check
**SYSTEM → SYSTEM STATUS → OS VERSION**:

| build | OS VERSION |
|---|---|
| MUTE_MODES, SIDECHAIN_COMPRESSOR, RELOAD_FROM_PROJECT, QUANTIZE_LIVE_REC_TOGGLE | `140C_KYOTI` |
| SIDECHAIN_COMPRESSOR light (the earlier version, WIP) | `140C_SCLT` |
| KYOTI V1.9 (the features in one image) | `KYOTI V1.9` |
| KYOTI V1.9C (V1.9 with CLYPS in RELOAD_FROM_PROJECT's place) | `KYOTI 1.9C` |
| CLYPS (with DIRECT_JUMP_KYOTI and the three bug fixes) | `CLYPS V1.0` |
| KYOTI V1.9BC (V1.9C + BLACKPYRAMIDS_303) | `KYOTI1.9BC` |
| KYOTI V1.8 / V1.8C / V1.8BC (the previous releases) | `KYOTI V1.8` / `KYOTI 1.8C` / `KYOTI1.8BC` |
| KYOTI V1.7 (the features in one image) | `KYOTI V1.7` |
| KYOTI V1.6 (the previous one) | `KYOTI V1.6` |
| KYOTI V1.5 (the previous one) | `KYOTI V1.5` |
| KYOTI V1.4 (the previous one) | `KYOTI V1.4` |
| DIRECT_JUMP_KYOTI | `140C_KDJ7` |
| REC_TRIG_MUTE | `140C_RTM` |
| BLACKPYRAMIDS_303 | `140C_BP303` |
| BLACKPYRAMIDS_303, heavy voice (studio only) | `140C_BPHVY` |
| VARISPEED | `140C_VARI1` |
| VARISPEED_EMUS | `140C_VEM10` |
| VARISPEED_EMUS VEM11 (WIP, the Part-switch guard) | `140C_VEMG2` |
| VARISPEED VRG2 (WIP: VRG1's Part-switch speed + QUAN enters VARI at 1/1) | `140C_VRG2` |
| VARISPEED_EMUS VEMG3 (WIP: VEM11 + QUAN enters VARI at 1/1) | `140C_VEMG3` |
| KYOTI V1.8 / V1.8C with VARISPEED VRG2 (WIP) | `KY18 VRG2` / `KY18C VRG2` |
| VARISPEED VRG3 (WIP: VRG2 + its own track bytes, beside BLACKPYRAMIDS_303) | `140C_VRG3` |
| VARISPEED_EMUS VEMG4 (WIP: VEMG3 + the same bytes) | `140C_VEMG4` |
| KYOTI V1.8 / V1.8C / V1.8BC with VARISPEED VRG3 (WIP) | `KY18 VRG3` / `KY18C VRG3` / `KY18BC VR3` |
| RELEASE CANDIDATE RC1 (WIP: VRG3 + the `[BANK]` trigless-lock LED change): KYOTI V1.9BC / V1.9C / V1.9, VARISPEED_EMUS, VARISPEED, BATCH_BUGFIXES | `KY18BC RC1` / `KY18C RC1` / `KY18 RC1`, `140CVEMRC1`, `140C_VRRC1`, `140CFIXRC1` |
| RELEASE CANDIDATE RC3 (WIP: RC2 + the BLKPYRAMD switch-blip fix): KYOTI V1.9BC, BLACKPYRAMIDS_303 | `KY18BC RC3`, `140C_BPRC3` |
| RELEASE CANDIDATE RC2 (WIP: RC1 + ERASE on MIDI tracks + the BLKPYRAMD chooser fix): KYOTI V1.9BC / V1.9C / V1.9, ERASE_EMPTY_TRIGLESS_LOCKS, BLACKPYRAMIDS_303 | `KY18BC RC2` / `KY18C RC2` / `KY18 RC2`, `140C_ERRC2`, `140C_BPRC2` |
| CLYPS 2 test images (`[FUNC]` + `[PTN]` + trig = a pattern's original, undo / redo, …; `C2-AE` = the 2026-12-01 finals' code): KYOTI V1.9BC / V1.9C, CLYPS | `KY18BCC2AE` / `KY18CC2-AE` / `CLYPSC2-AE` |
| ERASE_EMPTY_TRIGLESS_LOCKS and the BATCH_BUGFIXES builds | `1.40C` (stock string — check by behaviour) |
| a feature + BATCH_BUGFIXES | `BUG_` + the feature (`BUG_MUTEDT`, `BUG_DJV7`, `BUG_SC3X`, `BUG_RL3`, `BUG_QLREC`, `BUG_TRIGLK`, `BUG_RTM`, `BUG_BP303`, `BUG_VARI`, `BUG_VEM10`) |

PERSONALIZE is reset by every flash, so features are off until you re-enable them. A
quick check for each:

- **PROMOTED FINAL 2026-12-29, BLACKPYRAMIDS_303's heavy voice (the author's word, after `140C_BPHVY`, `.bin`
  `276ed96d…`, passed on the unit):** the studio build, `OT303_HEAVY=1`, standalone only. A voice on each core:
  tracks 1–4 clean with eight effects of any kind at any WAVE; tracks 5–8 take seven at any WAVE, and an eighth effect
  (DJ EQ, FILTER, DARK REV, LO-FI among those tried) stops the audio with loud static as soon as WAVE leaves pure saw
  (0); at saw eight play, except eight DJ EQs. The screen keeps working; remove the effect, then stop and start the
  transport. Check: OS VERSION `140C_BPHVY`; a BLKPYRAMD on T1 and T5, a second on T2 refused; saw and
  square with RES high; C0–C6; ties, slides, accents; Part and pattern changes. Pins (mainos): unit `2b495c1f…`,
  image `3814a6cc…`.
- **PROMOTED FINAL 2026-12-28, SIDECHAIN_COMPRESSOR KEY RANGE + MUTED SC KEY keeps MON (the author's word, after KYOTI
  V1.9BC `5f2ca96b…` and octabam `BUILD 87` passed on the unit; V1.9, V1.9C and the standalone not flashed):**
  SIDECHAIN_COMPRESSOR, KYOTI V1.9, V1.9C and V1.9BC, and VARISPEED / VARISPEED_EMUS (they assemble SC's switch code,
  which moved). KEY keeps stock's 128 values: OFF, T1..T8, and anything above 8 reads and plays OFF; nothing rewrites
  a stored KEY any more. A stock-made COMPRESSOR shows KEY OFF, KGN -64, KBAS OFF, KWID 0.5; the first turn of KEY
  sets KGN 0 and KWID OFF where they still hold stock's values. With MUTED SC KEY = INACTIVE (octabam: MUTE STOPS),
  MON ON still plays a muted key. What was confirmed on the unit (an MKI): OT DEMO Part 2 T1 FX2 page 2 as above;
  KEY's first turn, its OFF..T8 stops and the switch drawing; a hand-set T8 / KGN -64 / KBAS OFF / KWID 0.5 kept through
  SAVE, reload and power-cycle; RELOAD PART and a CLYPS full load come back KEY OFF; ducking with MON OFF and ON;
  20-30 Part changes while playing; MUTE MODES with a key track; the KWID clip and VARISPEED's QUAN / EMUS switches;
  a muted key heard through MON ON, ducking stopped again at MON OFF, back on unmute; ACTIVE unchanged.
- **PROMOTED FINAL 2026-12-13, SIDECHAIN_COMPRESSOR's stock reset at the load clamp (the author's word, after the
  V1.9BC image `bbd8da0b…` passed on the unit; re-promoted the same night with the effect told by its FX id, after
  V1.9BC `3bf4c113…` and the octabam test image `OB_K127A` passed; V1.9 and V1.9C not flashed):** SIDECHAIN_COMPRESSOR,
  KYOTI V1.9, V1.9C and V1.9BC. A stock-saved
  COMPRESSOR's KEY 127 is reset to the side-chain defaults where stock's Part load clamps it, before it can become
  KEY T8; the every-frame KEY-8 rule is gone. What was confirmed on the unit (an MKI, V1.9BC and OB_K127A): KEY moved to T8 with
  KGN -64, KBAS OFF and KWID 0.5 no longer snaps; that setting survives a save and reload; a stock-made COMPRESSOR
  still loads KEY OFF. Known trade-off: a stock COMPRESSOR that a KYOTI build from before 2026-12-10 loaded and then
  saved holds KEY T8 / KGN -64 / KBAS OFF / KWID 0.5 and now keeps it; set KEY OFF by hand.
- **PROMOTED FINAL 2026-12-13, MUTED SC KEY = ACTIVE / INACTIVE (the author's word, after the V1.9BC image passed on
  the unit):** KYOTI V1.9, V1.9C and V1.9BC. KYOTI's PERSONALIZE row is `MUTED SC KEY` again, `ACTIVE` (default: a
  muted KEY track still ducks) / `INACTIVE` (it stops on mute or solo-cut), in place of the `MUTED SC KEY DUCKS`
  checkbox; the stored setting is unchanged. What was confirmed on the unit (an MKI, V1.9BC): the row, both values and
  their behaviour. The standalone SIDECHAIN_COMPRESSOR, octabam and Modwerk forms are unchanged.
- **PROMOTED FINAL 2026-12-10, SIDECHAIN_COMPRESSOR idle gate, MON only-3, MUTED SC KEY DUCKS (the author's word,
  after `BC_SCMK5` and `C_SCMK5` passed on the unit):** SIDECHAIN_COMPRESSOR, KYOTI V1.9 and V1.9C (V1.9BC is
  re-pinned with the next BLACKPYRAMIDS_303 promotion). The key tap and MON commit idle while no COMPRESSOR is keyed;
  only `MON` = ON (3) auditions; a stock-saved COMPRESSOR (KEY 127, or the KEY 8 / KGN 0 / KBAS OFF / KWID 0 a
  load leaves) comes up KEY OFF; KYOTI's PERSONALIZE gains `MUTED SC KEY DUCKS` under MUTE MODE (ticked = stock).
  What was confirmed on the unit (an MKI): `BC_SCMK4`/`BC_SCMK5` (V1.9BC): OT DEMO Part 2 T1 FX2 loads KEY OFF, a
  user's T8 is kept, no silent master, the MON label follows the switch, the checkbox (RIGHT ticks, ticked ducks,
  cleared stops on mute or solo-cut, a soloed muted key keeps ducking, survives power-off), every MUTE MODE, BP
  sanity; `C_SCMK5` = V1.9C byte for byte (mainos `429093f2…`): the same plus VARISPEED QUAN's switch, KEY's switch,
  KWID's clip, MUTE MODE row, REC_TRIG_MUTE, the empty-pattern LED, a CLYPS track and pattern load. V1.9
  (`ca522069…`) and the standalone (`33117ec6…`) carry the same SC code, emulator-checked, not flashed as such.
- **PROMOTED FINAL 2026-12-05, CLYPS machine limits, refused loads, Multi re-entry (the author's word, after
  `OBCLYPS12` and `BC_MULTI2` passed on the unit):** CLYPS, KYOTI V1.9C and V1.9BC. In builds with a machine limit
  (V1.9BC, octabam machine modules) a FULL load past it is refused with the machine's message; a card reload's toast,
  header and flash come after its read (a refused one shows the message alone); a waiting load that loses its room
  is cancelled with `T3 LOAD CANCELLED` / `N LOADS CANCELLED` over the machine's message. A Multi brought back keeps
  a member active track, and moves a non-member to the member it was last left on. What was confirmed on the unit (an
  MKI): `OBCLYPS12` (octabam, CLYPS + OCTA303 / WAVE CF / CX OSC): refused / allowed card reloads, waiting loads
  cancelled (one and two), the staged-copy refusal, Multi re-entry; V1.9BC = `BC_MULTI2` byte for byte (mainos
  `62f33ac8…`, syx `123a6a27…`): ONE 303 PER CORE! card refusal, allowed card reload, `T2 LOAD CANCELLED`, an allowed
  waiting load landing, Multi re-entry. CLYPS (`590c59cc…`) and V1.9C (`db09ff4b…`) carry the same Clyps code (no
  machine limit there), route A only (`check_clyps_multi_last`), not flashed as such.
- **PROMOTED FINAL 2026-12-03, CLYPS C2-AG..AI (the author's word, after `OBCLYPS5` passed on the unit):** CLYPS,
  KYOTI V1.9C and V1.9BC. CREATE EMPTY PROJECT (and every other route to stock's empty project) clears the names and
  temp saves; temp saves are never filled for you (TRACK + [NO] says `SAVE FIRST!` until a TRACK + [YES]); SAVE AS NEW
  retakes the originals; a save's retake clears the x marks in an open Clyps view at once; a lone [NO] with the Multi
  showing hides it, a second [NO] closes Clyps. What was confirmed on the unit (an MKI): the octabam form `OBCLYPS5`
  (`CLYPS-BP 5`, `.bin` `e4961bbf…`): new project, SAVE AS NEW, temp saves, [NO] with the Multi. KYOTI V1.9BC (mainos
  `b4e53ac7…` = the emulator-checked `KY18BCC2AI` byte for byte), V1.9C and CLYPS carry the same Clyps code and were
  checked in the emulator (`check_clyps_newproj`, `check_clyps_multi_no`), not flashed as such.
- **PROMOTED FINAL 2026-12-02 (later), VARISPEED rp_bpm (Sam's PR #7, the author's word):** the same seven images.
  On octabam, VARI's gate keeps off only the machines the remix carries; KYOTI has no machine table, so its behaviour
  is unchanged, only its bytes. **Not flashed:** emulator only -- the V1.9BC BLKPYRAMD <-> VARI round trips, Part
  switch and reload byte-identical to the previous final; the VARI entry suite as before on the feature images.
- **PROMOTED FINAL 2026-12-02, VARISPEED octabam#1337 fix (the author's word):** VARISPEED, VARISPEED_EMUS (units
  and feature images), KYOTI V1.9 / V1.9C / V1.9BC. VARISPEED no longer writes over another machine's signature
  (octabam's WAVE / OCTA-303 / CX OSC / DRUMMER / ANALOG BD tracks turned FLEX) and keeps off a signed FLEX track.
  **Not flashed:** checked in the emulator only -- the BLKPYRAMD <-> VARI round trips, Part switch and reload on V1.9BC
  byte-identical to the previous final; the VARISPEED / VARISPEED_EMUS suites as before. On the unit, behaviour differs
  from the previous finals only on a track that carries another machine's signature (an imported octabam project).
- **PROMOTED FINAL 2026-12-01, PURGE SAMPLES fix (the author's word):** KYOTI V1.9 / V1.9C / V1.9BC, CLYPS,
  RELOAD_FROM_PROJECT, VARISPEED_EMUS, BLACKPYRAMIDS_303. Each differs from its previous final only in the 4 bytes of
  PURGE SAMPLES' bank-walk end (`0x400254fa`), which the DRAM loader had moved: PURGE SAMPLES walked off the end of RAM
  and froze. What was confirmed on the unit (an MKI): KYOTI V1.9BC (`.bin` `72036b32…`, mainos `f265cfb3…`), PURGE
  SAMPLES ran on a project and the unit kept working. The other six were checked in the emulator (the walk ends after
  16 banks), not flashed as such. **Check after any build with DRAM code: PURGE SAMPLES on a copy of a project.**
- **PROMOTED FINAL 2026-12-01 (the author's word, after `KY18BCC2AE` passed on the unit):** CLYPS 2 -- CLYPS, KYOTI
  V1.9C and V1.9BC. What was confirmed on the unit (an MKI): KYOTI V1.9BC as `KY18BCC2AE` (mainos `d11cc242…`, the
  final's byte for byte; the name is applied at the wrap): the walk-through below, parts A-P (P emulator only). KYOTI
  V1.9C (`fbe224bc…`) and CLYPS (`9a2aa761…`) carry the same Clyps code and were not flashed as such.
- **PROMOTED FINAL 2026-11-28 (the author's word, after `KY18 RLC2` passed):** RELOAD_FROM_PROJECT (the CLYPS 2 toast
  changes, split out of the clyps2 branch: the toast names the track -- `T3 SEQ` / `M2 FULL`, line 2 `RELOADED FROM
  PROJ` -- the track asked last, no plural) and KYOTI V1.9 (it carries RELOAD). What was confirmed on the unit: KYOTI V1.9
  as `KY18 RLC2` (mainos `fb40d210…`, the final's byte for byte; the name is applied at the wrap), [PTN] / [BANK] + TRACK
  toasts, MIDI side, several TRACKs in one hold. The standalone RELOAD image (`140C_RL`, `.bin` `7c465cdb…`, mainos
  `92f7f2d1…`) carries the same RELOAD code and was not flashed as such.
- **CLYPS 2 full walk-through** (PROMOTED FINAL 2026-12-01 as `C2-AE`, see the bullet above; written for `C2-AC`, parts O
  and P added for `C2-AD` / `C2-AE`; scope `reference/handoffs/CLYPS_2_SCOPE.md`).
  Everything new since the final CLYPS (CL47c). Image A = KYOTI V1.9BC `out/c2ac/OCTATRACK_KYOTI_V1.8BC.bin`
  (`KY18BCC2AC`, sha256 `a58141c9…`; part N = C2-AB / C2-AC, passed on `KY18BCC2AB` 2026-11-30 bar N9-N12 (C2-AC); the
  switch glitch fixed in C2-AA (M passed); earlier: A-G passed on `KY18BCC2-H`, H-K on `KY18BCC2-I`; C2-N timing fixed
  (C2-L / C2-M's whole-Part apply reverted), C2-O no gestures begun outside Clyps -- [FUNC]+[PTN] is stock's arranger, the
  opening chord held blocks [YES] / trigs until either key is let go -- C2-P [FUNC]+[NO] only, C2-Q the Multi FULL fix
  by first-trig republish); image B (part K only) = RELOAD_FROM_PROJECT
  `out/RELOAD_FROM_PROJECT/OCTATRACK_RELOAD_FROM_PROJECT.bin` (`140C_RL`, `7c465cdb…`). A saved project with several
  patterns in bank A, named sequences, T1-T4 with different sequences.
  **A. Jump to an original** ([FUNC] + [PTN] + trig). A1 edit A02, go to A01; hold [FUNC] then [PTN]: header
  `PTN LOAD: ORIGINAL`, the grid = bank A as loaded. Trig 2: A02's slot flashes, its text blinks until CHAIN AFTER, A02
  plays as loaded. A2 the same with [PTN] first. A3 tap [PTN] alone (SELECT PATTERN), then [FUNC] + [PTN] + trig: still the
  original. A4 Direct Jump on: the jump is instant. A5 page to bank B ([BANK] + arrows), [FUNC] + [PTN] + trig: a bank change
  to it as loaded. A6 on the pattern you are on, [FUNC] + [PTN] + its trig: ORIG PTN in place (flash, no message).
  **B. The [YES] gestures: the playing pattern, whatever bank is in view** (back in C2-J). B1 [FUNC] + [PTN] + [YES]: ORIG
  PTN of the playing pattern (in place, flash, no message), also with another bank in view; no Direct Jump toggle.
  B2 [PTN] + [BANK] held: header `PTN LOAD: PROJECT`; + [YES]: the playing pattern from the card (`PATTERN A01` /
  `RELOADED FROM PROJ`), also with another bank in view; + a trig: that pattern of the shown bank from the card.
  B3 [PTN] alone held: `PTN LOAD: CURRENT`; [PTN] + [YES] still toggles Direct Jump.
  **C. The opening chord.** From outside Clyps hold [PTN] + [BANK] (Clyps opens) + a trig, still holding the chord: it
  reloads as in B2 at once and Clyps stays open; + [YES]: the playing pattern from the card, Clyps stays open (C2-AB).
  **D. Card track reloads.** D1 view on T1, [PTN] + T3: no flash, header `T3 LOAD: PROJ TRK SEQ`, toast `T3 SEQ` /
  `RELOADED FROM PROJ`. D2 [BANK] + T1 (the viewed track): flash, `T1 FULL`. D3 hold [PTN], press T2, T3, T4: each press is its own
  reload, with its own toast (`T2 SEQ`, `T3 SEQ`, `T4 SEQ`); [BANK] the same (`T2 FULL` ...). D4 MIDI side: `M2 SEQ`.
  **E. Multi.** Build T1 + T2 ([CUE] + TRACK). E1 hold T1 + [YES]: both temp-saved (`TEMP TRKS SAVED`). E2 edit both, hold T2 +
  [NO]: both back (`TEMP TRKS RELOADED`, `MULTI LOAD: TEMP TRKS`). E3 [PTN] + T1: both from the card (`TRK SEQS`). E4 [PTN] + T5 or
  [BANK] + T5 (not a member): nothing, as T5 + [YES] / [NO] (C2-I). E5 loads / ORIG on all members as before. E6 without a Multi, hold T1 + T2 + [YES]: `TEMP TRKS
  SAVED`.
  **F. Temp toasts.** One track: `T3 TEMP SAVED` / `T3 TEMP RELOADED` (`M2 ...` on MIDI), inside and outside Clyps; after the
  reload the active pattern's slot reads `TEMP TRK` (C2-I).
  **G. Undo / redo** ([FUNC] + [NO]). G1 right after opening Clyps: `NOTHING TO UNDO`. G2 a slot load on T1, then [FUNC] +
  [NO]: `UNDO LOAD`, T1 back exactly, its box back; again: `REDO LOAD`, the load back; again: `UNDO LOAD` (it toggles). G3 the
  same after a FULL load (the sound back), an ORIG, a temp reload, a card track reload, ORIG PTN, and a Multi load (every
  member back). G4 load a slot, then re-fire the same slot (nothing changes): [FUNC] + [NO] still undoes the first load. G5
  playing, Direct Jump off and on: the undo / redo lands legato on the next step, no restart. G6 a load, then a pattern change
  that is not a Clyps pattern load (a chain, a program change; a Clyps pattern load is an undo point itself, part N), then
  [FUNC] + [NO]: `NOTHING TO UNDO`. G7 a load, close Clyps, open it: `NOTHING TO UNDO`.
  G8 an undo, then a new load: [FUNC] + [NO] undoes the new load.
  **H. Names** (outside or inside Clyps). H1 GRID REC on: name T1's sequence (in Clyps [FUNC] + [BANK]), [FUNC] + REC on T1
  (copy), go to T2, [FUNC] + STOP (paste): T2 shows T1's name; [FUNC] + STOP again (undo): T2's old name back; again: pasted.
  H2 [FUNC] + PLAY on T2 (clear): no name; again (undo): back. H3 GRID REC off: copy a pattern, paste it on another: its 16
  names come along, **and every other pattern's names and every temp save are still there** (the job-5 fix: CL47c wiped
  them); undo: the old names back; clear the pattern: no names, its slot reads `---` at once; undo: back.
  After a paste or a clear, [FUNC] + [NO]: `NOTHING TO UNDO` (C2-K). [FUNC] + PLAY, then any Clyps key ([FUNC] + [PTN],
  [FUNC] + [BANK], an arrow, a trig), then [FUNC] + PLAY: `CLEAR PATTERN` again, not its undo (C2-K). H4 after a clear, ORIG of that track brings the
  name as loaded; a card reload the name as saved. H5 load a named slot on A01 and A03 (both from A05), rename A05: both
  slots show the new name at once.
  **I. Arrows and LEDs.** I1 open Clyps: the arrows show at once, on T1's box (or its own slot); nothing hides them (a load, ORIG,
  a reload, a pattern landing, the chord held). I2 a load of another slot leaves them where they are. I3 LEDs: the pattern you are
  on solid red; the box dim red, steady; the arrows yellow; the arrows on the box or on your pattern: red with a short yellow
  flick, in time with stock's flashing locked trigs (a p-locked trig on screen flashes at the same moment); a cued slot
  yellow / off, its text blinking with it. I4 T2 and back: T1's arrows where you left them.
  **M. Multi FULL + pattern reloads** (C2-Q, the author's report; also stock picks and Direct Jump jumps after FULL loads). Reload the project, play A01; Multi T1-T4;
  [CUE] + [FUNC] + trig 11 (FULL); page to bank B, [FUNC] + [PTN] + trig 1 (B01 as loaded): lands right; page back to A,
  [FUNC] + [PTN] + trig 3: A03 lands with every track's sequence AND sound as loaded, from its first steps; then trig 5
  the same. Again with [PTN] + [BANK] + trig (the card), and with Direct Jump on.
  **N. Cancel and pattern undo** (C2-AB / C2-AC; OT DEMO: A01 Part 1, A05 Part 2, A11 Part 3; T1 active; running on A01,
  Direct Jump off unless said). N1 [PTN] + [BANK] held: the arrows move the box, the bank stays; [BANK] alone + arrows
  pages. N2 trig 11 (cued), [FUNC] + [NO]: `CUE CANCELLED`, T1 unchanged. N3 a Multi T1 + T2, trig 11, [FUNC] + [NO]:
  `CUES CANCELLED`. N4 [PTN] + trig 5 (cued), [FUNC] + [NO]: `CUE CANCELLED`, still A01. N5 an unsaved audible edit on
  A05; [PTN] + [BANK] + trig 5 (cued), [FUNC] + [NO]: `CUE CANCELLED`; A05 still has the edit. N6 [FUNC] + [PTN] + trig 5
  (cued), [FUNC] + [NO]: the same. N7 nothing cued, Direct Jump on, or stopped: [FUNC] + [NO] = undo / redo, never a
  cancel. N8 slot 10 then slot 11 on T1 (both landed), trig 13 (cued), [FUNC] + [NO]: `CUE CANCELLED`; [FUNC] + [NO]:
  `UNDO LOAD`, T1 = slot 10; again: `REDO LOAD`, slot 11. N9 (C2-AC) slot 11 cued, the trig of the slot T1 plays:
  `CUE CANCELLED`; again: no toast. N10 (C2-AC) a Multi's cue, the trig they play: `CUES CANCELLED`. N11 (C2-AC) [PTN] +
  trig 5 (cued), [PTN] + trig 1: `CUE CANCELLED`, still A01. N12 (C2-AC) A05 edited, [PTN] + [BANK] + trig 5 (cued),
  [PTN] + trig 1: `CUE CANCELLED`, A05 keeps the edit. N13 a card load of A05 lands: [FUNC] + [NO] `UNDO LOAD` -- back to
  A01, A05 as before (its edit); again `REDO LOAD` -- A05 from the card; again `UNDO LOAD`. N14 the same with [FUNC] +
  [PTN] + trig 5 (original), [PTN] + trig 5 (current), and [BANK] + bank + pattern. N15 an undo of a switch cued: [FUNC] +
  [NO] again before it lands: `CUE CANCELLED`, still on A05; the next [FUNC] + [NO] undoes it again. N16 A05 on another
  Part than the card's (T1 AMP VOL down on Part 2, A05 set to Part 3): the card load of A05 cancelled, or landed and
  undone: A05 on Part 3 again, Part 2's lowered volume still there.
  **O. C2-AD / C2-AE** (passed on `KY18BCC2AD` 2026-11-30 and `KY18BCC2AE` `fc35a164…` / `a5d5234d…` 2026-11-30 --
  2026-12-01, MKI). O1 (C2-AD) a Multi T1 + T2 on slot 10, T2's arrows on 11; trig 11 (both cued), the trig of slot 10:
  `CUES CANCELLED`, neither lands later. O2 a card pattern reload ([PTN] + [BANK] + trig / [YES]): no message, the slot
  flashes, header `PTN LOAD: PROJECT`. O3 temp reload / undo of another track: no slot flash for it. O4 [TRACK] + [YES]:
  header `T1 SAVE: TEMP TRK` (a Multi: `MULTI SAVE: TEMP TRKS`). O5 [PTN] / [BANK] + TRACK 3 held long: the active track
  stays. O6 Direct Jump on, a FULL load: the new sound from its first trig (the C2-AA rule, every legato FULL landing).
  O7 [FUNC] + [BANK] opens the naming window; [NO] closes it, a second [NO] closes Clyps.
  **P. MKII** (emulator only; the author's unit is an MKI). [ARR] and [FUNC] + [ARR] do nothing while Clyps is open
  (gate `diag_clyps_ui.py` section k, MKII keymap + MKI control, all three images); [PROJ], [PART], [MIX], [AED] open
  their stock windows over Clyps (the author's call); with the arranger on, [PTN] + [BANK] is stock's on both models.
  **R. Regression (CL47c, briefly).** R1 slot loads SEQ / FULL (trig, arrows + [YES], [FUNC]), cued with Direct Jump off,
  legato on; ORIG / ORIG FULL with the active pattern's trig. R2 a cued load: its slot blinks, picking what plays cancels
  it. R3 [PTN] + trig picks a pattern, Clyps stays; [BANK] + arrows pages; [BANK] + bank + pattern. R4 peek: hold AMP, turn
  a knob, release: the view back as it was. R5 rename ([FUNC] + [BANK]); SAVE PROJECT, RELOAD PROJECT: names, x marks and
  originals as saved. R6 a Multi of 3 tracks, [CUE] + trig, [NO] ends it, [NO] closes. R7 [FUNC] + [CUE] does nothing in
  Clyps. R8 power-cycle: the loads are still there, temp saves / undo gone.
  **K. Standalone RELOAD FROM PROJECT** (image B). [PTN] + T3: toast `T3 SEQ` / `RELOADED FROM PROJ`; [BANK] + T3: `T3 FULL`;
  hold [PTN], press T2 + T4 before it lands: the toast names the track pressed last; [BANK] + several: the same; MIDI side
  `M2 ...`.
- **PROMOTED FINAL 2026-11-25 (the author's word, 2026-11-24, after `KY18BCCLBH` passed every test):** CLYPS (CL47c),
  BLACKPYRAMIDS_303 (the machine-list silence and the switch-away blip fixed) and KYOTI V1.9 / V1.9C / V1.9BC. The
  finals' mainos are the tested builds' byte for byte (the OS VERSION is applied at the wrap): KYOTI V1.9BC
  (`KYOTI1.8BC`) = the flashed `KY18BCCLBH`; KYOTI V1.9C (`KYOTI 1.8C`) and CLYPS (`CLYPS V1.0`) = `KY18C CLBH` /
  `CLYPS CLBH` (emulator-gated, not flashed as such: the same Clyps code); KYOTI V1.9 (`KYOTI V1.8`) = `KY18 RC2`
  (not flashed as such; nothing it contains changed since); BLACKPYRAMIDS_303 (`140C_BP303`): its two fixes
  confirmed inside V1.9BC (RC2, the CLB test images, `KY18BCCLBH`), this image not flashed as such. Pins: NOTES
  2026-11-25 (`promote-1125`).
- **PROMOTED FINAL 2026-11-20 (from RC1 / RC2, the author's word):** VARISPEED VRG3, VARISPEED_EMUS (VEMG4 code),
  ERASE_EMPTY_TRIGLESS_LOCKS on MIDI tracks, EMPTY_PATTERN_LED_FIX's `[BANK]` change (BATCH_BUGFIXES), and every
  other feature image that carries the fixes (MUTE_MODES, QUANTIZE_LIVE_REC_TOGGLE, SIDECHAIN_COMPRESSOR,
  RELOAD_FROM_PROJECT, DIRECT_JUMP_KYOTI, REC_TRIG_MUTE: their units unchanged, only the fix bytes). The finals'
  mainos are the RC builds' (the OS VERSION is applied at the wrap): they read `140C_VARI1`, `140C_VEM11`, `140C_TL`,
  `140C_FIXES`, `140C_MM`, `140C_QLR`, `140C_SC`, `140C_RL`, `140C_KDJ7`, `140C_RTM`. What backs them: RC1's
  `140CVEMRC1` (every item; = the VARISPEED_EMUS final's mainos), `KY18BC RC1` / `KY18C RC1` (VARISPEED, the LED matrix,
  `[BANK]` held) and `KY18BC RC2` (ERASE on MIDI and audio tracks), all passed on the author's MKI. Not flashed as
  these images: VARISPEED (`140C_VRRC1` skipped), ERASE, BATCH_BUGFIXES and the six other feature images. **Not
  promoted that day:** BLACKPYRAMIDS_303, CLYPS, KYOTI V1.9 / V1.9C / V1.9BC (promoted 2026-11-25, above). Pins: NOTES 2026-11-20 (`promote-1120`).
- **RELEASE CANDIDATE RC3** (WIP, NOT promoted, NOT flashed; branch `release-1119` `0c465ee`, NOTES 2026-11-20 cont.).
  RC2 + one BLACKPYRAMIDS_303 fix: a track that stops being a BLKPYRAMD (chooser, SRC SETUP, a page paste, the net) no
  longer plays a blip of its FLEX sample (a short fast loop) until its next trig. Only `KY18BC RC3` changes for the
  flash: `out/rc3/OCTATRACK_OS1.40C_KYOTI_V1.8BC.syx` (syx `e28985dc…`, mainos `a3862c2c…`); `140C_BPRC3` (syx
  `6b68a619…`) carries the same control.c, no flash needed. KY18 / KY18C / ERASE are RC2's.
  1. Sequencer running, a track with samples in its FLEX and STATIC slots: BLKPYRAMD -> FLEX, -> STATIC, -> NEIGHBOR,
     -> THRU, each from the chooser: no blip at the switch; the new machine plays normally from the track's next trig.
  2. FLEX / STATIC / NEIGHBOR -> BLKPYRAMD: no blip, the voice sounds (RC2 item 1.1-1.4 again, briefly).
  3. A cued Part switch with a BLKPYRAMD carrying a note into a Part where that track is FLEX: the note rings over the
     change, then FLEX plays from its first trig; `ONE 303 PER CORE!` on a second one on T1-4.
  Report pass / fail with OS VERSION `KY18BC RC3`.
- **RELEASE CANDIDATE RC2** (WIP, NOT promoted, NOT flashed; branch `release-1119`, NOTES 2026-11-20). RC1 + two fixes
  from RC1's flashes 1-2 (the author's MKI, 2026-11-20: every other item passed): BLACKPYRAMIDS_303 -- a BLKPYRAMD chosen on
  a FLEX track played FLEX's live values (silent / ~-20 dB) until a machine change with a trig between, PLAY or a Part
  change (pre-existing, also in the FINAL); ERASE_EMPTY_TRIGLESS_LOCKS -- MIDI tracks too (it only ever covered audio).
  Files in the release worktree's `out/rc2/` (`SHA256SUMS` there):

  | flash | file | OS VERSION | syx sha256 |
  |---|---|---|---|
  | **1** | `OCTATRACK_OS1.40C_KYOTI_V1.8BC.syx` | `KY18BC RC2` | `12f33b35…` |
  | **2** | RC1's `OCTATRACK_OS1.40C_VARISPEED_EMUS.syx` (`out/rc1/`, unchanged) | `140CVEMRC1` | `bbb2c863…` |
  | (3, optional) | RC1's `OCTATRACK_OS1.40C_VARISPEED.syx` (`out/rc1/`, unchanged) | `140C_VRRC1` | `f752032d…` |
  | not needed | `KYOTI_V1.8C` `KY18C RC2` (`fc8588a5…`), `KYOTI_V1.8` `KY18 RC2` (`07ac9bca…`), `ERASE_EMPTY_TRIGLESS_LOCKS` `140C_ERRC2` (`6025364b…`), `BLACKPYRAMIDS_303` `140C_BPRC2` (`66e6f0ae…`) | | |

  KY18C / KY18 RC2 and the ERASE image differ from RC1 only in ERASE's 279 bytes, which flash 1 carries; KY18BC RC2 =
  a clean build of the BP fix (`278b05e`) + those 279 bytes; the BLACKPYRAMIDS_303 image carries the same control.c.

  **Flash 1 -- `KY18BC RC2`.**
  1. **BLKPYRAMD from the chooser** (sequencer playing, trigs on the track; T1-4 and T5-8, so both cores):
     1. a FLEX track with TSTR `OFF` -> `BLKPYRAMD`: sounds at full level from its first note; again from a FLEX track on
        `VARI` and from one on `BEAT`;
     2. STATIC -> `BLKPYRAMD`: sounds (as RC1);
     3. `BLKPYRAMD` -> `NEIGHBOR` -> `BLKPYRAMD` quickly (no trig between), and again via `THRU`: sounds right away;
     4. `BLKPYRAMD` -> `FLEX`: the FLEX track plays its own sample settings at once (not a 303-ish level / pitch);
     5. 1 and 4 on a pattern in a bank other than A;
     6. a BLKPYRAMD playing in Part 1 with notes held over the bar line, Part 2 with a BLKPYRAMD on another track of the
        same core: cue the Part switch -- the outgoing note rings over the change, the incoming one takes over at its
        first trig (the BLACKPYRAMIDS_303 FINAL's Part-change behaviour, unchanged).
  2. **ERASE on MIDI tracks** (LIVE REC: `[REC]`+`[PLAY]`, then hold `[NO]` and turn the knob, or `[NO]`+trig):
     1. a MIDI trigless lock with one locked value (NOTE or a CC), erase it: the step goes dark;
     2. two locked values: erase one -> still lit; erase the other -> dark;
     3. a `[FUNC]`+trig trigless lock with nothing locked, erase a never-locked value as the playhead passes: stays;
     4. a MIDI note trig with a lock, and a trigless trig with a lock: erasing the lock leaves the trig;
     5. the same 1 and 3 on an audio track (regression), and on a BLKPYRAMD track (left alone, as before).
  3. **Smoke:** OS VERSION `KY18BC RC2`; one VARI track (1.1 / 1.2 of RC1); LED rows 2 and 5 under `[BANK]`; a Clyps
     load; a DIRECT JUMP; `ONE 303 PER CORE!` on a second BLKPYRAMD on T1-4. Power-cycle at the end.

  **Flash 2 -- `140CVEMRC1`** and **(3, optional) `140C_VRRC1`:** RC1's flash 3 / flash 4 items below, unchanged.
  **Results (the author's MKI, 2026-11-20):** RC1 flashes 1-2 (`KY18BC RC1`, `KY18C RC1`): every item passed except the
  BLKPYRAMD chooser silence and ERASE on MIDI (the two RC2 fixes). `140CVEMRC1`: every item passed. `140C_VRRC1` not
  flashed (the author's call: VARISPEED's code is the same as in KYOTI and VARISPEED_EMUS, both passed). `KY18BC RC2`
  (2026-11-20): every item passed. Noted: a BLKPYRAMD tie does not carry over a change with DIRECT JUMP on (stock cued
  changes carry) -- as designed so far (tie_xfer: cued pattern boundary only; a Clyps load never carries either; the
  same on FINAL V1.8BC and RC1 in ot_emu, out/bpsilent/ties/), not an RC2 regression.

  Report each item pass / fail with the image's OS VERSION.
- **RELEASE CANDIDATE RC1** (WIP, NOT promoted, NOT flashed; branch `release-1119`, NOTES 2026-11-19 (`release-1119`)).
  One release: VARISPEED VRG3 (its own track bytes beside BLACKPYRAMIDS_303, QUAN enters VARI at 1/1, the
  QUAN memory across a save, the migration of older projects, a held VARI note keeps its speed through a Part
  switch) **+** EMPTY_PATTERN_LED_FIX's `[BANK]` trigless-lock change. Every other feature is byte-for-byte its
  FINAL. Files (all in the release worktree's `out/rc1/`, also in `out/KYOTI/`, `out/VARISPEED_EMUS/`, …):

  | flash | file | OS VERSION | syx sha256 |
  |---|---|---|---|
  | **1** | `OCTATRACK_OS1.40C_KYOTI_V1.8BC.syx` | `KY18BC RC1` | `0a8e18c7…` |
  | **2** | `OCTATRACK_OS1.40C_KYOTI_V1.8C.syx` | `KY18C RC1` | `281b10fa…` |
  | **3** | `OCTATRACK_OS1.40C_VARISPEED_EMUS.syx` | `140CVEMRC1` | `bbb2c863…` |
  | (4, optional) | `OCTATRACK_OS1.40C_VARISPEED.syx` | `140C_VRRC1` | `f752032d…` |
  | not needed | `OCTATRACK_OS1.40C_KYOTI_V1.8.syx` `KY18 RC1` (`4edb7163…`), `OCTATRACK_OS1.40C_BATCH_BUGFIXES.syx` `140CFIXRC1` (`283a1d29…`) | | |

  KYOTI V1.9 differs from V1.9C only by RELOAD in Clyps' place (RELOAD: emulator PASS, line for line as the FINAL);
  the LED predicate is the same 318 bytes in every image, and VARISPEED's code the same as in KYOTI. Before flash 1,
  **save a project on the FINAL V1.8BC (or V1.8C) you run now** with: T1 STATIC on `VARI`, QUAN `3/2`, its PTCH
  `+12` before VARI; T2 off VARI (PTCH `-5`); T5 a BLKPYRAMD with knobs you will recognise; T6 STATIC that used to be
  a BLKPYRAMD, now on `VARI`. It is item 1.3's migration test. Power-cycle once after each flash.

  **Flash 1 — `KY18BC RC1`** (the full walk-through).
  1. **VARISPEED, on a STATIC and on a FLEX track.**
     1. TSTR to `VARI` on a track with PTCH `+12` (and one with `-5`): QUAN reads `1/1`; back to `BEAT`: PTCH
        `+12` / `-5`. An AUTO track whose sample's ATTR TIMESTRETCH is `VARI`: `1/1`.
     2. **QUAN memory:** on VARI set `3/2`, TSTR `BEAT`, back to `VARI`: `3/2`. Again `3/2` -> `BEAT`, SAVE PROJECT,
        power off and on (or RELOAD PROJECT), back to `VARI`: `3/2`, and `BEAT` still gives PTCH `+12`. A Part
        where that track is on VARI and back: each Part shows its own.
     3. **The project saved on FINAL** (above) loads: T1 on VARI at `3/2`, `BEAT` gives `+12`, back to `VARI`:
        `3/2`; T2 enters VARI at `1/1` (an old build's memory off VARI is not kept); T5 is the same BLKPYRAMD with
        its knobs; T6 `BEAT` gives the PTCH you had, and choosing BLKPYRAMD on T6 again shows the knobs it had
        (FINAL brought defaults).
     4. **Speed through a Part switch:** Part 1 T5/T6 `VARI` on a loop whose ATTR TEMPO differs from the project's,
        notes held over the bar line; Part 2 TSTR `OFF`, trigs from step 9. Cue pattern 2: the held notes keep their
        VARI speed through the downbeat and change at their step-9 trigs. The same cue into another bank: nothing
        changes before the downbeat. PLAY on a project of VARI tracks: the first note plays VARI.
  2. **BLKPYRAMD beside VARI** (each on a STATIC and a FLEX track where it applies):
     1. FLEX on `VARI` (QUAN `3/2`, PTCH `+12`) -> machine chooser `BLKPYRAMD` -> back to FLEX: TSTR `VARI`, QUAN
        `3/2`; `BEAT`: PTCH `+12` (FINAL: TSTR `OFF`, PTCH lost).
     2. STATIC on `VARI` (PTCH `+12`) -> `BLKPYRAMD` -> `STATIC` -> `BEAT`: `+12` (FINAL: `+16`). Also: open the
        chooser on a STATIC VARI track, cursor on the BLKPYRAMD row, turn a knob, `[NO]`, `BEAT`: `+12`.
     3. A track that has been a BLKPYRAMD -> `STATIC` -> TSTR `VARI`: QUAN `1/1` (FINAL: `5/4`); SAVE / RELOAD
        keeps it.
     4. A real BLKPYRAMD (any VOL, also VOL `4`), the audio editor's ATTR TIMESTRETCH changed on that slot's STATIC
        sample: it stays a BLKPYRAMD with its knobs; no BLKPYRAMD appears on another track.
     5. **THRU / NEIGHBOR pages** (where VARISPEED now keeps its bytes): on a VARI track (PTCH `+12`) switch to THRU
        and NEIGHBOR, turn every knob of their SRC and SRC SETUP pages, paste another track's THRU page, back to the
        old machine, `BEAT`: `+12`. THRU still passes its inputs.
  3. **Pattern LEDs** — a new project's empty bank B; place a trigless lock with GRID REC (`[FUNC]` + trig until it
     shows as a trigless lock, not a trigless trig):

     | # | pattern 1 of the empty bank holds only… | `[PTN]` | `[BANK]` |
     |---|---|---|---|
     | 1 | an audio trigless lock, nothing locked | off | off |
     | 2 | the same step with one parameter locked (hold the trig, turn FILTER FREQ) | lit | **lit** (new) |
     | 3 | that trigless lock removed again (GRID REC: press its trig) | off | off |
     | 4 | a MIDI-track trigless lock, nothing locked | off | off |
     | 5 | a MIDI-track trigless lock with a locked NOTE or CC value | lit | **lit** (new) |
     | 6 | a trigless trig (one `[FUNC]` + trig), audio or MIDI | lit | lit (as stock) |
     | 7 | the pattern from 5, then LIVE REC `[NO]` + `[TRACK]` on that MIDI track until the playhead has passed | off | off |
     | 8 | case 2 in pattern 16 instead of pattern 1 | lit | lit |

     In 7 note whether the trig row still shows a trigless lock on that step (stock keeps the MIDI flag; it must
     stay dark). **`[BANK]` held:** sequencer playing, a few banks holding trigless-lock-only patterns: hold
     `[BANK]` ~10 s: grid and controls responsive, timing steady (emulator: +0.5 % on real content, +2 % worst).
  4. **V1.9BC smoke:** OS VERSION `KY18BC RC1`; a BLKPYRAMD on T2 and on T6 plays, a second on T1–T4 is refused
     (`ONE 303 PER CORE!`); FX2 chooser has no PLATE / SPRING REV, DARK REV rings; a Clyps load (plain and FULL)
     plays at its landing; a DIRECT JUMP between two Parts lands in time; MUTE MODE DT-T on the BLKPYRAMD track;
     a keyed COMPRESSOR ducks. Power-cycle at the end.

  **Flash 2 — `KY18C RC1`** (smoke, ~10 min): OS VERSION; item 1.1 and 1.2 on one track; the project saved on
  FINAL V1.8C (T1 VARI `3/2`, PTCH `+12`) loads at `3/2`, `BEAT` gives `+12`; LED items 2 and 5 under `[BANK]` and
  the `[BANK]`-held check; Clyps: a plain and a FULL load, a `[CUE]` group; DIRECT JUMP on (hold `[PTN]`, `[YES]`),
  a jump lands in time, a restart (STOP / PLAY) then a jump; MUTE MODE and SIDE-CHAIN as usual.

  **Flash 3 — `140CVEMRC1`** (VARISPEED_EMUS): items 1.1–1.4 here, plus: entering VARI gives EMUS `OT` unless the
  track had another EMUS when it last left VARI (S950 -> `BEAT` -> SAVE / reload -> `VARI`: `S950`); a project
  saved on the FINAL VARISPEED_EMUS (`140C_VEM11`) with a track on VARI (QUAN `3/2`, EMUS `SP12`): loads as it was.
  The VEM11 guard as before (four VARI tracks on S950 / SP12 and a cued Part switch: the toast, no crackle). The
  bug fixes moved in this image (the LED predicate to DRAM, MIDI_PLAYS_FREE_FIX's step code to another cave
  address): LED items 2 and 5, `[BANK]` held; a PLAYS FREE MIDI track with trig quantize DIRECT and notes on steps
  1 and 2: a manual trig keeps it running.

  **(Flash 4, optional — `140C_VRRC1`):** items 1.1–1.3 (the same code as in KYOTI, its UI part in the classic cave
  instead of DRAM) and LED item 2.

  Report each item pass / fail with the image's OS VERSION. Nothing here changes RELOAD, DIRECT JUMP, MUTE_MODES,
  SIDE-CHAIN, QLR, ERASE, REC_TRIG_MUTE or the BLKPYRAMD voice itself (their bytes are their FINAL's).
- **KYOTI V1.8BC walk-through** (FINAL 2026-11-19; `out/KYOTI/OCTATRACK_OS1.40C_KYOTI_V1.8BC.syx`, `python3
  tools/build_kyoti.py --clyps-bp`). **Results (the author's MKI):** the first image (mainos `b3df2058…`, syx
  `48d10402…`, 2026-11-18): items 1-10 pass, and of the BLACKPYRAMIDS_303 checks below TRACK PASTE (refused /
  allowed), the stale signature, Part changes and the idle feel pass; B4 (UNDO bringing a second one back) cannot
  be reached from the panel (selecting another track turns `[FUNC]` + PASTE back into PASTE TRACK); a project with
  two on a core was not tried (the author's choice). Seen once, not reproduced (by the author or in ot_emu): after
  pasting a BLKPYRAMD track into another Part's pattern, the sequencer would not advance from step 1 on PLAY.
  Found: a Flex SRC page pasted onto a BLKPYRAMD track left it a BLKPYRAMD with Flex's numbers (VOL 0 ...): fixed,
  item 11. That build (mainos `4c7fb0fe…`, syx `25bd7a24…`) flashed 2026-11-19: item 11 as intended. Then, in the
  octabam form (OCTABAM40-43, the same BLACKPYRAMIDS_303 runtime, remixes/test/blackpyramids-303), 2026-11-19:
  OCTABAM40 all pass but a quiet pop at a cued Part switch into a Part whose BLKPYRAMD is on another track with no
  trig on step 1, and the outgoing last-step note silent (fixed: item 12); OCTABAM41 all pass, and a note tied to
  the end of a pattern was cut at a change to a pattern starting with ties (fixed: item 13); OCTABAM42 the ties
  carry, but the first note after a load (or into another Part) was a blip / cut short (fixed: item 14);
  OCTABAM43 (syx `92801b0f…`) all pass. The FINAL (mainos `0704647c…`, syx `32c3f8ce…`) is that code, not
  flashed as this image.
  OCTABAM44 (syx `876a2cc4…`, BLACKPYRAMIDS_303 + VARISPEED, remixes test/bp-varispeed), 2026-11-27: all pass, with
  the VARI round trips, but item 12 with BLKPYRAMD on T3 in Part 1 and T2 in Part 2: the outgoing last step lost
  from the second switch on (fixed: item 15); OCTABAM45 (syx `38636b41…`), 2026-11-28: all pass (items 12, 13 and
  15 back and forth). The BLACKPYRAMIDS_303 FINAL of 2026-11-28 is that runtime, not flashed as this image.
  KYOTI V1.8C plus BLACKPYRAMIDS_303;
  SPRING REV **and PLATE REV** are given up for the voice and SIDE-CHAIN's DSP code. Run V1.8C's own checks
  (Clyps, DIRECT JUMP, MUTE MODE, SIDE-CHAIN, QUANTIZE LIVE REC, REC TRIG MUTE, VARISPEED) as usual, then:
  1. **Boot + version:** OS VERSION `KYOTI1.8BC`. Power-cycle once, then again at the end of the session.
  2. **The voice on each core:** BLKPYRAMD on T2 (core 1) and on T6 (core 0), a line with notes, an ACC p-lock
     (accent), a slide trig, a trigless lock and a trigless trig after a note (both tie): each sounds as on
     `140C_BP303`. A second BLKPYRAMD on T1–T4 is refused (`ONE 303 PER CORE!`). Turn every knob of both pages.
  3. **The FX2 chooser:** no PLATE REV and no SPRING REV (13 entries: NONE … DELAY, DARK REV). DARK REV on T1 and
     on T5 FX2 rings as on stock (long DECAY), also with a BLKPYRAMD and a keyed COMPRESSOR playing. A project
     saved with PLATE REV or SPRING REV on a track loads that FX2 as NONE (no knobs, NONE in the name field).
  4. **SIDE-CHAIN:** COMPRESSOR keyed from the same core and from the other core (e.g. T2 keyed by T1 and by T5;
     T6 keyed by T5 and by T1): it ducks; MON lets you hear the key; KBAS / KWID sweep. Key a COMPRESSOR **from a
     BLKPYRAMD track** (KEY = T6 with T6 a BLKPYRAMD) and put a COMPRESSOR **on** a BLKPYRAMD track keyed by a
     kick: both duck. No crackle with a BLKPYRAMD on each core and keyed COMPRESSORs running (core 0: a square
     voice, WAVE 127, under a heavy FX stack is the risky case; see NOTES 2026-11-17).
  5. **MUTE MODE on a BLKPYRAMD track, each mode** (PERSONALIZE → MUTE MODE): mute the BLKPYRAMD track while its
     line plays. OT: silent at once. OTFX: dry cut, FX tail rings. OTFX-T: the note fades with the AMP release, FX
     tail rings, no new notes. **DT-T: the sounding note finishes, then no new note sounds while muted** (this
     image's fix; before it, a muted BLKPYRAMD track kept playing in DT-T). Unmute: the line comes back on its next
     note. Also SOLO another track (the BLKPYRAMD track silenced) in DT-T: no notes.
  6. **ERASE_EMPTY_TRIGLESS_LOCKS:** on a BLKPYRAMD track, a trigless lock with a CUT lock after a note (a tie):
     LIVE-erase the CUT lock ([NO] + CUT while live recording): the trigless lock **stays lit and the tie still
     holds**. The same on a Flex/Static track: the emptied trigless lock **disappears** from the trig row, as before.
  7. **Clyps with a BLKPYRAMD track:** a FULL load ([FUNC] + trig) of a slot whose track is BLKPYRAMD onto a Flex
     track, and a FULL load of a Flex slot onto the BLKPYRAMD track: the machine changes with the load (BLKPYRAMD ↔
     Flex) and plays at the landing; a plain (sequence-only) load leaves the machine alone; ORIG restores. A FULL
     load that would put a second BLKPYRAMD on one core is refused: item 10.
  8. **DIRECT JUMP with a BLKPYRAMD track:** BLKPYRAMD on T2 in Part 1 only; jump (DIRECT JUMP ON) between a
     pattern on Part 1 and one on Part 2 and back: T2 changes machine at its first sounding trig after the jump,
     the voice stops / starts cleanly, in time.
  9. **Project round trip:** SAVE PROJECT, power cycle, LOAD PROJECT: the BLKPYRAMD tracks and their knobs come
     back; a jump, a Clyps load and a MUTE MODE change still behave.
  10. **One BLKPYRAMD per core on every path** (2026-11-17 rebuild). The BLACKPYRAMIDS_303 checks below
     (`140C_BP1PC`: TRACK PASTE T1->T3 refused and T1->T5 allowed, the stale signature, a project with two on a
     core) on this image too, then Clyps (every refusal shows `ONE 303 PER CORE!` once, and nothing changes):
     - BLKPYRAMD on T1 of the playing pattern's Part. Another pattern on another Part with a BLKPYRAMD on T2 and
       on T5. In Clyps on T2, `[FUNC]` + that pattern's trig (TRK FULL): refused; T2 keeps its sequence and its
       machine, no load flash. Without `[FUNC]` (TRK SEQ): the sequence loads as always.
     - A `[CUE]` group T2 + T5, then hold `[CUE]`, hold `[FUNC]`, press that trig: refused **whole** -- T5 does not
       load either, although alone it would.
     - T5 alone, `[FUNC]` + that trig: it **lands** (core 0 has none): T5 becomes a BLKPYRAMD and plays.
     - Temp reload: TRACK 5 + `[YES]` with T5 a BLKPYRAMD; set T5 to Flex and make T6 a BLKPYRAMD; TRACK 5 +
       `[NO]`: refused, no `TEMP TRK RELOADED`, T5 stays Flex.
     - Not tried in the emulator, check here: ORIG TRK FULL / ORIG PTN+PART and a card reload (`[BANK]` +
       `[TRACK]`, `[PTN]` + `[BANK]` + trig) that would bring a second one back onto a core: refused the same way.
     - Playing: a FULL load cued while running that would clash is refused at the press, not at the landing.
  11. **SRC page copy / paste keeps the machine** (2026-11-18): copy a Flex track's SRC page, paste it onto a
     BLKPYRAMD track: it becomes that Flex track's settings on a **Flex** track (FLEX shown, the pasted values);
     `[FUNC]` + PASTE again (UNDO): the BLKPYRAMD comes back with its knobs. A Static page pasted onto it: Static
     with the pasted values. Copy a BLKPYRAMD track's SRC page and paste it onto a Flex track on the other core:
     a BLKPYRAMD with the same knobs; onto a track on its own core: refused with `ONE 303 PER CORE!`, nothing
     changes.
  12. **A cued Part switch carries the voice:** Part 1 with a BLKPYRAMD on T2 playing a note every step, Part 2
     with a BLKPYRAMD on T3 whose first trig is not on step 1 (also the reverse, T4 into T2): no pop; Part 1's
     last-step note sounds and rings over the change; T3 takes the voice at its first trig. The same with no
     BLKPYRAMD in Part 2: the last note rings out.
  13. **Ties across a pattern change:** a note tied to the end of a pattern, then a pattern (same Part) starting
     with trigless locks: the note holds on, no retrigger. The next pattern starting with a note: that note
     plays. Starting with nothing: the note ends in the last step.
  14. **The first note's GATE:** LOAD PROJECT, PLAY: the first note is full length, not a blip. A switch into a
     Part with another GATE (BLKPYRAMD on the same track in both): the first step already has the new GATE.
  15. **Back and forth:** item 12's Parts with BLKPYRAMD on T3 in Part 1 and T2 in Part 2 (each other track
     FLEX, no trigs), then T2 / T3 swapped; the incoming track's first trig on step 1, then on step 5. Cue the two
     patterns back and forth, at least four switches: at every switch the outgoing step 16 plays, the incoming
     note comes on its own first trig, no pop.

- **KYOTI V1.7 walk-through** (FINAL 2026-11-02, flashed: all of it passed; `out/KYOTI/OCTATRACK_OS1.40C_KYOTI_V1.7.syx`).
  V1.6's features unchanged; only addresses move (NOTES 2026-11-01).
  1. A track with FX2 = DELAY at its defaults (BASE 0, WDTH 127), FB up: the repeats stay as bright as on
     stock 1.40C. On V1.6 they were low-passed around 5 kHz and darkened with every repeat.
  2. Sweep BASE and WDTH: the tone moves smoothly; no setting turns the echo thin / phasey.
  3. DIRECT JUMP (now from DRAM): `[PTN]`+`[YES]` -> `DIRECT JUMP ON`; cued patterns land on the next step, in
     time, as on V1.6.
  4. The moved pieces, one look each: PERSONALIZE lists MUTE MODE and switching it works; COMPRESSOR page 2
     (MON switch, KEY, KBAS, KWID); MIDI PLAYS FREE; the pattern LEDs under `[PTN]`; `[TRACK]`+`[REC]`
     `REC TRIGS MUTED`.
  5. `BUG_VEM10` (rebuilt, WIP): the same DELAY check; a pattern change between Parts with PICKUP/FLEX
     plays the right sample; the pattern LEDs under `[PTN]`.

- **MUTE_MODES** — PERSONALIZE → MUTE MODE → `OTFX`. Mute a track playing through a
  reverb: the dry sound cuts, the tail rings out, and unmuting picks up in time.
  **0.2.5c (FINAL 2026-12-02; all pass on the author's MKI in KYOTI V1.9BC: 1-5 as MM025 BC1, 5b as
  MM025 BC2, 5c and a rerun of 1-4 and 5b as MM025 BC3).** One project,
  playing: T1 a long sample (a pad, or AMP HOLD long) with different PTCH locks on its trigs; T3 a
  THRU with a synth on its inputs and a DELAY; T5 a sample, T6 a NEIGHBOR with a DELAY.
  1. DT-T, mute T1 right after a trig: what rings keeps its pitch to the end (0.2.4 stepped through
     the later trigs' PTCH locks). Unmute: the next trig plays with its own lock.
  2. DT-T, mute T3 (THRU): the dry input cuts at once and the DELAY rings out; unmute: the input is
     back at once. The same in OTFX-T (0.2.4: silent until T3's next trig). A PICKUP loop, likewise.
  3. Each of OTFX, OTFX-T, DT-T: mute T6 (the NEIGHBOR): T5's sound follows the mode (OTFX: dry cut,
     both DELAYs ring; OTFX-T: it fades, no new trigs; DT-T: it rides out, no new trigs). Mute T5
     alone: nothing changes, as on stock. Solo T6: the chain plays.
  4. Nothing else moved: a plain sample track in each mode as before; OT exactly as stock; with
     SIDE-CHAIN, a muted KEY track keeps ducking in every mode.
  5b. (0.2.5b) A COMPRESSOR somewhere with KEY = T5 (and again with KEY = T6): in each of OTFX,
     OTFX-T and DT-T, mute T6: the T5 -> T6 chain cuts at once as in OT (no tails), the compressor
     keeps ducking from the key; unmute: back at once. Muting T5 alone still changes nothing.
  5c. (0.2.5c, the sequencer prepares a step a whole step ahead) DT-T, T1 as in 1: mute T1, then
     unmute it in the sixteenth right before one of its trigs: that trig plays with ITS pitch lock
     (0.2.5b: the one from before the mute). Unmuted, mute T1 in the sixteenth right before a trig:
     the ringing note keeps its pitch through that trig (0.2.4 / 0.2.5b: it jumped once).
  5. Modwerk #2504 (not reproduced in the emulator): DT-T, a long-tail sample muted after a trig and
     left to end; the later trigs stay silent. If one plays, note the sample and its AMP settings.
- **DIRECT_JUMP_KYOTI** — hold `[PTN]`, tap `[YES]` → toast `ON`. While playing, cue
  another pattern: it takes over on the next step, in time with the metronome.
- **SIDECHAIN_COMPRESSOR** — COMPRESSOR on a track, page 2 (`RMS MON KEY KGN KBAS KWID`) →
  `KEY` = another track playing a kick. The compressed track ducks on the kick; `MON` lets you
  hear the key. Turn `KBAS` and `KWID` through their ranges (Hz, then octaves); with `MON` on,
  raising `KBAS` moves the whole band up, and `KBAS OFF` + `KWID` sweeps a plain low-pass.
  A project saved on stock firmware with a COMPRESSOR in it: that compressor's page 2
  reads `MON OFF`, `KEY OFF`, `KGN` centred, `KBAS` and `KWID` `OFF`, and it compresses as it
  did on stock; a KEY you set on this firmware is kept. A COMPRESSOR saved with the earlier
  version (before 22 Oct 2026) keeps its KEY; its other page-2 knobs need setting again. With a keyed COMPRESSOR running, DARK REV
  and PLATE REV in FX2 on T1 and on T5 (long settings) ring clean, with no other track's
  audio in them.
- **RELOAD_FROM_PROJECT** — save the bank, change a track's trigs, then `[PTN]` +
  `[TRACK n]` while playing: the saved trigs come back without the transport stopping.
  **MIDI tracks (fix of 2026-10-25):** in a pattern, give MIDI track 2 and audio track 2 a few
  trigs each, SAVE the project, then change both tracks' trigs (unsaved). On the MIDI tracks
  (`[MIDI]`), `[PTN]` + `[TRACK 2]` → `TRK SEQ` / `RELOADED FROM PROJ`: M2 is back to its saved
  trigs, and audio T2 (back on the audio side) still has your unsaved change. On the audio side
  `[PTN]` + `[TRACK 2]` still reloads T2 only.
  **Part-slice + pattern-reload + quantized-landing walk-through (FINAL 2026-11-09; passed on the
  author's MKI with KYOTI V1.7).** `[BANK]` + `[TRACK n]` now brings back track n's sequence AND
  track n's machine / FX / pages / scene locks / LFO designer *as the project was saved*; no
  other track changes. Start each step from a SAVE PROJECT, on a pattern whose Part T1 and T2
  share, with the transport running.
  1. Change T1's trigs, its FX1 type and a few knobs (SRC, AMP, FX), and one knob on T2.
     `[BANK]` + `[TRACK 1]` → `TRK FULL` / `RELOADED FROM PROJ`. T1's trigs and settings are
     back, and the knobs on screen show them at once. T2 keeps its change, and the transport
     never stops.
  2. Change T1's machine (e.g. Flex → Static) → `[BANK]` + `[TRACK 1]`: the saved machine is
     back and plays its saved sample. The old machine doesn't hang on.
  3. Change T1's scene locks (a scene A/B lock) and its LFO designer wave → `[BANK]` +
     `[TRACK 1]`: both come back.
  4. A Part never saved with SAVE PART works the same (no `SAVE PART FIRST!` any more). After a
     SAVE PART *since* the project save, `[BANK]` + `[TRACK n]` brings back the PROJECT's
     version of the track, not the SAVE PART one.
  5. `[MIDI]`: change M2's channel / program / a CC value and its trigs, and M1's channel.
     `[BANK]` + `[TRACK 2]` → `TRK FULL` / `RELOADED FROM PROJ`: M2 is back, M1 keeps its
     change.
  6. `[PTN]` + `[TRACK n]` still brings back only the trigs (`TRK SEQ` / `RELOADED FROM PROJ`).
  7. **Pattern reload, stopped.** Edit pattern A05 (trigs on several tracks, a Part setting of
     its Part) while on A01. Hold `[PTN]`, then `[BANK]`, tap trig 5 → `PATTERN A05` /
     `RELOADED FROM PROJ`, and the OT is on A05 with its saved trigs and settings. While the two
     keys are held the trigs show the patterns, not the banks; neither SELECT PATTERN nor
     SELECT BANK appears, on any press or release.
  8. **The other order, running.** Edit A05 again, then while A01 plays hold `[BANK]`, then
     `[PTN]`, tap trig 5: A05 is cued and starts where a stock pattern change would (with
     DIRECT JUMP on, at its landing point). The transport never stops.
  9. **The playing pattern.** While A05 plays, edit it, then `[PTN]` + `[BANK]` + trig 5: its
     trigs and its Part come back in place, and the knobs show the saved values.
  10. **No trig.** Hold `[PTN]` + `[BANK]` and let go of both: nothing happens, no window. Then a
      plain `[PTN]` tap still opens SELECT PATTERN, a plain `[BANK]` tap SELECT BANK, and
      `[PTN]` + trig / `[BANK]` + trig pick a pattern / bank as usual.
  11. With `[PTN]` + `[BANK]` held, a `[TRACK]` key only changes the track (no reload).
  12. **Quantized, track.** A busy 16-step loop on T1, transport running. Change T1's trigs, then
      `[PTN]` + `[TRACK 1]` anywhere inside a step: the saved trigs take over exactly on a step,
      in time — nothing early or late, no doubled or swallowed note at the changeover. The toast
      appears as the change is heard, not before.
  13. **Quantized, FULL.** Change T1's FX and a filter on a sustained sound, `[BANK]` + `[TRACK 1]`:
      the sound changes exactly on the step where the trigs change, not partway through.
  14. **Quantized, different rates.** T1 at 2x or 3/4 (PER TRACK), edit, reload: it lands on one
      of its own steps and stays in phase with the other tracks afterwards.
  15. **Quantized, pattern.** On the pattern that plays, edit several tracks and the Part, then
      `[PTN]` + `[BANK]` + its trig: every track changes on the same next step, in phase — with DIRECT
      JUMP on or off alike. A pattern you are NOT on still waits for CHAIN AFTER / the pattern end
      (or DIRECT JUMP's next step when it is on), as a pattern change does.
  16. **Length / scale.** NORMAL mode, 12 steps saved: set the length to 16, play to step 14, then
      `[PTN]` + `[TRACK 1]`: on the next step the pattern is 12 long again and every track carries on
      where a 12-step pattern would be (step 14 of 16 → step 3 of 12), in time. Same for a scale
      change, and for a pattern reload with a changed master length.
  17. **Several chords.** Within one step, `[PTN]` + `[TRACK 1]` then `[PTN]` + `[TRACK 2]`: both
      come back. `[PTN]` + `[TRACK 1]` then `[BANK]` + `[TRACK 1]`: T1 comes back with its sound
      (the later one wins). **Stopped:** a reload applies at once; press STOP while one waits: it
      still applies.
  18. **No click.** Hold `[PTN]` + `[BANK]` and tap trigs on a running pattern: no click on any press,
      whether the pattern is cued or reloads.
  19. **Cancel a cue.** On A01, cue A02 with `[PTN]` + trig 2, then before it lands `[PTN]` + `[BANK]` +
      trig 1: A01 reloads and A02 never comes in.
- **QUANTIZE_LIVE_REC_TOGGLE** — hold `[REC]`, tap `[PLAY]` → toast `LIVE REC: QUANTIZED` or
  `LIVE REC: UNQUANTIZED`; tap `[PLAY]` again while it is up → the setting inverts. With
  PROJECT → PERSONALIZE open, the QUANTIZE LIVE REC check mark changes at the same moment.
- **ERASE_EMPTY_TRIGLESS_LOCKS** — make a trigless lock with one p-lock, erase that lock
  in live record: the step goes dark.
- **REC_TRIG_MUTE** — a track with recorder trigs on every pattern cycle: hold its
  `[TRACK]`, press `[REC]` → toast `REC TRIGS MUTED`, two dots appear beside the track's machine letter
  (one above the other, the top one level with the letter's top row, one blank pixel from the
  letter, on the inner side: right of it on T1–T4, left on T5–T8; inverted on the active
  track's tab), the play/stop icon below stays stock, GRID REC
  does not switch, the current recording finishes and the next cycle does not record.
  `[TRACK]` + `[REC]` again → `REC TRIGS UNMUTED`, recording resumes. Stopped, the dots stay; unmuted, they go. Check
  BOTH dots on a left-side tab (T1–T4) as well as a right-side one: the 2026-11-06 build lost the
  top dot on T1–T4. Mute T1 alone, then hold T1 + T3 and press `[REC]` → `REC TRIGS TOGGLED`, T1
  unmuted and T3 muted. The toast lasts 1 s while the track key stays held (also after
  `[REC]` is let go), and closes the moment the track key is released. `[REC]` with no track
  key held still switches GRID REC; `[TRACK]` +
  `[YES]` / `[NO]` show stock's `ARM REC TRK` / `DISARM REC TRK`.
- **BLACKPYRAMIDS_303** — double-tap T1, pick `BLKPYRAMD`, put trigs on a few steps: each plays
  a 303 note. P-lock `PTCH` and `ACC` on a step; put a trigless trig after a note (it holds) and a
  slide trig on the next note (it glides). FX menus no longer offer SPRING REVERB. Choosing it on
  T2 as well is refused with `ONE 303 PER CORE!`; on T5 it is allowed. Stopped, right after
  power-on: the track key plays a held note; TRIG + YES on a step replays it every time; a
  MIDI note on the track's channel plays (AUDIO NOTE IN on). Hold three trigs and push-turn
  `PTCH`: all three locks move by the same octave and the display follows. An `ACC` lock of 127
  with the knob at 127 is the strongest accent; at 0 the step plays unaccented. Sweep `WAVE` on a
  held line: the level holds. A bright line (CUT high, RES 0) with full accents at VOL 99:
  rounded, no fizz. Sweep RES up from 0: a touch less boom below RES 20, the same from 20 up;
  RES locks between 0 and 20 on alternate steps do not click. A line with accents on neighbouring steps
  at high RES: the accents stack into a rising sweep. Sweep CUT from 0 to 127: still clearly audible at
  0, brighter all the way, one octave more above 100; at CUT 127 with RES 127 the resonance stays below
  piercing. Turn VOL across 64 / 65 and back while a note holds: no click or pop. Turn RES and ACC
  through their range: every part of the knob changes the sound.
  **One per core on every path** (FINAL 2026-11-19; checked on the unit in KYOTI V1.8BC, results there: this
  standalone image not flashed as such). Each refusal shows `ONE 303 PER CORE!` exactly once:
  - BLKPYRAMD on T1. TRACK COPY T1, select T3, TRACK PASTE: refused -- T3 keeps what it had (no `PASTE TRACK`
    toast); PASTE again on T3 is refused again (there is nothing to undo). Select T5, TRACK PASTE: allowed -- T5 is a BLKPYRAMD
    with T1's knobs, both play.
  - Stale signature: BLKPYRAMD on T2. Copy a STATIC track's SRC page and paste it onto T2 (SRC page paste): T2
    is Static. Make T1 a BLKPYRAMD (allowed). Copy a FLEX SRC page and paste it onto T2: T2 is a **Flex** track
    (it shows `FLEX` and its sample, not BLKPYRAMD, with the pasted page's values); T1 still plays the voice. No
    toast. (Before this build T2 came back as a second BLKPYRAMD on core 1.)
  - TRACK PASTE then undo: not reachable from the panel (the author, 2026-11-19): making T1 a BLKPYRAMD selects
    T1, and back on T3 `[FUNC]` + PASTE is PASTE TRACK again, never UNDO TRACK. The net would repair it anyway.
  - SRC page copy / paste: KYOTI V1.8BC item 11, the same here.
  - A project with two on a core (from a build with another allocation, or any older save that has two): on
    LOAD PROJECT the lower-numbered track of the core keeps BLKPYRAMD, the other is Flex with its old Flex
    values, the toast once, the Part marked edited. Part / pattern changes between Parts with BLKPYRAMD on
    different tracks of the same core: nothing refused, no toast.
  - Idle cost (2026-11-18 rebuild): with a BLKPYRAMD on each core playing and the UI idle, nothing sounds or
    reacts differently from `140C_BP303`; turning encoders and switching pages stays as responsive. The net still
    acts within about a second when nothing else wakes it (the cases above all show the toast at once).
- **VARISPEED** — a FLEX loop whose ATTR TEMPO matches it, TSTR on `VARI` (SRC SETUP, the
  fifth position): PTCH reads `QUAN`. Change the project tempo: the loop speeds up and slows
  down with its pitch and stays in time. QUAN `2/1` plays it an octave up at double speed.
  TSTR back to BEAT: PTCH shows its old value.
- **VARISPEED_EMUS** — as VARISPEED, and TSNS reads `EMUS` on a VARI track: `OT`, `S950`,
  `SP12` from low to high. Retrigger after a turn: `S950` adds grit, `SP12` sounds duller and
  crunchier. FX menus no longer offer SPRING REVERB. Put `SP12` on all four tracks of one core
  with a heavy FX stack: a turn or an FX choice that would overload the DSP is refused with
  `MAX DSP: EMU LIMIT`.
- **VARISPEED_EMUS VEMG2 walk-through** (FINAL 2026-11-19 as `140C_VEM11`; `out/VARISPEED_EMUS/OCTATRACK_OS1.40C_VARISPEED_EMUS.syx`,
  sha256 `12220cf0…`; NOTES 2026-11-18 `emus-guard` cont.). A Part switch is priced as the mix it plays; nothing
  changes unless that mix would overload the DSP. Set up on T5-T8 (one DSP core) STATIC or FLEX tracks with long held
  samples, TSTR `VARI`. Pattern 1 on Part 1, pattern 2 on Part 2; Part 2's tracks trig only from step 9 unless said.
  1. **Nothing when it fits.** Part 1 EMUS `SP12` on T5-T8, Part 2 the same tracks on `OT` (light FX): the held
     SP12 notes stay SP12 until their own step-9 trigs, as VEM10. No toast.
  2. **The clamp when it does not.** Part 1: T5 / T6 `SP12` with DJ EQ on FX1 and DARK on FX2, T7 / T8 `OT`, no FX.
     Part 2 the other way round (T7 / T8 `SP12` + DJ EQ + DARK, trigs on step 1; T5 / T6 `OT`, no FX). Each Part on
     its own plays clean. Cue pattern 2: no toast yet. On the downbeat T5 / T6's held notes turn OT and
     `MAX DSP: EMU LIMIT` shows; Part 2's EMUS still read `SP12` everywhere (the clamp is temporary). No crackle.
  3. **The step-down, committed at the switch.** As 2 with DJ EQ on BOTH FX slots of the heavy tracks: on the downbeat
     the held notes turn OT, Part 2's T7 / T8 play OT, the toast shows, and only now do Part 2's T7 / T8 EMUS read `OT`.
  4. **A cancelled cue leaves nothing.** Set up 3, cue pattern 2, then cue pattern 1 again before the bar ends: no
     toast, nothing changes, Part 2's EMUS still `SP12` (VEMG1 lowered them at the cue).
  5. **Sure first-step trigs.** Part 2 light enough on its own, every Part 2 track trigs on step 1 with no condition:
     the switch is clean, no toast. Put a `FILL` condition (or 50 %, or a micro-timing nudge) on two of those
     step-1 trigs whose tracks hold heavy notes from Part 1: they now count as carrying -- the toast and the clamp
     on the downbeat.
  6. **No early pitch change.** Part 1: T5 / T6 `VARI` on a loop whose ATTR TEMPO differs from the project tempo,
     notes held over the bar line. Part 2: T5 / T6 TSTR `OFF`. Cue: the held notes keep their VARI speed through the
     downbeat and change at their own next trig (VEM10: ~0.15 s before the downbeat). The reverse (Part 1 `NORM`,
     Part 2 `VARI`): the held notes change only at their own next trig too.
  7. **Another bank.** Step 3 with pattern 2 in another bank: the same on the downbeat.
  8. With the transport stopped a cue applies at once, as before. The VARISPEED_EMUS checks above (EMUS and FX
     refusals, TSTR onto VARI) unchanged. FREE MEM in the audio pool as with the FINAL image (one 6 KB arena page).
  - **Result (the user, 2026-11-19):** `140C_VEMG2` flashed (syx 12220cf0…, feature mainos e2faf75d…): all 8 checks pass.
    Promoted as VARISPEED_EMUS VEM11 (the same code, OS VERSION `140C_VEM11`).
- **VARISPEED VRG2 walk-through** (WIP, NOT promoted; `out/VARISPEED/OCTATRACK_OS1.40C_VARISPEED.syx`, sha256
  `4710a2d2…`; also in `out/KYOTI/OCTATRACK_OS1.40C_KYOTI_V1.8.syx` `KY18 VRG2` (`6f436dfe…`) and `..._V1.8C.syx`
  `KY18C VRG2` (`69b3b9e4…`); NOTES 2026-11-19 `emus-guard` (VRG1, and cont.: VRG2). VRG2 = VRG1 + item 7. VRG1
  (`2aae3558…`, `KY18C VRG1`): the author found QUAN on 5/4 instead of 1/1 when TSTR went to VARI (item 7's bug,
  present in every FINAL VARISPEED / VARISPEED_EMUS / KYOTI). A held VARI note keeps its speed through a Part switch
  until its own next trig.
  1. Part 1: T5 / T6 `VARI` on a loop whose ATTR TEMPO differs from the project tempo, notes held over the bar line.
     Part 2: T5 / T6 TSTR `OFF`, their trigs from step 9. Cue pattern 2: the held notes keep their VARI speed through
     the downbeat and change at their step-9 trigs (FINAL: ~0.15 s before the downbeat).
  2. The reverse (Part 1 `NORM`, Part 2 `VARI`): the held notes change at their own next trig, as before.
  3. The same cue into another bank: nothing changes before the downbeat (FINAL: a brief drop to stock speed ~0.15 s
     before it).
  4. Press PLAY on a project whose tracks are VARI: the first note plays VARI (speed locked to the tempo). STOP, change
     pattern / Part while stopped, PLAY: the first note again plays the new Part's settings.
  5. The usual VARISPEED checks (QUAN, tempo follow, TSTR back to BEAT restores PTCH).
  6. KYOTI images only: EMPTY_PATTERN_LED_FIX moved to another ROM zone -- hold `[BANK]` on a project with a
     pattern whose only content is a MIDI p-lock: its LED lights, the grid stays lit and responsive; the KYOTI V1.8 /
     V1.8C checks otherwise unchanged (Clyps, DIRECT JUMP, RELOAD, MUTE MODE, SIDE-CHAIN, QLR).
  7. **QUAN enters VARI at 1/1.** On the project where VRG1 showed 5/4: a track with PTCH `+12` (and one with `-5`),
     TSTR to `VARI` in SRC SETUP: QUAN reads `1/1` (the switch straight up), also on the track that showed `5/4`
     before. TSTR back to `BEAT`: PTCH reads `+12` / `-5` again. On VARI set QUAN `3/2`, TSTR to `BEAT`, back to
     `VARI`: `3/2` (the only case that is not 1/1); leave it there, SAVE PROJECT, power off and on (or RELOAD
     PROJECT): still `3/2`, and `BEAT` still gives PTCH `+12`. Change pattern into a Part where that track is on
     VARI and back: each Part shows its own (QUAN there, PTCH here). An AUTO track whose sample's ATTR TIMESTRETCH
     you set to `VARI` in the audio editor: QUAN `1/1`. STATIC and FLEX both. MIDI tracks unchanged. Once per track:
     a QUAN that an older build remembered off VARI is not kept (it enters `1/1`).
- **VARISPEED_EMUS VEMG3** (WIP, NOT promoted; `out/VARISPEED_EMUS/OCTATRACK_OS1.40C_VARISPEED_EMUS.syx`, sha256
  `c99ff40a…`; NOTES 2026-11-19 `emus-guard` cont.) = VEM11 + the QUAN fix. The VRG2 walk-through's item 7 on this
  image, plus: entering VARI gives EMUS `OT` unless the track had another EMUS when it last left VARI (as before);
  the VEMG2 checks 1-8 unchanged (the guard, the clamp, no early pitch change).
- **VARISPEED VRG3 walk-through** (WIP, NOT promoted; `out/VARISPEED/OCTATRACK_OS1.40C_VARISPEED.syx`, sha256
  `38b1f1ed…`; VARISPEED_EMUS VEMG4 `out/VARISPEED_EMUS/OCTATRACK_OS1.40C_VARISPEED_EMUS.syx` `951368de…`; KYOTI
  `out/KYOTI/OCTATRACK_OS1.40C_KYOTI_V1.8.syx` `KY18 VRG3` (`8d64d787…`), `..._V1.8C.syx` `KY18C VRG3` (`05b431f1…`),
  `..._V1.8BC.syx` `KY18BC VR3` (`9d519304…`); NOTES 2026-11-19 cont. (2) `emus-guard`). VRG3 = VRG2 + VARISPEED keeps
  what it remembers in bytes of its own (it shared NEIGHBOR's with BLACKPYRAMIDS_303 before). The VRG2 checks 1-7
  hold on every one of these images. Then:
  1. **QUAN memory across a save, off VARI.** A track on VARI, QUAN `3/2`; TSTR to `BEAT` (PTCH comes back); SAVE
     PROJECT, RELOAD PROJECT (or power off and on); TSTR back to `VARI`: `3/2` (VRG2 lost it there: `1/1`).
  2. **An older project.** A project saved by the FINAL VARISPEED / VARISPEED_EMUS / KYOTI (V1.8, V1.8C, V1.8BC) with a
     track on VARI, QUAN `3/2`, PTCH `+12` before: it loads on VARI at `3/2`; TSTR to `BEAT` gives PTCH `+12`; back to
     `VARI`: `3/2`. A track that was off VARI there enters `1/1` (the old builds' memory off VARI is not kept). On a
     V1.8BC project a track that once was a BLKPYRAMD: its STATIC PTCH comes back as you had it, and BLKPYRAMD again
     shows the 303 knobs you left (FINAL had overwritten its mark: they came back as defaults).
  3. KYOTI V1.8BC only (BLKPYRAMD beside VARI), each on a STATIC and a FLEX track:
     a. FLEX on `VARI` (QUAN `3/2`, PTCH `+12`) -> machine chooser `BLKPYRAMD` -> back to FLEX: TSTR `VARI`, QUAN
        `3/2`; `BEAT`: PTCH `+12`. (FINAL: TSTR came back `OFF`, PTCH lost.)
     b. STATIC on `VARI` (PTCH `+12`) -> `BLKPYRAMD` -> `STATIC` -> `BEAT`: PTCH `+12` (FINAL: `+16`). Also just
        opening the machine chooser on a STATIC VARI track, the cursor on the BLKPYRAMD row, turning a knob, `[NO]`,
        then `BEAT`: PTCH `+12`.
     c. A track that has been a BLKPYRAMD (any knobs) -> `STATIC` -> TSTR `VARI`: QUAN `1/1` (FINAL: `5/4`); SAVE /
        RELOAD keeps it so.
     d. A real BLKPYRAMD track (any VOL, also VOL `4`) and the audio editor's ATTR TIMESTRETCH changed on the STATIC
        sample of that track's slot: it stays a BLKPYRAMD with its knobs; no "phantom" BLKPYRAMD on another track.
     e. Two BLKPYRAMD (T1, T5), T2 STATIC VARI: QUAN `3/2` / `BEAT` / `VARI` cycles as on any track; one per core
        refusals as before (TRACK PASTE of a BLKPYRAMD onto a VARI track on its core: refused, the VARI track keeps its
        QUAN and PTCH).
     f. SRC page copy of a VARI page onto a BLKPYRAMD track / a BLKPYRAMD page onto a VARI track: the pasted page as
        V1.8BC FINAL does it; a later `BEAT` on the pasted VARI page gives PTCH `0` (the page carries no PTCH).
  4. **THRU / NEIGHBOR pages** (where the bytes live): on a VARI track (PTCH `+12`) switch the machine to THRU and
     NEIGHBOR, turn every knob on their SRC and SRC SETUP pages, copy a THRU page from another track and paste it here,
     then back to the old machine and `BEAT`: PTCH `+12`. THRU still passes its inputs as before.
  5. KYOTI images: the V1.8 / V1.8C / V1.8BC checks unchanged (Clyps, DIRECT JUMP, RELOAD, MUTE MODE, SIDE-CHAIN, QLR,
     the pattern LEDs; BLACKPYRAMIDS_303's one-per-core items on V1.8BC). VARISPEED's UI code now runs from the DRAM
     payload (the audio pool loses at most an arena page or two more than with FINAL; V1.8C: 1,709 pages, as FINAL).
- **MIDI_PLAYS_FREE_FIX** — a PLAYS FREE MIDI track, trig quantize DIRECT, SCALE MODE PER
  TRACK, notes on steps 1 and 2: a manual trig keeps it running instead of stalling.
- **EMPTY_PATTERN_LED_FIX** — a pattern whose only content is a p-lock on a MIDI track:
  its LED lights under `[PTN]`. Hold `[BANK]` for a few seconds: the grid stays lit and
  responsive.
- **EMPTY_PATTERN_LED_FIX `[BANK]` trigless locks (WIP)** — no image of its own: its hardware checks (the
  `[PTN]` / `[BANK]` matrix, the `[BANK]`-held stall check) are in **RELEASE CANDIDATE RC1** at the top of this
  list, run on the RC1 images.
- **PART_CHANGE_CARRYOVER_FIX** — a track that is PICKUP on one Part and FLEX on
  another: switching patterns across the Parts plays the FLEX sample, not the old loop.
- **KYOTI CL36 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL35's peek reworked + SAVE PART. Timing unchanged.
  **CL37:** + a SETUP selected inside Clyps no longer shows at the Clyps window's left / right edges (hidden while the
  Clyps view shows, back for a peek and after leaving Clyps).
  **CL38:** + SETUP set before entering Clyps: the first peek at that page shows SETUP; after a peek that opened SETUP,
  one [NO] closes Clyps (was two) and SETUP is what you see afterwards (was page 1).
  1. **The page as you left it:** outside Clyps put AMP in SETUP, open Clyps, hold AMP: AMP SETUP shows. Release:
     Clyps, drawn exactly as before (no offset, no stray pixels). Same with page 1.
  2. **Double tap in Clyps:** AMP, AMP quickly: the page flips (page 1 <-> SETUP) and Clyps does NOT show between the
     two taps; hold the second tap to tweak, release -> Clyps (after ~1/4 s). The flip sticks for the next peek.
  3. **[FUNC] + AMP in Clyps:** flips page 1 <-> SETUP the same way, shown while held, Clyps back on release.
  4. **SAVE PART:** on a pattern, change T1's machine / FX / levels, save the Part (Parts menu SAVE). In Clyps, FULL-
     load another slot onto T1, then ORIG FULL ([FUNC] + the trig of your pattern): T1 comes back AS SAVED (with your
     change), not as the project was loaded. ORIG PTN+PRT: the whole saved Part. The sequences' originals don't change.
  5. Then CL35's / CL34's items below.

- **KYOTI CL35 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL34 + a peek at the parameter pages. Timing unchanged.
  1. In Clyps, hold **PLAYBACK** (or AMP, LFO, FX1, FX2): the Clyps window goes and that page shows -- its regular
     page or its SETUP, as you last left it outside Clyps. Turn knobs: the values change and sound as normal.
  2. Release: the Clyps view is back as it was (arrows, box, header). The trig grid LEDs stay Clyps' throughout.
  3. Holding AMP, press LFO too: the page follows; Clyps returns only when both are released.
  4. While peeking, a cued load still lands (its blink resumes on return); [NO] during a peek closes Clyps cleanly.
  5. Then CL34's items below.

- **KYOTI CL34 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL33 + two changes; timing unchanged from CL29.
  0. **The cursor is always on screen** (the box or the arrows): open Clyps on T1 (playing its own sequence, no box):
     [YES] does nothing. Load slot 5 by its trig: the box on 5, no arrows. Your own pattern's trig (ORIG): the box
     goes, the arrows show on 5 (solid yellow). [YES]: 5 loads, the arrows tuck under its box again. ORIG again: the
     arrows on 5. Repeat as often as you like -- no arrow key needed. Trig-load 7: the box on 7, the arrows still on 5.
     An arrow press shows tucked arrows again and moves them. Also after ORIG PTN+PRT, a card reload, a pattern change.
     The reverse: arrows on your own slot, [YES] (ORIG): they hide under the highlight, its LED red. Trig slot 7:
     the box on 7, the arrows back on your own slot on screen -- its LED stays red (never yellow). [YES]: ORIG again.
     **Arrows follow the bank:** arrows on slot 7 in bank A, [BANK] + DOWN: they show on slot 7 of bank B; back to A:
     as they were there (hidden under the box after a load from them). Moved in B: they stay shown, on the new slot.
     **ORIG's confirmation:** the trig of your own pattern: the highlighted slot flashes; the header reads ORIG TRK
     SEQ (ALL with [FUNC]) without flashing. ORIG PTN+PRT still flashes the header.
     **Cued loads blink:** DJ off, load a slot (trig or [YES]): arrows on that slot blink (120 BPM at any tempo: on
     two thirds, off one) until it lands,
     then the box appears there. Arrows aimed elsewhere stay solid meanwhile.
  1. **PRE after an instant load** (DJ on): a track whose outgoing sequence's last conditional trig FAILED (e.g. a 1:2
     on its off pass); load a slot whose first conditional trig is PRE: it plays (CL33 followed the outgoing failure
     and stayed silent). As after STOP or a stock pattern change. A held FILL still carries over.
  2. **Keys:** in a multi group, hold [CUE], move the arrows, press [YES] (still holding [CUE]): every member loads
     (was: nothing). LEFT in the left column / RIGHT in the right column: nothing (no wrap); the other way: the other
     column. [FUNC]+[CUE] inside Clyps: nothing (no stock Part reload).
  3. Then CL33's item and CL32's four items below.

- **KYOTI CL33 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL32 + one fix; timing unchanged from CL29 (every landing, build and slice publish identical in the emulator).
  1. **Trig conditions after STOP -> PLAY:** DJ on, a track with a 1:2 trig. Play a while, STOP, PLAY, let a few
     passes go by, load a slot on that track: its 1:2 trig keeps alternating in step with an untouched track's
     (CL32 could land one pass out -- STOP's condition reset left a stale count that PLAY never cleared).
  2. Then CL32's four items below.

- **KYOTI CL32 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL29 (flashed) + the user's CL29 list (CL30 / CL31 never flashed). Timing unchanged from CL29.
  1. **Cued LED on every track:** DJ off, a load cued on T2..T8: the slot flashes YELLOW until it lands (CL29: red /
     green -- the grid read T1's cue for every track).
  2. **The arrows stay:** once moved they are always on screen; no load or reload (slot, ORIG, ORIG PTN+PRT, temp,
     card) moves or hides them. A track that has none yet shows none until an arrow moves them.
  3. **Their solid yellow:** when the slot under the arrows is the one loaded, its solid yellow goes once it lands
     (the slot shows the playing red / yellow flash); the next arrow brings the yellow back (also back onto it).
  4. **ORIG via the trig of your own pattern** (arrows elsewhere): the header reads ORIG TRK SEQ / FULL during its
     flash, then the arrows' label again.

- **KYOTI CL29 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL28 (flashed: FULL settings with the first sounding trig work) + the user's CL28 list:
  1. **Shared Parts:** OT DEMO A01, T3 active: [FUNC] + trig 7 (A07, Part 2), then [FUNC] + trig 2 (A02, Part 1): T3
     plays A02's sequence with Part 1's OWN T3 sample and settings (CL28 kept Part 2's). Also [FUNC] + trig 1 (your
     own pattern = ORIG SEQ/MCH/FX) after a FULL load: Part 1's T3 as loaded.
  2. **[PAGE] does nothing in Clyps** (alone, with [FUNC], with the [PTN]+[BANK] chord); the page LEDs are stock's
     (step indicator) all the time. ORIG SEQ = the trig of the pattern you are on ([FUNC] + it: SEQ/MCH/FX);
     ORIG PTN+PRT = [PTN]+[BANK]+[YES].
  3. **Arrows after a slot load** (trig or [YES], SEQ or FULL, a group too): the arrows and the solid yellow LED
     disappear; the loaded slot flashes red / yellow. The next arrow press shows them again on the slot next to the
     loaded one, solid yellow there. Restores (the trig of your own pattern), temp and card reloads leave the arrows.

- **KYOTI CL28 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL26 (flashed) + a FULL load's machine / track settings (and a new machine's restart) wait for the incoming
  sequence's first trig that actually sounds (CL27, never flashed, waited for the first trig step). DJ on:
  1. **The user's repro:** OT DEMO, A01 playing, Clyps on T1, [FUNC] + trig 5 (A05 T1) two steps before A01's end: A01
     T1's sample keeps its own settings until A05 T1's first trig, which starts with A05's settings.
  2. The same at other points of the bar, and with A16 (trig 16) / A13 (trig 13), and between differing scales.
  3. A first trig with a negative micro-timing, or a trig condition (e.g. 1:2) that fails on the first pass: the
     settings arrive with the trig that actually plays.
  4. CL26's checks still hold (no one-step offset; the sequence lands on time).

- **KYOTI CL26 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL25 (flashed: landings in time, three issues reported) + every landing one tick before its boundary, the new
  step scheduled for the boundary itself and the old one removed a tick ahead (on the unit the old event and the
  sample clock were a frame apart at the boundary, so it sometimes stayed). DJ on, transport running:
  1. **No one-step offset:** switch T1 between its 64 steps and a 16-step slot at many points in the bar (OT DEMO):
     the incoming sequence never plays one step off before falling into place.
  2. **FULL loads arrive together:** [FUNC] + trig 5 / 13 / 16 (A05 / A13 / A16 have other Parts): the new machine /
     volume / FX start with the new sequence's first step, never on the old sequence's last step.
  3. **Differing scales (CL25 check 4, DJ on):** the same FULL switches, no early settings and no loud click.
  4. **Card pattern reload, FULL** ([PTN]+[BANK]+trig of the pattern you are on): listen for the quiet click on the
     press -- report whether it is still there (it may be the card read itself, not the landing).

- **KYOTI CL25 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL24 (flashed) + loads land as DIRECT JUMP lands (the user's CL24 report and decisions, 2026-11-11). Transport
  running:
  1. **DIRECT JUMP on, the user's case (OT DEMO P1, T1 64 steps <-> a 16-step slot):** press the load just before a
     bar line -> the new sequence's step 1 plays ON the bar line (CL24: the old step played there and the new one
     came in at step 2). Any press: the new sequence sounds from the next master step, never a step later.
  2. **In place ([PAGE] / [FUNC]+[PAGE] ORIG, [NO]+TRACK temp reload, [PTN]/[BANK]+TRACK card reload):** the
     restored sequence sounds from the track's very next step.
  3. **The cycle's last step:** [PAGE] pressed during the last step of the master cycle -> the track stays on the
     grid and on its step (CL24: it jumped mid-step to a wrong step until the next wrap).
  4. **Scales:** a load that changes the track's scale (e.g. 1x <-> 3/4x) at a CHAIN AFTER point (DJ off): the new
     sequence's step at the point plays on the point.
  5. **Master edits stay:** change the pattern's master scale or length on the unit, then load a track and [PAGE] it
     back: the master keeps your edit (CL24 put the as-loaded value back, mid-cycle).
  6. **Trig conditions:** DJ on (or [PAGE] in place): a loaded sequence's A:B trigs (e.g. 1:2, 4:4) fire on the same
     passes as an untouched track of the same length would. DJ off, a cued load: they start again from pass 1.
  7. FULL loads: the new track sound arrives with the new sequence's first step (as CL24, now one step sooner with DJ on).

- **KYOTI CL24 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL23 (never flashed; its list below is CL24's too) + the last two RELOAD_FROM_PROJECT rules:
  1. A pattern landing that changes the Part link (the pattern's Part was changed since the save, then the card reload
     or ORIG PTN+PRT brings it back): every track lands, and a track whose machine differs from the one that SOUNDED
     restarts its voice.
  2. A landing whose track slice did not change sends nothing to the engine for that track (no needless re-apply).

- **KYOTI CL23 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL22 (its list below still applies) + card reloads and ORIG restores land in place (RELOAD_FROM_PROJECT's rules),
  and FULL loads change the sound with the new sequence. Transport running unless said:
  1. **FULL load timing (OT DEMO, P1 T1 <- [FUNC] + trig 5):** P5 T1's track volume / machine / FX arrive WITH its
     first step, not a step before (any FULL landing: slot loads, [FUNC]+[NO], [BANK]+TRACK, ORIG SEQ+MCH/FX).
  2. **Card track reload** ([PTN] alone or [BANK] alone + TRACK, inside Clyps): lands on the track's next step, in
     phase (no restart); its toast at the landing. Several chords before it lands: all land; the same track twice =
     the later kind wins.
  3. **Card reload of the pattern you are ON** ([PTN]+[BANK] + its trig): every changed track lands together on the
     next step they all share, in phase; no "cued" toast, no pattern change. A pattern you are NOT on: the OT goes to
     it (CHAIN AFTER, or DIRECT JUMP's next step).
  4. **Cancel:** on P1, reload P2 (cued), then reload P1 before P2 lands -> P2 never plays (try early and late).
  5. **NORMAL pattern, length edited, [PTN] + TRACK:** the length comes back and every track stays on the beat.
  6. **ORIG restores in place:** [PAGE] / [FUNC]+[PAGE] / [YES] on ORIG land on the track's next step (not at the
     CHAIN AFTER point); ORIG PTN+PRT (chord + [PAGE]) lands every changed track together, in place -- no pattern
     change, DIRECT JUMP on or off (no restarts, conditional trigs keep counting).
  7. **Mixed [YES] in a group:** one member's arrows on its own slot (a restore), another's on another slot (a load):
     both land together at the cued point.
  8. Stopped: card reloads and restores land at once, as before.

- **KYOTI CL22 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL21 (its list below still applies) + persistent arrows, stock picks keep Clyps, a project load closes it:
  1. Move the arrows to a slot, then load anything (a trig, [YES], [FUNC]+trig, [PAGE], a group load, a temp
     reload, a card reload): the arrows stay where they were; the loaded slot still flashes.
  2. Hold [PTN]+[BANK] (the ORIG PTN+PRT header): the arrows hide while held; after [PAGE]/[YES] or release they
     are back where they were.
  3. In Clyps: [PTN] + trig, a [PTN] tap then a trig (SELECT PATTERN), or [BANK] + bank trig + pattern trig:
     the pattern changes and Clyps stays open on top; another bank: the view goes to it.
  4. With Clyps open, LOAD PROJECT or RELOAD PROJECT: Clyps closes.
  5. Arrows on some slot, then a pattern change of any kind (a stock pick, the card's pattern reload, ORIG
     PTN+PRT): the arrows stay where you left them.

- **KYOTI CL21 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL20 (its list below still applies) + lean ORIG PTN+PRT while playing + REC_TRIG_MUTE's top-dot fix:
  1. Playing, edit one track, [PTN]+[BANK]+[PAGE]: the pattern comes back as loaded at the switch, as before
     (DIRECT JUMP off: stock's switch; on: a jump). Power-cycle: the unit comes back with the restored pattern.
  2. Unnamed slots with locks and no trigs still read `A01 07 LK` with the same counts.
  3. REC_TRIG_MUTE: a muted T1-T4 tab shows BOTH dots (top and bottom), also on the active track.

- **KYOTI CL20 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL19 (its list below still applies) + the "full span" cells (the approved mock-ups, 2026-11-07):
  1. Each edited "x" sits 1 px before its slot number; the highlight bar and the select box reach left over the
     "x" and the arrows, 1 px short of the window's border (column 1 on the left, column 2 on the right).
  2. Arrows on the highlight: dark notches on its edges, the inverted "x" 1 px clear of the left point.
  3. Arrows on the select box: the box loses the pixel just above and below each arrow's column (corner, gap,
     arrow, gap, corner on each side); the select box alone keeps its full outline and corners.
  4. Arrows on a slot without a box: the arrowheads at the same edges, 1 px clear of the "x".

- **KYOTI CL19 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL18 (its list below still applies, except its step 5) + the group's tabs redrawn:
  1. Hold [CUE], add T6, T7, T1: T1 (the active track) is the normal filled tab; T6 and T7 show a one-pixel
     outline of the tab's own edge (rounded corners), unfilled, their letters and icons visible.
  2. [CUE] up, TRACK 6: T6 becomes the filled tab, T1 an outline; no leftovers.
  3. [NO] ends the group: every tab back to stock (the active track filled, the others plain).
  4. The track LEDs still light every member as before.

- **KYOTI CL18 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL17 (its list below still applies) + the pattern reload switches pattern, a new tab line, and the
  REC_TRIG_MUTE mute dots:
  1. Stopped, in Clyps: hold [PTN]+[BANK], trig 5 (another pattern than yours): `PATTERN A05` /
     `RELOADED FROM PROJ`, and the OT is on pattern 5 at once -- Clyps stays, its highlight and box on 5.
  2. Same from outside Clyps (the chord opens it): Clyps closes and you are on that pattern.
  3. Playing, DIRECT JUMP off: the reload cues the pattern the stock way (it lands at CHAIN AFTER / the
     pattern end). DIRECT JUMP on: it lands as a jump.
  4. Your own pattern: reloaded in place, no pattern change (as before).
  5. A [CUE] group: the active member's tab shows one vertical line on its outer side, over the straight part of
     the edge (not at the rounded corners); no top or bottom strokes.
  6. REC_TRIG_MUTE: a recorder-trig-muted track shows two stacked dots beside its tab letter (inner side); the
     play / stop icon is stock (FLASHING §4 REC_TRIG_MUTE).

- **KYOTI CL17 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL16 (flashed 2026-11-06; its list below still applies) + the active-track tab line fixed:
  1. Hold [CUE], add T1 then T2 then T3 (left side): only the newest member's tab has the line, top and bottom
     halves both; the earlier members' tabs are back to plain.
  2. Same on the right (MIDI) side with the first member: a full line in the upper half too (not line / gap /
     single pixel / gap).
  3. [CUE] up, TRACK of another member: the line moves to it and leaves the old tab clean.
  4. [NO] ends the group: no tab keeps a line, top or bottom.

- **KYOTI CL16 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL15 (its list below still applies; CL15 was never flashed) + the new multi-select and executions:
  1. Every execution ([YES] or a trig, with or without [FUNC]) takes, per track: its pre-select arrows, else its select
     box (last loaded), else its highlight (its original). A load of data the track already plays does nothing.
  2. Group: hold [CUE], add tracks. The active track (the one on screen) has a line inside its sidebar tab.
  3. [CUE] up: TRACK of a member makes it active (its own slots, its own arrows); TRACK of any other track does
     nothing. Arrows move the active member's pre-select only.
  4. [YES]: every member loads its own (arrows, else select box, else original). A trig: the active member that slot,
     every other member its own.
  5. [CUE] held: the arrows move every member's pre-select to the same slot; a trig loads that slot into every
     member.
  6. [NO] ends the group (Clyps stays); [NO] again closes Clyps.
  7. The columns realigned: a 9-letter name (e.g. `SNAREROLL`) clears the pre-select arrows by a pixel on both sides;
     every "x" clears the boxes, the arrows and the window's border.

- **KYOTI CL15 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL14 (flashed 2026-11-06) + LED / name fixes and pre-select arrows per track:
  1. The grid's solid yellow shows only while the pre-select arrows are on screen -- on any slot, also over the
     last-loaded slot and your pattern's slot (it wins over red / yellow and red there). When the arrows go (a load,
     a track change, a restore...), the yellow goes with them.
  2. ORIG SEQ, ORIG FULL and ORIG PTN+PRT bring back the slot's name as loaded (or none) -- no garbage characters,
     also right after power-on.
  3. Pre-select arrows per track: on T1 move the arrows to slot 5, go to T2 (its own arrows, or its last-loaded slot),
     come back: T1's arrows are on 5 again. Close and reopen Clyps: still there. An execution on a track (a load,
     [PAGE], a temp save / reload) clears that track's arrows; a project load clears every track's.
  4. A `[CUE]` group: moving the arrows moves every member's to the same slot.
  5. Hold `[CUE]` without adding a track, then `[FUNC]`+`[YES]` (or a trig, or `[PAGE]`): nothing loads and nothing
     flashes.

- **KYOTI CL14 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL13 (its list below still applies; CL13 was never flashed) with the pre-select box as arrowheads and the
  locks label:
  1. Arrows: two small arrowheads, one at each side of the slot, pointing in at its text (no flashing); the grid's
     solid yellow follows them. Over the highlight bar they show inverted. They go at the next execution.
  2. The select box (full frame on the last load) as in CL13.
  3. A sequence with no sample / note trigs but locks reads e.g. `A01 07 LK`: 7 steps with a lock trig or a
     parameter lock (each step once, at most 64) -- was `LOCKS`. On the playing slot the source reads `B14 07 LK`.

- **KYOTI CL13 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL11 (its list below still applies; CL11 and CL12 were never flashed; CL12's brackets are gone) + the boxes as
  decided 2026-11-05 and the "x" for sequences only:
  1. Load a slot: a full frame (the select box) stays on it, its grid LED blinking red / yellow; on the playing slot
     (an original, a card reload, SAVED TRK) there is no select box.
  2. Arrows: the pre-select box -- the same frame, flashing slowly in step with the red / yellow LED -- moves; its
     grid LED is solid yellow. Over the select box that frame flashes; over the highlight only the bar's outline
     flashes, its inside stays solid.
  3. Any execution (a load, [PAGE], a reload, a temp save / reload, a track change): the pre-select box goes until
     the next arrow; a load still flashes the bar on its slot.
  4. A `[CUE]` group: switching between member tracks leaves the pre-select box where it is.
  5. The "x" means only that the sequence differs from its original: edit a Part (its knobs, a machine): no slot
     gets an "x". A card reload of a saved pattern (data as the original) leaves no "x".
  6. The slot text sits 1 px further right in both columns.

- **KYOTI CL12 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL11 (its list below still applies; CL11 was never flashed) + three boxes and the column text 1 px right:
  1. Open Clyps on a track playing its original: only the highlight (your pattern's slot).
  2. Arrows: corner brackets (the pre-select box) move; the grid's solid yellow follows them. On your pattern's
     slot the bar shows it (no brackets).
  3. `[YES]` / a trig: the slot loads; a full box (the selection box) stays on that slot, its grid LED blinking red /
     yellow. Move the brackets away: the full box does not move -- it shows the last load.
  4. A card reload / ORIG / a temp reload: the full box disappears (the track plays its own slot).
  5. Another track and back: the brackets go to that track's sequence (as CL10).
  6. A `[CUE]` group: move the brackets, switch between member tracks (TRACK keys): the brackets stay where they are.
  7. The slot text sits 1 px further right in both columns; boxes and bars as before.

- **KYOTI CL11 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL10 (flashed 2026-11-05) + card-reload fixes (the "x", the box, the names) and the headers:
  1. Hold `[PTN]`+`[BANK]`: the header reads `PTN LOAD: ORIG PTN+PRT`. A `[CUE]` group reads `MULTI LOAD: TRK SEQS` / `TRKS FULL` / `ORIG SEQS` / `ORIGS FULL`.
  2. SAVE PROJECT. In Clyps load slot 5 into a track of a NORMAL pattern whose length differs (the "x" appears on
     your pattern's slot, slot 5 blinks red / yellow). `[PTN]`+TRACK (card reload): the "x" goes, the box and the
     red / yellow blink are back on your pattern's slot, the pattern plays at its saved length.
  3. The same with `[BANK]`+TRACK and with `[PTN]`+`[BANK]`+your pattern's trig: no "x", the box home.
  4. Names: name your pattern's sequence on a track ([FUNC]+[BANK] on its slot), SAVE PROJECT, rename it, then reload
     the track from the card: the name as saved comes back. A sequence never saved with a name (named after the
     save): the card reload clears it (the default label) -- the card's version, not the original.

- **KYOTI CL10 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL9 (its list below still applies; CL9 was never flashed) + a box per track and new grid LEDs:
  1. Open Clyps on a track that plays its original: the box is on your pattern's slot. Load slot 5: the box is on 5,
     slot 5 blinks red / yellow (the track's sequence), your pattern's slot stays red.
  2. Move the box to slot 9 (not loaded): slot 9 is solid yellow, slot 5 still blinks red / yellow.
  3. Go to another track and back: the box is on slot 5 again (what the track plays), not on 9.
  4. Another track that plays its original (or a card reload / SAVED TRK): its box opens on your pattern's slot.
  5. Playing, load a slot: it flashes yellow (on / off) until it lands, then blinks red / yellow.
  6. `[PTN]`+`[BANK]` held, a pattern cued: it flashes yellow too.
  7. A `[CUE]` group: the box goes with the view's track; a load still loads the box's slot into every member.

- **KYOTI CL9 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL8 (its list below still applies; CL8 was never flashed) + ORIG PTN+PRT while playing is a pattern change to
  itself. Edit the playing pattern and its Part (a trig, a machine setting) first, then in Clyps hold `[PTN]`+`[BANK]`
  and press `[PAGE]` (or `[YES]`):
  1. DIRECT JUMP off: nothing changes until the pattern's CHAIN AFTER point (or the pattern end at the default);
     there it switches as a pattern change does -- every track from its first step, START SILENT tracks silent,
     conditional trigs (1:2 etc.) counting from the start, the Part as saved.
  2. DIRECT JUMP on: it jumps at the next master step, as a DIRECT JUMP to another pattern does (tracks stay
     clock-locked), with the pattern and Part as saved.
  3. Stop before it lands: nothing is restored (press again while playing, or stopped for an immediate restore).
  4. Stopped: as before -- at once.
  5. Cue another pattern after the chord, before it lands: that pattern plays; the restore is dropped.

- **KYOTI CL8 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL7 (its list below still applies; CL7 was never flashed) with leaner loads: no new behaviour, the same results
  with far less written to the battery memory and read from the card. Check that nothing changed:
  1. Loads in Clyps (a trig, `[FUNC]`+trig, `[PAGE]`, a `[CUE]` group, `[PTN]`+`[BANK]`+`[PAGE]`) play and show as
     before; switch tracks and come back: the grid and the slot labels as expected.
  2. Card reloads (`[PTN]`+TRACK, `[BANK]`+TRACK, `[PTN]`+`[BANK]`+trig, also a pattern late in the bank, e.g. 15 or
     16): the toast comes up sooner than on CL3 (they now read only the one pattern and its Part from the card), and
     the result is what you saved.
  3. Power-cycle right after some Clyps loads (no save): on boot the project comes back with those loads in place,
     as on CL3 (the battery memory still gets every change).
  4. The MEMORY page: 66 pages (about 400 KB) more free sample memory than CL7.
  5. Header: hold `[PTN]`+`[BANK]`: `MULTI LD: ORIG PTN+PRT` (it acts on every track). A `[CUE]` group: `MULTI LD: TRK
     SEQS` / `MULTI LD: TRKS FULL` ([FUNC]); on your own slot `MULTI LD: ORIG SEQS` / `MULTI LD: ORIGS FULL`. One track
     unchanged: `T6 LOAD: TRK SEQ` etc.

- **KYOTI CL7 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL6 (its list below still applies) + the `[CUE]` group's view follows the group, and two fixes (5, 6):
  1. In Clyps on T1, hold `[CUE]`, press T3 then T5: the view jumps to T3, then T5 (the grid shows that track's slots).
  2. Still holding `[CUE]`, press T5 again (out): the view goes back to T3. Press T3 (out): no audio member is left,
     the view goes back to T1 (where you were when the group began).
  3. Add a MIDI track (`[CUE]`+`[MIDI]`+TRACK): the view is on it, on the MIDI side. Back on the audio side, removing
     an audio member never jumps the view to the MIDI track: it goes to the newest audio member, else your
     pre-group track if that was an audio track, else it stays put.
  4. `[NO]` (dismiss the group) and closing Clyps leave the view where it is.
  5. DIRECT JUMP on, playing: in Clyps hold `[PTN]`+`[BANK]` and press `[PAGE]` (ORIG PTN+PART): the header flashes
     at the same quick cadence as with DIRECT JUMP off (3 quick flashes in half a second).
  6. Load (or SAVE) a project so everything is saved. In Clyps, hold `[PTN]`+`[BANK]` and press your pattern's trig
     (`PATTERN A01` / `RELOADED FROM PROJ`): no slot gets the edited "x", on any track's view (check a few tracks).
     Same for `[PTN]`+TRACK and `[BANK]`+TRACK card reloads.

- **KYOTI CL6 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL5 (its list below still applies; CL5 was never flashed) + one fix:
  1. Save the project with its Parts saved. Edit a Part that the playing pattern does NOT use (its mark shows).
     In Clyps, hold `[PTN]`+`[BANK]` and press the trig of a pattern on that Part: that Part comes back from the
     card and its edited mark goes; the Part you are hearing is not touched.

- **KYOTI CL5 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL4 (its list below still applies, CL4 was never flashed) with the user's corrections:
  1. Header order: `T6 LOAD: TRK SEQ` ... `BNK A` on the right; a group: `MULTI LOAD: TRK SEQS`.
  2. A group on your own slot: `LOAD: ORIG SEQS` / `LOAD: ORIGS FULL` ([FUNC]).
  3. TRACK + `[YES]` / `[NO]` (temp save / reload): releasing TRACK leaves the active track as it was.
  4. SAVE BANK, then edit a pattern of that bank: ORIG brings back the bank as saved.

- **KYOTI CL4 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = CL3 + the user's 2026-11-02 changes (scope §1.11).
  1. Header: `LOAD: TRK SEQ` on the left (`[FUNC]`: `LOAD: TRK FULL`), `T6 BNK A` on the right; the MIDI side reads the
     same. `[BANK]` held alone boxes `BNK A`.
  2. No 17th ORIG slot: UP / DOWN cycle the 16 slots. The box on your own pattern's slot (where Clyps opens) reads
     `LOAD: ORIG TRK SEQ` / `ORIG TRK FULL` ([FUNC]); `[YES]` or that slot's trig brings the original back.
  3. A `[CUE]` group: `LOAD: TRK SEQS` / `LOAD: TRKS FULL`; on your own slot `ORIG SEQS` / `ORIG FULL`.
  4. Outside and inside Clyps: hold TRACK, press `[YES]` -> `TEMP TRK SAVED`; hold TRACK, press `[NO]` -> `TEMP TRK
     RELOADED` (sequence + machine / FX as saved). While playing it lands on the track's next step, and works again
     after more edits. Two TRACK keys held: both. Right after power-on / a project load / SAVE PROJECT, with no temp
     save made, a reload brings the track's original (as loaded / saved).
  5. Stock ARM / DISARM REC TRK on TRACK + `[YES]` / `[NO]`: only with the Recording Setup menu open (then no temp
     save / reload). Open Recording Setup over Clyps: arrows, trigs and `[YES]` act on the menu, Clyps stays as it was.
  6. A temp reload in Clyps: the slot reads `SAVED TRK`.
  7. SAVE PROJECT, then make edits: ORIG (and a temp reload) bring back the project as saved, not as loaded.
  8. Card reloads in Clyps: `TRK SEQ` / `RELOADED FROM PROJ` and `TRK FULL` / `RELOADED FROM PROJ`, either side.

- **KYOTI CL3 walk-through** (WIP; `out/KYOTI_WIP/KYOTI_V1.7_WITH_CLYPS/OCTATRACK_OS1.40C_KYOTI_V1.7_WITH_CLYPS.syx`)
  = KYOTI V1.7 (FINAL, `ea1ffc08…`: the DELAY fix) with Clyps (as CLYPY) in place of RELOAD_FROM_PROJECT, tied to DIRECT
  JUMP (scope §1.10). (CL1 / CL2 were built on V1.6: never flash them.)
  1. Boot: OS VERSION `KYOTI CL3`. A Flex list's FREE MEM reads ~10 MB less than on V1.7 (Clyps' buffers).
  2. Hold `[PTN]`, press `[BANK]`, let go of `[BANK]` only, press `[YES]`: `DIRECT JUMP ON` toast, Clyps stays
     open, nothing loads, no SELECT PATTERN when `[PTN]` is released. Again: `DIRECT JUMP OFF`.
  3. DIRECT JUMP ON, playing: load a slot onto a track in Clyps: it lands at the next step (not at the
     pattern's end), in time with the other tracks. An ALL load (`[FUNC]`) too.
  4. DIRECT JUMP OFF, playing: a load lands at the pattern's end (or its CHAIN AFTER point), as in CLYPY.
  5. DIRECT JUMP ON: jump to another pattern while playing: as in V1.7; Clyps loads keep working after it.
  6. RELOAD_FROM_PROJECT's chords outside Clyps are gone ([PTN]/[BANK]+TRACK outside Clyps = stock);
     inside Clyps they are the card reloads, as in CLYPY.
  7. The rest of KYOTI beside Clyps: `[FUNC]`+TRACK mutes inside Clyps follow MUTE MODE; `[TRACK]`+`[REC]` (outside
     and inside Clyps) = `REC TRIGS MUTED`; `[YES]`+TRACK (YES first) = `TRACK n TEMP SAVED`; a VARI track: an ALL load from
     a slot whose track has another TSTR / QUAN, then check PTCH / QUAN read right and the pitch follows.

- **CLYPS — CLYPY.** Image `140C_CLYPY` = CLYPX (flashed 2026-10-31, all good) + temp save / reload toasts:
  `[YES]`+TRACK `TRACK n TEMP SAVED` (one line); MIDI `MIDI TRACK n` / `TEMP SAVED`; `[NO]`+TRACK `TRACK n` /
  `TEMP RELOADED`, MIDI `MIDI TRACK n` / `TEMP RELOADED` (two lines: 122-143 px in one, the line holds 113).

- **CLYPS — CLYPX walk-through.** Image `140C_CLYPX` = CLYPW + no stray `!` beside the machine glyph in the
  group, and the card reload toast with ALL back.
  1. In Clyps, hold `[CUE]`: the active track's tab goes away with no `!` beside its glyph.
  2. Still holding `[CUE]`, TRACK 2 and TRACK 4: whole tabs, no `!`. Add the active track too: whole tab, no `!`.
  3. Release `[CUE]`, `[NO]`: the tab is back on the active track, no `!` anywhere.
  4. Card reloads in Clyps: `[BANK]`+TRACK shows `TRACK n ALL` / `RELOADED FROM PROJ` (MIDI side: `MIDI TRACK n
     ALL` / `RELOADED FROM PROJ`); `[PTN]`+TRACK still `TRACK n SEQ` / `RELOADED FROM PROJ`.

- **CLYPS — CLYPW walk-through.** Image `140C_CLYPW` = CLYPT + the whole sidebar tab for the group,
  "FULL" renamed "ALL" in the Clyps labels, no ALL in the save / reload toasts, one-line toasts where they
  fit. (CLYPV, the same without the toast change, was never flashed.) (CLYPT flashed 2026-10-31: track LEDs correct; the tab
  followed the group in its upper half only, the play-status half stayed on the active track.)
  1. In Clyps, hold `[CUE]`: no tab anywhere (both halves: machine glyph AND play-status glyph plain), no
     `!` beside a machine glyph.
  2. Still holding `[CUE]`, TRACK 2 and TRACK 4: each gets the whole tab (both halves inverted), exactly like
     a stock active-track tab; T8 (or whichever is active) none. TRACK 4 again: out; again: in.
  3. Release `[CUE]`, then `[NO]`: the whole tab is back on the active track.
  4. ALL wording: `[FUNC]` held reads `LOAD: TRK ALL` (MIDI `LOAD: MIDI TRK ALL`); on ORIG `LOAD: ORIG TRK ALL`
     / `LOAD: ORIG MIDI ALL`; in a group `LOAD: ALL` / `LOAD: ORIG ALL`.
  5. Toasts, no ALL, one line where it fits (the toast line is 113 px): `[YES]`+TRACK `TRACK n SAVED`, MIDI
     `MIDI TRACK n SAVED`; `[NO]`+TRACK `TRACK n RELOADED`, MIDI two lines `MIDI TRACK n` / `RELOADED` (one
     line would be 1 px too wide). Card reloads in Clyps stay two lines: `TRACK n SEQ` / `RELOADED FROM PROJ`
     ([PTN]+TRACK) and `TRACK n` / `RELOADED FROM PROJ` ([BANK]+TRACK).

- **CLYPS — CLYPT walk-through.** Image `140C_CLYPT` = CLYPR + multi-track loads with a `[CUE]` group
  (scope §1.9). Run CLYPR's three steps below too (CLYPR was never flashed).
  1. In Clyps, hold `[CUE]`: the header's left reads `MULTI BNK A`, the right `LOAD: SEQ`; the sidebar tab
     leaves the active track; the track LEDs show only mute / cue (green, off, flashing). Nothing is cued.
  2. Still holding `[CUE]`, press TRACK 2 and TRACK 4: both get the sidebar tab and the active track's LED
     colour (red; yellow if muted). TRACK 4 again: out; again: in. Release `[CUE]`: the group stays.
  3. Pick a slot (trig or `[YES]`): T2 and T4 each load their OWN sequence from that slot; the active track
     (not a member) keeps its own. Hold `[FUNC]`: `LOAD: FULL`, and a load brings machine / FX too.
     Transport running: each member lands as a one-track load does.
  4. Box on ORIG: `LOAD: ORIG SEQ` (`[FUNC]`: `LOAD: ORIG FULL`); `[YES]`, `[PAGE]`, `[FUNC]`+`[PAGE]`: every
     member gets its own original back.
  5. A plain TRACK 3: the slots now show T3's sequences; the tabs and LEDs stay on T2 / T4, and loads still go
     to them.
  6. Hold `[CUE]`, press `[MIDI]`, TRACK 1, `[MIDI]`, release: MIDI track 1 joins (tab on the MIDI side).
  7. `[NO]`: the group is gone, the tab and the LED colours are back on the active track, Clyps stays.
     `[NO]` again closes Clyps. Outside Clyps, `[CUE]`+TRACK cues as in stock.
  8. Wording to judge: in a group the right label drops `TRK` / `MIDI TRK` (`LOAD: SEQ`, `LOAD: ORIG FULL`):
     the long per-track labels collide with `MULTI BNK A`.

- **CLYPS — CLYPR walk-through.** Image `140C_CLYPR` = CLYPQ + three fixes.
  1. Put the box on your own pattern's slot (the highlighted one) and load it (`[YES]` or its trig):
     the highlight bar flashes like any other slot.
  2. On a Part you have saved (SAVE PART), make a FULL load that changes a track's machine / FX, then
     bring it back (`[FUNC]`+`[YES]` on ORIG, or a FULL load of the original): when the Part is again
     identical to its saved version, stock's Part-edited mark is gone; while it differs, it shows.
  3. Hold `[PTN]`+`[BANK]` inside Clyps and press `[PAGE]` (or `[YES]`): the `ORIG PTN+PART` box flashes.

- **CLYPS — CLYPQ walk-through.** Image `140C_CLYPQ` = CLYPP + SEQ / FULL on the MIDI side + new toasts.
  1. MIDI side: header `LOAD: MIDI TRK SEQ`; hold `[FUNC]`: `LOAD: MIDI TRK FULL`. A plain trig loads only
     the sequence (the track's channel / program / CCs stay); `[FUNC]` + trig brings them too. On ORIG:
     `LOAD: ORIG MIDI SEQ` / `LOAD: ORIG MIDI FULL` (`[YES]` / `[FUNC]`+`[YES]`, also `[PAGE]` / `[FUNC]`+`[PAGE]`).
  2. Card reload toasts: `TRACK n SEQ` / `RELOADED FROM PROJ`, `TRACK n FULL` / ..., `MIDI TRACK n ...`,
     and `PATTERN A06` / `RELOADED FROM PROJ`.
  3. Temp save / reload toasts: `TRACK n FULL SAVED`; MIDI `MIDI TRACK n FULL` / `SAVED`; reload
     `TRACK n FULL` / `RELOADED` (MIDI: `MIDI TRACK n FULL` / `RELOADED`); nothing saved:
     `TRACK n: SAVE FIRST!` (MIDI: `MIDI TRACK n` / `SAVE FIRST!`).

- **CLYPS — CLYPP walk-through.** Image `140C_CLYPP` = CLYPO + reloads from the CF card (scope §1.8).
  Use a throwaway copy of a project and SAVE it first (the reloads read the saved `.strd`).
  1. In Clyps, change a track's trigs, its machine settings and an FX. Hold `[PTN]` alone and press
     its TRACK key: toast `TRK n` / `CF SEQ RELOAD`; the trigs are back as saved, the machine / FX
     settings stay as you changed them. The transport keeps running if it was.
  2. Change them again. Hold `[BANK]` alone + TRACK: toast `TRK n` / `CF FULL RELOAD`; trigs AND that
     track's machine, FX, pages, scene locks come back. Other tracks of the same Part keep your
     changes (not the whole Part). No SELECT BANK after letting go of `[BANK]`.
  3. MIDI side: the same with `MIDI TRK n` (channel, program, CCs come back with FULL).
  4. Hold `[PTN]`+`[BANK]` and press a TRACK key: no reload.
  5. Change several tracks of a pattern and its Part. Hold `[PTN]`+`[BANK]` (from outside Clyps) and
     press that pattern's trig: toast `PTN A05 CF RELOAD`; the whole pattern and its Part are as saved;
     Clyps closes. Pressed inside Clyps: the same, Clyps stays. Try another pattern than the
     playing one too (it reloads that one, of the playing bank).
  6. A project never saved: stock's "THIS BANK HAS NEVER BEEN SAVED!" message, nothing changes.

- **CLYPS — CLYPO walk-through.** Image `140C_CLYPO` = CLYPN (flashed, all good) with a shorter load
  confirmation: after a load the select box flashes inverted 3 times in 0.5 s (was ~0.75 s, faster).

- **CLYPS — CLYPN walk-through.** Image `140C_CLYPN` = CLYPM + new header words and the chord's grid.
  1. Header left: `T6 BNK A`, always (never hidden). Right: `LOAD: TRK SEQ`; `[FUNC]`: `LOAD: TRK FULL`;
     on ORIG `LOAD: ORIG TRK SEQ` / `LOAD: ORIG TRK FULL`; MIDI side `LOAD: MIDI TRK`, on ORIG
     `LOAD: ORIG MIDI TRK`; chord held `LOAD: ORIG PTN+PART`.
  2. In Clyps, hold `[BANK]` then `[PTN]`, and also `[PTN]` then `[BANK]`: the grid shows the same
     pattern view both ways (your pattern red, patterns with data green). `[BANK]` alone still
     shows the bank view. With the chord held a trig does nothing yet (the pattern reload comes next).
  3. `[PTN]` then `[BANK]`, let go of `[BANK]` first: `[PTN]` + trig is again a stock pattern change.
  4. While `[PTN]`+`[BANK]` are held (begun outside or inside Clyps) the select box is gone from the
     slots; let go of either key: it is back on the slot it was on.
  5. `[PTN]`+`[BANK]` held + `[YES]`: the same ORIG PTN+PART restore as + `[PAGE]`; chord begun
     outside Clyps: Clyps closes after; begun inside: it stays open.

- **CLYPS — CLYPM walk-through.** Image `140C_CLYPM` = CLYPL (its 4 steps below) + the audio temp
  reload now brings the whole sound back.
  1. On an audio track, hold `[YES]`+TRACK (temp save). Change its machine settings, FX and a scene
     lock, and edit a trig. Hold `[NO]`+TRACK: the sequence AND the machine, FX, page values, scene
     locks and LFO designer are back as saved (stopped: at once; playing: at its next step).
  2. The Part shows as edited afterwards (as after any load with machine / FX).
  3. Load an unnamed sequence from another bank: your pattern's slot reads e.g. `B14 06 TR` (bank,
     2-digit pattern, 2-digit trig count); `B04 LOCKS` / `B04 ---` for the other kinds.
  4. Empty slots: `---` sits in the middle of the label (places 4-6).
  5. Unnamed slots with trigs read like that: `A01 15 TR` (bank, pattern, trig count; no dashes).
  6. Load confirmation: after a trig or `[YES]` load, the select box flashes as an inverted bar
     (text inverted) for about 0.75 s. An arrow, `[BANK]`+arrows, or a TRACK key during it stops
     it at once; another trig restarts it on the new slot. `[YES]` / `[PAGE]` with the box on
     ORIG flashes the ORIG header box the same way.
  7. Mutes in Clyps: `[FUNC]`+TRACK mutes / unmutes that track as in stock; Clyps stays open and the
     active track does not change.
  8. Parts menu in Clyps: `[FUNC]`+`[MIDI]` opens the Parts menu over Clyps; leave it (`[NO]`): Clyps
     is still there, as it was. Other stock menus / windows opened from Clyps now also open over it
     instead of closing it -- tell me if any of them misbehaves that way.
- **CLYPS — CLYPL walk-through.** Image `140C_CLYPL` (CLYPK, all points passed + new wording).
  1. Audio: `LOAD: TRK SEQ`; hold `[FUNC]`: `LOAD: TRK SEQ/MCH/FX` (the left side then reads only
     `T6`, there is no room for `BANK X` beside it).
  2. Box on ORIG: `LOAD: ORIG TRK SEQ`; with `[FUNC]`: `LOAD: ORIG TRK SEQ/MCH/FX` (left: `T6`).
  3. MIDI side: `LOAD: MIDI TRK`, the box on `MIDI TRK`; on ORIG: `LOAD: ORIG`.
  4. Chord held: `LOAD: ORIG PTN/PART` (unchanged).

- **CLYPS — CLYPK walk-through.** Image `140C_CLYPK` (CLYPJ + your changes after flashing it).
  1. Boxes: the highlight bar and the select box have square corners again.
  2. Header: `LOAD: ` then `SEQ` / `SEQ/MCH/FX` (`[FUNC]`) in a dark box (square corners). On ORIG:
     `LOAD: ` then `ORIG SEQ` / `ORIG SEQ/MCH/FX` (`[FUNC]`) / `ORIG` (MIDI) in a dark box; with the
     chord held: `LOAD: ` + a dark `ORIG PTN/PART`. Holding `[BANK]` alone: `BANK X` in a dark box.
  3. The select box's trig LED looks like a stock p-locked trig: red, with a short yellow flash
     at stock's own rate. Compare it with a real p-locked trig outside
     Clyps (GRID REC). Your pattern stays solid red; a cued load solid yellow.
  4. Box on ORIG (track changed): all four page LEDs red with the same p-lock yellow flash. Run ORIG
     (`[YES]`, or `[PAGE]`): solid red. Cued while playing: solid yellow until it lands, then red.
     Chord held: the same for the whole pattern; chord + `[PAGE]`: solid red after.
  5. Slots without a name read `-06 TRGS-` (two digits, a leading 0 below 10); `LOCKS` / `---` as before.

- **CLYPS — CLYPJ walk-through.** Image `140C_CLYPJ` (CLYPH + your 2026-10-29 changes; CLYPI was
  never flashed).
  1. Looks: the highlight bar and the select box have their 4 corner pixels off. Header: an
     outline (no fill) round `BANK X` while you hold `[BANK]` alone; `LOAD: ` then an outlined
     `SEQ` / `SEQ/MCH/FX` (`[FUNC]`); on ORIG `LOAD: ORIG SEQ` / `ORIG SEQ/MCH/FX` / MIDI `ORIG`.
  2. `[BANK]` outside Clyps: nothing on press; SELECT BANK on release. `[BANK]`+trig still picks a
     bank. Entering Clyps `[BANK]` first: no SELECT BANK flash, and no box round `BANK X`.
  3. Grid: your pattern red, a cued load solid yellow, the select box flashing red.
  4. `[PAGE]`: this track's original sequence; `[FUNC]`+`[PAGE]`: with its machine / FX.
  5. Hold `[PTN]`+`[BANK]` (from outside): Clyps opens showing `LOAD: ORIG PTN/PART` (left side
     `T6` only); all four page LEDs: red if the pattern is all original, flashing red if not. Press
     `[PAGE]`: the whole pattern and its Part come back (cued while playing), and Clyps closes.
     Same chord pressed inside Clyps + `[PAGE]`: the same restore, Clyps stays open.
  6. Box on ORIG: all four page LEDs red (original) / flashing red (changed) / yellow (restore cued);
     move off ORIG and let go of the chord: the page LEDs step as normal again.
  7. Temp save a track (`[YES]`+TRACK), load another slot onto it, reload it (`[NO]`+TRACK): your
     pattern's slot reads `SAVED SEQ`; nothing reads SAVED in the header.

- **CLYPS — CLYPH full test list.** Image `140C_CLYPH` (CLYPG + FULL loads; CLYPG was never
  flashed, so its items are in here). Use a **throwaway copy** of a project with: patterns using
  different Parts (different machines / FX on a track), one PER TRACK pattern with CHAIN AFTER = 4,
  one NORMAL pattern, a 2x-scale track, and MIDI tracks with different channels / programs.
  A. Boot and basics
     1. The unit boots and plays a project; samples load as usual.
     2. Open with `[PTN]` held + `[BANK]`, and again with `[BANK]` held + `[PTN]`: no SELECT window
        or toast; letting go of both keys keeps Clyps open; `[NO]` closes it.
     3. After closing: stock `[PTN]` / `[BANK]` taps open their windows, trigs edit, no key stuck.
  B. `[BANK]` / `[PTN]` inside Clyps (new in CLYPG)
     4. Hold `[BANK]`: `BANK X` in the header is boxed and inverted (like `ORIG`); the arrows page
        the bank; let go: box gone, no SELECT BANK.
     5. Tap `[BANK]`: SELECT BANK opens over Clyps and stays; `[NO]` closes it, Clyps stays. Tap
        `[BANK]` twice: the second tap closes it.
     6. `[BANK]` held + trig: bank pending (`BANK X: SELECT PTN`), Clyps stays, nothing changes yet;
        then a trig: real bank + pattern change, Clyps closes. Once with `[BANK]` let go between.
     7. Tap `[PTN]`: SELECT PATTERN over Clyps; `[NO]` closes it. `[PTN]` + trig: real pattern
        change for all tracks, Clyps closes.
     8. The `[PTN]`+`[BANK]` chord pressed again inside Clyps: nothing.
  C. MIDI side
     9. In Clyps, `[MIDI]`: view and grid switch side at once; again: back.
     10. MIDI side: no `LOAD: SEQ` in the header; `[FUNC]` changes nothing; `ORIG` reads `ORIG`.
  D. Loads, stopped
     11. Plain trig on an audio track: sequence only; machine / FX unchanged.
     12. `[FUNC]` held: header `LOAD: SEQ/MCH/FX`; `[FUNC]` + trig on a slot whose pattern has
         another Part / machine: sequence + machine, FX, page values, scene locks, LFO designer;
         the pages show the new values; Part marked edited. `[FUNC]`+`[YES]` on the box: the same.
     13. MIDI track: a plain trig brings channel, bank, program, page values with the sequence.
         Tell me if anything stays behind (e.g. the arpeggiator note sequence).
  E. Loads, playing (never confirmed on hardware so far)
     14. Default CHAIN AFTER: trig -> slot flashes yellow, lands at the end of the pattern, red.
     15. PER TRACK pattern, CHAIN AFTER = 4: lands at the next 4-step point, in step with the other
         tracks (a 64-step sequence picked near step 9 enters at its own step 9-ish, not step 1).
     16. A 2x track onto a 1x track and the reverse: lands on time at its own rate.
     17. Pick a slot, then pick the slot already playing: the cue is cancelled.
     18. Cue a load, then a stock pattern change that lands first: the Clyps cue is dropped.
     19. Cue on several tracks (TRACK keys between picks): all land together.
     20. `[FUNC]` + trig while playing: the machine / FX change lands with the sequence; the other
         tracks play on undisturbed. Try FLEX -> STATIC or THRU, and to / from PICKUP.
  F. Originals
     21. Box on `ORIG`: `ORIG SEQ`; with `[FUNC]`: `ORIG SEQ/MCH/FX`. After a FULL load, `[YES]` puts
         the sequence back (machine stays new); `[FUNC]`+`[YES]` puts both back.
     22. `[PAGE]` undoes a load and a grid edit on the track; `[FUNC]`+`[PAGE]` restores every changed
         track of the pattern on one landing; playing: cued like a load.
     23. NORMAL pattern: load a slot of another length (it turns PER TRACK), then `[PAGE]`: NORMAL
         again, plays as before.
     24. The "x" left of a slot number: appears after a change, goes after a restore.
  G. Saved sequences (outside Clyps)
     25. Hold `[YES]` + TRACK n: `TRK n SAVED` toast. Change the track, hold `[NO]` + TRACK n:
         `TRK n RELOADED`, at once (stopped) / at its next step in step (playing). Nothing saved:
         `TRK n: SAVE FIRST`. Quick `[YES]` / `[NO]` taps still ARM / DISARM.
     26. MIDI track: save, change its channel, reload: the channel comes back too.
  H. Names (passed in CLYPF; one quick check)
     27. A named slot keeps its name after a load / ORIG / save + reload project.
  I. Lifetime and stress
     28. LOAD PROJECT, and a power cycle: saved sequences gone, `ORIG` = the project as loaded.
     29. Repeat B, D, E in a loop, both chord orders, different release orders: no stuck window,
         dead key or frozen panel.

- **CLYPS — CLYPG walk-through.** Image `140C_CLYPG`. As CLYPF (below), plus stock `[PTN]` /
  `[BANK]` inside Clyps and the BANK box. Open Clyps with the chord and let go of both keys first.
  1. Hold `[BANK]`: the header's `BANK A` turns into a dark box with lit letters (like `ORIG`).
     With it held, the arrows page the shown bank. Let go: the box goes, and no SELECT BANK
     appears.
  2. Tap `[BANK]` (no arrows): SELECT BANK opens over the Clyps view and stays. `[NO]` closes it;
     Clyps is still open. Tap `[BANK]` again, then tap it once more: the second tap closes it.
  3. Hold `[BANK]`, tap a trig: that bank is picked (`BANK x: SELECT PTN`), Clyps stays open and
     the playing bank has not changed. Tap another trig: a real bank + pattern change (cued if
     running), and Clyps closes. Try it once with `[BANK]` let go between the two trigs too.
  4. Tap `[PTN]`: SELECT PATTERN opens over Clyps; `[NO]` closes it, Clyps stays. Hold `[PTN]` and
     tap a trig: a real pattern change for all tracks, and Clyps closes.
  5. In Clyps, press the `[PTN]`+`[BANK]` chord again: nothing happens (no window, no change).
  6. After each of the above, outside Clyps: the trigs edit the sequence as normal, and a stock
     `[PTN]` / `[BANK]` tap still opens its window (nothing left stuck).
  7. In Clyps, press `[MIDI]`: the view and the grid switch to the MIDI track (slots, red / green)
     at once; press it again: back to the audio track.
  8. On the MIDI side: the header's right side shows no `LOAD: SEQ`, and holding `[FUNC]` changes
     nothing there. (A MIDI load still copies the sequence only; the track settings come later.)

- **CLYPS — CLYPF walk-through.** Image `140C_CLYPF`. As CLYPE (below), plus the new layout and
  names saved with the project. **Use a throwaway copy of a project for steps 4–5.**
  1. Layout: the "x" sits left of each number; the bars / boxes are narrower and the x is outside
     them; column 2's x is clear of column 1's bar / box; the select box is a full box, also
     right under the highlight.
  2. Name a slot (`[FUNC]`+`[BANK]` in Clyps), then SAVE PROJECT. Power-cycle, open Clyps: the
     name is there. Rename it, then RELOAD PROJECT: the saved name is back. Same with SAVE BANK /
     RELOAD BANK.
  3. LOAD another project and back: each project keeps its own names.
  4. EXPORT TO SET the throwaway project: the export finishes with no error; load the exported
     copy: its names are there.
  5. DELETE PROJECT the throwaway project: it is deleted with no "COULD NOT COMPLETELY DELETE"
     message (that message means our files were left behind -- tell me).
  On the card, each project folder now has clyps01..16.work / .strd files (2.5 KB each).

- **CLYPS — CLYPE walk-through.** Image `140C_CLYPE`. As CLYPD (below), plus the "edited" mark:
  1. After power-on or a project load, open Clyps: no slot has the small "x" left of its number.
  2. Load a sequence onto your pattern: your slot gets the x. Edit a trig in another pattern
     (outside Clyps), come back: that slot has it too.
  3. `[PAGE]` / `ORIG` (or a temp reload of the original, or a reload from the project): the
     x goes away. Edit the trig back by hand: it goes away too (the slot equals its original).
- **CLYPS — CLYPD walk-through** (names; still valid in CLYPE):
  1. In Clyps, put the box on a slot and press `[FUNC]`+`[BANK]` (EDIT): stock's name editor
     opens, titled `RENAME SEQUENCE`. It stops taking characters after 9. Check the screen under
     the editor looks normal (an emulator render showed odd text there).
  2. Type a name, `[YES]`: you are back in Clyps and the slot shows the name instead of its trig
     count. `[NO]` in the editor keeps the old name. On `ORIG`, `[FUNC]`+`[BANK]` does nothing.
  3. Load that slot onto your pattern: your slot shows the name too. A temp save / reload of the
     track keeps it; `ORIG` / `[PAGE]` brings back the name it had when loaded (none, for now).
  4. Names are not saved yet: a project load or a power cycle clears them.

- **CLYPS (WIP, test image `140C_CLYP9`)** — not in it yet: DIRECT JUMP timing, FULL loads, the
  page LEDs. New since CLYP7: its code and ~9.6 MB of buffers live in DRAM (the FREE MEM / MEMORY
  page still reads the stock total), saved sequences (F), originals (G). Use a project with a few
  patterns whose tracks differ (lengths, a 2x track, one pattern in PER TRACK mode with CHAIN
  AFTER = 4, one in NORMAL mode). Save the project on the card before you start.
  0. Boot: the unit starts normally and plays a project; samples load as usual.
  A. Opening and closing
     1. Hold `[PTN]`, press `[BANK]`: the Clyps window opens (header `T<n> BANK <x>`,
        `LOAD: SEQ`, 2 × 8 slots); the trigs light (full green = sample/note trigs, half green
        = other data only, off = empty, red = the sequence on the track). Release: no SELECT
        PATTERN, no SELECT BANK, no toast. Repeat with `[BANK]` first (SELECT BANK may flash
        for a moment: no release deferral in this image).
     2. Released without loading: the window stays (latched). `[NO]` closes it.
     3. After every close: `[PTN]` alone → SELECT PATTERN, `[BANK]` alone → SELECT BANK,
        trigs edit, every key responds.
  B. In Clyps (held or latched)
     4. UP/DOWN move the cursor 1 → 16 and wrap; LEFT/RIGHT change the bank A ↔ P and wrap,
        holding repeats quickly; the slots and trig LEDs follow.
     5. A TRACK key changes the track; the header, slots and LEDs follow. Then press `[MIDI]`
        and open Clyps on the MIDI side: the header reads `M<n>`, and the slots and trigs show
        the MIDI tracks' sequences (CLYP6 showed the audio tracks here). Load one: it lands on
        the MIDI track. (Double-tapping a TRACK key runs stock's double tap and closes Clyps.)
     6. Holding `[FUNC]` shows `LOAD: SEQ/MCH/FX` in the header (label only for now).
     6a. With the chord held, `[YES]` does nothing. Latched, hold `[PTN]` and tap `[YES]`: nothing
         loads and Clyps stays (DIRECT JUMP's toggle in KYOTI; this image has no DIRECT JUMP).
  C. Loads, transport STOPPED
     7. Chord held, tap a trig: that slot's sequence is on the track at once, its LED red;
        Clyps stays until you release the chord, then closes.
     8. Latched: move the cursor, `[YES]` → loads it and closes; or tap a trig → loads, closes.
     9. The bank shows unsaved changes afterwards (a load is an edit); stock reload brings the
        saved sequence back.
  D. Loads, transport PLAYING
     10. Pattern with CHAIN AFTER at its default: chord held, tap a trig → the slot turns
         **yellow**; at the end of the pattern it turns **red** and the new sequence plays from
         step 1, on time.
     11. PER TRACK pattern, CHAIN AFTER = 4: the load lands at the next 4-step point and plays
         **in step with the other tracks**; e.g. a 64-step sequence picked around step 9 enters
         at its own step 9 (or the next 4-step point), not at step 1.
     12. A 2x-scale track loaded onto a 1x track (and the reverse): lands on time at its own rate.
     13. Pick a slot, then the slot already playing: the yellow cue is cancelled.
     14. Cue a sequence, then cue a stock pattern change that lands first: the Clyps cue is
         dropped.
     15. Cue on several tracks (change track with TRACK keys between picks): all land at the
         same point.
  F. Saved sequences (one per track)
     16. In Clyps, `[FUNC]`+`[YES]`: the header shows a dark `SAVED` box (until the next key);
         Clyps stays.
     17. Load another slot onto the track, then `[FUNC]`+`[NO]`: the saved sequence is back.
         Stopped: at once. Playing: at the track's next step, in step with the other tracks
         (not from step 1). While it plays, the header shows `SAVED` and no slot is red.
     18. Change bank and pattern, `[FUNC]`+`[NO]` there: the saved sequence plays on that track.
         `[FUNC]`+`[NO]` on a track with nothing saved does nothing.
  G. Originals
     19. Load a slot onto a track, then UP from slot 1 (or DOWN past 16): the cursor reaches
         `ORIG` (no slot highlighted, a dark `ORIG` box in the header). Latched: `[YES]` puts the
         track back as it was before Clyps and closes. A track Clyps never touched has no `ORIG`.
     20. Load two different slots one after the other onto the same track, close Clyps, edit a
         trig, open Clyps again, `[PAGE]`: the track is back as it was before the FIRST load
         (the edit is gone too).
     21. Load onto three tracks, then `[FUNC]`+`[PAGE]`: all three come back on one landing.
     22. Playing: `[PAGE]` is cued like a load (lands at the end of the pattern / the next
         CHAIN AFTER point, in step).
     23. A NORMAL pattern: load a slot with another length (the pattern turns PER TRACK), then
         `[PAGE]`: the pattern is NORMAL again and plays as before.
  H. Lifetime
     24. LOAD PROJECT (or reload it): no `ORIG`, `[FUNC]`+`[NO]` does nothing.
     25. Power cycle: the same; the saved project's own sequences are intact.
  E. Stress: repeat A–D and F–G in a loop, both chord orders, holding and releasing in
     different orders. Nothing sticks: no stuck window, no dead keys, no frozen panel.

---

- **RELOAD_FROM_PROJECT walk-through, FINAL 2026-11-14** (Clyps' CL26-CL34 rules ported; passed on the author's MKI
  with the standalone `140C_RLCP4`, mainos `fc25a994…`, 2026-11-14). Start from a SAVE PROJECT, transport running. Gestures as before: `[PTN]` + `[TRACK n]` = the track's
  sequence from the card; `[BANK]` + `[TRACK n]` = its sequence + its Part slice (FULL); the pattern reload as before.
  1. **In phase, never a step late:** change T1's trigs, then `[PTN]` + `[TRACK 1]` at many different moments
     (mid-step, the last step of the pattern, with T1 at a different length / scale than the master): the saved trigs
     take over on the next step, in phase with the other tracks, never offset by a step.
  2. **FULL settings only with the first trig that sounds:** give T1 a sample that rings, change its filter / pitch a
     lot, then `[BANK]` + `[TRACK 1]` a couple of steps before a step without a trig: the ringing sample keeps the
     changed settings until the saved sequence's first sounding trig; from that trig on, the saved settings.
  3. **Trig conditions continue:** a `1:2` trig on T1 and the same `1:2` on T2; change T1, reload it: T1's `1:2` stays in
     step with T2's (it does not restart). A `PRE` trig right after the reload plays. Holding `[FILL]` across a reload
     keeps it. Also after STOP -> PLAY, a few bars in.
  4. **Unchanged:** the pattern reload, MIDI tracks (`[MIDI]` side), the toasts, stopped reloads (at once).
- **DIRECT_JUMP_KYOTI `140C_KDJC6` walk-through** (WIP, 2026-11-14; V7.2; NOT yet run on hardware). `[PTN]` + `[YES]`
  -> `ON`, transport running.
  1. **Pops (the main reason for this build):** jump ([PTN] + trig) between patterns at many moments; compare with
     stock's own change. If a pop remains, note: the crossfader at an end or in the middle? the two patterns on the same
     Part or different Parts? a sample still ringing on the switch step?
  2. **Never a step off:** jumps between patterns of different lengths (A01 64 steps <-> a 16-step one) and with tracks
     at other scales: every track lands in time, clock-locked, no one-step slip.
  3. **A cue in the last step:** a track at 1/4x, cue during the outgoing pattern's last step: the jump lands on its
     grid point in time (V7.0.1 could land 11 ticks late). A cue in the very last tick before a landing point goes to
     the next one (about 21 ms at 120 BPM): normal.
  4. **Trig conditions:** `1:2` / `1:4` trigs on the incoming pattern carry on as if it had been playing since PLAY (they
     do not restart at the jump); a held `[FILL]` survives the jump; a `PRE` trig right after the jump plays.
  5. **LFO AUTO CHANGE on** (project settings), jump to a pattern on another Part with a sample ringing: the ringing
     sample's LFO is not reset at the jump; each track's new LFO starts with its first trig. With it off: as stock.
  6. **Unchanged:** Part change on a jump, program change on re-cue, MIDI tracks, DIRECT JUMP off = stock.
- **DIRECT_JUMP_KYOTI `140C_KDJC9` -- A/B against `140C_KDJC8`** (WIP, 2026-11-15; V7.2.2 = V7.2 + the tracks the
  switch will silence are released with stock's note-off about a tick before the boundary; `140C_KDJC8` is the same
  build without it). NOT yet run on hardware. The case: OT DEMO, CONTROL > SEQUENCER > SILENCE TRACKS on, T8 as MASTER
  TRACK with different FX in A05 (Part 2) and A03 (Part 1), a sample ringing, DIRECT JUMP on, jump A05 -> A03 (`[PTN]` +
  trig 3; landing on a step where A03 has no trig, and on a 2-step point).
  1. **KDJC8:** the pop at the switch (as reported on KDJC6).
  2. **KDJC9:** no pop; the outgoing sound fades out over the last moment before the boundary (about a tick, ~21 ms
     at 120 BPM) instead of being cut on it. Listen also that the new pattern's first trigs still sound at full level.
  3. **KDJC9, SILENCE TRACKS off:** exactly as KDJC8 (nothing is released when no track is silenced).
  4. Items 2-4 and 6 of the KDJC6 list above: unchanged.
  - **Result (the user, 2026-11-15):** V7.2.2 flashed (the KDJ7-named syx 81014221…, mainos 7c6131e7… = KDJC9's
    code): "The DJ on, silence tracks ON, pattern change pop seems to be fixed." Items 2 (first trig level), 3 and 4
    not reported separately. Correctly named pair for further tests: out/ab/KDJC8/ (syx 5a906055…) and out/ab/KDJC9/
    (syx eb2436c0…).

- **DIRECT JUMP V7.3 -- the last restart is the time origin** (FINAL 2026-11-16). Images (all
  WIP, OS VERSION in brackets): `out/KYOTI/OCTATRACK_OS1.40C_KYOTI_V1.8C.syx` (`KY18C DJR1`, Clyps + DIRECT JUMP),
  `out/KYOTI/OCTATRACK_OS1.40C_KYOTI_V1.8.syx` (`KY18 DJR1`, RELOAD + DIRECT JUMP),
  `out/DIRECT_JUMP_KYOTI/OCTATRACK_OS1.40C_DIRECT_JUMP_KYOTI.syx` (`140C_DJR1`), `out/CLYPS/OCTATRACK_OS1.40C_CLYPS.syx`
  (`CLYPS DJR1`) -- hashes in NOTES 2026-11-16 (`dj-restart`). What changed: after a NORMAL pattern change (DIRECT JUMP
  off, a chain, the arranger) a jump lands in phase with the pattern that started at that change, not with PLAY; its
  trig conditions count from that change too, as RELOAD's and Clyps' loads already did. Setup: a project with A01 =
  16 steps, A02 = 12 steps, A03 = 12 steps (all 1x), a `1:2` hi-hat trig on step 1 of a track in A02 and A03 (and a
  plain kick on every 4th step, to hear the bar).
  1. **The restart case (by ear):** DIRECT JUMP **off**, PLAY on A01. Cue A02 the normal way: it starts at A01's end.
     Now `[PTN]` + `[YES]` (`DIRECT JUMP ON`) and, about 4 steps into A02, jump to A03 (`[PTN]` + trig 3). A03 must
     land **in phase with A02** -- on A02's next step, at the step A02 was about to play (step 5 here), not on step 9
     (where V1.8 / V1.8C land: A03's phase counted from PLAY). The bar does not shift; the kick stays on the beat.
  2. **`1:2` stays in step:** in case 1, A03's `1:2` hi-hat plays on the same passes as A02's would have: A02 started
     its first pass at the change, A03 carries on from there (it does not restart at the jump, and it is not counted
     from PLAY). Jump back and forth A02 <-> A03 a few times: the `1:2` never skips or doubles.
  3. **RELOAD beside it** (`KY18 DJR1`): after case 1, reload the hi-hat track (`[PTN]` + `[TRACK n]`): its `1:2` stays
     in step with the other tracks' `1:2` trigs (before: it could fall one pass out against them).
  4. **A Clyps load beside it** (`KY18C DJR1`): after case 1, load another 12-step sequence with a `1:2` trig onto one
     track from Clyps: its `1:2` stays in step with the untouched tracks'.
  5. **Other normal changes are restarts too:** the same as case 1 with a CHAIN AFTER point in A01 (e.g. CHAIN AFTER 16
     on a 64-step A01, so A02 starts mid-A01), and with a pattern chain that ends on A02: the jump lands in phase with
     A02 as it started.
  6. **Without a normal change nothing changed:** PLAY, DIRECT JUMP on from the start, jumps between patterns of
     different lengths and scales: exactly as V7.2.2 (clock-locked to PLAY, cue in the last step, `1:2` across jumps,
     LFO AUTO CHANGE, SILENCE TRACKS -- the `140C_KDJC6` / `KDJC9` lists above). STOP -> PLAY counts from PLAY again.
  7. **Unchanged:** DIRECT JUMP off = stock; Clyps' ORIG PTN+PRT with DIRECT JUMP on (a self-jump, not a restart) and
     off (stock's change to itself: a restart); Program Change on re-cues; MIDI tracks.
  - **Result (the user, 2026-11-16):** `KY18C DJR1` flashed (syx e50d8f5e…, mainos 9d1a29c9… = KYOTI V1.8C's FINAL):
    all three by-ear checks pass -- A03 lands in phase with A02 after the normal change, `1:2` stays in step, and a
    Clyps one-track load after the jump stays in step. `KY18 DJR1` (RELOAD after a jump) not flashed: emulator only.
- **KYOTI with Clyps "KY+CL DJC6"** (WIP, 2026-11-15; Clyps CL35 c72b4bc + DIRECT JUMP V7.2.2): the KDJC9 A/B above,
  inside and outside Clyps, then the DJC3 list below. NOT yet run on hardware.
- **KYOTI with Clyps "KY+CL DJC3" walk-through** (WIP, 2026-11-14; Clyps CL34 bc04617 + DIRECT JUMP V7.2; NOT yet run
  on hardware). Clyps behaves exactly as the CL34 already on the unit (its list: trkseq FLASHING.md "KYOTI CL34"); RELOAD
  is not in this image (Clyps' own card reloads are). Then:
  1. The DIRECT JUMP list above, items 1-5, inside and outside Clyps.
  2. **Clyps + DIRECT JUMP together** (LFO AUTO CHANGE on, a sample ringing): a Clyps FULL load, then a pattern jump
     before its first trig -- to a pattern on the same Part and on another Part; and a jump, then a Clyps FULL / SEQ load
     on a track before its first trig: settings only ever change with a trig that sounds, never on the ringing sample,
     and nothing stays stuck (the next trigs sound with the right Part).

## 5. Reverting to the official firmware

Reflash the official one with the **same steps in §3**, sending
`downloads/extracted/OCTATRACK_OS1.40C.syx`. Your CF card and projects are not affected.
Nothing the features store survives a revert except the PERSONALIZE block, which an EMPTY
RESET clears, and one VARISPEED setting:

- **VARISPEED / VARISPEED_EMUS / KYOTI: set every VARI back to OFF, AUTO, NORM or BEAT
  before reverting, and save.** A track's `TSTR` VARI is saved in the Part, and a sample's
  audio-editor TIMESTRETCH VARI is saved in its `.ot` file. Stock firmware does not know
  the value: it plays such a track with NORMAL timestretch instead of tape-style, and its
  `TSTR` field may show junk text.

---

## 6. If flashing fails, or the flashed OS misbehaves

**First, always: get back to a known-good OS** — the §1 recovery path works even from a
black or "Z" screen. Then work out what happened.

### (a) The transfer or flash never completed

Symptoms: SysEx Librarian errors or stalls; the TRIG lights stop advancing; "PREPARING
FLASH" never appears; the CF `.bin` path reports `-2` (not a valid OS), `-3` (length) or
`-4` (checksum).

This is almost never the patch — it's the transport. The builds differ from stock by at
most several kilobytes and repack through the same checksummed container as the
official file.

- **MIDI:** lower SysEx Librarian's send speed. Use a real 5-pin DIN interface; try
  another interface or cable.
- **CF card:** re-copy the `.bin` to the card **root**, **eject properly** (a cached,
  truncated write is the usual `-4`), and re-seat the card.
- Re-verify the file: `elektron-firmware-tool -i <file>.syx` must print `checksums : ok`;
  for the `.bin`, `python3 tools/bin_decode.py <file>.bin` must print `✓ COINCIDE`. If
  either fails, rebuild it.

### (a-bis) It boots, but audio is garbled — power-cycle first

An OS upgrade rewrites program memory but does **not** clear the DSP state RAM, so audio
can be garbled right after `UPDATING FLASH` — worst on delay and reverb. **Turn the unit
fully off and on before judging anything.**

### (b) It finished "UPDATING FLASH", but won't boot, traps or hangs

The feature you flashed is suspect. Recover with §1, then flash stock or another final
build to confirm the unit itself is fine, and report which build failed. You are never
stuck: the §1 recovery path always brings the unit back.

### (c) It boots and runs, but a feature doesn't work

- **Did the flash take?** Check OS VERSION against §4. PERSONALIZE is reset by every
  flash — features are off until you re-enable them.
- **Re-run the quick check** from §4.
- **A regression** (something that worked on stock misbehaves): note the exact steps and
  whether it also happens on stock. Report both.

---

## Risk notes

- This firmware is **modified by you, for your own unit, for study.** It is not official
  Elektron firmware and has no support from them.
- Every patch is checked in emulators before it is flashed. That is necessary, not
  sufficient: builds that passed every emulator check have still misbehaved on hardware.
  Each feature's hardware status is in [`README.md`](README.md) — read it before you
  flash, and have the recovery net ready (§1, §6).
- The only truly delicate moment is **"UPDATING FLASH"**: don't cut power there.
- The risk of a *hard*, unrecoverable brick is very low: a normal OS update does not
  touch the bootloader.
