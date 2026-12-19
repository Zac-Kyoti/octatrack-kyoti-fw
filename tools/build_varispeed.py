#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
Build VARISPEED on TOP OF STOCK 1.40C.

VARISPEED is VARI with QUAN and nothing emulated (spec §7): STATIC / FLEX TSTR gets a fifth
position, VARI; a VARI track plays dry at (project BPM x p) / (sample BPM x q), p/q the QUAN
ratio on the PTCH knob, exact in integers, an octave fold above 2x, RATE still applying; a
sample or project tempo outside 30..300 BPM plays as TSTR OFF. The audio editor's ATTR
TIMESTRETCH gains VARI. PTCH <-> QUAN swap with per-machine parks, the paste / clear / undo
and RELOAD PART holds, rp_sync. A VARI track's increment is VARISPEED_EMUS's on EMUS = OT,
bit for bit. No EMUS (TSNS stays TSNS), no engine tag or latch, no mask on stock tracks'
increments, no load guard, and no DSP change: SPRING REVERB stays, both FX choosers stock.
Spec: reference/handoffs/VARISPEED_SPEC.md §7; this build: VARISPEED_IMPL.md §14.

  ColdFire: octabam-modules/varispeed-emus/varispeed_emus.s -- the VARISPEED_EMUS source,
            assembled with VEM_EMUS = 0 (one source, so a fix lands in both); one unit at
            the classic cave's proven start (0x400d6500), the shared sites, pokes and splice
            of tools/varispeed_buildlib.py (17 detours, 10 descriptor pokes).
  DSP:      none. The builder refuses to write any byte that is not the unit's, a detour's
            or a poke's, so the DSP payloads and the FX choosers are stock by construction.

    out/mainos_varispeed.bin                   patched MAIN OS
    out/OCTATRACK_OS1.40C_VARISPEED.syx        MIDI DIN
    out/OCTATRACK_VARISPEED.bin                CF card
    out/elek_varispeed.bin                     the EFT container (make_bin's input)
    out/varispeed_syms.json                    unit symbols, hooks, pokes (the tests read it)

The octabam module (octabam-modules/varispeed/) assembles the same source through a
wrapper that enables VEM_OCTABAM_POLL. This builder compares both octabam
variants with direct links of the shared source using the same switches, then checks
the module's references. The standalone image keeps the original poll.

Usage:  python3 tools/build_varispeed.py [VERSTR]   (default 140C_VARI1)
"""
import hashlib, json, os, pathlib, shutil, sys
from kyoti_status import gate, seal

gate(__file__, note="VARISPEED: VARI + QUAN, nothing emulated (spec §7).")

import varispeed_buildlib as L
import kyoti_place

ROOT = L.ROOT
STOCK_SECT = L.STOCK_SECT
SRC = L.SRC
WRAPPER = ROOT / "octabam-modules/varispeed/varispeed.s"
MANIFEST = ROOT / "octabam-modules/varispeed/manifest.py"
OUT = ROOT / "out/mainos_varispeed.bin"
ELEK = ROOT / "out/elek_varispeed.bin"
OUT_SYX = ROOT / "out/OCTATRACK_OS1.40C_VARISPEED.syx"
OUT_BIN = ROOT / "out/OCTATRACK_VARISPEED.bin"
SYMS_JSON = ROOT / "out/varispeed_syms.json"
WORK = ROOT / "out/vari_build"
VERSTR = sys.argv[1] if len(sys.argv) > 1 else "140C_VARI1"
# A TEST variant (deliberately wrong builds for the tests): VARI_VARIANT=<tag> and
# VARI_VARIANT_SRC=<.s> build out/vari_variants/mainos_varispeed_<tag>.bin from that source,
# with every check, and no wrap. Never a flash candidate.
VARIANT = os.environ.get("VARI_VARIANT")
if VARIANT:
    SRC = pathlib.Path(os.environ["VARI_VARIANT_SRC"]).resolve()
    OUT = ROOT / f"out/vari_variants/mainos_varispeed_{VARIANT}.bin"
    SYMS_JSON = ROOT / f"out/vari_variants/varispeed_{VARIANT}_syms.json"
    WORK = ROOT / f"out/vari_variants/build_{VARIANT}"
    OUT.parent.mkdir(parents=True, exist_ok=True)

SWITCH = (("VEM_EMUS", 0),)
# KYOTI (tools/build_kyoti.py) carries SIDECHAIN's ui_switch unit too: QUAN's switch jumps to
# its sw9_draw instead of carrying a copy (the proven cave has no room for both).
UIS_AT = kyoti_place.at("uis_sw9_at", None)
if UIS_AT is not None:
    SWITCH += (("UIS_SW9_AT", UIS_AT),)
# VRG3 (KYOTI only): the UI-task code (the ATTR hooks, the formatters, QUAN's dial and step, the bulk
# writers' holds, the SRC page paste's guard) is the source's UI section, a piece of its own
# (patch_varispeed_ui: KYOTI's DRAM payload, linked at the address build_kyoti.py allocates; a stand-in
# while it sizes), so the proven cave keeps only the frame path. vem_bp: KYOTI V1.8BC carries
# BLACKPYRAMIDS_303, whose ot_assign calls vh_bptake / vh_bpback.
UI_AT = kyoti_place.at("patch_varispeed_ui", 0x40a95000) if UIS_AT is not None else None
UI_DRAM = bool(kyoti_place.at("patch_varispeed_ui_dram", True))
UI_BIN = WORK / "vem_ui.bin"
if kyoti_place.at("vem_bp", False):
    SWITCH += (("VEM_BP", 1),)
# VARISPEED_EMUS's own symbols: none may be in this unit (nothing emulated, no guard)
EMUS_ONLY = ("emus_widget", "emus_fmt", "emus_p2step", "emus_open", "emus_idx", "emus_stops",
             "vg_tick", "vg_fix", "vg_scan", "vg_sig", "vh_fx1", "vh_fx2", "vg_note",
             "str_emu_limit", "em_tally")


def main():
    if not STOCK_SECT.exists():
        sys.exit(f"missing {STOCK_SECT} -- run ./fetch-os.sh and ./analyze.sh first")
    stock = STOCK_SECT.read_bytes()
    img = bytearray(stock)

    print("=== ColdFire: varispeed_emus.s, VEM_EMUS = 0 (VARISPEED) ===")
    ui = None
    if UI_AT is None:
        blob, syms, end = L.build_unit(SRC, WORK, SWITCH)
    else:
        blob, ui, syms = L.link_split(SRC, WORK, "5407", L.CAVE, UI_AT, "5407", SWITCH)
        b2, u2, s2 = L.link_split(SRC, WORK, "54455", L.CAVE, UI_AT, "54455", SWITCH)
        if (blob, ui, syms) != (b2, u2, s2):
            sys.exit("the units link to different bytes for -mcpu=5407 and 54455 -- refusing")
        end = L.CAVE + len(blob)
        if syms["vem_end"] != end or end > L.CAVE_END:
            sys.exit(f"the cave unit 0x{L.CAVE:08x}..0x{end:08x} (vem_end 0x{syms['vem_end']:08x}) is wrong")
        for k in L.FRAME_PATH:
            if k in syms and not L.CAVE <= syms[k] < end:
                sys.exit(f"{k} (frame path) is not in the cave unit")
        for name, b in (("cave", blob), ("UI", ui)):
            for i in range(0, len(b) - 3):
                v = int.from_bytes(b[i:i + 4], "big")
                if L.SCRATCH[0] <= v < L.SCRATCH[1]:
                    sys.exit(f"the {name} unit references 0x{v:08x} (the unreliable scratch block) at +0x{i:x}")
        (WORK / "vem_5407.bin").write_bytes(blob)       # the cave unit (build_kyoti.py reads both)
        UI_BIN.write_bytes(ui)
        shutil.copy2(WORK / "vem_5407.elf", WORK / "vem_ui.elf")
        print(f"  cave unit {len(blob)} B @ 0x{L.CAVE:08x}..0x{end:08x}; UI section {len(ui)} B @ 0x{UI_AT:08x}"
              f"{' (DRAM: carried by the combined image, not written here)' if UI_DRAM else ''}; 5407 == 54455")
    left = [s for s in EMUS_ONLY if s in syms]
    if left:
        sys.exit(f"the VARISPEED unit carries VARISPEED_EMUS symbols {left} -- the switch failed")
    written = L.splice(img, blob, syms, L.CORE_DETOURS, L.CORE_POKES, L.CORE_CONTEXT, L.CORE_RETURNS,
                       ui=(UI_AT, ui) if ui is not None else None)
    if ui is not None and not UI_DRAM:
        uo = UI_AT - L.BASE
        if not (0 <= uo and uo + len(ui) <= len(img)) or any(img[uo:uo + len(ui)]):
            sys.exit(f"patch_varispeed_ui at 0x{UI_AT:08x} is not free ROM in this image")
        img[uo:uo + len(ui)] = ui
        written.update(range(uo, uo + len(ui)))

    # Nothing else: every byte that differs from stock is the unit's, a detour's or a poke's.
    # So the DSP payloads, SPRING REVERB and both FX choosers are stock.
    stray = [i for i in range(len(stock)) if stock[i] != img[i] and i not in written]
    if stray:
        sys.exit(f"{len(stray)} changed byte(s) belong to no detour, poke or the unit, first at "
                 f"0x{L.BASE + stray[0]:08x} -- refusing")
    print("  every changed byte is the unit's, a detour's or a poke's: the DSP payloads, "
          "SPRING REVERB and the FX choosers are stock")

    OUT.write_bytes(bytes(img))
    seal(__file__, OUT)
    changed = sum(1 for a, b in zip(stock, img) if a != b)
    sha = hashlib.sha256(bytes(img)).hexdigest()
    print(f"\n  {OUT.name}: {changed} bytes changed vs stock, sha256 {sha}")
    SYMS_JSON.write_text(json.dumps(dict(
        cave=L.CAVE, end=end, size=len(blob), unit_sha256=hashlib.sha256(blob).hexdigest(),
        syms={k: v for k, v in sorted(syms.items())},
        detours={f"0x{k:08x}": [v[1], v[2], len(v[0]) // 2] for k, v in L.CORE_DETOURS.items()},
        pokes={f"0x{k:08x}": [v[0], syms[v[1]] if isinstance(v[1], str) else v[1], v[2]]
               for k, v in L.CORE_POKES.items()},
        mainos_sha256=sha), indent=1))
    print(f"  standalone unit linked at 0x{L.CAVE:08x}, {len(blob)} B, sha256 "
          f"{hashlib.sha256(blob).hexdigest()}")
    if VARIANT:
        print(f"  test variant {VARIANT}: no wrap")
        return

    if UIS_AT is not None:               # the KYOTI form: not the octabam module's bytes
        L.wrap(OUT, ELEK, OUT_SYX, OUT_BIN, VERSTR)
        return
    # the octabam module's form: the wrapper + remix.inc (the shared source's text)
    # Keep the standalone image intact. Link the octabam poll directly
    # from the shared source before comparing the two module wrappers.
    oct_switch = SWITCH + (("VEM_OCTABAM_POLL", 1),)
    ow = WORK / "octabam_poll"
    ow.mkdir(parents=True, exist_ok=True)
    oblob, osyms, _ = L.build_unit(SRC, ow, oct_switch)
    inc = WORK / "octabam_inc"
    inc.mkdir(parents=True, exist_ok=True)
    (inc / "remix.inc").write_text(L.octabam_shared_source(SRC))
    for cpu in ("5407", "54455"):        # the ROM-cave form and the DRAM form's chip
        wb, wsyms = L.link_unit(WRAPPER, WORK, cpu, L.CAVE, f"octabam_{cpu}", incdir=inc,
                                tools_inc=False)
        if wb != oblob or wsyms != osyms:
            sys.exit(f"{WRAPPER.relative_to(ROOT)} (+ remix.inc, -mcpu={cpu}) does not assemble "
                     "to this unit -- refusing")
    print(f"  = {WRAPPER.relative_to(ROOT)} + remix.inc (the octabam form): the same bytes")
    L.check_manifest_reference(MANIFEST, oblob, "plain")
    # The octabam form beside BLACKPYRAMIDS_303 (2026-11-25): the same source with VEM_BP, whose vh_bptake /
    # vh_bpback the voice's ot_assign calls (weak symbols, resolved in octabam's DRAM link); its own reference,
    # "vem_bp" in the manifest's table (WIP: no standalone image carries it; KYOTI V1.8BC links its own at another
    # address). Built and checked here; the image above is untouched.
    bpw = ROOT / "out/vari_build_vem_bp"
    bpw.mkdir(parents=True, exist_ok=True)
    bblob, bsyms, _ = L.build_unit(SRC, bpw, oct_switch + (("VEM_BP", 1),))
    if "vh_bptake" not in bsyms or "vh_bpback" not in bsyms:
        sys.exit("the VEM_BP unit has no vh_bptake / vh_bpback")
    binc = bpw / "octabam_inc"                          # its own remix.inc (the plain one above stays as it was)
    binc.mkdir(parents=True, exist_ok=True)
    (binc / "remix.inc").write_text("        .equ    VEM_BP, 1\n" + L.octabam_shared_source(SRC))
    for cpu in ("5407", "54455"):
        wb, wsyms = L.link_unit(WRAPPER, bpw, cpu, L.CAVE, f"octabam_bp_{cpu}", incdir=binc, tools_inc=False)
        if wb != bblob or wsyms != bsyms:
            sys.exit(f"{WRAPPER.relative_to(ROOT)} (+ remix.inc with VEM_BP, -mcpu={cpu}) does not assemble "
                     "to the VEM_BP unit -- refusing")
    print(f"  octabam reference beside BLACKPYRAMIDS_303: {len(bblob)} B, sha256 {hashlib.sha256(bblob).hexdigest()}")
    L.check_manifest_reference(MANIFEST, bblob, "vem_bp")

    L.wrap(OUT, ELEK, OUT_SYX, OUT_BIN, VERSTR)


if __name__ == "__main__":
    main()
