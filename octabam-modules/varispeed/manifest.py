# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""VARISPEED -- tempo-locked varispeed for STATIC and FLEX (VARI + QUAN, nothing emulated).

    TSTR    OFF AUTO NORM BEAT VARI (STATIC / FLEX; PICKUP keeps its own)
    VARI    the track plays dry at (project BPM x p) / (sample BPM x q), exact in
            integers, an octave fold above 2x; p/q is the QUAN ratio, RATE still applies.
            AUTO plays a sample whose TIMESTRETCH (audio editor, ATTR) is VARI the same
            way. A sample or project tempo outside 30..300 BPM plays as TSTR OFF.
    QUAN    the PTCH knob on a VARI track: 1/2 2/3 3/4 4/5 1/1 5/4 4/3 3/2 2/1

The plain build of VARISPEED_EMUS (octabam-modules/varispeed-emus/): the SAME source,
assembled with its switch VEM_EMUS = 0, so a fix to the shared code lands in both. No EMUS
(TSNS stays TSNS), no sampler engines, no load guard, no DSP section: SPRING REVERB stays.
A VARI track's increment is VARISPEED_EMUS's on EMUS = OT, bit for bit.

COLDFIRE. Unit vari_cf: varispeed.s sets VEM_EMUS to 0 and enables VEM_OCTABAM_POLL before
`.include "remix.inc"` -- whose remix.inc (Linked.include) is the text of
../varispeed-emus/varispeed_emus.s with ../../tools/ui_switch.s (QUAN's rotary switch, shared
with SIDECHAIN_COMPRESSOR) in place of its `.include`, so this folder needs both beside it. 16 detours: the
render's increment store (the frame hook), five in the audio editor's ATTR page, the four
SETUP-page dial resolvers, the two Part applies, RELOAD PART, and hold wrappers on the bulk
writers (SRC page paste, track paste, the PART menu's paste core). The PART menu's CLEAR
holds and forgets as a STORE client instead (unit vari_store, varispeed_store.s: partclear
holds, the partsaved that ends the clear forgets), because STORE owns 0x4004a9d0; so this
module requires STORE. The standalone image keeps its own detour there. The STATIC and
FLEX descriptors: TSTR count 4 -> 5 with stock's 5-position select and this unit's
formatter; PTCH's widget and encoder step. The PTCH <-> QUAN swap keeps PTCH of each
machine, and the QUAN it remembers off VARI, in four bytes of the same track's record that
stock never edits or shows (VRG3: THRU page 1 slots 2 / 5, THRU's and NEIGHBOR's slot bytes;
claimed below). An older build's park in NEIGHBOR's '---' bytes is moved in at first sight and
cleared there, on a track whose NEIGHBOR bytes hold nothing else.

PLACE. DRAM (the default) or CAVE (the classic cave, where the standalone puts it).
BESIDE BLACKPYRAMIDS_303 (2026-11-25) the unit is assembled with VEM_BP: vh_bptake / vh_bpback, which the voice's
ot_assign calls before it takes a track (FLEX off VARI, a TSTR of VARI remembered) and after it gives one back (TSTR
VARI again); its weak symbols resolve to these in the platform runtime's one link, so this needs PLACE DRAM (CAVE is
refused beside it). Its own reference ("vem_bp" below, the author's build at the same address). Without
BLACKPYRAMIDS_303 the unit is the plain one, byte for byte.
The ledger refuses this module beside VARISPEED_EMUS or any other that writes the STATIC /
FLEX TSTR words or the same sites: one design at a time.

MEASURED. The unit, linked at the standalone image's address, is that image's bytes
(tools/build_varispeed.py assembles this wrapper too and refuses a difference). On the
standalone image in ot_emu with real hardware-exported projects: VARI increments bit-identical
with VARISPEED_EMUS's on OT, stock tracks' with stock 1.40C (reference/handoffs/
VARISPEED_IMPL.md §14). On hardware: the author's MKI, 15 Oct 2026 (the VARI1
build); this version (VRG3) on 20 Nov 2026 in KYOTI V1.8BC / V1.8C release candidates and
VARISPEED_EMUS (the same source), the standalone image not flashed as such.
"""

import dataclasses
import os

from remix.schema import (Category, Claims, Detour, Keep, Kind, Linked, Module, Poke, Proof,
                          SymbolRef)

try:                                    # module settings (octabam since 2026-10): PLACE
    from remix.schema import Apply, Option, Setting, Store
except ImportError:                     # an older octabam: DRAM, no setting
    Apply = Option = Setting = Store = None

# This module's own directory, relative to the build's cwd (octabam's repo root), however
# the folder is reached (checked out directly, symlinked, or a submodule of this repo).
_HERE = os.path.relpath(os.path.dirname(os.path.realpath(__file__)))
_SHARED = os.path.join(_HERE, os.pardir, "varispeed-emus", "varispeed_emus.s")
# QUAN's rotary switch, shared with SIDECHAIN_COMPRESSOR: the source `.include`s it from the
# assembler's path (tools/ in the standalone builders); here its text is put in its place.
_UI_SWITCH = os.path.join(_HERE, os.pardir, os.pardir, "tools", "ui_switch.s")
_UI_INCLUDE = '        .include "ui_switch.s"\n'


_BP = "BLACKPYRAMIDS_303"


def _shared_source(modules):
    """remix.inc: the VARISPEED_EMUS source, which varispeed.s assembles with VEM_EMUS = 0, with
    tools/ui_switch.s in place of its `.include`. Beside BLACKPYRAMIDS_303, with VEM_BP: vh_bptake /
    vh_bpback, which the voice's ot_assign calls (its weak symbols, resolved in the platform runtime's link)."""
    with open(_SHARED) as f:
        text = f.read()
    with open(_UI_SWITCH) as f:
        ui = f.read()
    if text.count(_UI_INCLUDE) != 1:
        raise ValueError("varispeed_emus.s: expected one `.include \"ui_switch.s\"`")
    text = text.replace(_UI_INCLUDE, ui)
    return ("        .equ    VEM_BP, 1\n" + text) if _BP in modules else text


def _shared_source_cave(modules):
    """PLACE=CAVE: the same, refused beside BLACKPYRAMIDS_303 -- its runtime is a DRAM unit and finds vh_bptake /
    vh_bpback only in the platform runtime's own link, so in the cave they would stay unresolved and a VARI track
    taken by the voice would lose its PTCH / TSTR."""
    if _BP in modules:
        raise ValueError("VARISPEED PLACE=CAVE beside BLACKPYRAMIDS_303: the voice reaches VARISPEED's vh_bptake / "
                         "vh_bpback only in DRAM -- set PLACE to DRAM")
    return _shared_source(modules)


# the unit linked at the standalone image's address with the octabam poll (tools/build_varispeed.py
# checks both): plain, and beside BLACKPYRAMIDS_303 (VEM_BP)
_REFERENCES = {
    "plain": (0x400d6500, "e867036dd6ef1bacaa78d2bd3d386207d27f3907a29c4e0c657c80f0861c90ba"),
    "vem_bp": (0x400d6500, "45cf83edcdb8ba4aed62154670416e099dce8e478750b4b3c2de498241351fca"),
}


def _reference(modules):
    return _REFERENCES["vem_bp" if _BP in modules else "plain"]


U = "vari_cf"
LINKED = (
    Linked(U, os.path.join(_HERE, "varispeed.s"), reference=_reference, include=_shared_source),
    # STORE's partclear / partsaved handlers (vs_st_*), octabam only: no standalone twin.
    Linked("vari_store", os.path.join(_HERE, "varispeed_store.s")),
)

_X = bytes.fromhex
DETOURS = (
    Detour(0x40004100, _X("a1c0eca027400024"), U, "vem_frame",
           "render, second pass: the increment store (VARI speed, dry)", pad_to=8),
    Detour(0x4006e71c, _X("4879400b94f660000154"), U, "attr_label",
           "ATTR TIMESTRETCH label: 4 -> VARI", pad_to=10),
    Detour(0x4006ee48, _X("202801106608"), U, "attr_up", "ATTR TIMESTRETCH up: ... BEAT -> VARI"),
    Detour(0x4006ef7c, _X("20280110b280"), U, "attr_down", "ATTR TIMESTRETCH down: VARI -> BEAT ..."),
    Detour(0x4006eef0, _X("245f4ef94006dbdc"), U, "attr_tail", "ATTR up tail: poll the gates", pad_to=8),
    Detour(0x4006f026, _X("245f4ef94006dbdc"), U, "attr_tail", "ATTR down tail: poll the gates", pad_to=8),
    Detour(0x40036698, _X("206c00304a88660641f9400479b4"), U, "qdial1", "SETUP dial resolver 1", pad_to=14),
    Detour(0x4003690c, _X("206b00304a88660641f9400479b4"), U, "qdial2", "SETUP dial resolver 2", pad_to=14),
    Detour(0x4003786a, _X("206b00304a88660641f9400479b4"), U, "qdial3", "SETUP dial resolver 3", pad_to=14),
    Detour(0x40037c06, _X("206b00304a88660641f9400479b4"), U, "qdial4", "SETUP dial resolver 4", pad_to=14),
    Detour(0x40009094, _X("4fefff9848d77cfc"), U, "rp_apply1", "heavy Part apply: forget", pad_to=8),
    Detour(0x40009e00, _X("4fefffb448d77cfc"), U, "rp_apply2", "light Part apply: forget", pad_to=8),
    Detour(0x4004aab4, _X("4fefffe048d70c3c"), U, "rp_reload", "RELOAD PART: hold, forget", pad_to=8),
    Detour(0x40027e4c, _X("4fefffcc48d77cfc"), U, "vh_srcpaste", "SRC page paste (+ undo): hold, forget", pad_to=8),
    Detour(0x4002b654, _X("4fefffbc48d77cfc"), U, "vh_trkpaste", "track paste (+ undo): hold, forget", pad_to=8),
    Detour(0x40029a4c, _X("4fefffec48d7043c"), U, "vh_partpaste", "PART menu paste core (PASTE, UNDO): hold, forget",
           pad_to=8),
)
# The PART menu's CLEAR (0x4004a9d0) is STORE's site: vari_store's vs_st_partclear /
# vs_st_partsaved hold and forget there (STORE's CLIENTS lists them).

_u32 = lambda v: v.to_bytes(4, "big")
POKES = (
    Poke(0x400d30de, _u32(4), _u32(5), "STATIC TSTR count 4 -> 5"),
    Poke(0x400d3270, _u32(4), _u32(5), "FLEX TSTR count 4 -> 5"),
    Poke(0x400d313e, _u32(0x40046c28), _u32(0x40046ab4), "STATIC TSTR widget -> stock 5-position select"),
    Poke(0x400d32d0, _u32(0x40046c28), _u32(0x40046ab4), "FLEX TSTR widget -> stock 5-position select"),
)
SYMBOL_REFS = (
    SymbolRef(0x400d310e, 0x4003b6a4, U, "tstr_fmt", "STATIC TSTR formatter"),
    SymbolRef(0x400d32a0, 0x4003b6a4, U, "tstr_fmt", "FLEX TSTR formatter"),
    SymbolRef(0x400d3116, 0x400479b4, U, "quant_widget", "STATIC PTCH widget"),
    SymbolRef(0x400d32a8, 0x400479b4, U, "quant_widget", "FLEX PTCH widget"),
    SymbolRef(0x400d3146, 0x40032d08, U, "quant_step", "STATIC PTCH encoder step"),
    SymbolRef(0x400d32d8, 0x40032d08, U, "quant_step", "FLEX PTCH encoder step"),
)
KEEPS = (
    Keep(0x40046b08, _X("7004b085"), "the 5-position select's bound (moveq #4): TSTR's five positions"),
    Keep(0x40046b9e, _u32(0x400be316), "the 5-position select's stock icons"),
)

# VRG3: the four bytes of every track this module keeps, in the Part window (offsets from 0x8ed80):
# THRU page 1 slots 2 / 5 ('---', never editable: STATIC's / FLEX's PTCH park) and THRU's / NEIGHBOR's
# slot bytes (no slot list, ignored on a THRU / NEIGHBOR trig: STATIC's / FLEX's side byte)
_PARKS = tuple(
    (base + k * t + slot, 1, f"T{t + 1} {what}")
    for t in range(8)
    for base, k, slot, what in ((0x2a, 30, 14, "STATIC PTCH park"), (0x2a, 30, 17, "FLEX PTCH park"),
                                (0x2ca, 5, 2, "STATIC side byte"), (0x2ca, 5, 3, "FLEX side byte")))

# DRAM: the units in octabam's platform runtime; CAVE: vari_cf with the include that refuses BLACKPYRAMIDS_303 (only
# the variant refuses: a tool reading MODULE.linked without a variant gets the plain include, never an error)
_DRAM_LINKED = tuple(dataclasses.replace(u, dram=True) for u in LINKED)
_CAVE_LINKED = tuple(dataclasses.replace(u, include=_shared_source_cave) if u.label == U else u for u in LINKED)

PLACES = ("DRAM", "CAVE")


def _variant(values):
    """PLACE -> vari_cf's placement (DRAM: octabam's platform runtime; CAVE: a ROM run)."""
    if values["PLACE"] == "DRAM":
        return {"linked": _DRAM_LINKED}
    return {"linked": _CAVE_LINKED}


_SETTINGS = {} if Setting is None else dict(
    settings=(Setting(1, "PLACE", Option(*PLACES), default="DRAM", apply=Apply.BUILD,
                      doc="DRAM: vari_cf in octabam's platform runtime; CAVE: in the ColdFire "
                          "free region (where the standalone image puts it)"),),
    variant=_variant, store=Store("kyoti.varispeed"))

MODULE = Module(
    name="varispeed",
    key="VARISPEED",
    kind=Kind.CF_PATCH,
    doc="STATIC/FLEX TSTR VARI: dry, tempo-locked varispeed with QUAN ratios on PTCH "
        "(the plain build of VARISPEED_EMUS: nothing emulated, stock DSP).",
    linked=LINKED if Setting is not None else _DRAM_LINKED,
    detours=DETOURS,
    pokes=POKES,
    symbol_refs=SYMBOL_REFS,
    keeps=KEEPS,
    claims=Claims(part_window=_PARKS),
    requires=("STORE",),
    category=Category.MACHINES,
    author="Zac-Kyoti",
    author_url="https://github.com/Zac-Kyoti/octatrack-kyoti-fw",
    proof=Proof.HARDWARE,
    proof_note="the author's MKI: 15 Oct 2026 (the VARI1 build); VRG3 on 20 Nov 2026 in KYOTI and "
               "VARISPEED_EMUS images with the same source",
    **_SETTINGS,
)
