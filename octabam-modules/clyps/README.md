# CLYPS (octabam form)

The octabam module of [CLYPS](../../README.md#clyps), the clip launcher and reload suite: the same source
(`tools/clyps/patch_clyps.s`), assembled with `CL_OCTABAM` as one DRAM unit of octabam's platform runtime.
What it does for the player is in the [Clyps user manual](../../docs/clyps/MANUAL.md).

## Contents

- `manifest.py` — the module: the unit, its sites (read from `tools/build_clyps.py`), the buffers as the
  DramRegion `cl_bss`, and what it needs beside it.
- `reference.py` — links the unit as octabam's oracle does and checks `REFERENCE` and `BSS_SIZE`.

## Beside other modules

- **Requires** STORE (it is STORE's client at Part save, the masked bank load and the power-on bank
  restore) and DIRECT_JUMP_KYOTI (CLYPS calls its landing from phase D; an Override of DIRECT JUMP's
  detour there).
- **Beside BLACKPYRAMIDS_303** it works as in KYOTI V1.8BC: one BLKPYRAMD per DSP core on CLYPS' loads too,
  and CLYPS takes the UI loop's tail, calling BLACKPYRAMIDS_303's net first (`CL_BP`, the manifest's `select`).
- **Refuses** RELOAD_FROM_PROJECT (CLYPS reloads from the card itself), Tim's DIRECT JUMP (a second
  DIRECT JUMP) and FREE LOOP (the UI task's tick).
- Beside MORPH, the `[TRACK]`-held layer's YES / NO records are CLYPS' through HOOKS' `track_key` bridge.
