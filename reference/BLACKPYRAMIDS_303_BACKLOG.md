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

1. **Clean-VOL knee**: linear to about -3 / -1 dBFS, then tanh. Clean VOL still clips 2-4 % of samples on accents
   at RES ~0. Needs ~12-14 program words (re-roll the second half-band, ~+2 % cycles). Simulated only.
   NOTES 2026-10-16 (round 16).
2. **Resonance easing over CUT's top octave**: RES x1 -> x0.75 from CUT 100 to 127. Prototype in bp_render.cpp, not
   built. OT303_VOICE_CALIBRATION.md §7; BLACKPYRAMIDS_303.md §3.
3. **VOL 1-64 through the soft drive**: removes the faint switching residual at VOL 64/65, but rounds clean VOL's
   loudest peaks. Not built. Same sources.
4. **Light ladder saturation**: ~+60 cycles a sample; core 0's worst case not checked. Calibration §7.
5. **More than +3 dB of drive without clipping**: needs a DSP input-stage change. Idea only. Calibration §7.
6. **Low-CUT resonance vs OCTA303**: the 350 Hz loop high-pass finding predates the 2026-10-21 recalibration (loop
   now 55 Hz); re-measure before acting. (OCTA303's fs/4 whistle is its own fault.) Memory octa303 comparison.

32. **The 4x voice's square at C8 still aliases a little** (round 4, 2026-12-09): with OT303_R4F's falling-edge fix the
   4x square is -45..-54 dB up to C7 but -23 dB at C8 (CUT 90: -10); the lite voice reaches -50 there through its
   per-note edge slope (the record's SQ word). The 4x engine reads S70 as a builder constant: a per-note S70 needs the
   same SQ-word route. NOTES "round 4". Moot: the author caps the heavy voice at C6 too (2026-12-11, heavy roadmap A8);
   close at the promotion.
33. **Blends at RES 0 sit 0.3-0.7 phon above the saw** (twin, ISO 532-1): round 4's blend gain only raises the quiet
   side (RES 32+). Not asked for. NOTES "round 4".
34. **One extreme still clips inside the lite ladder**: C8, CUT 127, RES 127, square (126 samples; LITE3 4,806). A
   stronger tamer (TOP_PRE_DB) would end it. NOTES "round 4".

## Behaviour / UI

7. **Ties across a DIRECT JUMP landing and Clyps loads**: "possible future enhancement" (author, 2026-11-20).
   Open: which landings carry, where Clyps hooks in. START_HERE §6; OT303_OCTABAM_HANDOFF §4.
8. **Tie across a cued Part switch between two tracks on one core** (KY18BCCLB1): design sketch only. START_HERE §6.
9. **SEQ = OWN / M1..M8**: a MIDI track drives the voice directly. Marked "later" in OT303_SCOPE.md §6 (2026-10-04).
10. **OCTA303 and BP in one image** (seven-row machine list, merged seam handlers): ~3-5 days, nothing built.
11. **Plain PTCH knob may skip detents** (ot_emu: 3 detents from rest gave +2). Never checked on the unit.
    NOTES 2026-10-14.
30. **Trig Count is ignored** (the author, 2026-12-06): a BLKPYRAMD trig plays once whatever its Trig Count; it
    should retrigger like stock tracks. The count lives in the trig word `TRAC + 0x89a + (s-1)*2`,
    bits 15-13 = count-1 (file copy one byte earlier, `+0x899`): NOTES Session 90 continued.
    **2026-12-10: FIXED in bp-opt (WIP, uncommitted, not flashed)**: control.c rt_arm / rt_hit, ot_emu
    tools/ot303/verify_trig_count.py ALL GOOD. NOTES "Trig Count on BLKPYRAMD tracks". Blocks the lite promotion (author).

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

18. **Square voice on core 0 under the heaviest FX stack may crackle**: estimated -75..-130 cycles a sample
    (-115..-170 in V1.8BC with SIDECHAIN), scaled from an older build, never measured with the final voice.
    BLACKPYRAMIDS_303.md §4. Related: the DSP LOAD GUARD scope on unpushed branch load-guard (3df5153).
19. **Not worth doing (recorded so nobody re-derives them)**: zsqb/zsqc unrolls, the output pointer, MEGS/RC1W.
    NOTES 2026-10-15.
20. **The one-per-core net's repair-pass cost and the unit's real UI message rate**: never measured. NOTES 2026-11-18.
31. **BP + 8 DJ EQ crashes the sequencer on BOTH cores in V1.8BC -- the author's number one priority** (the
    author, on the unit, current final KYOTI V1.8BC): BLKPYRAMD on a core 0 track (2026-12-07) and on a core 1 track
    (2026-12-08) runs fine with up to 7 DJ EQs in the FX slots; the 8th stops the sequencer (the UI keeps running),
    and only a restart recovers. Before (the author, 2026-11-17, summing up earlier tests): "BP303 runs fine with 8
    DJ EQs per core, with a 303 on each core, with only minor crackle on Core 0 (none with 7 DJEQs)". BP joined KYOTI
    only on 2026-11-17 (7396796, V1.8BC placement), so that result was most likely on the standalone image: find
    which image it was, then what V1.8BC adds to each core's DSP loop (SIDECHAIN's tap / key bus, VARISPEED, MUTE
    MODES, ...) and whether an overrun that used to crackle now stops the sequencer. Both cores lost about one DJ EQ
    (~350 modelled cycles/sample) or more. Goal: BP runs in KYOTI beside the otherwise stock FX set, every slot at
    its most expensive, one per core, without crashing (2026-12-07 the author also cleared bit-exact speed-ups for
    every form, as long as compatibility holds). Related: item 18, BLACKPYRAMIDS_303.md §4 table, item 23, the DSP
    LOAD GUARD scope (branch load-guard), NOTES 2026-12-08 (bp-opt).
    **2026-12-08 status:** cause = SIDECHAIN's always-on ~45 cycles/core on top of a scene already at the edge.
    SC idle gate built (tools/sc_idle_gate.py, SC_IDLE_GATE=1, WIP, off by default): V1.8BC BP+8 DJ EQ 3,909 / 3,585
    (standalone 3,896 / 3,572); test image BC_SCIDLE1 not flashed; waiting on the author (the KEY-engage 1.8 ms
    question). Still needed for a clean core 0: BP voice cycles (fork: bit-exact trims -15 saw / -18 square, 11 words,
    out/bpcyc; A/B candidates listed in NOTES), BP's always-on DSP check (~10/sample with no BP track).
    **2026-12-08 later:** gate redesigned (clear on idle, no warm-up; 696 w) + the 4 bit-exact voice trims folded
    in (0f7fe24): V1.8BC BP+8 DJ EQ 3,895 / 3,576 (standalone clean 3,896 / crackle 3,572). Test image BC_SCIDLE2,
    not flashed. Next, in order: (a) SC per-track copy (only tracks a COMPRESSOR keys; ~-39 of 45 while SC is in
    use; word budget is the limit: V1.8BC A has 1 word spare); (b) more bit-exact candidates: half-band
    coefficient folding if the signal's headroom makes (a+b)*c exact (HB2 34 + HB1 26 cycles today), the stock
    tracks' seam call (47.8 cycles/call, ~10/sample/core with no BP track), the 3 unbuilt trims (~-6);
    (c) sound-changing, A/B only, PARKED in this order (least character change first): 14 Hz allpass (phase
    only, -7); cutoff/envelopes every 2nd sample (-30, fast accent attacks); glide per block (-18, slides only);
    HB2 31 taps (-6); square tanh without interpolation (-12, square); 7.5 Hz notch LAST: it is 4.7 octaves wide,
    -3.8 dB at C1 / -1.7 dB at A1 today, so removing it fattens low notes (-25); the author 2026-12-08: fuller lows
    are not necessarily bad, so it stays a candidate to hear, not a negative.
    **2026-12-08 night:** window-only tap (d480b3e): -7/sample/core while keyed, bit-exact (renders with MON
    on); half-band folding ruled out; per-track copy now worth ~7-10 and needs ~45 words (V1.8BC A: 1 spare).
