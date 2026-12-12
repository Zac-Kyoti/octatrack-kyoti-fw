# BLACKPYRAMIDS_303 backlog

The one list of parked ideas, known issues and follow-ups for BlackPyramids (BLKPYRAMD), gathered 2026-12-02 from
NOTES.md, the handoffs, START_HERE §6, reference/BLACKPYRAMIDS_303.md, memory and every worktree. Any session that
parks a BlackPyramids idea adds it here (one line + where the detail lives); any session that closes one moves it
to "Done / dropped". Nothing here is scheduled until the author says so. **Sound** = changes how BP sounds: the
author decides by ear (A/B pack, at most 10 comparisons).

**The heavy (4x) voice as a studio build, later** (the lite voice becomes the main final): reference/BLACKPYRAMIDS_303_HEAVY_VOICE_ROADMAP.md
lists what the lite voice work found that should carry over (faster pitch-following attack, no resonance guard, the
square fixes, blend loudness, the top-note tamer, the low-note minimum gate, the C6 range, Trig Count) and what must
not (the lite voice's cycle savings; an oscillator restart).

## Sound / voice (all need the author's ear)

1. **Clean-VOL knee**: linear to about -3 / -1 dBFS, then tanh. Clean VOL still reaches full scale on accented
   notes at RES 0 with the filter open: lite final 2026-12-11, 74 of 90 such settings at VOL 64, 0.3 % of their
   samples (median), 0.6 % at most; 0.02 % over all RES; never from RES 8 up or unaccented (BLACKPYRAMIDS_303.md
   §2 "Headroom"; the 2-4 % of 2026-10-16 predates the recalibration). Needs ~12-14 program words. Simulated only.
   NOTES 2026-10-16 (round 16).
2. **Resonance easing over CUT's top octave**: RES x1 -> x0.75 from CUT 100 to 127. Prototype in bp_render.cpp, not
   built. OT303_VOICE_CALIBRATION.md §7; BLACKPYRAMIDS_303.md §3.
3. **VOL 1-64 through the soft drive**: removes the faint switching residual at VOL 64/65, but rounds clean VOL's
   loudest peaks. Not built. Same sources.
4. **Light ladder saturation**: ~+60 cycles a sample; core 0's worst case not checked. Calibration §7.
5. **More than +3 dB of drive without clipping**: needs a DSP input-stage change. Idea only. Calibration §7.
6. **Low-CUT resonance vs OCTA303**: the 350 Hz loop high-pass finding predates the 2026-10-21 recalibration (loop
   now 55 Hz); re-measure before acting. (OCTA303's fs/4 whistle is its own fault.) Memory octa303 comparison.

33. **Blends at RES 0 sit 0.3-0.7 phon above the saw** (twin, ISO 532-1): round 4's blend gain only raises the quiet
   side (RES 32+). Not asked for. NOTES "round 4".

## Behaviour / UI

7. **Ties across a DIRECT JUMP landing and Clyps loads**: "possible future enhancement" (author, 2026-11-20).
   Open: which landings carry, where Clyps hooks in. START_HERE §6; OT303_OCTABAM_HANDOFF §4.
8. **Tie across a cued Part switch between two tracks on one core** (KY18BCCLB1): design sketch only. START_HERE §6.
9. **SEQ = OWN / M1..M8**: a MIDI track drives the voice directly. Marked "later" in OT303_SCOPE.md §6 (2026-10-04).
10. **OCTA303 and BP in one image** (seven-row machine list, merged seam handlers): ~3-5 days, nothing built.

## Bugs / robustness

12. **BP can overwrite another machine's signature**: ot_setup_edit_row and ot_assign (tools/ot303/cf/control.c)
    write 0x50 over e.g. WAVE's 'W','V',1. Only with BP beside another signature machine (V1.8BC + a project from
    octabam). Fix = VARISPEED's rp_sig-style guard. NOTES "2026-12-01 (vs-sig-guard, varispeed)", "Known, not
    changed (2)".
13. **BP's mm_drops -> MUTE_MODES' VSIL byte**: NEIGHBOR-chain mutes disagree with MUTE_MODES until then. MM 0.2.5c
    (promoted 2026-12-02) has the symbol, so it can be done now. Mutes only, not sound.
    MM025_BP_VSIL_HANDOFF.md.
14. **Sequencer froze once** (step 1 lit) after TRACK COPY / PASTE of a BP track into another Part's pattern. Not
    reproduced. NOTES 2026-11-19.
15. **Never tested**: a project saved with two BLKPYRAMD on one core (B6; recipe in KYOTI_BC_HANDOFF.md); stock UNDO
    bringing back a second voice (B4, RAM-driven only); the one-per-core net during a real card LOAD PROJECT; Clyps
    ORIG TRK FULL / ORIG PTN+PART / card-reload refusals in the emulator. NOTES 2026-11-17.
16. **VARISPEED migration edge cases** (VRG3): an old V1.8BC track whose FLEX entered VARI after a BP round trip
    keeps the old PTCH; an all-zero parked-knob block reads as a VARISPEED park; a BP slice arriving by TRACK PASTE,
    Clyps FULL load or project load bypasses ot_assign. NOTES 2026-11-19.
17. **Emulator gaps**: ot_emu renders no BLKPYRAMD audio; verify_ot303's core-1 DARK REV stopwatch line always fails
    (noisy gate).

## CPU / memory

19. **Not worth doing (recorded so nobody re-derives them)**: zsqb/zsqc unrolls, the output pointer, MEGS/RC1W.
    NOTES 2026-10-15.
20. **The one-per-core net's repair-pass cost and the unit's real UI message rate**: never measured. NOTES 2026-11-18.
21. **SC word reclaim** (612 -> 566 words, pinned) and **ColdFire hot-path trims**: memory ot-sc-word-reclaim-pin,
    ot-cf-hotpath-audit.


36. **verify_ot303's DARK REV check fails on the current final too** (found 2026-12-09): core 1's fourth track runs
   3,276-3,299 instructions against stock's 3,252-3,276 in the last-8 window (it jitters in stock itself); every other
   check passes. Pre-existing, not the round-4 renderer front (same failure with the old renderer). NOTES "round 4".
37. **The soft attack's RES fade (MT10) never acts** (found 2026-12-10): params.c fades RC1 out for RES 100-114 and
   drops it from 115, but it reads the tapered RES (knob 127 -> 86) since 205d540, so every final runs the 1 ms soft
   attack at every RES. Do not "fix" it blindly: that 1 ms attack is what gives high notes at high RES their onset
   "ping" (the author prefers the final's top-note attack, AB_L4). NOTES "Attack on top notes".

## octabam port

27. **BP as a MACHINES client** (the author, 2026-12-04, via the CLYPS session): BP303 should be a machine in
    octabam like OCTA303 / WAVE CF / CX OSC, not a port that refuses MACHINES, OCTA303, WAVE CF and CX OSC.
    Scope (2026-12-04, octabam ad1523f):
    - MACHINES already holds 24 of BP's 57 sites (17 detours + 7 pokes: names, rows, commits, SETUP editor/drawer,
      validator, UI tick, page resolver, LFO names). BP drops them and exports bp_mc_defaults, bp_mc_page,
      bp_mc_tick, bp_mc_keep, reads bp_mc_row instead of row 5; CLIENTS entry ("BLACKPYRAMIDS_303", "bp", b"OT\x01",
      "BLKPYRAMD", FLEX, slot False). Signature shape and name length already fit.
    - Gaps in MACHINES: no refusal at the commit (BP's one-per-core check lives in its commits today) -> ask Sam for
      an `admit` hook (Modwerk's base has one: admit_track); BP's knob memory across machine changes vs MACHINES'
      "first signing writes defaults" needs reconciling.
    - Outside MACHINES: the FLEX renderer slot 0x400d6438 (HOOKS' render chain; ANALOG BD is "last" too), MIDI
      note-on 0x4000e746 (CX OSC, SYNTH MACHINE), live request 0x40005030 (DRUMMER, CX OSC), UI-loop tail 0x40062d1c
      (CX OSC). The Modwerk port already mapped the same sites onto base events (render, ui_tick, admit_track,
      ev_midi_note_on, ev_octave_key, ev_keyboard_draw): reuse that map.
    - DSP side, separate from the list: ANALOG BD (the same DSP source seam) and SPRING REV / TAPE ECHO (the voice
      is SPRING's words) stay conflicts. SIDECHAIN_COMPRESSOR is NOT a conflict in KYOTI V1.8BC (SPRING + PLATE
      given up, SC's DSP section from PLATE's first word, key bus Y:$7e00); only the octabam form still declares it
      (manifest: "octabam does not yet place a DSP section beside a source machine"; key bus at Y:$7f0-$9ff in the
      voice's Y there) -- an octabam placement job: carry V1.8BC's layout over.
    - Depends on Sam: OCTA303, WAVE CF and CX OSC are still on HOOKS' machine_rows chain, not MACHINES clients, so
      BP beside them needs their move too (MACHINES.md "Open"). MACHINES has room for 3 clients (PB_TABLE).
    - Card builds keep their bytes: an octabam-only client form of the runtime (as OT303_BASE_RUNTIME for Modwerk),
      with its own reference pin. ColdFire plumbing only; the record path must stay bit-exact (host_check).
28. **One message for every machine's limit** (author, 2026-12-04): CLYPS session is drafting an octabam issue to Sam
    (tab letter per machine, double-tap [TRACK] -> machine list as BP's ot_chooser_level, one wording such as "MAX
    MACHINES IN PART" / "AT MACHINE MAX" / "NO MORE MACHINES"). BP's real limit stays one per DSP core; only the
    message is shared (it would live in the MACHINES `admit` path of item 27).
29. **Optional, UX only: BP's list could count a waiting CLYPS load** (V1.8BC). Not a bug: two BLKPYRAMD on a core
    never stick, because BP's net (bp_uitail) repairs a landed clash itself (CLYPS port NOTES 2026-12-04, "waiting
    loads asked again"). CLYPS adds cl_mcwait in V1.8BC so such a load is refused with the toast instead of the net
    quietly reverting a track (WIP, BC_WAIT1). A list that refuses the pick itself would be tidier; low priority.

## Modwerk port

22. **#2495 answered 2026-12-01**: lease prototype A = yes (Improvement PR); B = don't build yet (Jannik decides
    after A's numbers + a note on how B refuses a changed owner); ledger bit 16 = yes (Fix PR); dispatch-table region
    check = yes (separate Fix PR). One change per PR, each with the MKI run and build named.
23. **T5 / medium pattern ~105-114 % (CPU FULL)** even with A and the bit-exact trims: BP's own share (~11 %) has to
    drop further; any non-bit-exact trim is a sound change.
24. **Housekeeping**: BP's Y claim vs Output Matrix core 0 (Y $c00+$c1) unchecked; BP's Y range not claimed on the
    agent board; board claims expire 2026-12-13; controller trust rows tie module updates to base releases.
25. **MKI session still owed**: Jannik's NONE-everywhere T5 stall test, device:price, soak (needs mido +
    python-rtmidi), listening, power cycle, modules:compat to post on BP's own PR; the re-imported twin (twin-ri)
    measured on T1.

## Docs

(none open)

## At risk of loss (not on GitHub)


- **Modwerk BP port**: everything in ~/Documents/modwerk/.claude/worktrees/bp-next (base fixes 836603e85, port
  e82ba5779 + cea9b6ba9, lease prototype A uncommitted), and branches bp-port / bp-usb / blackpyramids. No fork refs.
- **Branch bp-spring** (3 commits, 2026-10-26: a Part saved with SPRING REV opens the NONE page in octabam). Probably
  obsolete since Sam settled #934 (2026-10-31): keep or drop.
- **Tie-carry design sketch + emulator matrix**: only in gitignored
  ~/Documents/octatrack-kyoti-fw-release-1119/out/bpsilent/ties/ (copy out before that worktree goes).
- Already lost: the OCTA303 comparison tooling and its 140C_OA303 build (findings survive in memory only).

## Done / dropped

- 2026-12-11: **reference/BLACKPYRAMIDS_303.md rewritten for the lite voice** (the author: "quite a bit of
  inaccurate info") closes 26 (the ERASE skip, detours 49, the cycle estimates) and 18 (square on core 0 under the
  heaviest stack: the lite voice plays there, BC_LITE2-9). The 4x voice's own facts and record are its §7.
- 2026-12-11: **the lite voice PROMOTED FINAL** (the author, after BC_LITE9 on the unit) closes: 31 (BP + 8 DJ EQ:
  one voice per core now plays beside eight DJ EQs, BC_LITE9, no cracks found), 30 (Trig Count: control.c rt_arm /
  rt_hit, confirmed on AB_L6), 11 (PTCH detents: one semitone a detent, the dial ending at C6, the pitch read
  rounded; NOTES 2026-12-11), and 32 / 34 / 35 (C8 aliasing, the C8 clip, the top octave's cost: the range ends at C6;
  the heavy voice takes C6 too). The 4x voice builds with OT303_HEAVY=1 (heavy roadmap).
- 2026-12-02: the bit-exact speed-ups (m64, idle accent skip) are Modwerk-only by the author's decision; card builds
  keep their bytes (2a85d72). Superseded 2026-12-07: the author clears optimizations for every form (KYOTI, octabam,
  standalone, Modwerk) as long as they don't impinge on anything else or on compatibility.
- 2026-12-02: Modwerk port re-imported at 2a85d72 with its own runtime (local cea9b6ba9).
- VARISPEED_EMUS octabam form / VEM_BP wiring: closed (no varispeed-emus octabam module, author's rule).
- octabam #1195, #1202 (and #814, #855, #972, #1028): merged.
