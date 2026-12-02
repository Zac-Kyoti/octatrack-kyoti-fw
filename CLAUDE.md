# Working in this repository

**This file is auto-loaded every session — `START_HERE.md` and `NOTES.md` are
not, so treat what's below as the guaranteed minimum, then go read them.**

## Before doing any RE, patch, or KB work

1. **`START_HERE.md`** — the real onboarding doc: read order, document map,
   which branch has the current frontier. Read it before anything else.
2. **`NOTES.md`** — jump to the newest `## Session N` (it's chronological
   from 2026-07; do not read top-to-bottom). `grep -nE '^## ' NOTES.md` for
   the index.
3. **`reference/kb/*.md`** — the distilled external-RE knowledge base
   (address map, file format, DSP, container, techniques, **caves**). Check
   the file relevant to what you're touching before proposing anything; each
   fact carries its own source attribution.
4. **`reference/EXTERNAL_RESEARCH.md`** / **`reference/UPSTREAM_INBOX.md`** —
   what's tracked from the other Octatrack RE projects and what's pending
   distillation. `.claude/skills/pull-research/` is the one-command way to
   check upstream and fold anything new into `kb/`.

## Scope of this project

**Both planes, on OS 1.40C, hardware MKI:** the **ColdFire** control plane *and* the
**DSP56300** signal plane. This repo ships DSP56300 assembly — the SIDE-CHAIN
COMPRESSOR's `KEY` input is hardware-confirmed — so the DSP is **not** out of scope,
and any older note saying "ColdFire-only" or "the DSP side is out of scope per
COVERAGE.md" predates that and is wrong.

In practice the DSP is a **second front pursued when a feature or bug needs it**, which
is how the side-chain happened. So when triaging an upstream repo's work:
- **In scope:** DSP mechanisms, dispatch/module maps, the toolchain and emulator, the
  level law and frame protocol, and any effect this project touches or might donate.
- **Not for us** (say so explicitly rather than skipping silently): per-effect ear
  tuning of effects this project does not ship, kit/slot schemes we have not adopted,
  and synth emulation unrelated to the Octatrack.

[`COVERAGE.md`](COVERAGE.md) is the map of what is actually mapped so far; it is
descriptive, and this section is the policy.

## Always say, explicitly, when a build exists and what to flash

If a session ends a turn having produced a build (ran a `build_*.py`, even a
diagnostic variant) — or if the right next step is for the user to flash
something, whether or not this turn built it — **say so in plain, unmissable
words**, not implied by mentioning a filename in passing. State:

- **Whether a new build exists this turn**, yes or no.
- **The exact file to flash** (`out/OCTATRACK_OS1.40C_..._....syx`) with its
  sha256, so it's unambiguous which of possibly several candidates (mainline
  vs. diag, rev N vs. rev N+1) is meant.
- **Whether the user has already flashed it** — don't assume; multiple
  candidates in flight (e.g. a diag build and a mainline build with unrelated
  fixes) make "flashed" ambiguous unless the specific file is named.
- If nothing needs flashing this turn (pure RE, a doc update, a build that
  failed), say that too, briefly — "no build this turn" — rather than leaving
  it to be inferred from the absence of a syx filename.

This came up 2026-09-27 (Session 108): several builds (mainline + diag,
across multiple revisions) were in flight in one thread and it stopped being
obvious which one the user had actually flashed versus which one was newly
built and waiting.

## Hard constraints (do not relearn these the hard way)

- **Choosing an address for new code? Read `reference/kb/caves.md` FIRST.**
  Not "if it seems relevant" — always, before naming a cave address. Two
  projects have bricked units into MIDI-only recovery getting this wrong, and
  the trap is counter-intuitive: **27 KB of zeros at the tail of the image
  (`0x401087e4..`, `0x4010cdd1..`) has ZERO static references and is still
  written at runtime.** A static scan showing "no references" is *necessary and
  not sufficient* — only a canary run settles it. The 6 KB cave we build in is
  contested by four other projects and is effectively full; when it runs out
  the answers are in that file (append-a-runtime, or a CF-card payload), not a
  new region.