21. **SC word reclaim** (612 -> 566 words, pinned) and **ColdFire hot-path trims**: memory ot-sc-word-reclaim-pin,
    ot-cf-hotpath-audit.

35. **The lite voice's top octave costs more than its middle**: bench lines transposed to C7-C8 (OT_PSHIFT=-20):
   square 342 average, worst plain frame 403, note 411 cycles a sample (middle lines 299 / 336 / 357); saw 301 / 344.
   Round 4 fixed the classifier there (L > 1 was limited: square wraps missed), so LITE3's own top-octave figure is not
   comparable. Load-tested 2026-12-10 (BC_LITE4, core 0, 8 DJ EQ, a long session with many C8 notes): bears the load;
   the author heard one or two isolated, quiet cracks, barely noticeable, no action wanted. If they come back: replay
   the same C8 passage with 7 DJ EQs (cracks gone = a rare core-0 overrun at the top octave's worst frames; still there
   = the voice itself, e.g. item 34's last internal clip at C8 CUT 127 RES 127 square). NOTES "round 4", "round 5".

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

26. **BLACKPYRAMIDS_303.md is stale in places**: §1 says the ERASE skip is "not built yet" (V1.8BC has had
    patch_triglock_bp since 2026-11-17); §6 counts 44 detours and the 21 Oct form (now 49); §4 has pre-final-voice
    cycle estimates.

## At risk of loss (not on GitHub)

- **Lite voice rounds 2-6 + Trig Count + the heavy-voice roadmap** (2026-12-11): uncommitted in the bp-opt worktree;
  full snapshot out/BP_LITE/round6_full.patch (bp-opt; replaces round4_full.patch), roadmap included.

- **Modwerk BP port**: everything in ~/Documents/modwerk/.claude/worktrees/bp-next (base fixes 836603e85, port
  e82ba5779 + cea9b6ba9, lease prototype A uncommitted), and branches bp-port / bp-usb / blackpyramids. No fork refs.
- **Branch bp-spring** (3 commits, 2026-10-26: a Part saved with SPRING REV opens the NONE page in octabam). Probably
  obsolete since Sam settled #934 (2026-10-31): keep or drop.
- **Tie-carry design sketch + emulator matrix**: only in gitignored
  ~/Documents/octatrack-kyoti-fw-release-1119/out/bpsilent/ties/ (copy out before that worktree goes).
- Already lost: the OCTA303 comparison tooling and its 140C_OA303 build (findings survive in memory only).

## Done / dropped

- 2026-12-02: the bit-exact speed-ups (m64, idle accent skip) are Modwerk-only by the author's decision; card builds
  keep their bytes (2a85d72). Superseded 2026-12-07: the author clears optimizations for every form (KYOTI, octabam,
  standalone, Modwerk) as long as they don't impinge on anything else or on compatibility.
- 2026-12-02: Modwerk port re-imported at 2a85d72 with its own runtime (local cea9b6ba9).
- VARISPEED_EMUS octabam form / VEM_BP wiring: closed (no varispeed-emus octabam module, author's rule).
- octabam #1195, #1202 (and #814, #855, #972, #1028): merged.
