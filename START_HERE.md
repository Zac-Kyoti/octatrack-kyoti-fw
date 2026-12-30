# START HERE — onboarding for a new session

Octatrack (OS 1.40C) firmware reverse-engineering and custom behaviour patches. This is the
stable entry point: read it, then the pointers it names. Keep it short, and update §6 at the
end of each session.

---

## 0. What loads automatically

Running Claude on this Mac auto-loads the project memory
(`~/.claude/projects/-Users-kyoti-m4/memory/octamax-re-project.md`) — a per-session digest
of state. Treat it as the summary; this repo's docs are the detail.

Local repo: `~/Documents/octatrack-kyoti-fw/`, published as
<https://github.com/Zac-Kyoti/octatrack-kyoti-fw>. It is an independent project: none of
octamax's feature code is in a build, only its concepts and a few setup scripts (credit in
`CREDITS.md`, the licence carve-out in `LICENSE`). Remotes: `origin` = the published repo,
`upstream` = mxldyn (fetch only, for `whatsnew.py`).

## 1. Read order for a new chat

1. **This file.** §5 is how work is organised, §6 the open work.
2. **`NOTES.md`** — the RE log. **Do not read top-to-bottom** (it starts at 2026-07 recon).
   Jump to the newest `## Session N` and the most recent `### … STATE OF PLAY` /
   `### NEXT …` blocks. Section index: `grep -nE '^## ' NOTES.md`.
3. **`reference/kb/*.md`** for anything touching the descriptor table, file formats, DSP,
   the container or **caves**; then the task-specific docs from §2.
4. Only then open `tools/*` and `out/ghidra/*` for the subsystem in question.

## 2. Document map

| File | Use it for |
|---|---|
| `README.md` | the final features, what each does, its hardware status and final build |
| `BUILD_KYOTI.md` | how to build: prerequisites, setup, one command per final feature |
| `FLASHING.md` | how to flash (MIDI and CF card), verify, and recover |
| `NOTES.md` | the full chronological RE log — every finding, every session, every dead end |
| `reference/kb/*.md` | the distilled knowledge base — address map, file format, DSP, container, techniques, caves; ours merged with external RE |
| `reference/MERGE.md` | the combined image (`tools/build_kyoti.py`): its cave layout across zones, the evidence for each zone, the resolved merge blockers |
| `reference/handoffs/*.md` | design contracts and scopes: `DIRECTJUMP_V7_DESIGN.md` (DIRECT_JUMP_KYOTI), `VARISPEED_*` (VARISPEED and VARISPEED_EMUS: `VARISPEED_SPEC.md`, `VARISPEED_IMPL.md`), `RELOAD3_SEQFAIL_HANDOFF.md` |
| `reference/RELOAD_REDESIGN.md` | RELOAD_FROM_PROJECT's chord design and the measured keymap facts |
| `reference/OT_SEQUENCER_BUGS.md` | every stock sequencer bug we have determined, and the measured NOT-bugs |
| `reference/AR_*.md` | the Analog Rytm's sequencer and pattern-commit arithmetic (DIRECT_JUMP_KYOTI research) |
| `reference/EXTERNAL_RESEARCH.md` · `UPSTREAM_INBOX.md` | the external OT-RE repos we track, and what is pending distillation |
| `COVERAGE.md` | this project's own RE coverage: what is mapped vs still dark, per manual chapter |
| `ARCHITECTURE.md` | memory map, container format, boot/upgrade chain |
| `octabam-modules/` | the features packaged as octabam modules — one self-contained folder each |
| `modwerk-modules/` | the source Modwerk ships for each of our modules (its own copy; no builder here reads it) |

## 3. Hard constraints (do not relearn these the hard way)

- **Hardware = Octatrack MKI only.** The user does not own a MKII. Stock 1.40C is one image
  for both; the boot `0x46c8d18c` probe adapts it (e.g. the MKI shows 15 PERSONALIZE items,
  no `LED BRIGHTNESS`). Earlier notes that said "MKII" were wrong and are corrected.
- **Test data**: only ever use real hardware-exported project files. Never fabricate or
  hand-edit a `.work`/bank/project blob. If a run needs test banks, ask the user to export.
- **macOS TCC**: `~/Documents` is protected; the responsible binary is the Anthropic `claude`
  binary, **not** VS Code. Grant Full Disk Access to
  `~/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude`
  (re-add after each extension update) or run `claude` from Terminal.app.
- **Builds are guarded binary patches**, never hand-assembled images: every splice asserts the
  stock bytes it overwrites, asserts caves are free / non-overlapping / within the free zone,
  and round-trips through Elektron's own firmware tool. Keep it that way.
- "Corruption" in the notes = **Ghidra failing to decompile** dense ColdFire functions
  (`halt_baddata()` markers), a readability limit — *not* corruption in the OS or our output.

### Measurement rules, each paid for by a hardware regression

- **A green suite does not mean a current flashable image.** A builder can `sys.exit()`
  after writing `out/mainos_*.bin` but before wrapping the `.syx`/`.bin`; every emulator
  tool loads the pre-abort file, so the tests pass while the artifact you would flash is
  stale. Check the **mtime of the artifact you would actually flash** against the commits
  it should contain. The tests cannot tell you this, by construction.
- **Never snapshot at a detour site; snapshot at the return address.** A Unicorn code hook
  fires *before* the instruction executes, so hooking your own `jsr` measures stock's
  output. This has produced both a false FAIL on correct code and a false PASS on code
  that was corrupting tracks.
- **Unicorn zero-fills memory**, so every uninitialised global reads 0 in the emulator and
  a hook gated on one can never fire there. A differential gate cannot see this class of
  bug — it reported IDENTICAL on a build that locked the unit up. Poison the scratch block
  before the patched run.
- **Role-equivalence is not semantic equivalence.** Before copying any AR per-track write
  onto its OT counterpart, measure OT's own writers and readers of that array first. The
  mapping table pairs arrays by role; that is not licence to copy writes element-wise.
- **Keep time by reading the clock, never by reseeding it.** Both DIRECT JUMP and RELOAD3
  shipped a bug that came down to writing the master playhead; the metronome's beat flags
  derive from the same word, so one write breaks two things at once.
- **Grade against the spec, not a proxy.** DIRECT JUMP V1–V5 passed gate after gate that
  measured timing classes modulo the step length, which cannot see a whole-step shift. V7
  was graded by equality with a never-switched reference run of the same pattern
  (`tools/diag_reflock.py` + `cmp_reflock.py`), after the oracle itself was shown to fail the
  known-bad builds — and passed first time on hardware.
- **`er.stage_project` is not concurrency-safe** — it stages into a single shared tree, so
  two full-firmware diagnostics started in parallel race in `mkdir`. Run the suite
  sequentially.

## 4. Toolchain entry points

