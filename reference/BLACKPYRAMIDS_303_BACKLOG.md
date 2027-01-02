# BLACKPYRAMIDS_303 backlog

The one list of parked ideas, known issues and follow-ups for BlackPyramids (BLKPYRAMD), gathered 2026-12-02 from
NOTES.md, the handoffs, START_HERE §6, reference/BLACKPYRAMIDS_303.md, memory and every worktree. Any session that
parks a BlackPyramids idea adds it here (one line + where the detail lives); any session that closes or abandons one deletes it
(NOTES.md keeps the history). Nothing here is scheduled until the author says so. **Sound** = changes how BP sounds: the
author decides by ear (A/B pack, at most 10 comparisons).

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

45. **Heavy voice: a little ladder clipping held A5-C6** at RES 127, CUT ~80 (mostly square): the top-note tamer is
   only at 1/6-1/3 strength there; the 4x voice clips 2-3x more than lite at the same settings. Never reported by
   ear. Lever: start the tamer's ramp lower (check with item 6's +4 dB re-measure of the tamer). From the retired heavy
   roadmap.
46. **Heavy voice: Din Sync re-score** with the carry-overs in (the earlier 4x voice scored 2.362, LITE5 2.359, the
   303 against itself 1.07): measurement only.

33. **Blends at RES 0 sit 0.3-0.7 phon above the saw** (twin, ISO 532-1): round 4's blend gain only raises the quiet
   side (RES 32+). Not asked for. NOTES "round 4".

## Behaviour / UI

7. **Ties across a DIRECT JUMP landing and Clyps loads**: "possible future enhancement" (author, 2026-11-20).
   Open: which landings carry, where Clyps hooks in. START_HERE §6; OT303_OCTABAM_HANDOFF §4.
8. **Tie across a cued Part switch between two tracks on one core** (KY18BCCLB1): design sketch only. START_HERE §6.
9. **SEQ = OWN / M1..M8**: a MIDI track drives the voice directly. Marked "later" in OT303_SCOPE.md §6 (2026-10-04).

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
48. **A 2 ms dip before the last trigless trig of a tie** (ot_emu, found 2026-12-29, the lite final and the heavy
    voice alike): line N G G G (trigless trigs as ties, then an untied note), every bar-quarter the voice is silent
    (below -50 dB) for 2 ms about 3 ms before step 3's trigless trig; with trigless locks (N T T T) none. Not checked on
    the unit (a faint tick there, if real). tools/ot303/diag_tie_trigless.py T2 (OT303_LINE=NGGGNGGGNGGGNGGG) flags it.
39. **Why the queue held one note too many at the pattern wrap** (2026-12-15): on the unit only, now and then; the trig
    pairing by the playing step (control.c take()) drops it harmlessly (BP_TIEDIAG3 marked it), but its source is
    unknown and ot_emu never makes it (tools/ot303/diag_tie_trigless.py, 218 bars). NOTES 2026-12-15.

## CPU / memory

47. **Heavy bench and A/B tooling**: host_probe.cpp (the heavy bench) does not yet take the note words and gate from
    the record as host_probe_lite.cpp does (needed since the minimum gate is in heavy); verify_ot303 holds both cores
    to one voice, so an A/B image with two voices fails its Y-image / RC1W lines for that alone.
20. **The one-per-core net's repair-pass cost and the unit's real UI message rate**: never measured. NOTES 2026-11-18.
21. **SC word reclaim** (612 -> 566 words, pinned) and the **remaining ColdFire hot-path trims** (VARISPEED,
    MUTE_MODES, SIDE-CHAIN; BP's own non-BP-track check is done): memory ot-sc-word-reclaim-pin, ot-cf-hotpath-audit.
50. **Modwerk form: skip the write lease on frames whose record is unchanged** (2026-12-30; for UI speed). Each BP
    takes a lease every frame (~21 µs average, ~6 % of a frame) even when it rewrites the same words (between notes, no
    knob or LFO moving). Near 100 % the UI only gets what is left, so a few points of MEAN CPU are noticeable (two BPs
    read 96-100 % on the twin, UI sluggish); the longest frame / release figure does not move. Keep ot_render's
    sequencing every frame, take the lease only when a word changes. Check: controller_board.c use_tick marks a
    feature used once its lease is seen in the bank (sticky until a bank change), so ask at least once per bank;
    confirm on the unit that the engine is never parked. Measure mean CPU with two BPs before/after.
51. **Modwerk form: one lease a frame for all BP tracks** (2026-12-30; smaller than 50). A lease is per call site and
    feature, not per track, so the frame's last BP render could write every BP's record under one lease (the others
    only compute). The second BP already costs less (warm caches: twin, medium pattern, CPU meter 57 FLEX / 77 one BP /
    85 two; curve +23 then +6), so likely 2-4 points of mean CPU. Risks: a guard-dropped last render loses every
    record that frame; earlier tracks' records reach the DSP later in the frame. One BP (the release figure) unchanged.
    **50 and 51 are BLOCKED on BP's side (found 2026-12-30):** the DSP takes a record only once (rec[0] carries a
    number; a repeated one means silence, host.asm sg_sig), and the frame's first call (stock's silent source) writes
    over the slot's start, so BP must write a whole record under a lease every frame. What is left is the base's:
    later Begins in one frame trusting the first one's owner check, asked as repeat98/modwerk#3308.