- **The parameter-page descriptor table `0x400d2e52..0x400d5f00` is live data, zero bytes
  included** (31 × 402-byte page records; a zero pointer or nibble means "use the default").
  midisc's pads CAVE2 / SEAM_CAVE / RELOAD_CAVE / SCENE_PASTE_CAVE / FILT_PERSIST_LOAD all lie
  inside it. KYOTI V1.0 filled them and crashed: an encoder on an FX page set to NONE, and T8's
  MASTER PLAYBACK/LFO page. It was withdrawn 2026-10-06. `reference/kb/caves.md` §0.
- **A borrowed address or signature is a claim, not a fact — verify it against
  our own image before relying on it.** Every upstream we track cites the same
  MAIN OS (`section_3_MAIN_OS.bin`, sha256 `164f3122…`), so their addresses are
  directly comparable *and* sometimes wrong: on 2026-09-24 a borrowed function
  signature was wrong (`apply_part(part, pattern)`; it is `(bank, part)`) and a
  "this word is referenced in stock" warning turned out to be unsubstantiated.
  Thirty seconds of `m68k-elf-objdump -D -b binary -m m68k:cfv4e -EB
  --adjust-vma=0x40000400 --start-address=… out/raw/section_3_MAIN_OS.bin` is
  the difference. Mark a fact **C** on our own reading, not on someone's label.
