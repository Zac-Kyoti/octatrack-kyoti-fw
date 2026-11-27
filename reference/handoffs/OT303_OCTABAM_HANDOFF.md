# Handoff: BLACKPYRAMIDS_303 + VARISPEED: the hand-over calls, the push, and octabam #1195 / #1202

Written 2026-11-27 by the session that was the BlackPyramids session (kyoti-m4-ee, worktree `kyoti-bp`). You now
own BLACKPYRAMIDS_303 and this thread's VARISPEED work. Read, in order:
1. `CLAUDE.md`.
2. This file.
3. NOTES.md's `2026-11-19 (kyoti-bp)` and `2026-11-19 cont. (kyoti-bp)` entries, and the release session's
   `2026-11-20 (release-1119, BLACKPYRAMIDS_303)` entries.
4. The memory file `octabam-module-pr-checklist.md`, before any octabam work.

## 1. Where everything is

**Our `main` is at `211055b`.** CLYPS (CL47c), BLACKPYRAMIDS_303 and KYOTI V1.8 / V1.8C / V1.8BC were all promoted
there. The FINAL pins in `tools/kyoti_status.py`:

| Final | Pin |
|---|---|
| BLACKPYRAMIDS_303 unit | `2a0b9901…` |
| BLACKPYRAMIDS_303 feature image | mainos `4f2b2ec9…` (syx `32072660…`, `140C_BP303`) |
| KYOTI V1.8BC | `0a8aad47…`, flashed by the author as KY18BCCLBH (CLB17) |
| VARISPEED | unit `2e365957…`, image `fe4e7f50…` |
| VARISPEED_EMUS | unit `b54e7246…`, image `f3b08c79…` |
| CLYPS | `eb3cc85b…` |

**Branch `kyoti-bp` (worktree `~/Documents/octatrack-kyoti-fw-kyoti-bp`) is 4 commits ahead of `origin/main`, NOT
pushed:**

| Commit | Thread | What |
|---|---|---|
| `8545fad` | ot303 | `control.c`'s VARI_TAKE / VARI_BACK now call VARISPEED's `vh_bptake` / `vh_bpback` through **weak externs**, null-tested before the call. `build_blackpyramids_303.py` gives KYOTI V1.8BC the two addresses as `--defsym` at the runtime's link, instead of `-D` at compile time. |
| `9205c97` | varispeed | `octabam-modules/varispeed/manifest.py`: see below. `tools/build_varispeed.py` builds and checks both references. `varispeed_buildlib.check_manifest_reference` gained a `key`. |
| `bfca2d3` | ot303 | octabam's BlackPyramids module regenerated: runtime 46,896 B, `c662b13d…`. |
| `8c2dd50` | varispeed | Review fixes: only the CAVE variant refuses; a note in VARISPEED_EMUS' manifest; the VEM_BP `remix.inc` gets its own directory. |

`9205c97`'s manifest change, in detail:
- When the selection carries BLACKPYRAMIDS_303, `include` adds `.equ VEM_BP, 1`.
- The reference comes from a table: `plain` `3aa1d430…`, `vem_bp` `b09e9aa7…`. Both are the unit linked at `0x400d6500`.
- PLACE=CAVE is refused beside BLACKPYRAMIDS_303. Only the CAVE variant refuses; the base `linked` takes the plain
  include.

**Why the weak externs.** BlackPyramids' runtime and VARISPEED's unit are both DRAM units in octabam's platform runtime,
which links all of them together. So with VARISPEED in a remix the calls resolve to its routines. Without it they stay
0, as they do in the standalone. octabam's byte-for-byte check links BlackPyramids alone, where they are 0, so it
still matches the standalone runtime.

**The release session (kyoti-m4-09) reviewed all four:** "no correctness bugs". Its round trips were identical to the
FINAL V1.8BC on both test images, and the take/back hit counts were identical too. Evidence:
`~/Documents/octatrack-kyoti-fw-release-1119/out/vari_bp_review/`.

**What the four commits change in the finals:**
- The BlackPyramids unit becomes `2f7dd420…`.
- The standalone feature image becomes mainos `11842094…`.
- KYOTI V1.8BC becomes mainos `c6248082…`.
- VARISPEED, VARISPEED_EMUS, KYOTI V1.8 and V1.8C stay byte-identical; both the release session and I checked
  without the opt-in.