52. **Modwerk form: the steady frame and the idle sweep** (2026-12-30, in tools/ot303/cf, base form only; every card
    form compiles to the same assembly). A frame with no event, the same knobs / CUT / ENV as the last one and the voice
    settled resends last frame's words without working them out again. Found on the way: after any accent the capacitor
    keeps ~300 counts (Q30): its discharge floors to 0 below 2^30 / DIS (276-413), so the old idle skip never fired
    again. Those counts never reach the cutoff word (below 512, oct >> 11 is 0), so the idle skip now takes them too,
    keeping them (bit-exact). A true full discharge would move word 14 by 1 LSB on 0.05-0.08 % of frames (the next
    accent's charge): inaudible, not done. Emulator (ot_record): quiet frame after an accent 123 -> 43 code lines,
    1,444 -> 308 instructions; CUT moving after an accent 266 -> 237 / 3,188 -> 2,356; unaccented note 241 -> 202 /
    3,027 -> 2,166; busy frames +10..14 instructions. Proof: steady_check.sh (native, 400 M frames), ColdFire lockstep
    and the whole renderer (out/cfprof, scratch). DSP words unchanged. NEXT: MKI twin, mean CPU with two BPs.
53. **Card forms <-> Modwerk form: what one has and the other lacks** (the author's standing rule, 2026-12-30, for all
    our Octatrack firmware: gains flow both ways where they help, one shared source, as few form splits as possible).
    Card forms -> Modwerk: nothing outstanding. The Modwerk form is built from the same cf/ sources and host.asm
    (base_engine.py); at b262007's parent it regenerated the port's vendored bp_base_runtime.s (5ec5f2a6) and
    bp_base_engine.asm (bfa087e0) byte for byte. Re-vendor the port whenever cf/ or host.asm moves.
    Modwerk -> card forms: the ColdFire speed-ups made so far only in the Modwerk form. All keep
    the record words to the bit (record.c, under OT303_BASE_RUNTIME / OT_IDLE_SKIP / OT_STEADY today); moving any into
    a card form changes its FINAL bytes, so: steady_check.sh-style proof, bench on both CPUs, a flash, re-promotion.
    - the sweep's exact 64-bit products without __muldi3 (Modwerk since 2a85d72, 2026-12-02); the card forms still
      multiply through __muldi3; m32 (32-bit operands, ~52 instructions a call against m64's 91; in the Modwerk form
      since 2026-12-30: an accent tail's ot_record 1,577 -> 1,261 instructions) faster still;
    - the idle sweep (no accent charge, the capacitor empty or holding the counts an accent leaves): the card forms run
      the whole sweep every frame, after the first accent for good (backlog 52's finding);
    - the accent envelope's decay skipped at 0;
    - the steady frame (backlog 52), the settling frame (backlog 56) and the ENV-only memo (backlog 58);
    - the Y-table chunk copy (the base form sends none, ~3 % of a frame on an MKI): the card forms copy a chunk every
      frame forever; streaming only until the DSP holds the tables needs a sign of a DSP restart or reload (research).
    Expect less than in Modwerk where the card form's frame is warmer (no lease); measure before and after.
54. **Modwerk form: the voice held through the frame guard's dropped renders** (2026-12-30, the author's go; base form
    only, base_engine.py + control.c render_free). The unit (diagnostic twin, two BPs, DJ EQs on both cores): the guard's
    ceiling drops BP's render on step frames, 451 of 531 T1 notes in 83 s, longest run 2 frames, no note lost (the base
    raises the start again a frame later). A drop was stock's silent source on the track: the DSP freed the voice, a
    16-sample hole. Now the DSP plays the voice on through up to two such frames on its last words; BP's own releases send
    OT_EV_FREE and free at once. Bench (host_check OT303_BASE=1, lite/host_probe_lite.cpp OT_DROPS / OT_DROPMAX /
    OT_DROPNOTE / OT_FREE): bit-exact against the model in every mode; the largest jump around a dropped frame against
    the undropped output: median x1.00, 95th percentile x1.01 (holes: x6.6 / x13, up to 0.535 of full scale). Costs: DSP
    +1.5 cycles a sample (281.3 -> 282.8 saw; re-measure the 408 price on the unit), 911 -> 952 words. A machine change
    the base never tells BP about rings BP's voice up to two frames over the new machine's first ones (bench: B takes
    the voice at 15266, was 15264). Card forms: they never drop BP's render (no per-track guard), so nothing to carry.
    Open: the ColdFire voice state still skips a dropped frame (eases, accent envelope a frame behind: -46 dB), as before.
55. **Modwerk form: the voice through the base's skipped DSP frames** (2026-12-31, the author's go; base form only:
    base_engine.py sg_rep / sg_nrep / TRF bit 5 / NSER, record.c rec_events, record.h OT_EV_NREP). The unit (twin-3299h +
    USB Audio, MAIN recorded, T1 alone): every click left was a base late-entry wait, a DSP frame skipped. Stock tracks
    play on; BP's DSP saw its old record again and went silent for 1-2 frames, and a note whose record fell in the skipped
    frame never started (step 1's accent, twice in 75 s). The full-scale junk burst on MAIN at each wait is the base's
    (its 2026-12-03 record; on T8's stem, not BP's). Now an old record on the voice's own track holds the voice (HOLD,
    two frames with the stock records'), a note's record is sent again in the two frames after it with its number, and
    the DSP starts a repeat only when a record was missed (its number jumped) and the note's number is not the last one
    started: a frame late, not lost. A live release repeats the same way. Bench: normal play bit-identical to 2001afc
    (OT_NOSTALE, both payloads); OT_SKIPS=300 OT_SKIPNOTE=1: 89 skips held, 21 of 21 skipped notes started a frame late,
    no step larger than the clean run's (worst x1.01) but the late notes' onsets (x2.0); holes would give x6.6 median.
    ColdFire lockstep 300k x2 (two seeds): identical but the repeats; the event work out of line (cold): quiet frames
    -6 code lines, accent tails -7, note frames +5 (+34 instructions). DSP +0.6 cycles a sample, 1004 words (952).
    **Card forms (rule 53):** check whether KYOTI / octabam ever skip a DSP frame (octabam's FRAME GUARD holds the
    late frame); if they do, the same hold and note repeat carry over.
56. **Modwerk form: the settling frame** (2027-01-01, WIP in bp-mc, base form only: record.c OT_STEADY). The unit
    (twin-3299q, sections timed, the owner's project: two BPs, T1 five steps with a slide, a tie, one step locking
    PTCH / ENV / ACC): 69 % of BP frames untouched were "worked" (no note, not steady) at 8.5 % of a frame against the
    steady frame's 4.3 %: the tapers and parameters 2.7 %, the ease 0.5 %, the sweep 1.8 %. After every accented note the
    accent envelope decays ~1.4 s and the capacitor drains seconds more, so a loop with an accent never reaches the
    steady frame. Now a frame with the same inputs and the words settled skips the tapers, the parameters, the ease and
    the level's path, and runs the sweep alone (kin_ok 2: quiet with an accent charge). ColdFire (out/cfprof/diff,
    settle_prof.py, five steps, an accent a loop): a settling frame 1,143 -> 946 instructions, 112 -> 92 code lines;
    ot_record 3,686 -> 3,830 bytes (an empty asm keeps jump threading from duplicating the sweep: +816 without it).
    Proof: steady_check.sh, the whole renderer 20,000 frames, the card forms' .text unchanged. Tried and not taken: an
    unsigned m32 (inline 790 instructions but 124 lines; one copy 906 / 101). MKI twin-3299v (2027-01-01): T5 render
    6.19 -> 5.53 % untouched, T1 unchanged (its cost was the slide step: backlog 58), the frame interrupt 82.5 -> 81.4 %,
    waits as before; by ear the same (owner).
