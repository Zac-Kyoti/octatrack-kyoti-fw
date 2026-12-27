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

## In progress: the 2026-12-27 round (WIP, built, not flashed, not promoted)

Every item of the 2026-12-19 list is built: the faster frame check in every form, its EMUS checks, the dropped V1.8BC
repair and the per-voice trims. Octabam's own follow-up (#1509, the light Part apply forgets only on a bank / Part change)
is merged with its commit kept (851082a). NOTES.md "2026-12-27 (vari-next)" has the details and the checks. What is left:

1. **Flash on the MKI.** The new KYOTI V1.9 (or V1.9BC) and the standalone VARISPEED. Check that VARI plays across pattern
   loops and Part changes, that QUAN and the SIDECHAIN KEY switch draw and turn (`ui_switch` now runs from DRAM), and that a
   project with VARI tracks loads and plays.
2. **Promote** on the author's word: VARISPEED, VARISPEED_EMUS, KYOTI V1.9 / V1.9C / V1.9BC (and copy the finals into the
   main checkout).
3. **octabam re-pin.** octabam pins the sambanks fork at 851082a. After the promotion, a pin PR to our commit. Its
   `modules/varispeed` README and manifest text still name `VEM_OCTABAM_POLL`, which is gone.
4. **ui_switch in DRAM: tell the SIDECHAIN session.** `build_sidechain_compressor.py` gained a `ui_switch_dram` placement
   key (unused standalone; its image is unchanged).

## Known test failures (the FINAL images fail them the same way)

5. **Test tooling, not firmware:**
   - `tools/varispeed_test.py` exits after its static check's `import build_sidechain_compressor` (the feature-image hand-off):
     run it with `KYOTI_UNIT=1`.
   - The `widget` cases of varispeed_test.py and varispeed_emus_test.py read zeros from the knob stub.
   - `ref_fx_alone` needs `--build-variants lowbudget` first.
   - quan_entry `final_off` enters VARI at QUAN 3/2, not 1/1: a project saved off VARI by the FINAL keeps the remembered
     QUAN. Decide whether the test or the rule is out of date.
