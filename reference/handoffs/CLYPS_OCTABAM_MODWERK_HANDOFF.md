# CLYPS -> octabam and Modwerk (handoff, 2026-12-01)

**Goal:** make CLYPS available as an octabam module and as a Modwerk module, each ending in a PR
(sambanks/octabam, repeat98/modwerk). The work happens in stages. Every design question goes to the user
before anything is built. Every image the user flashes is handed over as the full .bin path and its sha256.
Nothing is promoted or posted without the user's word.

**Naming:** "CLYPS" (capital letters) is the whole module: module ids, manifests, PR titles, docs.
Parts of it keep their own case: "Clyps View", the Clyps manual, and so on. The person is "Zac Kyoti".
"Zac-Kyoti" is only the GitHub login, used in paths and `author=` fields.

## 0. Start

1. Read `CLAUDE.md`, then the newest `## Session` / dated blocks of `NOTES.md`. Grep NOTES for the thread's
   keywords (clyps, octabam, modwerk, DRAM, SUPERSEDE) and read every hit. Don't stop at the last pointer.
2. Read these memory files (`~/.claude/projects/-Users-kyoti-m4/memory/`):
   - ot-clyps-scope
   - clyps-exclusive-combos
   - octabam-module-pr-checklist (the 2026-11-28 AGENTS.md block overrides its gate items)
   - shared-octabam-clone-hazard
   - octabam-emu-is-slow-not-hanging
   - modwerk-author-workflow
   - modwerk-agent-board-routine
   - modwerk-no-beta-access-needed
   - modwerk-bp-port (the most recent port of ours to Modwerk, and what broke)
   - ot-bp303-hands-off
   - ot-final-copy-in-main
   - feedback-build-emu-fixtures-yourself
3. Create a worktree: `tools/worktree.sh new clyps-port`. There is ONE branch, `main`. Commit explicit paths
   only: never `git add -A`, never bare `git stash`, never force-push. The commit hook assigns
   `tools/clyps/*` and the Clyps diags to thread `trkseq`, so commits touching them need `Thread: trkseq`.
4. Copy this file into the worktree (`reference/handoffs/`) and commit it first.
5. **Correct the record.** START_HERE.md §6 and memory still call octabam #1304 (the RELOAD pin PR) "open".
   The user says it is not. Check what happened with `gh` as Zac-Kyoti (`gh auth status` first; never the
   personal account), fix START_HERE §6, and note it in NOTES.

## 1. What CLYPS is today (all FINAL; CLYPS 2 main `ce499b4`, re-promoted with C2-AG..AI 2026-12-03 and machine limits + Multi re-entry 2026-12-05)

| Image | Builder | mainos pin | Contents |
|---|---|---|---|
| CLYPS | `build_kyoti.py --clyps-standalone` (via `build_clyps.py`) | `590c59cc…` | CLYPS + DIRECT_JUMP_KYOTI + BATCH_BUGFIXES |
| KYOTI V1.8C | `build_kyoti.py --clyps` | `db09ff4b…` | KYOTI + CLYPS |
| KYOTI V1.8BC | `build_kyoti.py --clyps-bp` | `62f33ac8…` | V1.8C + BLACKPYRAMIDS_303 (flashed, HW-confirmed MKI) |

- **Sources:** `tools/clyps/patch_clyps.s` and `tools/clyps/clyps_reload.s`.
- **Scopes:** `reference/handoffs/CLYPS_SCOPE.md` and `CLYPS_2_SCOPE.md`.
- **Manual:** `docs/clyps/MANUAL.md`. It belongs to the manual session; don't edit it.
- **Hook sites:** listed in the `build_clyps.py` docstring, about 29 sites:
  - PTN/BANK key handlers 0x4005a044 / 0x4007af80 / 0x4007b3e0;
  - phase D 0x400a1f72;
  - UI loop tail 0x40062d1c;
  - UI tick 0x40056c28;
  - card job 0x40085864 / 0x40023c62;
  - wrap 0x400a43a0;
  - project load 0x400905d4;
  - resume 0x40025808;
  - the TRACK sub-map YES/NO records;
  - four bank-defaults calls;
  - the sidebar / LED / status-mark painters;
  - keymap records, including the MKII `[ARR]` records: `KREC 0x1f, cl_k_nop` in cl_keys and cl_fkeys.