So pushing them makes `main`'s BlackPyramids builder and `build_kyoti.py --clyps-bp` refuse without
`KYOTI_ALLOW_WIP=1` until those are re-promoted. **Push only on the author's word, after the hardware below.**

**Test images (WIP). Whether the author has flashed them is NOT known to this session, so ask first:**

| Image | Path and hashes |
|---|---|
| OCTABAM44, the octabam remix `test/bp-varispeed` (BLACKPYRAMIDS_303 + VARISPEED + STORE + the stock FX without SPRING) | `~/Documents/octatrack-kyoti-fw-kyoti-bp/out/octabam-bp1pc/out/OCTATRACK_OS1.40C_OCTABAM44.syx`, `876a2cc4…`, mainos `074da1e8…`. Built at `kyoti-bp` `8c2dd50`. In `runtime.map`, `vh_bptake` is `0x40aa11b0` and `vh_bpback` is `0x40aa1234`, and `ot_assign` loads both. |
| KYOTI V1.8BC with the weak externs | `~/Documents/octatrack-kyoti-fw-kyoti-bp/out/KYOTI_WIP/KY18BC_WK1/OCTATRACK_OS1.40C_KY18BC_WK1.syx`, `009e4d0d…`, OS VERSION `KY18BC WK1`. |
| Standalone, optional (its only change is two calls that never fire without VARISPEED) | `~/Documents/octatrack-kyoti-fw-kyoti-bp/out/BLACKPYRAMIDS_303/OCTATRACK_OS1.40C_BLACKPYRAMIDS_303.syx`, `b9b80c08…`, `140C_BPWK1`. |