- **`sync.py --update octabam` silently changes OUR emulator.**
  `tools/emu_rtos.py` runs octabam's script from inside `refs/octabam/` against
  a Unicorn patched in that clone's `.venv`. After any octabam sync, re-run a
  known-good scenario before trusting a new result. **Do not sync it wholesale:** octabam
  retired route A (`tools/emu/emu_rtos.py`, their 60509404, 26 Sep 2026) the day after our
  pin, and ~36 of our tools still run it; the FINAL builders also load its
  `tools/build/dsp_modmap.py`. When a task needs current octabam tooling (the C++ port,
  dsp_modmap, the loader), fetch and build it at that time (the author's rule, 2026-12-01),
  and re-prove every FINAL that loads it. And **an emulator "green"
  from before a sync is not evidence for a build after it.**
  **The clone also needs a local patch to boot our images at all**:
  `tools/refs/local-patches/octabam-emu-samplebank-map.patch` (the external
  audio-sample SDRAM bank; without it boot dies `UC_ERR_WRITE_UNMAPPED` in
  `gate_m6a`). A sync un-applies it — `sync.py` now prints the re-apply command,
  and `tools/refs/local-patches/README.md` explains why the lock still pins the
  upstream commit rather than the local one.

- **Never call a UI or kernel primitive from an engine/frame hook — and do not
  trust a note calling a site a "per-frame tick".** `0x400522ca`
  (`FUN_40052200`) crashed a real MKI on 2026-09-25: dead controls plus a loud
  persistent HF crackle, after QLREC drove a toast from it. `FUN_4005a2b8`
  (NOTIFY) and `FUN_40056bec` (close) both bottom out in **`FUN_40000c3c`, the
  kernel post/wake** — it masks to `0x2700`, marks a blocked task runnable and
  pokes the ready-list head `0x800068d8`. That is legal from a **key handler**,
  not from the engine frame path. The same hook also fires far too rarely to
  drive a countdown (route A: 0 entries across a bare boot, a `--load-project`
  run and a 4000-frame `--sequencer` run), so anything timed from it never
  expires. **If you need "has N seconds passed", read the OS's own state**
  (`0x460d1e70` handle / `0x460d1e6c` countdown for a toast) instead of
  counting ticks yourself. NOTES "Session 93".
- **"Hardware-confirmed" must name what was confirmed.** QLREC carried
  "hardware-confirmed, final" for six sessions while containing the latent
  crash above: what was actually confirmed was *it did not hang during that
  flash*. A rare crash and a clean feature look identical at flash time. Write
  the specific observation into the status line, not the conclusion.

- **Scratch RAM at `0x80006a40+` is NOT reliable under live audio, and our
  emulator cannot tell you.** QLREC kept one magic longword at `0x80006a60`;
  on hardware it was already gone by the *next key press* (a diagnostic build
  reported it on screen), while it persisted perfectly in route A — which does
  not run the DSP/audio path for real. The block sits in the **DSP shared-RAM
  window**. A static "no references" scan says nothing about runtime writes
  (`kb/caves.md` says as much about the image tail; it is just as true here).
  **Prefer keeping no private state at all** — read the state the OS already
  maintains (for a toast: the handle `0x460d1e70`). **Proven a second time
  (Session 98): RELOAD3's request bytes at `0x80006a54-55` were overwritten on
  the unit between the chord and the worker — it reloaded MIDI track 6 instead
  of audio track 1 and said RELOADED.** RELOAD3 now keeps them in its cave, and
  `build_reload_from_project.py` refuses any reference into `0x80006a40..0x80006abf`.
  DIRECT_JUMP_KYOTI keeps all its state in the cave too, and
  `build_direct_jump_kyoti.py` refuses the same range. NOTES "Sessions 94-96",
  "Session 98".
  **Cause found (2026-10-25):** `0x80006924..0x80007873` is the work area of the stock
  **timestretch task** (prio 1, entry `0x40098a5c`). It refills the area with audio on
  every grain while tracks play, and route A never streams samples, so the emulator shows
  none of it. MUTE_MODES' SHADOW (`0x80006c66`) lived there too and has moved into its
  unit. **`seal()` (`tools/kyoti_status.py`) now refuses, for every builder, any changed
  word in an image that points into that range.** Keep patch state in the patch's own unit
  (cave, or a DRAM unit's `.data`; its `.bss` is not zeroed). The image tail
  `0x401086f4..0x4010fdf0` is SRAM's boot image (`0x4000f938`), not free space either:
  `reference/kb/memory-map.md` (Timestretch), `caves.md` §1.
- **When hardware and the emulator disagree, build a diagnostic, don't reason.**
  Three flashes of this one were spent on theories that all survived static
  analysis and emulation; a build whose toast *named* the failing condition
  settled it on the first try. The emulator's blind spots (no UI tick, no real
  DSP path) are exactly where the bugs lived, so "emulator ALL GOOD" is evidence
  about the logic, never about the machine. Say which one you mean.

- **Hardware = Octatrack MKI only. No MKII.** Stock 1.40C is one image for
  both; the boot probe `0x46c8d18c` adapts it (MKI shows 15 PERSONALIZE
  items, no `LED BRIGHTNESS`). Any older note saying "MKII" predates this
  correction and is wrong.
- **Test data**: only real hardware-exported project files. Never fabricate
  or hand-edit a `.work`/bank/project blob — ask the user to export one.
- **Builds are guarded binary patches, never hand-assembled images**: every
  splice asserts the stock bytes it overwrites, asserts caves are free /
  non-overlapping / within the free zone, and round-trips through Elektron's
  own firmware tool.
- **One branch (`main`). Everything is WIP until the user promotes it to final.**
  `tools/kyoti_status.py` holds the FINAL list: each promoted builder pinned to the sha256
  of the image it built when promoted. Every builder calls `gate(__file__)` first and
  `seal(__file__, image)` after writing its image; anything not on the list — and any
  final builder whose image has since changed — refuses to run without
  `KYOTI_ALLOW_WIP=1`. **Promote only on the user's explicit instruction**: put the sha256
  `seal()` prints into `FINAL`, and give the feature its `README.md` / `BUILD_KYOTI.md`
  entry. An update to a final feature replaces the old final — in place, or by taking the
  old builder's FINAL entry and deleting the old builder. **There is no superseded tier:
  do not keep old versions around** (git history has them) — the exceptions are what the
  user asks to keep available: DIRECT JUMP V6.4 (`tools/build_direct_jump_v6_4.py`) and the
  earlier SIDECHAIN_COMPRESSOR, "light" (`tools/build_sidechain_compressor_light.py`), WIP
  on purpose and never to be promoted. A new builder needs no tier
  declaration — it is WIP until promoted. Use a short-lived topic branch for risky work.
- **README.md is a feature catalogue, kept short (the user's rule, 2026-09-30).** It holds
  the intro, "Builds" (bring your own OS, the WIP gate), one entry per FINAL build — what it
  does for the player, a **Hardware:** status line, a **Final build:** link — and "Before you
  flash". Nothing else: no bug histories or changelogs, no "Update"/WIP notes, no mechanism,
  addresses, hashes or session references, no WIP features. A fix to a final feature does
  not get README text; change the entry only if what the feature does for the player
  changes. History goes in `NOTES.md`, hardware checks in `FLASHING.md` §4, build commands
  in `BUILD_KYOTI.md`, the frontier in `START_HERE.md` §6.
- **Feature names** — use them in builders, output images, docs and octabam keys:
  MUTE_MODES, DIRECT_JUMP_KYOTI, SIDECHAIN_COMPRESSOR, RELOAD_FROM_PROJECT,
  QUANTIZE_LIVE_REC_TOGGLE, ERASE_EMPTY_TRIGLESS_LOCKS,
  REC_TRIG_MUTE, BLACKPYRAMIDS_303, VARISPEED, VARISPEED_EMUS, CLYPS, and BATCH_BUGFIXES
  (MIDI_PLAYS_FREE_FIX, EMPTY_PATTERN_LED_FIX, PART_CHANGE_CARRYOVER_FIX).
  `START_HERE.md` §5 maps each to its builder and octabam module.
- **Several sessions work on this repo at once — read "Concurrent sessions" below before
  your first edit or commit.**
- **macOS TCC**: `~/Documents` is protected; grant Full Disk Access to the
  actual running `claude` binary if a tool call fails with "Operation not
  permitted" on this path — see `START_HERE.md` §3 for the exact binary path.

## Concurrent sessions

Since 2026-09-27 two or more Claude sessions (DIRECT JUMP and a second feature thread) have
worked on this repo in parallel. Sharing ONE checkout, a repo-wide add in either session committed the other's
unfinished, unverified edits into an unrelated commit — twice (`10173b3`, `eb8f022`). Rules:

1. **One worktree per session (preferred).** `tools/worktree.sh new <thread>` makes
   `../octatrack-kyoti-fw-<thread>` on branch `<thread>` with its **own `out/`** (so builds and
   flash files can't be confused between sessions), sharing `refs/`, `vendor/`, `downloads/`,
   `ghidra_project/` and `out/raw/` by symlink — builds there are byte-identical (tested).
   Work and commit there; `tools/worktree.sh publish` rebases onto `origin/main` and pushes to
   `main`; `tools/worktree.sh status` lists everything. A session that finds another one
   already active in the primary checkout moves to a worktree before editing.
2. **Commit explicit paths — never `git add -A` / `git commit -a`** — and check `git status`
   for files you did not touch.
3. **Thread ownership** is declared in `tools/githooks/threads.txt`. The commit-msg guard
   (`git config core.hooksPath tools/githooks`, once per clone; worktrees share it) refuses a
   commit that mixes two threads' files, or that stages another thread's files under a
   `Thread: <name>` line. Replayed on history it refuses both sweeping commits. Register a new
   thread's files there **before** its first commit. Editing another thread's file on purpose
   (e.g. a number it quotes from yours) is fine: commit it on its own with `Thread: <owner>`, or
   `KYOTI_ALLOW_MIXED=1` when mixing is genuinely intended.
4. **Shared files** (README, NOTES, MERGE, START_HERE, CLAUDE.md, `reference/kb/*`, …) cannot be
   attributed per hunk: edit and commit them in one step, and check that
   `git diff --cached <file>` holds only your edits. NOTES.md is union-merged
   (`.gitattributes`), so concurrent session entries rebase without conflict (tested).
5. **Publishing:** `git fetch` first; `main` only moves forward — rebase onto `origin/main`,
   never force-push, never rewrite another session's commits. Checkouts on `main` update with
   `git pull --rebase --autostash`.
   **Never publish your commit by cherry-picking it past another session's unpushed commit**:
   NOTES.md's union merge silently carries that session's NOTES entry along (it happened in
   `def0295`, undone by `dec7248`). Commit in your own worktree, or make the edit directly in a
   fresh worktree of `origin/main`, then push.

Full detail, toolchain entry points, and the current frontier: `START_HERE.md`.
