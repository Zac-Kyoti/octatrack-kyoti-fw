# VARISPEED backlog

This is the single list of parked ideas, known issues and follow-ups for VARISPEED and VARISPEED_EMUS, started 2026-12-19.
When you park something, add it here as a short item that says where the detail lives. When you close or abandon an item,
delete it; NOTES.md keeps the history. Nothing here is scheduled until the author says so.

A change to the shared source (`octabam-modules/varispeed-emus/varispeed_emus.s`) means rebuilding:
- `tools/build_varispeed.py`;
- `tools/build_varispeed_emus.py`;
- `tools/build_kyoti.py` in all three forms: V1.9, `--clyps` and `--bc`;
- the octabam module's references (`octabam-modules/varispeed/manifest.py`).

Every promoted image then needs the author's promotion and a flash check on the MKI.

## The faster frame check after a Part apply (Sam's PR #9, merged 2026-12-19, 57689d0)

After any Part apply, VARISPEED forgets what it knew about every track. On the next frame, each STATIC/FLEX track then runs
the full slow check (`rp_swap`), whether or not it is on VARI. Stock applies the Part at transport START and at every
pattern switch, so this lands on frames that are already busy with trigs. PR #9 adds `vf_adopt`, a short check in front of
the slow one, behind the switch `VEM_OCTABAM_POLL`. Only octabam's wrapper turns that switch on.

Measured per track with Unicorn instruction counts (tools/varispeed_poll_fuzz.py):
- **First frame after a Part apply:** 519-555 instructions before, 220-270 after, plain tracks included. With 8 tracks the frame
  drops from about 4.4k to about 1.9k instructions, roughly 10 % of a stock frame.
- **A VARI track on an ordinary frame:** about 140 before, about 120 after.

1. **Bring it to the standalone VARISPEED and KYOTI.** Make it the only code path: drop the octabam-named switch and keep a
   single poll. KYOTI has no FRAME GUARD, so the START and pattern-switch spike is unguarded there.
   - **Cost:** about 316 B more. KYOTI's proven ROM cave has only 24-32 B free in V1.9 / V1.9C / V1.9BC, and frame-path code
     has to stay in that cave (build_kyoti.py), so something else must move out first. The standalone has about 1.2 KB free.
   - **Then:** re-promote VARISPEED and the three KYOTI images, and flash-check them.
   - **When:** do it together with the next real VARISPEED change, not on its own (item 4 is one candidate).
2. **VARISPEED_EMUS form.**
   - **Why it is unsafe as written:** in the EMUS build, `rp_migrate` also moves the page-2 TSNS parks, and `vf_adopt`
     doesn't check them. These are `OLD_PK2_ST` (page 2 byte 5) and `OLD_PK2_FL` (byte 3).
   - **What it needs:** checks for those two bytes in both copies (the working DB and the SRAM copy). It also needs the
     equivalence test run on an EMUS unit, extended to vary those bytes.
3. **Small follow-ups from the PR #9 review** (posted on the PR):
   - **Assembler guard:** refuse `VEM_OCTABAM_POLL` together with `VEM_EMUS=1` (an `.error`) until item 2 is done.
   - **Stale README:** `octabam-modules/varispeed/README.md` still describes the two-line wrapper (line 24). Lines 31-32
     still say the standalone build refuses when the octabam form's bytes differ. That form now differs on purpose; the
     builder compares it with a direct link made with the same switches.
   - **MKI check:** octabam v0.7.1 ships this form, but the hardware comparison ran on an MKII. Build an octabam test
     remix with VARISPEED and run it on the MKI.

## Older items

4. **Remove `rp_migrate`'s BlackPyramids repair** (agreed with the author 2026-12-02).
   - **The problem it repairs:** the first KYOTI V1.8BC FINAL (live 2026-11-19 to 2026-11-20) could write VARISPEED's
     parked PTCH over BlackPyramids' mark byte (0x50) on a track that had left BLKPYRAMD and was then set to STATIC on VARI.
     The repair puts the mark back when such a project loads.
   - **Why remove it:** the repair code is still in the shared source, so V1.9 / V1.9C / V1.9BC and the standalone all
     carry it. It only matters for projects saved during those two days.
   - **What to remove:** the `tst.l %d2 / bne 9f ... moveq #0x50` branch in `rp_migrate`. Without it, an affected track's
     parked BP knobs come back as defaults.
   - **What to keep:** the general old-park migration (the `1:` path). Older VARISPEED builds and octabam's older pins
     still write the NEIGHBOR park.
   - **Test:** re-run tools/varispeed_quan_entry_test.py. Its `bc_mark` case should then expect the byte unchanged.
5. **ColdFire trims in the frame path** (audit 2026-11-04, re-checked 2026-12-07, worktree cf-hotpath).
   - **Where:** `vem_frame`'s common path costs about 36 instructions per voice, mostly the AUTO→`voice_set` check.
     VARISPEED adds about 234 instructions to a stock frame's p99.
   - **How to prove a trim:** a lockstep state diff, not audio.
   - **When:** with the next real VARISPEED change.