57. **Where BP's frame goes on the unit** (2027-01-01, twins 3299p / 3299q, unit-0101/RESULTS.md in modwerk-bp-test):
    - the lease: Begin + End 4-5 % of a frame per BP per frame (T1 5.3, T5 4.1 with #3312's trust): the base's;
    - a moving CUT (LFO or press-sweep) puts T1's render at ~15 % (7.9 untouched): the cont memo, cont_cut's 21
      __muldi3 (989 of a knob frame's 2,926 instructions). Tried 2027-01-01: its products through m32 when the operands
      fit 32 bits: 3,216 instructions, 303 code lines (269 before), cont_cut 1,698 -> 2,906 bytes; __muldi3 is ~47 a
      call and the operand checks cost more. Every word cont_cut makes follows CUT, so nothing is reused while it moves.
      No cheap bit-exact gain known for a moving CUT; parked (an ENV-only move: backlog 58, not small after all). The
      clicks (waits = clicks 1:1, twin-3299w): ~1-1.5 a minute untouched, 13 in 2 min with one BP press-swept hard (both
      at once cannot be swept by hand); square at rest costs nothing on the ColdFire. A wait follows a long frame (guard
      max ~120-125 %), likely a note frame (each BP's render peaks 35-40 %); NEXT: find which frames run long, then cut
      the peak (notes; notes during a sweep), not the mean;
    - every frame pays ~3.4 % in sections that do little (entry, cursor + knobs, events, glides, words): cold code and
      data, not instructions;
    - one BP against two: T1's slot the same (14 %), the frame interrupt 82.5 -> 70.2 %: no cache fight between them.
    - T1 had an LFO on CUT in every two-BP session before 2027-01-01 (the owner found it): those CPU and drop numbers
      are the LFO case.
59. **Modwerk form: interrupt-time stack margin (URGENT, before more savings)** (2027-01-01 night, RESULTS.md in
    modwerk-bp-test/unit-0101). The profiling twins (3299w: the timed lease adapter; 3299x: + the frame log) crashed
    twice with USB Audio 3c3c996d, ~35 s into a USB take: the stock UI tick task (stack 0x460d51d4+0x800, TCB
    0x460d59d4) resumed at a bad PC (records 2 and 3: PC 0x40056f10 mid-instruction, then PC 0). Untimed 3299t (old
    runtime) and 3299y (new runtime 66ab2087) + USB Audio: 90 s clean each, 0 waits. Guess, not proven: the frame
    interrupt runs on the interrupted task's stack, and BP's deepest path is ~650-700 bytes (GCC -fstack-usage, base
    form: ot_render_full 160, ot_record 260, lite_pitch_memo 44, pitch_words 72, exp2q 72, + __muldi3 and returns) on top
    of the lease, the base and stock; the profiling's few tens of bytes tipped it, so the production margin may be tens
    of bytes. NEXT: measure it (a twin that paints the task stacks and reports each one's deepest use with BP + USB
    Audio playing, the note + knob path forced); map which task's stack sits above 0x460d59d4 (0x460d5de4?); if thin,
    cut BP's depth (ot_record's 260-byte frame, the pitch path's chain) and tell Jannik (base / USB Audio margin).
    Also: untimed twins had 0 waits in 90 s where timed ones had ~3/min: the profiling tips borderline frames.
    Every form (GCC call graph, deepest path from ot_render_full, __muldi3 24 assumed): card lite (KYOTI / standalone)
    644 B, octabam MC client 644, heavy 612, Modwerk base form 668; the stock task stacks (create 0x400005fc):
    0x800 for the UI tick task (0x460d51d4), 0x4005593c (0x460d4780, p4) and 0x4001ee30 (0x460bc42c, p5); 0x1000 for
    0x40005540; 0x2000-0x4000 for the rest (timestretch 0x4610555c). Modwerk adds the lease (32 B struct + Begin/End),
    the guard and its hooks: the least margin. Measure every form: Modwerk twins by USB mem reads of each stack's
    untouched (zero) bottom after play (if the stacks start zeroed); KYOTI / octabam need a diagnostic build that
    reports the same marks (card or screen).
    DONE offline 2027-01-01 night: (1) the ENV-only memo had made the base form 40 B deeper (628 -> 668: cont_cut_m
    inlined into ot_params_cont_memo); its two halves are now out of line and called one after the other (cut_half,
    cont_cut_m): 612. (2) ot_record's note words (struct ot_note) and control words (cw[14]) are static in the base form
    (never nested: the frame interrupt only): ot_record 260 -> 164 B, the deepest path 516 B (-152 B, -23 %; now via
    the pitch path). Cost: +8 code lines and +8 instructions a still frame, +8 lines / +22 instructions a note's frame
    (writing the 14 words one by one instead cost 29 lines: not taken). Bit-exact: steady_check.sh 50M x 8 IDENTICAL,
    the whole renderer 20,000 frames, settle_prof; the card forms' objects byte-identical (5 flag sets); runtime
    48,676 -> 48,464 B. tools/ot303/stack_probe.py (ot_emu, the standalone card form, 16,000 frames): BP adds 148-160 B at
    the deepest points reached, >= 1,252 B free on every 2 KB stack (UI tick 796 of 2,048). Unit check prepared:
    modwerk-bp-test RUNBOOK "the stack margin" (twins 3299y / 3299z, prof-lease/stack-read.py).
60. **The clicks: T5's note frame, its words worked out ahead** (2027-01-01 night, a plan; after 59's unit check). The
    twin-3299x frame log: every wait but one was T5's BP note (24.5 % of a frame, starting ~81 % in) on the one frame a
    pattern pass where stock alone is ~97 %, ending at 120-124 % (a wait from ~122 %). ot_emu (the trace's frame stamps,
    verify_ot303's scene): ot_note queues each note 440 frames (a step) before its trig, the frame after the previous
    trig. A note's frame on the ColdFire (fnprof_note.py): 1,479 instructions / 238 code lines with its pitch and note
    words memoized, 2,209 / 252 with a new pitch: ~730 instructions (~2-4 % of a frame on the unit) could move to the
    queue frame. Plan (base form, bit-exact by construction): at ot_note, the step's predicted knobs (its PTCH / ACC
    locks or the Part's, the taper as record.c) fill a SECOND memo slot (pitch words, inc, note words); at the trig the
    memo lookups try both slots; a wrong prediction (an LFO on PTCH, a transpose, a live note) only misses. Needs: a
    check that drives the step handler (steady_check drives ot_record only), stack cost 0 on the trig path (the slot is
    in the voice), the unit's frame log to confirm. Not the code lines: a note's frame still touches ~240 lines.
58. **Modwerk form: the ENV-only memo** (2027-01-01, WIP in bp-mc, base form only: params.c cont_cut_m). A slide trig
    makes the OS glide the step's locks across the step, so T1's ENV lock moved every frame for one step in five (v-idle:
    ~19 % of T1's frames at ~19-23 % of a frame, as under a CUT sweep). ENV moves only cont_cut's cutoff base and env
    amount; the ring law, the gains and the level follow CUT, RES and VOL, kept in the memo (k_cut) while those hold.
    ColdFire (slide_prof.py): an ENV-moving frame 2,310 -> 1,296 instructions, a full slide step 2,324 -> 1,310 and
    289 -> 230 code lines; a moving CUT +13. The base form leaves out cont_cut / ot_params_cont(_q8) (host tools and card
    forms only): params 12,754 -> 12,326 bytes, the runtime 48,752 -> 48,676. steady_check.c hashes the memo to its note
    words (the cache after them is derived). Proof: steady_check.sh 50M x 8 IDENTICAL, the whole renderer 20,000 frames,
    the card forms' objects byte-identical in 5 flag sets. MKI twin-3299w: T1 render 7.91 -> 6.18 % untouched (-22 %),
    15.82 -> 12.46 % press-swept; the frame interrupt 81.4 -> 80.9 / 86.7 -> 85.3 %.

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

29. **Optional, UX only: BP's list could count a waiting CLYPS load** (V1.9BC). Not a bug: two BLKPYRAMD on a core
    never stick, because BP's net (bp_uitail) repairs a landed clash itself (CLYPS port NOTES 2026-12-04, "waiting
    loads asked again"). CLYPS adds cl_mcwait in V1.9BC so such a load is refused with the toast instead of the net
    quietly reverting a track (WIP, BC_WAIT1). A list that refuses the pick itself would be tidier; low priority.
40. **BP beside OCTA303 and WAVE CF: octabam PR sambanks/octabam#1638 OPEN** (2026-12-29, ready, CI pending): BP last on
    HOOKS' flex_render, machine_ui draws its 3 and asks ot_row_type, OCTA303 / WAVE CF conflicts dropped (SAWWW's kept:
    the DSP seam), test remix bp-machines; pin 24f31c1. Test image OCTABAM89 (bp-machines) built, not flashed. Left:
    OCTABAM89 passed its checks on the unit (two of each machine: too heavy -> octabam#1641); refusal now MACHINE
    LIMIT (beb3eaa). Left: Sam's merge.
49. **octabam#1641**: Sam said yes to both (2026-12-31), separate PRs. **Part 1 = sambanks/octabam#1652** (one Part limit,
    PART_LIMIT 2 over every client with a limit; BP counts, one per core on top; DRUMMER / ANALOG BD not counted; CI green).
    **Part 2 = sambanks/octabam#1653**, stacked on it (MACHINES stashes FLEX's values and parks the client's knobs in
    NEIGHBOR's bytes; BP keeps its own change hook, unchanged). Both MERGED 2027-01-01 (039a1dda, a41efbc9). OCTABAM90
    on the MKI (2027-01-01): the Part limit from the list, SRC SETUP and TRACK PASTE passes; an SRC **page** paste did
    not (a WAVE page gave a FLEX track WAVE's numbers, no toast: a FLEX page carried no machine). Fixed 2027-01-01:
    the page carries its machine (stock rule, no AMP / LFO init), a refused page undo ends the key, BP's client form drops
    its own page hooks (dfb9dda, pin ad86933); OCTABAM92 on the MKI: all page-paste checks + knob round trips + save /
    reload pass. octabam commit 538a955e (branch machines-page-paste) NOT pushed; PR waits on the author's OK.
41. **BP's DSP source seam chained** (larger; after 40). BP's DspHook (A P:$39C / B P:$1A2) returns a non-BP record
    to stock; SAWWW (DspOverride into OCTA303 SEAM), OCTA303 SEAM and ANALOG BD hook the same seam. BP's section would
    hand a non-BP record on to the next seam owner. Then BP beside SAWWW, ANALOG BD and OCTA303 SEAM, DSP time per
    core permitting (two voices on one core).
42. **Other sites BP shares in octabam** (registry, main a3265d17), each blocking one pairing: CHORDS FACTORY and
    LOCKS 0x40044006 (BP's ot_led_hook: SLOTS / SLICES LEDs); CX OSC and SYNTH MACHINE the MIDI note-on 0x4000e746;
    NEIGHBOR LINK 0x40005030 (live request); MACHINE ARP 0x4004fc84; SCALE QUANTIZER HOOKS' chromatic sites
    (declared conflict). A HOOKS bridge or a moved site would fix each. Pricing: BP keeps `pressure_blocker`
    (octabam's pressure render does not run a hook-only voice).
## Modwerk port

23. **Modwerk base part = repeat98/modwerk#3299** (draft, 2026-12-30, into base/octatrack-next): feature 16 (first to land
    keeps it vs Master Thru #3191), LISTED_LATER, recipes recaptured. Asked Jannik there: the CPU (~105 % on the medium
    pattern with one BP: waiver, or more savings?), Output Matrix's Y $c00-$cc0 inside BP's Y block on core 0, the
    4x-era price file. Left: this exact base on the MKI, CI, his answers, then the module PR on main.
25. **MKI session still owed**: Jannik's NONE-everywhere T5 stall test, soak (needs mido + python-rtmidi),
    listening, power cycle, modules:compat to post on BP's own PR; the re-imported twin (twin-ri) measured on T1.
    (device:price done 2026-12-28 for the narrow-B lease PR, repeat98/modwerk#3275.)

## At risk of loss (not on GitHub)

- **Modwerk BP port**: the fork has blackpyramids-port-0811 (6a6f53cf3) and blackpyramids-lite; still local only:
  ~/Documents/modwerk/.claude/worktrees/bp-next (base fixes 836603e85, port e82ba5779 + cea9b6ba9) and branches
  blackpyramids-port / blackpyramids-usb / blackpyramids.
- **Branch bp-spring** (3 commits, 2026-10-26: a Part saved with SPRING REV opens the NONE page in octabam). Probably
  obsolete since Sam settled #934 (2026-10-31): keep or drop.
- **Tie-carry design sketch + emulator matrix**: only in gitignored
  ~/Documents/octatrack-kyoti-fw-release-1119/out/bpsilent/ties/ (copy out before that worktree goes).
- Already lost: the OCTA303 comparison tooling and its 140C_OA303 build (findings survive in memory only).