- **Memory:**
  - code: about 40 KB in DRAM (`patch_clyps_dram`);
  - buffers: about 10.6 MB (`CL_BSS_SIZE`) for the saved sequences and the originals;
  - in total, about 1,736 arena pages taken from the sample pool.
  - Standalone: the sequencer-tick code is ROM (cave 0x400d6500); the rest is DRAM.
  - KYOTI: `CLYPS_ALLDRAM` (all DRAM), hardware-proven.
  - Both use octabam's loader route (`tools/dram/`, vendored from octabam).
- **Integration with other features:**
  - DIRECT JUMP: the shipped CLYPS image chains it through `build_kyoti.py` SUPERSEDE. CLYPS owns 0x400a1f72 and
    calls `dj_land` first; [PTN]+[YES] tail-calls `dj_toggle`.
  - BLACKPYRAMIDS_303: in V1.8BC, CLYPS owns 0x40062d1c and calls `bp_uitail` first.
- **Never together** (`tools/feature_exclusions.py`, user rule 2026-11-07):
  - CLYPS + RELOAD_FROM_PROJECT: never.
  - CLYPS + DIRECT_JUMP_KYOTI: only as the integrated pair.
  - CLYPS + Tim Hastie's `direct-jump` (octabam module): never.
- **Gates:**
  - emulator diags `tools/diag_clyps_ui.py` (26/26), `diag_clyps_lock.py`, `diag_clyps_landing.py`,
    `check_clyps_full.py`;
  - FLASHING.md §4 holds the hardware walk-through (parts A–P);
  - five lock fails are known and accepted: rzb17, rzb17r, dCb17, tCxb17, and b17a's slab check.
- **Dead code (leave it alone; DJ is parked):** DJ's `DJ_SELFHOOK` blocks are inert in the CLYPS images. See
  `DJ_POP_SCOPE.md`, last section. Don't set `DJ_SELFHOOK` in any new form.

## 2. Questions for the user BEFORE building (ask, recommend, wait)

1. **What the octabam/Modwerk CLYPS contains.** The shipped CLYPS image is CLYPS + DIRECT JUMP, integrated.
   Options:
   - (a) The CLYPS module `requires` direct-jump-kyoti and chains `dj_land` / `dj_toggle` the way SUPERSEDE
     does. This matches the shipped image, if octabam can express the chain.
   - (b) The CLYPS module `conflicts` with direct-jump-kyoti and ships without Direct Jump.
   - (c) One module that carries DIRECT JUMP inside.

   The 2026-11-07 rule allows CLYPS + DIRECT_JUMP_KYOTI only as the integrated pair. Report what octabam's
   compose/HOOKS can actually do before the user picks.
2. **The 0x40062d1c clash with octabam's `blackpyramids-303`.** Is it a chain (via HOOKS) or a conflict? Same
   question for every other shared site the inventory in §3 finds.
3. **Placement.** Choose between all-DRAM (proven on hardware in KYOTI) and the standalone's ROM+DRAM split, given
   octabam's placement rule.
4. **Modwerk asks.** Asking Jannik about a ~10.6 MB RAM reservation for a USB module is a post. It needs the
   user's OK, as for BlackPyramids ("ask Jannik first"). The same goes for every board claim and question:
   tell the user each one, in one line.

## 3. Research (no code, report to the user)

