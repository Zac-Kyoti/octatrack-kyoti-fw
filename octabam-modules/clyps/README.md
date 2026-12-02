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
- **Refuses** RELOAD_FROM_PROJECT (CLYPS reloads from the card itself), Tim's DIRECT JUMP (a second
  DIRECT JUMP), BLACKPYRAMIDS_303 and FREE LOOP (a shared UI-task site each).
- Beside MORPH, the `[TRACK]`-held layer's YES / NO records are CLYPS' through HOOKS' `track_key` bridge.
