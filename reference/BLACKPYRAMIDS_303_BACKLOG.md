# BLACKPYRAMIDS_303 backlog

The one list of parked ideas, known issues and follow-ups for BlackPyramids (BLKPYRAMD), gathered 2026-12-02 from
NOTES.md, the handoffs, START_HERE §6, reference/BLACKPYRAMIDS_303.md, memory and every worktree. Any session that
parks a BlackPyramids idea adds it here (one line + where the detail lives); any session that closes or abandons one deletes it
(NOTES.md keeps the history). Nothing here is scheduled until the author says so. **Sound** = changes how BP sounds: the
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
    write 0x50 over e.g. WAVE's 'W','V',1. Only with BP beside another signature machine (V1.9BC + a project from
    octabam). Fix = VARISPEED's rp_sig-style guard. NOTES "2026-12-01 (vs-sig-guard, varispeed)", "Known, not
    changed (2)".
13. **BP's mm_drops -> MUTE_MODES' VSIL byte**: NEIGHBOR-chain mutes disagree with MUTE_MODES until then. MM 0.2.5c
    (promoted 2026-12-02) has the symbol, so it can be done now. Mutes only, not sound.
    MM025_BP_VSIL_HANDOFF.md.
14. **Sequencer froze once** (step 1 lit) after TRACK COPY / PASTE of a BP track into another Part's pattern. Not
    reproduced. NOTES 2026-11-19.
15. **Never tested**: a project saved with two BLKPYRAMD on one core (B6; recipe in KYOTI_BC_HANDOFF.md); stock UNDO
    bringing back a second voice (B4, RAM-driven only); the one-per-core net during a real card LOAD PROJECT; Clyps
    ORIG TRK FULL / ORIG PTN+PART refusals (the card-reload refusal passed on the unit, BC_MULTI2, 2026-12-05). NOTES 2026-11-17.
16. **VARISPEED migration edge cases** (VRG3): an old V1.8BC track whose FLEX entered VARI after a BP round trip
    keeps the old PTCH; an all-zero parked-knob block reads as a VARISPEED park; a BP slice arriving by TRACK PASTE,
    Clyps FULL load or project load bypasses ot_assign. NOTES 2026-11-19.
17. **Emulator gap**: ot_emu renders no BLKPYRAMD audio.
39. **Why the queue held one note too many at the pattern wrap** (2026-12-15): on the unit only, now and then; the trig
    pairing by the playing step (control.c take()) drops it harmlessly (BP_TIEDIAG3 marked it), but its source is
    unknown and ot_emu never makes it (tools/ot303/diag_tie_trigless.py, 218 bars). NOTES 2026-12-15.

## CPU / memory