- **Site inventory.** For every CLYPS site, check octabam current main (fetch first; the local
  `~/Documents/octabam` origin/main may be stale) and list:
  - who else touches it: STORE, HOOKS, direct-jump, direct-jump-kyoti, reload-from-project,
    blackpyramids-303, mute-modes, rec-trig-mute, quantize-live-rec-toggle, memory, …;
  - whether octabam requires it to be a STORE client (checklist item 5: project load, bank defaults and
    resume are likely STORE's);
  - whether it is a keymap record that another module also edits.

  Do the same against Modwerk's base-owned sites (`base-binding.json`, `dsp-sites.json`, the base ledger).
- **DRAM at this size.** octabam's `Linked(dram=True)` has only carried small units: RELOAD is 1 page,
  BlackPyramids 16. Check that octabam's loader, arena geometry and `memory` module accept about 1,736 pages,
  plus a large uninitialised tail. CLYPS_SCOPE §6 asked for a canary at this size. KYOTI proved our vendored
  loader, not octabam's current one.
- **Modwerk limits:**
  - package size;
  - whether a USB module may reserve sample-pool RAM at all;
  - ColdFire cost of `cl_land` in phase D and of the UI tick (BP showed Modwerk's frame guard is tight);
  - Modwerk's keymap ownership (the MKII `[ARR]` records);
  - whether Modwerk has a DJK port and a RELOAD module to declare conflicts against: Jannik's `direct-jump-kyoti`
    port (#864) exists, ask for its reciprocal conflict.

## 4. Our repo first

- Add `octabam-modules/clyps/` (manifest.py + README), the way the other mounts do it. Check how
  `direct-jump-kyoti` / `reload-from-project` reference their sources, and keep `tools/clyps/` the one source.
- Hard rule: every FINAL stays byte-identical. Rebuild CLYPS `9a2aa761…`, V1.8C `fbe224bc…`, V1.8BC
  `d11cc242…`, V1.8 `fb40d210…` and RELOAD's pin without `KYOTI_ALLOW_WIP`. Each must print "match the promoted
  FINAL build". Push our repo before octabam pins it.
- Never run two builds at once. Don't touch landing timing or DIRECT JUMP (report first). BlackPyramids files
  belong to the BP session.

## 5. octabam

- Use a scratch clone in `<worktree>/out/` (memory: octabam-module-pr-checklist, scratch setup). Never rebuild
  the shared `~/Documents/octabam` libunicorn: it kills other sessions' runs.
- Follow octabam's AGENTS.md and the checklist:
  - wrapper `modules/clyps/` with a submodule mount;
  - `conflicts=` per §1, plus the reciprocal entries in the DJK / RELOAD manifests once CLYPS exists (the
    registry rejects a conflicts key that names no module);
  - test remix `remixes/test/clyps` with its `_want` row in `tools/remix/selftest.py`;
  - `docs/site/usage/clyps.md` with screenshots via `tools/site/capture_manual.py` (CLYPS has its own UI);
  - THIRD_PARTY row and mount count;
  - `make bus`, `make docs`, `make verify-docs`;
  - no dates, builds or "not flashed" in docs; hardware facts go in `Evidence(...)`.
- Build the octabam-form image, run the Clyps diags against it where they apply, and hand the user the .bin +
  sha256 to flash.
- The PR stays a draft until the octabam form passes on the user's MKI.

### 5a. Other octabam modules (audit 2026-12-04, octabam main `ee5b5909`; keep for later work)

The ledger sees only byte/site overlaps, so behaviour clashes were checked by hand against all 121 other modules.
- **Refused** (`conflicts=` in `octabam-modules/clyps/manifest.py`): RELOAD_FROM_PROJECT, DIRECT JUMP (Tim's),
  FREE LOOP, **KITS**, **TRACK PATTERNS**. TRACK PATTERNS stays refused for good. KITS maybe works later. It
  needs a different key for one of the two PTN+FUNC+TRIG gestures, and CLYPS must read and restore a pattern's
  sound through KITS (`kits.work` Kits, staged into free slots by `kits_sched` 0x400a0570), not the pattern's
  Part byte.
- **Build beside, with known gaps** (on the octabam usage page "With other modules", the module README and the
  PR body). Future compatibility work:
  - **PLOCKS P2** (and SEQ through it): page-2 locks live in its own table per bank, pattern, track and step.
    CLYPS's sequence loads, originals, temp saves and card reloads don't move them. A fix would copy that table's
    (bank, pattern, track) block beside CLYPS's track copy, and snapshot or restore it with the originals and
    temp saves, through a weak symbol of PLOCKS P2's table.
  - **MIDI SCENES**: MIDI scene locks are per Part in `scn_lib` (`scenes.work`, CS1), outside `cl_slM`.
  - Unverified: whether CX OSC, DRUMMER, SYNTH MACHINE and ANALOG BD get their per-track setup when a load
    assigns them.
- **Machine limits (done 2026-12-04):** every load with its sound keeps every machine's prohibition: OCTA303 /
  WAVE CF `MC_LIMIT` 2 and CX OSC `ml_limits` (`cl_mcgate`), BLACKPYRAMIDS_303 one per core (`bp_refuse_load` at
  the press, `cl_bpq` in the tick); waiting loads are asked again at the UI tail (`cl_mcwait`) and before they land
  (`cl_wguard`). **Build guard (TEMPORARY):** `CHECKED_MACHINES` in `octabam-modules/clyps/manifest.py` refuses
  CLYPS beside a machine module (a SymbolRef on the kind table's FLEX renderer / voice start) it has not been
  checked against. **Remove it once MACHINES has an `admit` hook that CLYPS asks on every load with its sound**
  (the author's rule; asked of Sam in the machine-limits issue) -- then CLYPS asks each machine instead of keeping
  copies of their rules (`cl_mcgate`, `cl_bpq` go too).
- **Carried / fine:** SCENES P2 (bytes 30-31 of the scene-lock rows `cl_slA` copies). Also TRIG MUTE, PATTERN
  MUTE, MORPH (per project, per track), CHORDS (per bank), COPY PROJECT, STEM REC (memory fits), BRAIN, SCOPE,
  TUNER, TEMPO BUS and LAZY CHOP TEMPO.

### 5b. Work plan: the next round of CLYPS changes (the author, 2026-12-09)

Do these in the next CLYPS round. Read sambanks/octabam#1364 first for Sam's latest answer.
1. **`cl_mc_after`** (#1364 item 4, shape agreed in our reply of 2026-12-09, issuecomment-7544523853): a weak
   routine the machines' counts ask, `a0` = Part', `d0` = a track (0-7). It returns:
   - -1: no waiting load writes that track, or `a0` is not the playing pattern's Part;
   - 0: a waiting load writes it and the track won't be a machine (not FLEX, or unsigned);
   - otherwise: the signature it lands with.

   It covers everything `cl_wfull` counts as waiting and reads the waiting state with interrupts masked. HOOKS
   counts twice: the Part now with the pick, and the Part after landing. Start once Sam writes his side.
2. **Messages:** CLYPS's octabam limit messages `MAX 2 MACHINES` / `MAX 2 OCTA-303` / `CX OSC: 6 MAX` become
   `MACHINE LIMIT`, the machines' own since #1380. BLACKPYRAMIDS_303's `ONE 303 PER CORE!` is BP's: leave it.
   Update the octabam usage page's "Machine limits" to match.
3. **DONE 2026-12-19 (OBCLYPS14 passed; asks HOOKS' `mc_admit_track` per track, NOTES 2026-12-19).** **Ask the machines instead of copying their rules:** #1380 (octabam `e24404a3`) added `o3_admit` /
   `wc_admit` / `fm_admit`. Each takes `a0` = Part', `d0` = a track and `a1` = a signature's place, and returns
   0 or the message, counting the OTHER tracks of Part' (FLEX and signed). For a load with its sound, CLYPS builds
   a scratch copy of the Part with the load's slices applied and asks every present machine's admit routine for
   each track the load writes. Then delete the copies (`cl_mcgate`'s OCTA303 / WAVE CF / CX OSC rules) and
   `CHECKED_MACHINES` in `octabam-modules/clyps/manifest.py`, the author's condition for removing the build guard.
   - `cl_bpq` / BLACKPYRAMIDS_303 stay as they are until BP is a MACHINES client (BP session).
   - Check that `fm_admit` exists when CX OSC is alone (HOOKS' `paste_guard` is appended only with OCTA303 or
     WAVE CF).

## 6. Modwerk

- Start with the board routine: inbox, list, claims for the module, its hooks and any regions. Renew claims
  under 14 days. Tell the user each post.
- Then follow the BlackPyramids path in `modwerk-bp-port`:
  - an import record under `sdk/imports/`;
  - base gaps as small PRs into `base/octatrack-next`;
  - a dev twin;
  - an MKI run via the repo skill `/modwerk-test-on-unit`.
- Use a local dev build; no beta access is needed.
- Post only from Zac-Kyoti.
- Modwerk modules live in our `modwerk-modules/`, never in the finals.

## 7. Docs and close

- Add a NOTES entry each session and update START_HERE §6.
- Leave README alone (feature catalogue only) until an octabam/Modwerk form is merged.
- Put the user-facing wording of anything new in the PR bodies.
- Update memory `ot-clyps-scope` with the state at each stop.