The hardware checklist for OCTABAM44 and WK1 (the author's):
1. **A VARI round trip:** a FLEX track on VARI with a QUAN other than 1/1, then BLKPYRAMD, then FLEX. It comes back on
   VARI with its PTCH and QUAN. Also STATIC VARI. Also an ex-BLKPYRAMD track entering VARI, which starts at 1/1.
2. **Choosing BLKPYRAMD** on a FLEX track while it plays: it sounds at once, with TSTR OFF and with VARI.
3. **Switching away:** BLKPYRAMD to FLEX, STATIC or NEIGHBOR while playing gives no FLEX-sample blip.
4. **The earlier checks:** one per core (chooser, TRACK PASTE, SRC page paste); a cued Part switch (no pop, the last
   step plays); ties across a pattern change; the first note's GATE after a load and into another Part; a project
   round trip.

**The octabam scratch clone:** `~/Documents/octatrack-kyoti-fw-kyoti-bp/out/octabam-bp1pc`. It has its own vendor
(`scripts/setup.sh`), and `out/raw` and `downloads` are linked in. Branches there:
- `blackpyramids-303-07f47d1` is #1195's head, `37228865`.
- `bp-vari-test` has a local commit `6e2303b6`, SCRATCH, not for a PR: the OCTABAM44 state (both submodules at
  `8c2dd50`, #1195's VARISPEED conflict dropped, `remixes/test/bp-varispeed`).

Never `git checkout origin/main -- tools` there: it stages every new file of main.

**The octabam PRs (both drafts):**
- **#1195** (mine): Zac-Kyoti/octabam:`blackpyramids-303-07f47d1`, head `37228865`.
  - It pins BLACKPYRAMIDS_303 to our `07f47d1`, with 49 detours.
  - Its wrapper declares a VARISPEED conflict, a stopgap.
  - It corrects THIRD_PARTY's SIDECHAIN_COMPRESSOR pin to `6c9180d`.
  - It updates the usage page, and raises `test/blackpyramids-303`'s evidence to unit.
- **#1202** (the release session's): Zac-Kyoti/octabam:`kyoti-varispeed-2cd3109`, head `edd12873`. It pins VARISPEED
  to `2cd3109` (VRG3), without VEM_BP. It is back in draft, on the author's word, until the BlackPyramids items are in.
  - It shares a THIRD_PARTY row with #1195; the second to merge rebases.
  - Sam's request on BOTH (2026-11-25): rebase onto octabam's `origin/main`. The docs rewrite `a56a249e` ("drop proof
    levels and run histories") conflicts with `README.md`, `THIRD_PARTY.md` and one more README.
  - Docs must also follow AGENTS.md "How docs are written here": no unit, image, build, date, PR number or run tally
    in a doc (READMEs, usage pages, manifest docstrings as text). The manifest's `Evidence` record keeps those.
    Write what the code does now.

**Clyps 2:** worktree `~/Documents/octatrack-kyoti-fw-clyps2`, branch `clyps2`, 33 commits ahead of `origin/main` and
0 behind. It touches no BlackPyramids, VARISPEED or `build_kyoti.py` file. It will promote a new CLYPS and with it a
new KYOTI V1.8BC (the "KYOTI BC variant").

## 2. Does Clyps 2 have to be finished first? No, for octabam. Yes, for one pin.

- **octabam has no Clyps.** #1195 and #1202 depend only on BlackPyramids' and VARISPEED's sources, and on their
  octabam-form hardware run, OCTABAM44.
- **The only shared thing is KYOTI V1.8BC's pin.** `kyoti-bp`'s commits change V1.8BC's bytes (BlackPyramids' runtime
  is inside it), and so will Clyps 2's promotion. To re-pin V1.8BC once rather than twice: land `kyoti-bp` on `main`
  first, then Clyps 2 merges `main` and promotes V1.8BC with both. Its release candidate's hardware run should then
  include checklist items 1-3 above.
- Until Clyps 2 promotes, `main`'s V1.8BC pin (`0a8aad47`) stays stale after the push, and `--clyps-bp` needs the
  opt-in. That's the same accepted state as the release session's partial promotion on 2026-11-20.
- **The author decides**, and might choose otherwise: re-pin V1.8BC now from WK1's flash. Then Clyps 2 re-pins it
  once more later.

## 3. The steps, in order

**0. Ask the author.** Have OCTABAM44, KY18BC WK1 and (optionally) the standalone been flashed, and what were the
results against §1's checklist? A fail: reproduce in ot_emu where possible. The emulator renders NO BLKPYRAMD audio
(§4), so build a diagnostic image if they disagree. Do not push.

**1. Promote BlackPyramids on the author's word, and push.**
1. In `kyoti-bp`: `git fetch` and rebase onto `origin/main`. Rebuild the standalone with
   `KYOTI_ALLOW_WIP=1 python3 tools/build_blackpyramids_303.py`, without `KYOTI_VERSTR` so it is the final name
   `140C_BP303`. Confirm the unit is `2f7dd420…` and the image's mainos is `11842094…`.
2. Pin them in `kyoti_status.FINAL`: `build_blackpyramids_303.py` takes the unit, and `feature_image.py`'s
   `mainos_blackpyramids_303.bin` takes the image.
3. V1.8BC: per §2, either leave it to Clyps 2 (recommended), or re-pin `mainos_kyoti_v1.8bc.bin` to `c6248082…` if
   the author says so.
4. Check that every other FINAL rebuilds to its pin without the opt-in. The pattern is
   `out/bp1pc/final_regress.sh`: `build_kyoti.py` with `""` / `--clyps` / `--clyps-standalone`, and `--clyps-bp`
   only if V1.8BC was re-pinned, plus `feature_image.py --only <all>`.
5. Docs: NOTES, a FLASHING §4 result, START_HERE §6, and the README BlackPyramids Hardware line (catalogue rule: what
   was confirmed, without mechanism).
6. Push with explicit-path commits and `Thread:` lines. Copy the finals into the main checkout's `out/`.
7. Tell the Clyps 2 session (worktree `clyps2`; find it with ListAgents) that it must merge `main` before its
   V1.8BC promotion. Tell the release session (`kyoti-m4-09`) too.

**2. octabam #1202 (VARISPEED) first, then #1195.** #1195's VARISPEED pairing needs VARISPEED's VEM_BP wiring.
Before any of it, ask the author or the release session who updates #1202. The release session asked to review the
Varispeed half before anything reaches #1202.

For each, in the scratch clone, from octabam's `origin/main`:
1. Squash the branch, then rebase it once onto octabam's `origin/main`; generated files conflict, so squash first.
2. `git submodule update --init --reference ~/Documents/octatrack-kyoti-fw`. Move the pin to the pushed `main`
   commit: `modules/varispeed/upstream` for #1202, `modules/blackpyramids-303/upstream` for #1195.
3. **#1195:** remove the VARISPEED conflict block in `modules/blackpyramids-303/manifest.py` (it begins
   "# VARISPEED parks a track's PTCH"). Add `remixes/test/bp-varispeed` (`remix.py` + `README.md`; copy from
   `bp-vari-test`) so the pairing is gated. THIRD_PARTY row: the new pins.
4. **Docs per Sam's rule:**
   - Strip unit, image, build and date narrative from the wrapper docstrings and README / usage text. Keep the
     behaviour.
   - Each module's `Evidence(Level.UNIT, unit="MKI", who="Zac Kyoti", image="OCTABAM44", date=…)` keeps the hardware
     facts.
   - The remix evidence the same way.
5. **Gates, on the rebased tree:**
   - `make bus REMIX=test/bp-varispeed`, and also `test/blackpyramids-303` and `test/varispeed`. Expect "matches the
     author's build" for `bp_runtime` (46,896 B) and for `vari_cf` (4,120 B beside BP, 3,900 B plain).
   - `make docs` (commit the regenerated READMEs).
   - `make verify-docs`.
   - `make reach RUN=1 KEEP=1`. Never interrupt it; its selftest leaves `xhfixture` / `_selftest_xh` behind.
   - `verify_hooks`: the release session's note; tools read `MODULE.linked` without a variant.
   - Put the base commit and each gate's result in the PR body.
6. **The PR text:** update it (`gh pr edit --body-file`), from the account Zac-Kyoti (`gh auth status`). The commit
   author name is "Zac Kyoti" (`git config user.name` in the scratch clone). **Show the author both PR texts before
   marking either ready.** Mark ready only on the author's word.

**3. Afterwards.** Update NOTES and START_HERE §6. Update the memory files `ot-303-scope.md` and the `MEMORY.md` index
line.

## 4. Facts and traps from this thread

- **This ot_emu renders no BLKPYRAMD audio.** Only core 0's ESAI out is captured, and not the voice. A "level" in a gate
  is a record or DSP word (e.g. word 6 of the control record = VOL's `sc_out`), never sound.
- **Gate scripts:** `tools/ot303/verify_one_per_core.py`, `verify_page_paste.py`, `verify_part_carry.py`,
  `verify_tie_xfer.py` and `verify_first_gate.py` (`STALE=1`). Run each as `[image] [elf]`; V1.8BC uses its own
  `bp_runtime/ot303_runtime.elf`. octabam's form runs on the standalone ELF, because the runtime sits at the same
  `0x40a955e0`.
- **The V1.8BC gate set:** `out/bp1pc/bc_gates.sh` and `carry_gates_b.sh`. Before the Clyps UI suite, regenerate
  `out/bp1pc/bc_clyps_syms.txt` from `kyoti_v1.8bc_map.json` (symbols.patch_clyps_dram). A stale file makes scenario Y
  fail and then loop forever. `bc_gates.sh` starts the DJ runs with `nohup … &`, so wait on `pgrep -f diag_reflock`
  before reading them.
- **ot_emu poke steps:** one `--step -:poke:` per frame. Several `-:` poke steps are not all applied.
- **The background limit:** a background task is killed at 2 h. Split long gate runs.
- **The per-track source Part pair** (`0x8000182a` / `0x80001832` + t): moved at the track's own first trig in a new
  pattern, `0xff` after PLAY or a load. The renderer, `play_rank` / `yields` and the release session's seed guard all
  use it.
- **Where BLKPYRAMD keeps its state:** a FLEX track, with its signature, FLEX's stash and the parked knobs in NEIGHBOR's
  bytes. VARISPEED parks moved out of NEIGHBOR (VRG3). Its routines run inside `ot_assign`: take before the stash,
  back after the restore.
- **Not done, by the author's choice:** DIRECT JUMP landings into a tie keep the old rule.
- **Still open:**
  - The once-seen sequencer freeze after a cross-Part TRACK PASTE (2026-11-18, not reproduced).
  - A project saved with two BLKPYRAMD on a core, never tried on the unit.
  - The square voice on core 0 under the heaviest FX stack.
  - Modwerk's BlackPyramids form is parked (repeat98/modwerk#1542, waiting on Jannik).
  - VARISPEED_EMUS has no octabam form and no VEM_BP wiring.