| Need | Command |
|---|---|
| decompressed stock image | `out/raw/section_3_MAIN_OS.bin` (base `0x40000400`); regenerate with `./fetch-os.sh && ./analyze.sh` |
| disassemble | `m68k-elf-objdump -D -b binary -m m68k:cfv4e -EB --adjust-vma=0x40000400 --start-address=… out/raw/section_3_MAIN_OS.bin` |
| Ghidra headless | JDK 21 + Ghidra 12.1.2 paths in the memory file; project `ghidra_project octamax`, `-process section_3_MAIN_OS.bin -noanalysis`; helpers in `tools/ghidra/`, dumps land in `out/ghidra/` |
| ColdFire emulation | `tools/emu_rtos.py` (Unicorn on real image bytes, via octabam's emulator in `refs/octabam/`) |
| DIRECT_JUMP_KYOTI timing gate | `tools/diag_reflock.py` + `tools/cmp_reflock.py` (equality with a never-switched reference run) |
| VARISPEED_EMUS DSP kernel gate | `tools/varispeed_emus_dsp_*` (bit-exact against the reference engine) |
| DSP assembly | `tools/dsp_xasm.py` over `vendor/dsp56300`'s `dsp_asm` |
| a final build | `tools/build_<feature>.py` → `out/<FEATURE>/` `.syx` (MIDI) + `.bin` (CF card), always with the three BATCH_BUGFIXES (composed by `tools/feature_image.py`; `KYOTI_UNIT=1` builds the bare unit for the harnesses); see `BUILD_KYOTI.md` |
| the combined images | `tools/build_kyoti.py` — **KYOTI V1.9** (released as V1.8 until 2026-12-11; RELOAD + DIRECT JUMP V7.3) and, with `--clyps`, **KYOTI V1.9C** (released as V1.8C until 2026-12-11; CLYPS in RELOAD's place), both FINAL (re-pinned 2026-11-16 with DIRECT JUMP V7.3); `--clyps-standalone` is what `build_clyps.py` builds; V1.7 builds from tag `ref/kyoti-v1.7-2026-11-09`, V1.6 from `ref/kyoti-v1.6-2026-10-29`, V1.5 from `ref/kyoti-v1.5-2026-10-22` (see §6) |
| octabam's remixer (`make remix`) | `sh tools/octabam_remixer.sh` — its own clone at `~/Documents/octabam`, fast-forwarded to octabam's `main` on every launch; `refs/octabam` stays the pinned research harness |
| every feature image in one run | `tools/feature_image.py` (`--only NAME,...`); was `build_bugbuilds.py` until 2026-11-15 |
| DIRECT JUMP V6.4, the OT↔AR parity build | `tools/build_direct_jump_v6_4.py` — WIP **by design**: kept buildable at the user's request (hardware-confirmed image `4a6c1b5e…`), never to be promoted |
| SIDECHAIN_COMPRESSOR light, the earlier version (one-knob KFLT) | `tools/build_sidechain_compressor_light.py` — WIP **by design**: kept buildable at the user's request (the FINAL image until 2026-10-22, `462798bd…`), never to be promoted; sources `*_light` |
| external RE research | `python3 tools/refs/sync.py` (clone or refresh the tracked repos into `refs/`) · `python3 tools/refs/whatsnew.py` |

## 5. How work is organised

**One branch, `main`**, carries everything. **Several sessions may work at once** —
`CLAUDE.md` "Concurrent sessions": one git worktree per session (`tools/worktree.sh`),
explicit-path commits, and a commit guard driven by `tools/githooks/threads.txt`.

**Everything is WIP until the author promotes it to final.** `tools/kyoti_status.py` holds
the FINAL list: each promoted builder, pinned to the sha256 of the image it built when
promoted. Every builder calls `gate(__file__)` first — a builder not on the list refuses to
run without `KYOTI_ALLOW_WIP=1` — and `seal(__file__, image)` after writing its image: a
final builder whose image has changed since promotion is WIP again, and refuses without the
opt-in. Diagnostic variants build a different image, so they are WIP too.

**Promotion happens only on the author's explicit instruction.** Build it, put the sha256
that `seal()` prints into `FINAL`, and give the feature its entry in `README.md` (and
`BUILD_KYOTI.md`). An update to a final feature replaces the old final: in place when the
builder itself was updated, or — when the update is a new builder — it takes the old
builder's FINAL entry and the old builder is deleted. There is no superseded tier.

**Feature names.** Use these everywhere — builders, images, docs, octabam keys:

| feature | builder | octabam module |
|---|---|---|
| MUTE_MODES | `build_mute_modes.py` | `octabam-modules/mute-modes` |
| DIRECT_JUMP_KYOTI | `build_direct_jump_kyoti.py` | `octabam-modules/direct-jump-kyoti` |
| SIDECHAIN_COMPRESSOR | `build_sidechain_compressor.py` (base-width key filter since 2026-10-22; model `sc_keyfilt.py`; the earlier version: `build_sidechain_compressor_light.py`, WIP) | `octabam-modules/sidechain-compressor` (octabam #565; the earlier version on hardware 2026-10-04) |
| RELOAD_FROM_PROJECT | `build_reload_from_project.py` | `octabam-modules/reload-from-project` |
| QUANTIZE_LIVE_REC_TOGGLE | `build_quantize_live_rec_toggle.py` | `octabam-modules/quantize-live-rec-toggle` |
| ERASE_EMPTY_TRIGLESS_LOCKS | `build_erase_empty_trigless_locks.py` | `octabam-modules/erase-empty-trigless-locks` |
| REC_TRIG_MUTE | `build_rec_trig_mute.py` | `octabam-modules/rec-trig-mute` |
| BLACKPYRAMIDS_303 (shown as BLKPYRAMD; working name OT-303) | `build_blackpyramids_303.py` (sources `tools/ot303/`, the voice's tables `tools/ot303/body/`) | `octabam-modules/blackpyramids-303` (octabam #779 merged; generated by `tools/ot303/octabam_module.py`; `reference/BLACKPYRAMIDS_303.md` §6) |
| VARISPEED | `build_varispeed.py` | `octabam-modules/varispeed` (needs `varispeed-emus/` beside it) |
| VARISPEED_EMUS | `build_varispeed_emus.py` | `octabam-modules/varispeed-emus` |
| CLYPS | `build_clyps.py` (the image: CLYPS + DIRECT_JUMP_KYOTI + BATCH_BUGFIXES, composed by `build_kyoti.py --clyps-standalone`; `KYOTI_UNIT=1` gives the bare unit for the harnesses, never promoted); KYOTI V1.9C = `build_kyoti.py --clyps`; KYOTI V1.9BC (V1.9C + BLACKPYRAMIDS_303) = `build_kyoti.py --clyps-bp`; sources `tools/clyps/`, scope `reference/handoffs/CLYPS_SCOPE.md`, manual `docs/clyps/MANUAL.md` | none yet (its manifest must declare conflicts with DIRECT_JUMP_KYOTI, RELOAD_FROM_PROJECT and octabam's `direct-jump`) |
| BATCH_BUGFIXES: MIDI_PLAYS_FREE_FIX · EMPTY_PATTERN_LED_FIX · PART_CHANGE_CARRYOVER_FIX | `build_batch_bugfixes.py` (the image); units `build_midi_plays_free_fix.py` · `build_empty_pattern_led_fix.py` · `build_part_change_carryover_fix.py` | `octabam-modules/batch-bugfixes` |

The assembly sources keep their historical names (`patch_directjump_v7.s`,
`patch_trigscale.s`, …) so they stay greppable against `NOTES.md`. Octabam module folders
are lowercase-hyphen, because octabam requires a module's name to equal its folder.

## 6. Open work — UPDATE THIS EACH SESSION

> Check this against the tree before trusting it; it has gone stale before.

- **2026-12-29: BLACKPYRAMIDS_303's heavy voice PROMOTED FINAL** (the author's word, after `140C_BPHVY` passed on the
  unit): `OT303_HEAVY=1 python3 tools/build_blackpyramids_303.py` -> `out/BLACKPYRAMIDS_303_HEAVY/` (feature image
  BLACKPYRAMIDS_303_HEAVY). The 4× voice with the lite voice's carry-overs; standalone only, on the author's GitHub only
  (never octabam, Modwerk or KYOTI). The lite voice stays the default and the KYOTI voice. Pins (mainos): unit
  `2b495c1f…`, image `3814a6cc…`; README entry with its studio-only warning. NOTES 2026-12-29 (`bp-opt`).
- **2026-12-28: VARISPEED round PROMOTED FINAL** (the author's word, after `BC_VARI1` = this V1.9BC main OS passed on
  the unit): `vf_adopt` is the frame poll in every form (Sam's PR #9, EMUS-safe), octabam #1509 (the light Part apply
  forgets only on a bank / Part change; sambanks 851082a merged), the V1.8BC mark repair dropped, per-voice trims;
  KYOTI's `ui_switch` moved into the DRAM payload (cave room). Re-pinned (mainos): VARISPEED unit `582db4a5…` / image
  `7e5eadbb…`, VARISPEED_EMUS unit `4b4570b6…` / image `a324d2aa…`, V1.9 `1f1970af…`, V1.9C `e2afc457…`, V1.9BC
  `8c98d92c…`. Next: octabam re-pin PR (its varispeed README still names `VEM_OCTABAM_POLL`). Follow-ups:
  `reference/VARISPEED_BACKLOG.md`, which also holds the parked cross-feature idea "new settings wait for the
  track's next trig" (normal Part changes, SRC paste / UNDO). NOTES 2026-12-28 (`vari-next`).
- **2026-12-19: CLYPS (octabam form) asks the machines** (#1364 item 3, OBCLYPS14 passed on the unit). `cl_mcgate`
  asks HOOKS' `mc_admit_track` on a scratch Part' per loaded machine track; CLYPS' copied rules and `CHECKED_MACHINES`
  are gone, so CLYPS builds beside any machine with an admit routine (SAWWW included). Octabam form only: CLYPS,
  V1.9C, V1.9BC unchanged. octabam PR (HOOKS export + re-pin + clyps-sawww test remix). NOTES 2026-12-19.
- **2026-12-11: KYOTI V1.9C and V1.9BC PROMOTED FINAL** (the author's word). V1.9C = the image released as V1.8C, renamed (mainos
  `429093f2…`, unchanged); V1.9BC = the one released as V1.8BC, with the lite voice, MAIN OS `0f91feb2…` = BC_LITE9's (passed on the unit),
  OS VERSION `KYOTI1.9BC`. `build_kyoti.py --clyps` / `--clyps-bp` now write KYOTI_V1.9C / KYOTI_V1.9BC.
- **2026-12-11: BLACKPYRAMIDS_303's lite voice PROMOTED FINAL; KYOTI V1.8 renamed V1.9** (the author's word, after
  BC_LITE9 passed on the unit). The builders' default is now the lite voice (2× ladder, control path every 8 samples,
  ATK05, NO_RESGUARD, range C0–C6, minimum gate, Trig Count, PTCH knob fixes); `OT303_HEAVY=1` builds the earlier 4×
  voice, the start of the studio "heavy" voice (FINAL 2026-12-29, above; KYOTI main only,
  never octabam or Modwerk). Pinned (mainos): BP unit `87873f99…` / image `4e03fdd7…`; V1.9 `ca522069…` (= the V1.8 release's,
  the name lives in the container). V1.8C / V1.8BC became V1.9C / V1.9BC the same day (above); the V1.8BC release (old voice) builds from tag `ref/kyoti-v1.8bc-2026-12-05`, the old standalone BP from
  `ref/blackpyramids-303-2026-12-05`. The Modwerk form (`base_engine.py`) is pinned to the 4× voice. Next: the octabam
  form (regenerated module, test image on the unit, then the pin PR). NOTES 2026-12-11 (`bp-opt`).
- **2026-12-28: SIDECHAIN_COMPRESSOR KEY RANGE + MUTED SC KEY keeps MON PROMOTED FINAL** (the author's word, after
  V1.9BC `5f2ca96b…` and octabam BUILD 87 passed on the unit). KEY keeps stock's count 128; above 8 is OFF in key_fmt,
  sw9_widget, key_step, the DSP (one guard after KEY 0's test, 697 -> 695 w per core) and MUTE_MODES' key mask, so the
  per-frame `sc_norm` scan and the validator hook `sc_key127` are gone. key_step's first turn from a stock row sets KGN 64
  / KWID 127 (working Part, SRAM bank copy, lane). `sc_mutekey` skips a slot whose MON is ON. Re-pinned (mainos): SC unit
  `b38e3904…` / image `2c78dd2f…`, V1.9 `00038e4f…`, V1.9C `cb612c1d…`, V1.9BC `067b34de…`, and VARISPEED unit `e760186b…`
  / image `26d2d744…`, VARISPEED_EMUS unit `55bf5d7c…` / image `b870bccc…` (their `ui_switch.s` copy shifted 10 B; their
  octabam references updated). Next: octabam pin PR (sidechain-compressor + mute-modes; varispeed's references ride the
  next varispeed pin); Modwerk 0.2.4 waits on Jannik's route (#3216 reply posted 2026-12-28: KEY RANGE recommended,
  base PRs offered). NOTES 2026-12-27/28 (`sc-norm-drop`); scope record reference/handoffs/SC_KEY_RANGE_SCOPE.md.
- **2026-12-13: KYOTI's MUTED SC KEY row back to ACTIVE / INACTIVE, PROMOTED FINAL** (the author's word after V1.9BC
  passed on the unit). Re-pinned (mainos): V1.9 `59ddd752…`, V1.9C `3d027d92…`, V1.9BC `30e497c4…` (V1.9BC is re-pinned
  with it, the BP lite voice included). Standalone SC (`33117ec6…`), VARISPEED_EMUS and MUTE_MODES rebuilt = their
  finals. NOTES 2026-12-12 (`sc-mon3`).
- **2026-12-10: SIDECHAIN_COMPRESSOR idle gate + MON only-3 + sc_norm KEY-8 reset + MUTED SC KEY DUCKS PROMOTED FINAL**
  (the author's word, after `BC_SCMK5` and `C_SCMK5` passed on the unit). Re-pinned (mainos): SC unit `cb6ab51a…` /
  image `33117ec6…`, V1.9 `ca522069…`, V1.9C `429093f2…`. **V1.9BC NOT re-pinned** (the author: it goes with the next
  BLACKPYRAMIDS_303 promotion; until then `--clyps-bp` from main is WIP). The idle gate is always on
  (the `SC_IDLE_GATE` switch is gone, the author 2026-12-10; the ungated form is in git history). Sam's PR #8 superseded (he agreed the design). The octabam form
  (hook in `tools/sc_mutekey.s` as DRAM unit `sc_mk`, BRAIN setting MUTE STOPS) passed on the unit 2026-12-11 (OB_SCMK1);
  octabam#1389 becomes Sam's re-pin. Next:
  Modwerk SC 0.2.3 (#2789; precheck change waits on Jannik). NOTES 2026-12-10 (`sc-mon3`).
- **2026-12-05: CLYPS machine limits / refused loads / Multi re-entry PROMOTED FINAL** (the author's word, after
  `OBCLYPS12` and V1.9BC `BC_MULTI2` passed on the unit). Re-pinned (mainos): CLYPS `590c59cc…`, V1.9C `db09ff4b…`,
  V1.9BC `62f33ac8…` (= BC_MULTI2); V1.9 unchanged. octabam references 41,804 B / BP 42,012 B; TEMPORARY build guard
  CHECKED_MACHINES until MACHINES has an admit hook (sambanks/octabam#1364). PR #1353 re-pinned. NOTES 2026-12-05.
- **2026-12-03: CLYPS C2-AG..AI PROMOTED FINAL + the octabam form** (the author's word, after the octabam form
  `OBCLYPS5` passed on the unit). A new project is a clean slate (no names, no temp saves); temp saves are never filled
  for you; SAVE AS NEW retakes the originals; a save's retake redraws an open view; a lone [NO] hides a showing Multi
  first. Re-pinned (mainos): CLYPS `96a216b7…`, V1.9C `d864407a…`, V1.9BC `b4e53ac7…`; V1.9 and RELOAD unchanged.
  octabam: module `clyps` (requires STORE + direct-jump-kyoti, beside blackpyramids-303 via `select`), DRAFT PR
  sambanks/octabam#1353 (mounts clyps + direct-jump-kyoti at 9dc824d; CI pending, then ready on the author's word). Modwerk port next (parked until the author starts it). NOTES 2026-12-03 (`clyps-port`).
- **2026-12-02 (evening): MUTE_MODES 0.2.5c PROMOTED FINAL** (the author's word; V1.9BC flashed as MM025 BC3, all
  checks pass): NEIGHBOR chains (Modwerk #2002), THRU / PICKUP dry cut (#2537), a muted trig's locks (#2502, gated
  where the trig sounds: `lockflags` 0x4000c42c), keyed chains. Re-pinned (mainos): MUTE_MODES unit `2ab1d82c…` /
  image `a37072c6…`, V1.9 `a41d9975…`, V1.9C `fac3281f…`, V1.9BC `d8ad7ef8…`. Open: octabam pin PR, Modwerk 0.2.5 package (on 0.2.4 = PR #5, merged e68fee7), BP's
  mm_drops -> VSIL (reference/handoffs/MM025_BP_VSIL_HANDOFF.md), #2504 not reproduced. NOTES 2026-12-02 (`mm-025`).

- **2026-12-02 (later): VARISPEED rp_bpm PROMOTED FINAL** (Sam's PR #7 + ab9eb6b; the author's word; emulator-checked,
  not flashed). Re-pinned (mainos): VARISPEED unit `979725b5…` / image `194c93e0…`, VARISPEED_EMUS unit `afc1c602…` /
  image `d6fa4542…`, V1.9 `0205e101…`, V1.9C `f11f6248…`, V1.9BC `236eda34…`. Octabam re-pin to main 3cec1cf waits on
  Sam (#1337). NOTES 2026-12-02 (`vari-bpm`).
- **2026-12-02: VARISPEED octabam#1337 fix PROMOTED FINAL** (the author's word; emulator-checked, not flashed):
  `rp_bpt` keeps VARISPEED off any signed FLEX track (Sam's #6), `rp_sig` stops `rp_migrate` writing 0x50 over a
  signature on any type. Re-pinned (mainos): VARISPEED unit `fb1a94e5…` / image `a28b9cc1…`, VARISPEED_EMUS unit
  `3bf41783…` / image `a98e3b2c…`, V1.9 `05ae7b9e…`, V1.9C `0787f702…`, V1.9BC `35c054cc…`; every other final rebuilt
  byte-identical. Octabam re-pin to main 56e5816 waits on Sam (#1337). NOTES 2026-12-01 (`vs-sig-guard`).
- **2026-12-01: PURGE SAMPLES fix PROMOTED FINAL** (the author's word, after KYOTI V1.9BC ran PURGE SAMPLES on the
  unit): our DRAM loader (`tools/dram/dram.py`, `tools/ot303/dram.py`) no longer moves `0x400254f8`, the end of
  PURGE SAMPLES' bank walk (octabam a49a38de); `seal()` refuses any image that does. Re-pinned, each only that operand
  changed: V1.9 `66a17548…`, V1.9C `946e34d2…`, V1.9BC `f265cfb3…`, CLYPS `c3d70c41…`, RELOAD unit `0c799ca6…` / image
  `086c7ee9…`, VARISPEED_EMUS unit `b6d534f3…` / image `0f98552c…`, BLACKPYRAMIDS_303 unit `06fc1d3f…` / image
  `950b77b0…`. The pins quoted in older entries below are the previous finals. `tools/refs/vendored.py` now tracks every
  file copied from octabam (builds refuse on unreviewed upstream changes; `refresh.sh` runs it daily). NOTES 2026-12-01
  (`purge-fix`).
- **2026-12-01: CLYPS 2 PROMOTED FINAL: CLYPS, KYOTI V1.9C and V1.9BC** (the author's word, after `KY18BCC2AE`
  passed on the unit, an MKI). Pins (mainos): V1.9BC `d11cc242…` (= the flashed `KY18BCC2AE`, byte for byte), V1.9C
  `fbe224bc…`, CLYPS `9a2aa761…` (= `KY18CC2-AE` / `CLYPSC2-AE`, emulator-gated, the same Clyps code, not flashed as
  such). README entries back, with the manual link. Every Clyps form blocks the MKII-only [ARR] / [FUNC]+[ARR]
  (emulator only). Next: octabam / Modwerk Clyps forms, if any, need the same [ARR] records (handoff
  `reference/handoffs/CLYPS_OCTABAM_MODWERK_HANDOFF.md`, worktree `clyps-port`). octabam RELOAD pin PR #1304 was
  MERGED 2026-11-30 (checked 2026-12-01), as were #1202 (VARISPEED) and #1195 (BlackPyramids). DJ's self-hook is dead code in the Clyps images (`reference/handoffs/DJ_POP_SCOPE.md`, last section;
  DJ parked). NOTES 2026-12-01 (`clyps2`).
- **2026-11-28 (ended 2026-12-01, above): CLYPS, KYOTI V1.9C and V1.9BC are WIP until CLYPS 2** (the author's word): their pins are out of
  `kyoti_status.FINAL` and their README entries are gone; `build_kyoti.py --clyps` / `--clyps-bp` /
  `--clyps-standalone` (`build_clyps.py`) need `KYOTI_ALLOW_WIP=1`. The last finals (V1.9C `94fe94c2…`, V1.9BC
  `0a8aad47…`, CLYPS `eb3cc85b…`) stay rebuildable from `211055b`. CLYPS 2 (worktree `clyps2`) re-promotes all three
  and restores their README entries. KYOTI V1.9, BLACKPYRAMIDS_303, VARISPEED and VARISPEED_EMUS stay final.
- **2026-11-28: BLACKPYRAMIDS_303 RE-PROMOTED FINAL** (the author's word, after OCTABAM45 passed every test): unit
  `d73bbc34…`, feature image `64333506…` (`140C_BP303`, syx `9dadf588…`; its runtime = OCTABAM45's, not flashed as
  this image). In it: VARI_TAKE / VARI_BACK through weak symbols (octabam's VARISPEED resolves them) and the
  stale-pair fix (a cued switch back and forth between two BLKPYRAMD tracks of a core lost the outgoing last step
  from the second switch; gate `tools/ot303/verify_part_roundtrip.py`). VARISPEED's octabam manifest takes the VEM_BP
  unit beside BLACKPYRAMIDS_303. **KYOTI V1.9BC's pin (`0a8aad47…`) is stale until the Clyps 2 promotion** (the
  author's choice: Clyps 2 merges `main` and re-pins V1.9BC once; `--clyps-bp` needs `KYOTI_ALLOW_WIP=1` until then;
  KY18BC WK2 `a9cd7072…` = this code, not flashed). Next: octabam #1202 (VARISPEED pin) then #1195 (BlackPyramids pin,
  VARISPEED conflict dropped, remixes/test/bp-varispeed), the kyoti-bp session. NOTES 2026-11-27 (`kyoti-bp`).
- **2026-11-25: CLYPS (CL47c), BLACKPYRAMIDS_303 and KYOTI V1.9 / V1.9C / V1.9BC PROMOTED FINAL** (the author,
  2026-11-24, after `KY18BCCLBH` passed every test; branch `promote-1125` = origin/main + `release-1119` 9db8bc6, firmware
  f847ace). Pins: KYOTI V1.9BC mainos `0a8aad47…` (= the flashed `KY18BCCLBH`), V1.9C `94fe94c2…`, CLYPS `eb3cc85b…`
  (= `KY18C CLBH` / `CLYPS CLBH`, the same Clyps code, not flashed as such), V1.9 `02e30123…` (= `KY18 RC2`, not flashed
  as such), BLACKPYRAMIDS_303 unit `2a0b9901…`, feature image `4f2b2ec9…` (`140C_BP303`, not flashed as such; its
  chooser / blip fixes confirmed inside V1.9BC). Every FINAL builder seals without the opt-in again. Table: NOTES
  2026-11-25 (`promote-1125`). Next: octabam's `blackpyramids-303` pin (#1195, the BlackPyramids session's) can move to
  this control.c; Clyps' manual is the trkseq session's (up to date with CL47c, 9f64bf5); the open BLKPYRAMD items below
  (ties across DIRECT JUMP / Clyps / a two-track Part switch) are unscheduled.
- **2026-11-20: PROMOTED FINAL from RC1 / RC2 (branch `promote-1120`, the author's word):** VARISPEED VRG3 (unit
  `2e365957…`, image `fe4e7f50…`), VARISPEED_EMUS (unit `b54e7246…`, image `f3b08c79…` = the flashed `140CVEMRC1`),
  ERASE_EMPTY_TRIGLESS_LOCKS on MIDI tracks (unit `3d60c731…`, image `0f9f1f6f…`), EMPTY_PATTERN_LED_FIX's `[BANK]`
  change (unit `074315c2…`, BATCH_BUGFIXES `fa374dd8…`), and the six other feature images with the new fix bytes
  (MUTE_MODES `316f01f7…`, QLR `9b51ad03…`, SC `2d5a4016…`, RELOAD `38f2f7de…`, DJK `79b422fd…`, RTM `f8ee2d55…`; units
  unchanged). Table: NOTES 2026-11-20 (`promote-1120`). BLACKPYRAMIDS_303, CLYPS and KYOTI V1.9 / V1.9C / V1.9BC
  were left out that day; they are FINAL since 2026-11-25 (above). octabam pin PRs (all on 2cd3109, base 382a478b, every gate green,
  waiting on Sam): batch-bugfixes sambanks/octabam#1200, erase-empty-trigless-locks #1201, varispeed #1202 (#1201 and
  #1200 edit one THIRD_PARTY row; #1202 shares a row with #1195); no varispeed-emus module (none should exist). VARISPEED's `vh_bptake` / `vh_bpback` (VARI_TAKE /
  VARI_BACK, under `VEM_BP`) are not in octabam's varispeed module yet: octabam's BlackPyramids is to call them once the
  varispeed pin merges (the author's plan; NOTES says why they were left out of this pin).
- **2026-11-20: RELEASE CANDIDATE RC2 (WIP, NOT promoted, branch `release-1119`)** -- RC1 + the BLKPYRAMD chooser fix
  (5511929, 278b05e) + ERASE on MIDI tracks (54769ae). Flashed: `KY18BC RC2` (syx `12f33b35…`) all pass; RC1's
  `140CVEMRC1` all pass; `140C_VRRC1` skipped (author). Images in `out/rc2/` + `out/rc1/`. Next: promotion on the author's
  word, then ping the BlackPyramids session (kyoti-m4-ee) to re-pin octabam #1195.
- **Possible future enhancement (the author, 2026-11-20; not scheduled): BLKPYRAMD ties across a DIRECT JUMP landing and a
  Clyps load.** Today a tie carries only over a stock cued change (pattern or Part, same track: tie_xfer at the pattern
  boundary). With DIRECT JUMP on it never carried (November's "a jump into a tie keeps the old rule"; even a boundary
  landing is missed -- the landing re-schedules step 0 after the wrap's own step 0), and no Clyps load carries (the
  pattern id does not change). Design sketch + emulator matrix: out/bpsilent/ties/ in this worktree (FINAL / RC1 / RC2
  identical). Open questions when picked up: which DJ landings carry (any tied landing vs boundary only), Clyps' hook.
  Also (the author, 2026-11-20, KY18BCCLB1): a tie across a cued **Part switch between two different tracks** (the
  outgoing BLKPYRAMD ends tied on track A, the incoming Part's BLKPYRAMD on track B of the same core begins with ties)
  is cut at the change: tie_xfer is same-track only, so the outgoing note's gate ends where it was computed (wrapping into
  its own pattern's step 1); the incoming ties set no trig flag and claim nothing. ot_emu (out/bpsilent/blip/tx.py,
  cvx.py): RC2, FINAL V1.8BC and KY18BCCLB1 identical -- not a regression. Expected so far, never scoped. Design sketch
  (not built): at B's step 0 of the other Part, if B starts with ties and the core's carrier A has a note tied to the
  end with its gate open, run tie_xfer's arithmetic with A's note and B's masks / GATE and send NOTE|SLIDE on A (A keeps
  the voice; play_rank / one-per-core / own_prev / dfr untouched; the tail sounds through A's old Part); gate = a
  verify_tie_xfer variant with A != B, reverse order, ties as trigless trigs.
- **2026-11-19: RELEASE CANDIDATE RC1 (WIP, NOT flashed, NOT promoted, branch `release-1119`)** -- VRG3 (`emus-guard`)
  + the `[BANK]` trigless-lock LED change (`led-fix`) in one release. Images `KY18BC RC1` (syx `0a8e18c7…`), `KY18C RC1`
  (`281b10fa…`), `KY18 RC1` (`4edb7163…`), `140CVEMRC1` (`bbb2c863…`), `140C_VRRC1` (`f752032d…`), `140CFIXRC1`
  (`283a1d29…`); copies in `out/rc1/`. Every other unit = its FINAL pin; LED-only images = led-fix's bytes; KYOTI's = the
  union (out/rc1/relcmp.py). Merge fixes: feature_image.py trigscale-first retry (VARISPEED_EMUS did not build),
  seal()'s stock-SRAM scan reads the depacked DRAM runtime (tools/kyoti_status_sram_test.py). All gates pass or match
  FINAL; RELOAD quant PASS 32/32 (slow, ~85 min, not stuck); the MMTESTDT tempo_edge_7200 difference is frame phase
  (FINAL shows it with its pokes shifted 3 frames). Next: the author flashes FLASHING §4 "RELEASE CANDIDATE RC1" (KY18BC,
  KY18C, 140CVEMRC1, optional 140C_VRRC1); promotion re-pins everything in NOTES 2026-11-19 (`release-1119`)'s table.

- **2026-11-19: VRG3 -- VARISPEED's own track bytes, beside BLACKPYRAMIDS_303 (WIP, NOT flashed, branch `emus-guard`,
  origin/main 07f47d1 merged)** -- VARISPEED kept its PTCH parks in NEIGHBOR's bytes, which BLACKPYRAMIDS_303 owns (the bc-park
  probe's S1-S10). Now four bytes of its own that stock never edits or shows: THRU page-1 slots 2 / 5 (PTCH parks) and
  THRU's / NEIGHBOR's slot bytes (remembered QUAN / EMUS, BP's "was VARI"), all <= 127 so the Part validator keeps
  them (VARIG2's bit-7 memory was zeroed on load). Older projects migrate at first sight (NEIGHBOR read only where BP
  left nothing; V1.8BC FINAL's STATIC park over BP's mark recovered); VARISPEED never touches a BLKPYRAMD track; in
  V1.8BC BP's ot_assign calls VARISPEED before / after its stash (FLEX off VARI, TSTR VARI remembered). BP standalone
  unchanged (pins kept). KYOTI: VARISPEED's UI-task code is a DRAM piece (`patch_varispeed_ui`), pattern_led back in
  CAVE (`move_for_varispeed` gone; the merged V1.8BC builds again). Images `140C_VRG3` (syx `38b1f1ed…`), `140C_VEMG4`
  (`951368de…`), `KY18 VRG3` (`8d64d787…`), `KY18C VRG3` (`05b431f1…`), `KY18BC VR3` (`9d519304…`). FLASHING §4 "VARISPEED
  VRG3"; NOTES 2026-11-19 cont. (2). Open: the author's hardware check; promotion re-pins VARISPEED / VARISPEED_EMUS
  (unit + feature), KYOTI V1.8 / V1.8C / V1.8BC, octabam references; the led-fix merge (its `move_pattern_led` should merge cleanly; re-run its matrix and the KYOTI builds).

- **2026-11-19: VARIG2 -- QUAN enters VARI at 1/1 (WIP, NOT flashed, branch `emus-guard`)** -- the author's report on
  `KY18C VRG1` (QUAN `5/4` on entering VARI). Not a regression: the same on every FINAL VARISPEED / VARISPEED_EMUS /
  KYOTI (the swap took the PTCH slot's domain from RAM `rp_prev`, re-adopted from the gate after every forget, and took
  any park >= 4 as a remembered QUAN: PTCH +12 = 76 = `5/4`). Fix in the shared `varispeed_emus.s`: the park carries
  the domain (remembered QUAN = bit 7; on VARI it holds PTCH >= 4), first sight checks the bytes (`rp_unent`).
  Images `140C_VRG2` (syx `4710a2d2…`), `140C_VEMG3` (syx `c99ff40a…`), `KY18 VRG2` (syx `6f436dfe…`), `KY18C VRG2`
  (syx `69b3b9e4…`); VRG1 / VEMG2 superseded as test images. Gate: `tools/varispeed_quan_entry_test.py`. FLASHING §4
  "VARISPEED VRG2" item 7 + "VARISPEED_EMUS VEMG3"; NOTES 2026-11-19 cont. Open: the author's check; promotion would
  re-pin VARISPEED (unit + feature), VARISPEED_EMUS (unit + feature), KYOTI V1.8 / V1.8C, octabam references; V1.8BC
  (FINAL on main since 1f43bd3) needs VRG1 + VARIG2 merged and its BP303 gates rerun (BP's signature shares NEIGHBOR
  byte 18 = STATIC's PTCH park).

- **2026-11-19: VARISPEED VRG1 (WIP, NOT flashed, branch `emus-guard`)** — the VEMG2 freeze ported to plain VARISPEED:
  a held VARI note keeps its speed through a Part switch until its own next trig (FINAL changed it ~7 ticks early,
  and a cross-bank cue dropped it briefly). Images `140C_VRG1` (syx `2aae3558…`), `KY18 VRG1` (syx `07df9d49…`),
  `KY18C VRG1` (syx `eba5cf5d…`); in KYOTI, EMPTY_PATTERN_LED_FIX's predicate moves CAVE -> SPRING (build_kyoti
  `move_for_varispeed`). VARISPEED_EMUS VEMG2 unchanged. FLASHING §4 "VARISPEED VRG1"; NOTES 2026-11-19. Open: the
  author's check; V1.8BC (kyoti-bp) gets it at its merge -- SPRING there also holds patch_triglock_bp.

- **2026-11-19 (`led-fix`, WIP, NOT flashed): EMPTY_PATTERN_LED_FIX lights `[BANK]` for trigless locks that carry a
  locked parameter** (the author's spec; a trigless lock with nothing locked stays dark under both grids; `[PTN]`
  unchanged). **Ships bundled with the VARISPEED / BLACKPYRAMIDS_303 clash fix (`emus-guard`), one flash** (the
  author). The `[BANK]` path reads only the trigless-lock masks (audio/MIDI +0x10) and the set steps' 32-byte lock
  rows, at most 16 rows per call; cave 158 -> 318 B. Gates: `tools/led_trigless_matrix.py` (33 cases, both grids, audio +
  MIDI, real-project sweep) and the S119 stall gate `tools/led_bank_stall.py` ([BANK] held, transport running: +0.3-0.5 %
  on real content, +2.3 % worst case, under the FINAL's own [PTN]-held cost). Placement: KYOTI V1.8/V1.8C/V1.8BC carry it
  in DRAM (`build_kyoti.py move_pattern_led`); VARISPEED_EMUS's DRAM grows to 2 arena pages. Merged with origin/main
  07f47d1; promoting changes every feature-image and KYOTI pin (NOTES 2026-11-19 cont. has the list). octabam pin PR
  drafted locally (out/octabam-led, not pushed). NOTES 2026-11-19 (`led-fix`), FLASHING §4.
- **2026-11-19: VARISPEED_EMUS VEM11 FINAL** (the author flashed `140C_VEMG2`: all 8 FLASHING §4 checks pass; the final is
  that code as `140C_VEM11`: unit `d23d9e63…`, feature mainos `e2faf75d…`) — the load guard across
  a Part switch, the author's second round (VEMG1 superseded): the transition is priced before the switch with only real
  carry (a track sure to trig on the new pattern's first step switches at once); over budget, carried notes are clamped
  first (temporary), the new Part's EMUS stepped only if that is not enough; nothing is written until the switch (the
  frame hook applies the decisions on the APPLIED switch frame, the UI then commits and toasts; a cancelled cue leaves
  nothing); a held VARI note keeps its speed (and, when it fits, its engine) until its own next trig, read from stock's
  per-track live-bytes pair 0x8000182a/32. Emulator: `tools/varispeed_emus_switch_test.py` (28 cases x unit + feature
  image, all gates pass), A/B pack in that worktree's out/ab_emus_guard2/. Image: syx `12220cf0…`, mainos `e2faf75d…`.
  FLASHING §4 "VARISPEED_EMUS VEMG2"; NOTES 2026-11-18/19 (`emus-guard`). Open: the plain-VARISPEED port (branch
  `emus-guard`, images VRG1, WIP, not flashed). No octabam VARISPEED_EMUS module exists; octabam's varispeed module
  shares the source (its pin moves with the port).
- **2026-11-19: KYOTI V1.8BC + BLACKPYRAMIDS_303 (one per core) FINAL** (the author flashed V1.8BC: FLASHING §4
  "KYOTI V1.8BC walk-through" items 1-11 pass; the standalone image not flashed as such). `python3 tools/build_kyoti.py
  --clyps-bp` (alias `--bc`): KYOTI V1.8C + BLACKPYRAMIDS_303, OS VERSION `KYOTI1.8BC`, out/KYOTI/. SPRING REV and PLATE
  REV given up (SIDE-CHAIN's DSP from PLATE's first word, the voice after it); the voice's runtime is a unit of KYOTI's
  DRAM payload; ERASE skips BLKPYRAMD tracks; a silenced BLKPYRAMD track starts no note in OTFX-T / DT-T.
  - **One BLKPYRAMD per DSP core, on every path** (both images): TRACK PASTE (stock's wrapper 0x4002b988) refused
    whole; SRC page copy / paste carries the machine (2026-11-18: the copy core 0x40026314 notes a BLKPYRAMD source,
    the page paste 0x40028fc4 and the page UNDO's push 0x40028f94 assign before stock writes; VARISPEED owns the
    paste itself, 0x40027e4c), a BLKPYRAMD page onto its own core refused; in V1.8BC every Clyps FULL load (single,
    `[CUE]` group, ORIG, temp reload, card) refused whole; a UI-task net (the loop tail 0x40062d1c; Clyps' cl_uitail
    calls it in V1.8BC, SUPERSEDE; idle pass 54 instructions) repairs whatever else gets there. All with
    `ONE 303 PER CORE!`.
  - **Part and pattern changes (2026-11-19, from the octabam form OCTABAM40-43):** the renderer asks the Part each
    track plays (stock's per-track bank / Part 0x8000182a / 0x80001832 + t, moved at the track's own first trig) whether
    it is a BLKPYRAMD, not the UI Part, which moves ~7 ticks early: an outgoing voice rings over a cued change and plays
    its last step, an incoming one takes the voice at its first trig (`play_rank`, `yields`, a one-frame hold when the
    carrier is a higher track); a note tied to the end of a pattern is re-timed from the next pattern's first steps
    (`tie_xfer`, a same-pitch slide into the open gate; not for DIRECT JUMP landings, the author's choice); a note's
    GATE comes from its pattern's Part, not the live byte stock re-stages at the trig (the first note after a load
    was a blip).
  - Pins (re-promoted 2026-11-19 with the Part-change fixes): KYOTI V1.8BC mainos `0704647c…` (syx `32c3f8ce…`; the
    first V1.8BC `4c7fb0fe…` / `25bd7a24…` was the one flashed), BLACKPYRAMIDS_303 unit `1d53ef7f…`, feature image
    `b4b55638…` (`140C_BP303`). Gates: `tools/ot303/verify_one_per_core.py`, `verify_page_paste.py`,
    `verify_part_carry.py`, `verify_tie_xfer.py`, `verify_first_gate.py` (all three forms), `tools/kyoti_bc_check_*.py`.
  - Open: a sequencer that would not advance after pasting a BLKPYRAMD track into another Part's pattern, seen once
    on the unit, not reproduced (FLASHING §4); a project saved with two on a core not tried on the unit; the
    VARISPEED / BLACKPYRAMIDS_303 NEIGHBOR-byte clash found by the emus-guard session (its fix, not this thread's); the
    square voice on core 0 under the heaviest FX stack (BLACKPYRAMIDS_303.md §4). octabam's `blackpyramids-303`
    gets the paste refusal, the net and the page fixes (the author, 2026-11-19): an octabam test image to flash
    first, then the pin PR. Modwerk's form: parked (#1542). NOTES 2026-11-19 (`kyoti-bp`).

- **2026-11-16: DIRECT JUMP V7.3 FINAL** (the author flashed `KY18C DJR1`: the three by-ear checks pass) — the last restart (PLAY or any stock
  pattern switch) is a jump's time origin, for its landing and its trig conditions (detour 0x400a4850 `dj_swres`).
  Emulator: the restart REF-LOCK scenarios FAIL on V7.2.2 and PASS on V7.3; RELOAD / Clyps loads after a jump keep their
  A:B counters in step; the existing DJ gates pass. WIP images `KY18 DJR1`, `KY18C DJR1`, `140C_DJR1`, `CLYPS DJR1`:
  NOTES 2026-11-16 (`dj-restart`), FLASHING §4 "DIRECT JUMP V7.3". Pins: DJ unit `7b48fdd6…`, its image `c58591c0…`,
  KYOTI V1.8 `8807feee…` (RELOAD after a jump: emulator only), V1.8C `9d1a29c9…`, CLYPS `94e41a22…`. Next: octabam #1146
  moves to this pin; the Modwerk 0.2.0 test image is rebuilt with V7.3.
- **2026-11-15: KYOTI V1.8 + V1.8C, DIRECT JUMP V7.2.2, CLYPS — all FINAL; every feature image carries the bug fixes.**
  - **KYOTI V1.8C** (`build_kyoti.py --clyps`, OS VERSION `KYOTI 1.8C`): the `KY+CL DJC9` code the author flashed ("all
    checks out well"), mainos `32108f95…`. **KYOTI V1.8** (default): RELOAD_FROM_PROJECT + DIRECT JUMP V7.2.2, not flashed
    as this image.
  - DIRECT_JUMP_KYOTI V7.2.2: unit `7c6131e7…` (flashed as `140C_KDJ7`: the SILENCE TRACKS pop fixed).
  - **Feature images** (the author): no standalone without the three fixes. A feature builder run on its own hands off
    (`kyoti_status.gate`) to `tools/feature_image.py` (was `build_bugbuilds.py`): unit (KYOTI_UNIT=1, `out/mainos_<f>.bin`,
    pinned under the builder) + the fixes -> `out/<FEATURE>/` (pinned under `feature_image.py`; OS VERSIONs `140C_MM`,
    `140C_SC`, `140C_RL`, …). `build_batch_bugfixes.py` = the three fixes alone. CLYPS = `build_clyps.py`.
  - Not flashed as such: KYOTI V1.8, the CLYPS image, BATCH_BUGFIXES, and every feature image but MUTE_MODES (README says so).
  - Kept without the fixes, WIP by the author's earlier request: DIRECT JUMP V6.4, SIDECHAIN_COMPRESSOR light; and the
    `sysex/` MIDI_PLAYS_FREE_FIX hunks. Ask before changing them.
  - Open: octabam / Modwerk forms of Clyps (conflicts per `tools/feature_exclusions.py`); DJK pin PR for V7.2.2.

- **RELOAD_FROM_PROJECT — FINAL 2026-11-14: Clyps' landing rules (CL25-CL34) ported.**
  - `[PTN]` + `[TRACK n]` = the track's sequence from the card, `[BANK]` + `[TRACK n]` = + its Part slice, `[PTN]` +
    `[BANK]` + trig = the whole pattern (all as 2026-11-09). Running: a track lands one tick before the boundary and
    fires for it (ahead 2, a one-track purge a tick ahead, the next tick's reload fixup); the FULL slice reaches the
    engine with the incoming sequence's first SOUNDING trig (`rl_sptrig`); trig conditions as if the saved sequence had
    always played (`rl_cond`, PRE latch = 1, FILL kept); STOP's condition reset no longer leaves a stale tick.
  - Confirmed on the author's MKI with the standalone `140C_RLCP4` (mainos `fc25a994…`), 2026-11-14: every item of
    FLASHING §4's walk-through.
  - Pins: standalone mainos `fc25a994…` (syx `a72242f2…`, `140C_KYOTI`), `BUG_RL3` mainos `188ec12c…` (syx `cde59614…`).
    KYOTI V1.8 does not carry it (Clyps' own card reloads replace it). The unit is in DRAM, 51,620 B, 10 pages. octabam REFERENCE
    `8035e2fa…`.
  - Gates: `tools/diag_reload_quant.py`, `_oracle.py`, `_ptn.py`; tick-level `tools/diag_reload_lock.py` +
    `check_reload_lock.py --rules` + `check_reload_full.py`.
  - octabam: pin PR (this promotion) -- see NOTES.
- **The stock DELAY's coefficient table (`0x400d24d0..0x400d2ce0`, midisc's "SAFE_CAVE") is not free** —
  **KYOTI V1.7 FINAL 2026-11-02** (flashed: all tests pass, DELAY repeats as stock). V1.1–V1.6 and BUG_VEM10 kept
  code there and darkened DELAY repeats. `seal()` refuses any image that changes the range (every builder);
  V1.7 moves DIRECT JUMP to DRAM (beside RELOAD) and packs the old SAFE pieces into the classic cave; the
  Bugbuild fallback is a DRAM unit. Pins: KYOTI V1.7 mainos `4c0a4c40…` (syx `dd15ff9a…`, re-pinned for MUTE_MODES'
  OT-exit hold, below), BUG_VEM10 mainos
  `52823ea6…` (syx `ba7697fb…`; not flashed as such). octabam has the same range in its free list:
  sambanks/octabam#1007. NOTES 2026-11-01/02, `reference/kb/caves.md`.
- **MUTE_MODES: a track still muted when MUTE MODE leaves OT stays cut** — **FINAL 2026-11-03** (the user flashed
  KYOTI V1.7, standalone MUTE_MODES, BUG_MUTEDT and OCTABAM39: all tests pass). Stock plays a muted track's trigs
  under its post-FX cut, so OT -> DT-T uncovered that voice to its end (OTFX-T/OTFX: one blip), and a KEYHOLD bit
  could outlive an unmute in OT (Sam, octabam#1013). OT now holds every track (UNHELD byte, one `clr.w` with SHADOW).
  Pins: standalone mainos `7d48737d…` (syx `ade9e85c…`), BUG_MUTEDT mainos `857d80d3…` (syx `2cdcc460…`), KYOTI above.
  octabam pin PR + Modwerk #1007 update: next. NOTES 2026-11-03 (`mm-keyhold`).
- **MUTE_MODES KEYHOLD (with SIDECHAIN_COMPRESSOR)** — **FINAL 2026-11-02** (KYOTI V1.7 re-pinned; the user flashed it
  and OCTABAM37: all tests pass). A muted track that has been a KEY stays cut post-FX until unmuted; in DT-T the
  voice it started as a key was heard to its end once KEY moved away (octabam#934). Standalone MUTE_MODES unchanged.
  octabam `mute-modes` pin PR: next. NOTES 2026-11-01 (`mm-keyhold`).
- **MUTE_MODES: SHADOW out of the stock timestretch task's SRAM** — **FINAL 2026-10-26** (the user flashed the
  standalone `140C_MMSH1`, BUG_MM and KYOTI V1.6: all good). SHADOW lives in the unit; `seal()` refuses any
  builder's reference into `0x80006924..0x80007873`. Pins (then): standalone mainos `560de340…`, BUG_MM `2b5f7c70…`
  (syx `46a75da2…`), KYOTI V1.6 mainos `ee59be31…` (syx `dd9dbec2…`). octabam pin PR sambanks/octabam#928 MERGED; Modwerk
  Mute Modes 0.2.2 is **repeat98/modwerk#1007** (owner review, waiting on Jannik): see NOTES "2026-10-25 (`ts-sram`)".

- **Link clips + rotary switches** — **FINAL 2026-10-23** (the user flashed the four standalones: all good):
  BLACKPYRAMIDS_303 draws the clip CUT–RES and DEC–ACC; SIDECHAIN_COMPRESSOR's KEY is a 9-position rotary
  switch (Spectrum's LADR knob, 22.5-degree steps) and KWID carries the clip to KBAS in the FX SETUP window;
  VARISPEED's QUAN is the 9-position switch, VARISPEED_EMUS's EMUS the 3-position one. Shared source
  `tools/ui_switch.s`. Standalones: BP303 mainos `88d49307…` (syx `b1a96edd…`), SIDECHAIN mainos `5c8cd7ad…`
  (syx `ae95a895…`; the flashed `4d6ffd01…` / `38b4751e…` differs only in the glyph data's packing),
  VARISPEED mainos `ce4f7696…` (syx `f061eb4f…`), VARISPEED_EMUS mainos `dbf8cd68…` (syx `048d48bc…`, 152 B
  of the cave left). Bugbuilds re-pinned (BUG_VEM10's bug fixes now partly in SAFE_CAVE). KYOTI V1.6
  re-pinned (QUAN uses SIDE-CHAIN's switch unit; not flashed). octabam: see `NOTES.md` "ui-switch".

- **BLACKPYRAMIDS_303** (`tools/build_blackpyramids_303.py`) — **FINAL 2026-10-21: the recalibrated voice**,
  mainos `ecc85887…`, CF `.bin` `88045b78…`, syx `acbe9aac…`, `140C_BP303`. **Flashed by the user
  (as `140C_BPB8`, the same mainos): all good.** The voice is recalibrated on the TB-303's circuit and fitted
  against Din Sync's recordings (tone 1.91 dB from the real 303, against 5.86 for MT35; the 303 against
  itself 1.07), with every behaviour chosen by ear (rounds B1–B10): circuit couplings (0.7 Hz in, 55 Hz loop,
  110 Hz out), a 70 Hz filter floor, the 303's accent sweep capacitor on the pots, the 303's decays, RES / ACC
  evenly spaced over the 303's range, CUT the 303's range + an octave beyond (RES guard there), loudness
  steadier than a 303's across CUT, +3 dB ramped drive, a click-free VOL 64 / 65 crossing. Data and ColdFire
  words only; the DSP code and its cycles are MT35's. Record: `reference/handoffs/OT303_VOICE_CALIBRATION.md`;
  what is Open303's and what is new: `reference/BLACKPYRAMIDS_303.md`. Tools: `tools/ot303/body/`.
  Bugbuild `BUG_BP303` (mainos `31e99207…`, `.bin` `13f52793…`, syx `5e9e92eb…`): built, not flashed.
  **Re-promoted 2026-10-23 with the CUT–RES / DEC–ACC link clips** (flashed: all good): mainos `88d49307…`,
  syx `b1a96edd…`; `BUG_BP303` mainos `afc4e27b…`, syx `7062a6b7…`.
  - The octabam module (`octabam-modules/blackpyramids-303/`) is regenerated for this build (runtime
    39,736 B, `2c430200…`); its pin move is **sambanks/octabam#855 (draft, pin `b74c2f8`)**: every octabam gate
    passed, the emulator check ALL GOOD on its image; **this octabam form flashed 2026-10-21: all good**.
  - Kept on record, not built: the full resonance easing in CUT's extension, VOL 1–64 through the drive,
    light ladder saturation (`OT303_VOICE_CALIBRATION.md` §7).
  - Open: clean VOL can still hard-clip on bright, low-RES accents (driven VOL never does).
  - Open: a square-wave voice on core 0 under the heaviest FX stack may overrun (`BLACKPYRAMIDS_303.md` §4).
  - Open: the ColdFire cost of the new per-frame work is not re-measured.
  - Open: not in KYOTI yet. SIDE-CHAIN's key bus has left the voice's Y, but both still need SPRING REV's
    program words, so a combined image gives up a second effect for one of them. ERASE_EMPTY_TRIGLESS_LOCKS
    must also skip these tracks (an empty trigless lock is a tie here). KYOTI V1.5 is built without it.

- **KYOTI V1.6** — **FINAL 2026-10-22**, flashed (all good, before QUANTIZE_LIVE_REC_TOGGLE's
  2026-10-22 toasts, which it now carries): V1.5 with the base-width SIDECHAIN_COMPRESSOR in place of
  the earlier one (its 600 B unit in SAFE, 624 B left). mainos `bc86d2b7…`, syx `ea11c681…`.
  **Re-pinned 2026-10-23** with the rotary switches and KWID's clip: SIDE-CHAIN's `ui_switch` unit (616 B)
  in SAFE (8 B left), VARISPEED's QUAN jumps to it (`UIS_SW9_AT`), so VARISPEED's unit stays 2,388 B in
  CAVE (42 B left). mainos `c2376adb…`, syx `cdabef89…`. Rendered under ot_emu (KEY, clip, QUAN); not flashed.
- **KYOTI V1.5** — superseded 2026-10-22 (tag `ref/kyoti-v1.5-2026-10-22`); was **FINAL 2026-10-16**: every
  feature in it is confirmed on its own, the combined image is not. V1.4 + VARISPEED + the
  SIDE-CHAIN of 2026-10-16.
  - **Layout:** VARISPEED's unit is CAVE's first piece, at its own address 0x400d6500. MUTE
    MODE's menu piece and `rtm_mask` move to SAFE. RELOAD_FROM_PROJECT goes to DRAM (one 6 KB
    page), as in V1.2–V1.3.
  - **Builds:** mainos `8ec9997e…`, syx `f559cb86…`, CF `.bin` `e0f7d460…`; it builds without the
    opt-in and seals. Re-pinned 2026-10-16 with RELOAD_FROM_PROJECT's `[CUE]`+`[TRACK]` fix
    (PR #3); the first V1.5 pin was mainos `6f6f3268…`, syx `8950f824…`.
  - **Composer checks:** every delta is disjoint; outside the caves each feature equals its
    standalone; VARISPEED's bytes are identical to its standalone.
  - **Emulator:**
    - VARISPEED's suite passes 9/11 on it. `static` and `spring` assert a standalone-only
      image.
    - The DRAM arena after boot equals RELOAD linked there.
    - The SIDE-CHAIN project's mix equals the SIDE-CHAIN standalone's (per-slot RMS).
- **KYOTI V1.4** (`tools/build_kyoti.py` at `19348d9`, 2026-10-13) — V1.3 without its earlier varispeed module,
  ROM-only (RELOAD back in the proven cave, EMPTY_PATTERN_LED_FIX in SAFE_CAVE). **FINAL
  2026-10-14 until 2026-10-16** (replaced by V1.5), mainos `72710a3c…`, syx `568b2efb…`; flashed by the user: everything works.
- **KYOTI V1.3** — FINAL 2026-10-10 until 2026-10-13, syx `9f6d2374…`, mainos
  `d14555ec…`; flashed by the user: everything works, PLATE REVERB fixed. It is V1.2 with
  SPRING's reclaim bounded by its real record (P..P+0x192); V1.2 (syx `cd5a723b…`, FINAL
  2026-10-08) overwrote PLATE's page tail and is superseded. V1.2 = V1.1 + that module's rev 17 (RELOAD in DRAM,
  one 6 KB page) + the octabam #561 review fixes (DIRECT JUMP's scale guard, RELOAD's
  mvz.w). Its pin breaks whenever a feature it contains is re-promoted: rebuild, re-test,
  re-pin with that feature's Bugbuild.
- **DIRECT_JUMP_KYOTI / RELOAD_FROM_PROJECT standalones and their Bugbuilds** — re-pinned
  2026-10-08 with the review fixes; same sources as V1.2/V1.3, not flashed on their own. The
  DIRECT JUMP standalone now folds in MIDI_PLAYS_FREE_FIX.
- **SIDECHAIN_COMPRESSOR** — **FINAL 2026-10-25: MON, KEY and the octabam table fix.**
  - MON stores 2 = OFF (left) / 3 = ON (right): count 4, `mon_step` keeps it on 2..3, `sc_norm`
    sets any other value OFF, so a COMPRESSOR saved with an earlier version loads MON OFF.
  - KEY has its own step handler (`key_step`, P+0x12a + 4·8): stock's generic one multiplies a
    pressed turn by 7 (`0x4003240c`); `key_step` uses the unscaled tally `0x4003249c`.
  - MON/KEY fade 16 blocks (256 samples) instead of 4: a KEY change with MON on clicked softly.
  - The octabam/Modwerk forms loaded the key-filter table from a register the gain store had
    moved (KBAS/KWID garbage on OCTABAM31 / MW_SC020); now `ptable2` + its own literal.
    `tools/emu_sc_dsp3.py --ftab-lua` replays the bug.
  - The attack-onset click (fast ATK) was investigated and dropped: only lookahead (added
    latency) helps the simultaneous-trig case.
  - Confirmed on the author's MKI: `140C_SCKD3` (standalone) and OCTABAM32 (table fix).
  - Pins: standalone mainos `44465569…` (syx `88c4553c…`), `BUG_SC3X` mainos `4febe2e6…`
    (syx `1a4b92ab…`), KYOTI V1.6 mainos `0dda8919…` (syx `e44f980c…`; SC's units grew to
    698 B, so `patch_qlrec` moved to SPRING's reclaimed record; flashed 26 Oct 2026, all good).
  - octabam: PR #886 (pin `b0d49bf`) merged 26 Oct 2026; its form flashed as OCTABAM33, all good.
    Modwerk 0.2.0's native image flashed as MW_SC021, all good (PR to Jannik pending).
- **RELOAD_FROM_PROJECT** — **FINAL 2026-10-25: the MIDI-side fix.**
  - The MIDI-tracks flag `0x80000012` is a long and was read as a byte, so on the MIDI tracks the
    chords reloaded the audio track.
  - Confirmed on the author's MKI with the standalone: on the MIDI tracks the chords reload the
    MIDI track, and the audio track is left alone.
  - Pins: standalone mainos `439aa320…`, `BUG_RL3` mainos `0881b726…`, KYOTI V1.6 mainos
    `c2692220…` (syx `94d84ff6…`).
  - Emulator gate `tools/diag_reload_midi.py`.
  - octabam: pin PR sambanks/octabam#906 (`6a2da8d`); waiting on Sam.
- **RELOAD_FROM_PROJECT** — re-pinned **FINAL 2026-10-16** (the user's instruction) with PR #3
  (Ilia Murzinov): `[CUE]` + `[TRACK n]` no longer reloads a track. Confirmed on Ilia's MKII,
  not yet on the author's MKI. Standalone mainos `607a7d73…` (syx `2602870e…`), `BUG_RL3`
  mainos `ee380bb6…` (syx `d97adc6e…`).
- **KYOTI V1.0** (`tools/build_kyoti.py`) — **WITHDRAWN 2026-10-06** (was FINAL 2026-09-30,
  syx `5106f7fb…`). Its midisc pads are live stock parameter-page tables. Confirmed crashes:
  - an encoder on an FX page set to NONE;
  - T8's PLAYBACK/LFO page with T8 MASTER on.

  Builds only with `KYOTI_ALLOW_WIP=1`. `reference/handoffs/KYOTI_LOAD_AUDIT.md` §8/§8b;
  replacement under discussion (octabam remix). The octabam images OBKYOTI6–12 are clean.
- **DIRECT_JUMP_KYOTI** — not yet on hardware: MIDI tracks, and Program Change on fast
  re-cues.
- **SIDECHAIN_COMPRESSOR** — **FINAL 2026-10-16**; the user flashed the 15 Oct build
  and tested it: all checks pass.
  - **The change:** the DSP keybus and MON words moved from Y:`$800–$9ff`/`$7f0` to
    Y:`$7e00–$7fff`/`$7df0` (the first internal FX2 slot's unused tail), freeing `$7f0–$9ff` for
    BLACKPYRAMIDS_303's voice. `sctap` now copies each block in one pass, at 2 instructions a word
    (ot_emu: 96 instructions a call against 163).
  - **Pins:** standalone mainos `9f7899d4…` (syx `b26551a2…`, CF `.bin` `1d5c7ad4…`); `BUG_SC3X`
    mainos `5513f93b…` (syx `6cf980e1…`). The full `build_bugbuilds.py` run passes again.
  - **Sam's PR #2 on our repo** (`scmonbody`, MON's body exported for octabam's LOAD METER):
    merged 2026-10-15 (`cccdb77`).
- **SIDECHAIN_COMPRESSOR** — `sc_norm` (FINAL 2026-10-08, syx `d21762d0…`): a COMPRESSOR saved
  on stock firmware (KEY byte 127) comes up with its side-chain OFF. User flashed the standalone
  and KYOTI V1.1 `370d7705…`: no issues. Not specifically tried on hardware: a project saved on
  stock firmware (the reset is emulator-verified). octabam: sambanks/octabam#648 merged
  2026-10-09 (pin 45ab46c).
  `NOTES.md` Session 126.
- **VARISPEED / VARISPEED_EMUS** (`tools/build_varispeed.py`, `tools/build_varispeed_emus.py`)
  — **FINAL 2026-10-15**; the user flashed both and tested them: everything works.
  - **VARISPEED:** mainos `ce7e69fd…`, syx `78cfad33…`, `140C_VARI1`. Bugbuild `BUG_VARI`: mainos
    `ea2b4f60…`, syx `f2f37df3…`.
  - **VARISPEED_EMUS:** mainos `9926d557…`, syx `1427a9af…`, `140C_VEM10`, SPRING REVERB removed.
    Bugbuild `BUG_VEM10`: mainos `6a078481…`, syx `e0b173fb…`.
  - **Re-promoted 2026-10-23 with QUAN / EMUS as rotary switches** (flashed: all good): VARISPEED mainos
    `ce4f7696…` (syx `f061eb4f…`), `BUG_VARI` mainos `c3af514f…` (syx `8628f941…`); VARISPEED_EMUS mainos
    `dbf8cd68…` (syx `048d48bc…`), `BUG_VEM10` mainos `9e0e3f92…` (syx `02580a87…`).
  - **Sources:** one ColdFire source, `octabam-modules/varispeed-emus/varispeed_emus.s` (switch
    `VEM_EMUS`); the DSP kernel `tools/varispeed_emus_dsp.asm` and its gates
    `tools/varispeed_emus_dsp_*`.
  - **Tests:** `tools/varispeed_emus_test.py` 45/45, `tools/varispeed_test.py` 11/11.
  - **Record:** `reference/handoffs/VARISPEED_SPEC.md` and `VARISPEED_IMPL.md`; the SP12 mid/side
    design is kept at tag `ref/sp12-midside-vem7` (`SP12_MIDSIDE_REFERENCE.md`).
  - **KYOTI:** V1.5 carries this VARISPEED. VARISPEED_EMUS is not in KYOTI: it needs
    SPRING REVERB's DSP space, as SIDE-CHAIN and BLACKPYRAMIDS_303 do.
  - **Open:** the S950 recording-rate option is parked (`VARISPEED_EMUS_S950_RATE_SCOPE.md`).
- **octabam port** — the six modules, REC_TRIG_MUTE and SIDECHAIN_COMPRESSOR (+ MUTE_MODES'
  SC_KEY variant, #565) are merged in octabam. `NOTES.md` Session 120 continued (4)-(8).
- **KYOTI modules × Octakit** — ⚠️ octabam removed Octakit on 2026-10-06 (replaced by its own KITS), so the
  conflicts below no longer bite there; KITS is untested with our modules. DIRECT_JUMP_KYOTI and RELOAD_FROM_PROJECT crash beside
  Octakit and are refused with it until bridges exist (`a7a5291`, `c9a66cf`; live in octabam
  since `f3b12f36`). Scope, findings and the plan:
  `reference/handoffs/DIRECTJUMP_OCTAKIT_SCOPE.md` — start at its §0. `NOTES.md` Session 121.
- **REC_TRIG_MUTE** (`tools/build_rec_trig_mute.py`) — **FINAL 2026-10-29 with `[TRACK]` +
  `[REC]`**, a per-track toggle (`[TRACK]` + `[YES]` / `[NO]` stock again), QLREC's 1.0 s toast
  closed on the track key's release. The user flashed KYOTI V1.6 with it twice (toggle, then
  toast): all good. Pins: standalone mainos `72260bfd…` (syx `a553af0c…`), BUG_RTM `9691e449…`
  (syx `1c4b1604…`), KYOTI V1.6 mainos `05460b97…` (syx `a78205e7…`); the standalone and
  BUG_RTM were not flashed on their own. MIDI CC 80 not tried on hardware yet. Not done on
  purpose: MIDI echo / CC 80 state at power-up. octabam: #566 merged `fa24fb53`; pin move to
  `553d8d2` is **sambanks/octabam#977** (open, waiting on Sam; this DRAM form not flashed). `reference/handoffs/REC_TRIG_MUTE_SCOPE.md` §17, `NOTES.md`
  Sessions 122–123 and 2026-10-29. **2026-11-06:** the mute indicator moved — two dots stacked
  beside the tab's machine letter on its inner side (letter renderer `0x40040146`; the status
  icon renderer is stock again); emulator pixel-checked, user OK'd the render, NOT flashed;
  re-pinned on the user's instruction. **2026-11-07:** hardware (KYOTI V1.7 + Clyps) lost the TOP dot on
  T1–4: stock's mark painter `0x40044804` (runs last) rewrites that column; fixed by `rtm_mark` at
  `0x400448ba`; re-pinned: standalone `60e97fb3…` (syx `0c289ab5…`), BUG_RTM `dac87abd…` (syx `9582710c…`),
  KYOTI V1.7 `e7cadcca…` (syx `f50ece8d…`), NOT flashed (scope §20–21).
- **KYOTI load audit** (Session 125) — `reference/handoffs/KYOTI_LOAD_AUDIT.md`: ranked DSP/ColdFire
  costs of every feature, the hardware test plan (HW-A first, no flash), and **a KYOTI V1.0 crash on
  the MASTER track's PLAYBACK/LFO page** (emulator; section 8), not fixed yet.
- **CLYPS** (Sessions 131+, worktree `trkseq`, WIP, unpushed) — `[PTN]`+`[BANK]` per-track
  sequence picker: the view, the grid, held/latched states, cued phase-continuous landings.
  - Latest test image `140C_CLYP7` (syx `61f9bd90…`), NOT flashed. The user still has to run
    FLASHING §4 CLYPS steps 11–16 on it.
  - **Start at `reference/handoffs/CLYPS_SCOPE.md` §0**: the state, the next steps (DRAM move →
    saved sequences → originals/ORIG → FULL loads → page LEDs → KYOTI/DJ), and the traps.
