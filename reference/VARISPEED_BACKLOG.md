# VARISPEED backlog

This is the single list of parked ideas, known issues and follow-ups for VARISPEED and VARISPEED_EMUS, started 2026-12-19.
When you park something, add it here as a short item that says where the detail lives. When you close or abandon an item,
delete it; NOTES.md keeps the history. Nothing here is scheduled until the author says so.

A change to the shared source (`octabam-modules/varispeed-emus/varispeed_emus.s`) means rebuilding:
- `tools/build_varispeed.py`;
- `tools/build_varispeed_emus.py`;
- `tools/build_kyoti.py` in all three forms: V1.9, `--clyps` and `--bc`;
- the octabam module's references (`octabam-modules/varispeed/manifest.py`, `octabam-modules/varispeed-emus/manifest.py`).

Every promoted image then needs the author's promotion and a flash check on the MKI.

## Open follow-ups of the 2026-12-27/28 round (PROMOTED FINAL 2026-12-28)

The round (the faster frame check in every form with its EMUS checks, octabam #1509 merged with its commit kept
(851082a), the dropped V1.8BC repair, the per-voice trims, `ui_switch` in KYOTI's DRAM payload) passed on the MKI as
`BC_VARI1` (= the V1.9BC main OS) and is FINAL. NOTES.md "2026-12-27 (vari-next)" and "2026-12-28" have the details.

1. **octabam re-pin.** octabam pins the sambanks fork at 851082a. A pin PR to our commit (ask the author before
   posting). Its `modules/varispeed` README and manifest text still name `VEM_OCTABAM_POLL`, which is gone.
2. **ui_switch in DRAM: tell the SIDECHAIN session.** `build_sidechain_compressor.py` gained a `ui_switch_dram`
   placement key (unused standalone; its image is unchanged), and `kyoti_status.gate()` now hands off to
   feature_image only when the builder is the script being run.

## Parked: new settings wait for the track's next trig (cross-feature; the author 2026-12-28)

Seen on the MKI in BC_VARI1: an SRC page paste or UNDO that brings another sample changes the sounding (old) sample's
settings at once (a VARI / PTCH swap included), and the new sample only plays from the next trig, so you hear the new
settings on the old sample. Stock behaviour, not VARISPEED's: the slot is read at a trig, every other value goes to the
DSP each frame. A stock pattern change to another Part does the same: the engine applies the Part on the landing frame
and a track without a trig there rings on under the new Part's settings (NOTES, DIRECT JUMP "Item 3", 2026-11).

DIRECT JUMP, RELOAD and CLYPS (FULL loads) already hold a track's new sound until its first trig that plays; VARISPEED
keeps a held VARI note's speed through a Part switch; BLACKPYRAMIDS_303 carries its voice to the first trig. The cases
still stock:
- **a normal pattern change to another Part** (DIRECT JUMP off). It changes stock timing for everyone, so an option
  (a PERSONALIZE row?) rather than a default. The deferral machinery exists in DIRECT JUMP / CLYPS.
- **SRC page paste and UNDO.** These are edits made while listening (stock: like knob turns). Middle way: defer only a
  paste / undo that changes the sample slot, so the settings arrive with the new sample. The paste wrapper is
  VARISPEED's `vh_srcpaste` (varispeed_emus.s); stock has its own path when VARISPEED is not built in.

Open for the author: option or default; paste always or only on a slot change; which images (KYOTI only, or the
standalones and octabam too).