20. **The one-per-core net's repair-pass cost and the unit's real UI message rate**: never measured. NOTES 2026-11-18.
21. **SC word reclaim** (612 -> 566 words, pinned) and the **remaining ColdFire hot-path trims** (VARISPEED,
    MUTE_MODES, SIDE-CHAIN; BP's own non-BP-track check is done): memory ot-sc-word-reclaim-pin, ot-cf-hotpath-audit.

36. **verify_ot303's DARK REV check fails on the current final too** (found 2026-12-09): core 1's fourth track runs
   3,276-3,299 instructions against stock's 3,252-3,276 in the last-8 window (it jitters in stock itself); every other
   check passes. Pre-existing, not the round-4 renderer front (same failure with the old renderer). NOTES "round 4".
   A known emulator effect (it shows on every build). The author (2026-12-15): at some point, not now, find out
   whether it affects the sound, in DARK REV or anywhere else.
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
      is SPRING's words) stay conflicts. SIDECHAIN_COMPRESSOR is NOT a conflict in KYOTI V1.9BC (SPRING + PLATE
      given up, SC's DSP section from PLATE's first word, key bus Y:$7e00); only the octabam form still declares it
      (manifest: "octabam does not yet place a DSP section beside a source machine"; key bus at Y:$7f0-$9ff in the
      voice's Y there) -- an octabam placement job: carry V1.9BC's layout over.
    - Depends on Sam: OCTA303, WAVE CF and CX OSC are still on HOOKS' machine_rows chain, not MACHINES clients, so
      BP beside them needs their move too (MACHINES.md "Open"). MACHINES has room for 3 clients (PB_TABLE).
    - Card builds keep their bytes: an octabam-only client form of the runtime (as OT303_BASE_RUNTIME for Modwerk),
      with its own reference pin. ColdFire plumbing only; the record path must stay bit-exact (host_check).
    **Re-survey 2026-12-18 (octabam main 0efcc30b + #1487):** MACHINES' clients are DRUMMER and ANALOG BD; it holds
    23 of BP's 56 sites (19 detours + 4 pokes: validator, page resolver, LFO names, list/SRC SETUP names, rows,
    opens, commits, SETUP editor/drawer, UI tick, row counts); the other 33 stay BP's own (live play, chromatic,
    page copy/paste/undo, TRACK PASTE, SLOTS/SLICES, step handler, one-shot, bp_uitail, double-tap). MACHINES'
    client hooks: page (required), tick, keep. Gaps: (a) no admit at mc_main_commit / mc_src_commit(2) -> BP's
    one-per-core refusal; (b) mc_commit gives every change to/from a client the new machine's init (Tim's rule:
    defaults, FLEX defaults on leaving, trk_init resets AMP / AMP SETUP / LFO / LFO SETUP), BP instead stashes
    FLEX's values and parks its own knobs and leaves AMP / LFO alone. **The author (2026-12-18): keep BP's memory**
    -> ask Sam for an optional client `change` hook (client does its own switch, MACHINES skips defaults +
    trk_init) and an `admit` hook in HOOKS' admit ABI (a0 = Part', d0 = track, a1 = signature place -> 0 / message:
    the same bp_admit serves MACHINES' commits, HOOKS' paste guard and mc_admit_part, which Sam OK'd on #1364
    2026-12-18 for the CLYPS session). BP side then: octabam-only client form of the runtime (drop the 23 handlers,
    export bp_mc_defaults / page / tick / keep / admit / change, read bp_mc_row), finals byte-identical.
    **2026-12-28 BUILT (WIP, local):** octabam form = MACHINES client (OT303_MC_CLIENT; finals byte-identical: standalone
    a25b05cc / runtime 3a63aeb8; client unit 2d5d448d, 55,432 B). Hooks bp_mc_admit (asm, HOOKS ABI), bp_mc_change
    (enter: admit snapshots the 3 signature-place bytes MACHINES signs over -- parked mark, PTCH, CUT), bp_mc_keep,
    bp_mc_page; bp_mc_row weak. octabam branch blackpyramids-303-machines-client (on #1618 + #1487): CLIENTS entry,
    conflict gone, 5 remixes + MACHINES, MACHINES' editor fix (a hidden knob by the page's count, not "field 0":
    BP's WAVE / WAVE's VIBR were uneditable). Gates: machines/verify.py 61 PASS, verify_hooks 130, AB cf 8, image
    check, selftest, docs; tools/ot303/verify_mc_client.py ALL GOOD. Not on a unit yet.
    **Open (MACHINES, ask Sam):** SRC SETUP on a track that is NOT the client: the client's row previews and edits that
    track's FLEX SETUP bytes with the client's ranges (BP WAVE turn -> FLEX LOOP 8, range 0-2); the standalone edited
    BP's parked knobs there. Also FLEX's row on a BP track edits BP's knobs (FLEX bytes); the standalone refused it.
