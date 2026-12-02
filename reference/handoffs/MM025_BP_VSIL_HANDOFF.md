# Handoff to the BlackPyramids session: read MUTE_MODES 0.2.5's VSIL (KYOTI V1.8BC)

From the Mute Modes 0.2.5 work (worktree `mm-025`, 2026-12-02). BP files are yours; nothing here was edited.

## Why

`tools/ot303/cf/control.c` (`KYOTI_MM_GATE`, `mm_drops`) re-derives MUTE_MODES' "silenced" rule from GATE,
MUTE_STATE and KEYMASK. MUTE_MODES 0.2.5 changes that rule (Modwerk #2002):

- a track that feeds a NEIGHBOR is never silenced by its own mute (stock: muting it does nothing);
- a muted chain end (the last track of a NEIGHBOR chain) silences the chain's SOURCE track.

So a BLKPYRAMD track that is the source of a NEIGHBOR chain would disagree with MUTE_MODES: muting the
NEIGHBOR keeps BP's notes playing while MUTE_MODES drops the track's trigs, and muting the BP track itself
drops BP's notes while MUTE_MODES leaves it alone.

## What 0.2.5 gives you

`pre` publishes the rule as one byte, **`VSIL`**, in `mm_softmute`'s unit (beside `UNHELD`, `SHADOW`,
`KEYMASK`, `CMASK`). Bit t = track t+1's new trigs are dropped. It already:

- folds in solo the way `pre` does (SOLO_FLAG path included);
- applies the NEIGHBOR remap above;
- excludes SIDE-CHAIN key tracks (so `& ~KEYMASK` is no longer needed).

It is only meaningful in OTFX-T (GATE 1) and DT-T (GATE 2); `pre` clears it in OT. It lags MUTE_STATE by
at most one frame, as every MUTE_MODES hook now does.

## Suggested change

In `tools/build_kyoti.py`, next to `bp_mm_keymask`, pass `syms["patch_softmute_dt"]["VSIL"]` (say
`bp_mm_vsil`), and in `control.c`:

```c
static unsigned mm_drops(unsigned t) {
    uint32_t g = U32(0x800000dcu);
    if (g != 1u && g != 2u) return 0;
    return U8(KYOTI_MM_VSIL) >> t & 1u;
}
```

Same answer as today for every track that is not in a NEIGHBOR chain; the chain cases then match
MUTE_MODES. The Modwerk form's `mm_trig_muted` (FM Synth, #777) now returns the same byte.

## Status

0.2.5 is WIP, not promoted. Do this after 0.2.5 lands on `main` (the symbol does not exist before).
