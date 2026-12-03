# MUTE_MODES

Choose what muting an audio track does, in **PERSONALIZE → MUTE MODE**:

| mode | what a muted (or soloed-out) track does |
|---|---|
| **OT** | stock: an instant cut after the FX |
| **OTFX** | the dry sound cuts, the track's delay/reverb tails ring out, and the sequencer keeps running underneath, so unmuting picks up where the pattern would have been |
| **OTFX-T** | as OTFX, and new trigs are suppressed |
| **DT-T** | a Digitakt-style mute: the sounding note plays out on its own amp envelope, only new trigs are suppressed |

In OTFX-T and DT-T a muted track's trigs are ignored completely: they neither play nor change
the sound that is still ringing (no pitch or other parameter lock reaches it). A THRU or PICKUP
track, which never stops by itself, gets OTFX's cut in OTFX-T and DT-T too: the dry sound drops, its
effects ring out, and unmuting brings it straight back. A NEIGHBOR chain mutes as on stock:
mute it from its last track (the whole chain follows the MUTE MODE), and muting an earlier track
of the chain does nothing. With SIDECHAIN_COMPRESSOR, a chain with a KEY track anywhere in it
mutes as in OT (an instant cut on its last track), so the compressor keeps its key.

Default **OT**, so a freshly flashed unit behaves as stock. The setting survives
power-off; an OS upgrade resets it with the rest of PERSONALIZE.

## Contents

| file | what it is |
|---|---|
| `manifest.py` | the octabam module declaration — two linked units, seven `jmp` detours, three grown tables, four pokes |
| `patch_softmute.s` | the mute behaviour (unit `mm_softmute`) |
| `patch_mutemode.s` | the PERSONALIZE row: label, getter, setter (unit `mm_menu`) |

Standalone image: `tools/build_mute_modes.py`. Both sources assemble to that image's bytes
with no symbols defined (`DT_MODE`, the four-mode build, is the source default).

## How it works

| site | displaces | symbol |
|---|---|---|
| `0x40004dc6` | `move.l (0x80000008).l,%d5` — the frame builder's mute word | `pre` |
| `0x40006844` | `move.w %sr,%d2; move.w #0x2700,%sr` | `mt_trig` |
| `0x4000f4dc` | two `move.l` into the voice record (8 B) | `mt_rebind` |
| `0x4000d498` | `move.l %d0,-(%sp); move.l %d3,-(%sp); jsr (%a0)` — trig dispatch | `dt_trig` |
| `0x40006820` | the fresh-voice bind's prologue (8 B) | `fresh_bind` |
| `0x40004c72` | `moveq #3,%d0; and.l %d1,%d0; beq` — per-trig flag bits | `trigflag` |
| `0x400a2d7c` | `move.l %d5,-(%sp); jsr 0x4009d1e8` — the sequencer's per-step lock apply | `lockgate` |

`pre` works out, once a frame, which tracks are silenced for the trig hooks (`VSIL`: mute and
solo, NEIGHBOR chains, less SIDE-CHAIN key tracks) and which are THRU or PICKUP (`CMASK`, from
the current Part's machine types); every hook tests `VSIL`.

**State:** `0x800000dc` (0 = OT), a free PERSONALIZE word. To survive power-off, the boot
`ANDY` battery restore is widened from `pea 0x64` to `pea 0x70` at `0x4001f322`,
`0x4001f3be` and `0x4001fb24`, and the setter writes the shadow at `0x100fff6c`.

**The menu row.** The three stock PERSONALIZE pointer arrays (`0x400b2a34` labels,
`0x400b2a74` getters, `0x400b2ac0` setters) are relocated with MUTE MODE inserted at row 2,
after PREVIEW WITHOUT FX (`TableGrow(count=16, insert_at=2)`), and the row count at
`0x40068fb2` goes from 15 to 16. LED BRIGHTNESS stays the last row, which the stock count
shows on an MKII only. Nothing in the firmware keys off a PERSONALIZE row's position.

**With SIDECHAIN_COMPRESSOR:** a muted track that a COMPRESSOR uses as its KEY keeps
feeding it, as on stock. `patch_softmute.s` includes `remix.inc`, which carries
`.set SC_KEY,1` only when SIDECHAIN_COMPRESSOR is in the remix (the source tests it with
`.ifdef`). That variant is byte-identical to the KYOTI V1.0 combined image's, and ran on the
author's MKI in an octabam-built image with SIDECHAIN_COMPRESSOR (2026-10-04): a muted KEY
keeps ducking in every MUTE MODE.

## Placement in octabam (PLACE)

A build setting, store `kyoti.mute-modes`, picks where octabam links the two units:

| PLACE | units |
|---|---|
| `CAVE` (default) | the ColdFire free region, as before; the image is bit-identical to the build without the setting (`test/mute-modes`) |
| `DRAM` | octabam's platform runtime, as `rl3` and `dj7`; each unit is still re-linked at `0x400d7400` / `0x400d7880` and compared with the author's bytes |

A remix pins it: `settings={("kyoti.mute-modes", "PLACE"): Pin("DRAM")}`. The three
PERSONALIZE tables are placed by the build either way. `tools/build_mute_modes.py`
does not read the manifest, so the standalone image is unchanged. `DRAM` has not
run on a unit.

## Measured vs inferred

**Hardware-confirmed** (the author's Octatrack MKI): all four modes, from the standalone
image and the KYOTI V1.0 combined image.

**This module** has been built by octabam (`make bus`, upstream `363861e3`, alone and with
DIRECT_JUMP_KYOTI): both units re-linked at their octabam addresses match the author's
build at `0x400d7400` / `0x400d7800`, and the image changes the same stock sites as the
standalone build. It has not been flashed in an octabam image.

**0.2.5 (NEIGHBOR chains, THRU / PICKUP, muted trigs' locks, keyed chains):** confirmed on the author's
MKI in the KYOTI V1.8BC image; this octabam form has not been flashed. Route A
(`tools/emu_mm_chains.py`): the chain, solo and THRU cases per mode. The DSP port
(`tools/emu_mm_dtt_renders.py`, the factory OT DEMO): a DT-T tail keeps the pitch of the step it
played, where the previous version followed every later step's PTCH lock.