28. **One message for every machine's limit** (author, 2026-12-04): asked of Sam in octabam#1364 (open)
    (tab letter per machine, double-tap [TRACK] -> machine list as BP's ot_chooser_level, one wording such as "MAX
    MACHINES IN PART" / "AT MACHINE MAX" / "NO MORE MACHINES"). BP's real limit stays one per DSP core; only the
    message is shared (it would live in the MACHINES `admit` path of item 27).
29. **Optional, UX only: BP's list could count a waiting CLYPS load** (V1.9BC). Not a bug: two BLKPYRAMD on a core
    never stick, because BP's net (bp_uitail) repairs a landed clash itself (CLYPS port NOTES 2026-12-04, "waiting
    loads asked again"). CLYPS adds cl_mcwait in V1.9BC so such a load is refused with the toast instead of the net
    quietly reverting a track (WIP, BC_WAIT1). A list that refuses the pick itself would be tidier; low priority.
38. **BP in octabam remixes as freely as OCTA303** (author's goal, 2026-12-14, via the SC session). Today the octabam form
    is a `dsp_source` machine (bp_image.integrate() writes the voice over SPRING REV last), so build_bus.py refuses it
    beside any DSP module, and leaving SPRING out would put its words in the donor region BP then overwrites. Proposal:
    rebuild it like OCTA303 SEAM. That means a relocatable voice in a HYBRID `DspSection` entered by a `DspHook` at the
    same seam (A P:$39C / B P:$1A2), the X data as ptable/ptable2, Y:$7a5-$feb and the X block declared as `DspRange`
    claims, and a thinner conflict list (drop SPRING REV / TAPE ECHO / SC once claims agree; SC moves its key bus out
    of Y:$7f0-$9ff first). Pricing (`pressure_blocker`) comes later. The voice stays bit-exact. Claims scan: BUSDELAY
    Y:$0-$7fff and BUSVERB Y:$800-$57ff overlap BP's Y too. After octabam #1422; ask the author before any push/PR/post.
    Detail: reference/handoffs/OT303_OCTABAM_SECTION_HANDOFF.md (16c2f89).
    Status 2026-12-14: section form built and checked (worktree bp-sect, WIP); BP + SIDECHAIN_COMPRESSOR builds since
    SC's key bus moved (sc-mon3 7e8a15a). Found on the way: CHORDS FACTORY and BP both detour 0x40044006 (BP's
    ot_led_hook, SLOTS / SLICES LEDs dark), so the two cannot share a remix (a HOOKS bridge or a moved site would fix it);
    octabam's staging-range scan tripped on BP's packed Y table (needed OCTABAM_STAGE_SHIFT=3 beside descriptor clones):
    fixed in octabam's build (2026-12-18, branch build-stage-coincidence eb18cb15, local): on a hit it rebuilds once
    with staging moved and keeps a word whose bytes did not move; image byte-identical to the shift-3 build.
    BP_OBVRB2 (octabam main + SC 4496c0a + BP 067a5a6) passed on the MKI 2026-12-18 (the step-1 crack gone).

## Modwerk port

22. **#2495 lease B**: don't build yet; Jannik decides after A's numbers and a note on how B refuses a changed owner
    (narrow B proposed on #2495, waiting). Lease A, the ledger fix and the region check are merged (#2753, #2752,
    #2754).
23. **T5 / medium pattern ~105-114 % (CPU FULL)** even with A and the bit-exact trims: BP's own share (~11 %) has to
    drop further; any non-bit-exact trim is a sound change.
24. **Housekeeping**: BP's Y claim vs Output Matrix core 0 (Y $c00+$c1) unchecked; BP's Y range not claimed on the
    agent board; board claims expire 2026-12-13; controller trust rows tie module updates to base releases.
25. **MKI session still owed**: Jannik's NONE-everywhere T5 stall test, device:price, soak (needs mido +
    python-rtmidi), listening, power cycle, modules:compat to post on BP's own PR; the re-imported twin (twin-ri)
    measured on T1.

## At risk of loss (not on GitHub)

- **Modwerk BP port**: everything in ~/Documents/modwerk/.claude/worktrees/bp-next (base fixes 836603e85, port
  e82ba5779 + cea9b6ba9), and branches bp-port / bp-usb / blackpyramids. No fork refs.
- **Branch bp-spring** (3 commits, 2026-10-26: a Part saved with SPRING REV opens the NONE page in octabam). Probably
  obsolete since Sam settled #934 (2026-10-31): keep or drop.
- **Tie-carry design sketch + emulator matrix**: only in gitignored
  ~/Documents/octatrack-kyoti-fw-release-1119/out/bpsilent/ties/ (copy out before that worktree goes).
- Already lost: the OCTA303 comparison tooling and its 140C_OA303 build (findings survive in memory only).
