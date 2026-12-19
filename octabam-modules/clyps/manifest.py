"""CLYPS -- a clip launcher and reload suite, in the spirit of Ableton Live's Session view.

Every pattern in a bank holds a sequence for each track; CLYPS treats each of those as a clip. While
the pattern plays, load any other pattern's sequence onto one track, alone or with its sound (machine,
sample, FX and settings from that pattern's Part), and the other tracks carry on. Whatever you load
can be put back: the track or the pattern as originally loaded, a temp save, the project as saved on
the card, or the last load undone.

[PTN] + [BANK] opens CLYPS ([NO] closes it): the screen and the trig keys show the active track's
sequence in all 16 patterns of the bank. A trig loads that slot; [FUNC] + trig loads it with its sound;
your own pattern's trig puts the original back. [FUNC] + [NO] cancels a waiting load, or undoes the
last one. Inside and outside CLYPS, [TRACK] + [YES] temp-saves a track and [TRACK] + [NO] puts the
temp save back; [PTN] / [BANK] + [TRACK] reload a track's sequence (and sound) from the card.

DIRECT JUMP KYOTI comes with it (required): off, CLYPS keeps stock timing (a load is cued and lands
where a pattern change would); on ([PTN] + [YES]), loads take over on the track's next step. CLYPS
calls DIRECT JUMP's landing from its own phase-D hook (an Override of DIRECT JUMP's detour there), as
the author's KYOTI images do.

THE UNIT. tools/clyps/patch_clyps.s, assembled with CL_OCTABAM and CLYPS_ALLDRAM: one DRAM unit in
the platform runtime (`.dram` is `.text` there), clyps_reload.s its remix.inc. DIRECT JUMP's entries
(dj_land, dj_toggle, dj_state, DJ_MODE) are weak references the runtime link binds to DIRECT JUMP
KYOTI's globals. The originals, the saved sequences, the names and the undo sets (BSS_SIZE bytes,
about 10.1 MiB) are the DramRegion `cl_bss`: uninitialised, read only behind CLYPS' own marks.

SHARED SITES. STORE holds four of the author's sites: CLYPS is its client there (partsaved = SAVE
PART's exit, loadmask_pre / post = the masked bank load, fromcs1 = the power-on bank restore). STORE's
newproj fires before the new project's bank reset, so CLYPS takes the next call instead (0x400909e2):
the reset, then the originals, then that call -- the order of the author's images. The [TRACK]-held
layer's YES / NO records are CLYPS' (HOOKS track_key beside MORPH). RELOAD_FROM_PROJECT shares eight
sites and CLYPS reloads from the card itself; FREE LOOP shares the UI task's tick.

BESIDE BLACKPYRAMIDS_303 (select): as in KYOTI V1.8BC. The unit is assembled with CL_BP: CLYPS asks
BLACKPYRAMIDS_303's bp_refuse_load before every load with sound (one BLKPYRAMD per DSP core: a load that
would put a second one on a core is refused whole, with that module's toast), and the UI loop's tail
(0x40062d1c), which both hook, is CLYPS' (an Override): cl_uitail calls BLACKPYRAMIDS_303's net bp_uitail
first. Both entries are weak references the runtime link binds; REFERENCE_BP is that unit's oracle.

THE MACHINES' LIMITS (cl_mcgate). A load with its sound skips the machine list, whose limits keep a Part
playable. CLYPS keeps no copy of them: before every load with sound that brings a machine the remix has (HOOKS'
mc_all_sigs), it builds the Part as it will be once the loads land -- a scratch copy of the playing Part' with each
loaded track's machine byte and signature place from its source -- and asks HOOKS' mc_admit_track for each loaded
track that brings a machine (every present machine's admit routine, that track beside the other seven: the question
the machine list and a track paste ask). A refusal refuses the load whole, with the refusing machine's own message
(MACHINE LIMIT). Both are weak references the runtime link binds, so one unit serves every selection; a remix without a
machine that has a limit asks nothing. The two scratch Parts (the presses' and the sequencer tick's) are at the end
of `cl_bss`.
A load with its sound that waits for the pattern change is asked again with every other waiting one: at the UI
loop's tail after each message (cl_mcwait: the moment the Part changed, the message at once) and in the
sequencer tick before any of them can land (cl_wguard, the message at the next tail; BLACKPYRAMIDS_303's rule
there too, cl_bpq). Refused, all of them go, before a step of them sounds; the message is CLYPS' own two lines
(cl_wmsg): "T3 LOAD CANCELLED" (several: "2 LOADS CANCELLED") over the limit's message. A reload with its sound
from the card is checked once the card has been read (cl_rqarm); with a limit in the remix its toast, header
and flash wait for that check (cl_rqdef), so a refused one shows the limit's message alone.
The other way round, the machines' counts ask CLYPS' global cl_mc_after (their weak entry, octabam #1387): for a
track of a Part', the signature a waiting load with its sound will land with (-1 none, 0 not a machine), so a
pick in the list or a paste is refused when the Part now or the Part once the waiting loads land goes over.

The standalone image is tools/build_clyps.py (CLYPS with DIRECT JUMP KYOTI built in), and KYOTI
V1.8C / V1.8BC carry the same code. reference.py prints this unit's reference and checks REFERENCE.
"""

import ast
import os

from remix.schema import Category, DramRegion, Detour, Kind, Linked, Module, Override, SymbolRef

_HERE = os.path.relpath(os.path.dirname(os.path.realpath(__file__)))
_ROOT = os.path.join(_HERE, os.pardir, os.pardir)
_SRC = os.path.join(_ROOT, "tools", "clyps", "patch_clyps.s")
_INC = os.path.join(_ROOT, "tools", "clyps", "clyps_reload.s")

# ---- the sites: tools/build_clyps.py's DETOURS and SUBMAP, read from that file (one source) --------
def _table(name):
    with open(os.path.join(_ROOT, "tools", "build_clyps.py")) as f:
        tree = ast.parse(f.read())
    node = next(n for n in tree.body if isinstance(n, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == name for t in n.targets))
    return ast.literal_eval(node.value)


# the author's sites STORE holds in octabam (its events call CLYPS' cl_st_* instead)
STORE_SITES = {
    0x4004A9C4: "partsaved",        # cl_psv: SAVE PART's exit
    0x400905D4: "loadmask",         # cl_projload: the masked bank load
    0x40025808: "fromcs1",          # cl_sramrest: the power-on bank restore
    0x400909DC: "newproj",          # cl_rstall: the new project's reset (STORE spans 0x400909d8..e1)
}
NEWPROJ_NEXT = (0x400909E2, "4eb940025848")   # jsr 0x40025848, after the reset: cl_np
DJ_LAND_SITE = 0x400A1F72                      # phase D: DIRECT JUMP KYOTI's detour too (Override)
UI_TAIL_SITE = 0x40062D1C                      # the UI loop's tail: BLACKPYRAMIDS_303's net too (Override)
BP = "BLACKPYRAMIDS_303"

_DETOURS = [d for d in _table("DETOURS") if d[0] not in STORE_SITES]
_SUBMAP = _table("SUBMAP")

DEFSYMS = (("CL_OCTABAM", 1), ("CLYPS_ALLDRAM", 1))
DEFSYMS_BP = DEFSYMS + (("CL_BP", 1),)          # with BLACKPYRAMIDS_303 (select)

# ---- the author's oracle (reference.py): linked alone at the stock arena base with DEFSYMS and
# clyps_reload.s as remix.inc; DIRECT JUMP's weak entries and cl_bss are 0 there.
REFERENCE = (0x40A955E0, "688fd20a1cc1754edbb5fe44ffeea456d56394de52caaca4e9adbfb479d64a5e")
REFERENCE_BP = (0x40A955E0, "c260cabe345044abc237bf16fd9b315107278f185c8a93d742c7e5aff3993c33")
BSS_SIZE = 0xA1D2F0                            # CL_BSS_OCTABAM (reference.py checks it)


def _remix_inc(modules, remix):
    with open(_INC) as f:
        return f.read()


def _unit(defsyms, reference):
    return Linked("clyps", _SRC, dram=True, defsyms=defsyms, include=_remix_inc, reference=reference)


_OVERRIDES = (Override(DJ_LAND_SITE, "DIRECT_JUMP_KYOTI"),)


def _select(keys):
    if BP not in keys:
        return {}
    return {"linked": (_unit(DEFSYMS_BP, REFERENCE_BP),),
            "overrides": _OVERRIDES + (Override(UI_TAIL_SITE, BP),)}


MODULE = Module(
    name="clyps",
    key="CLYPS",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="Zac Kyoti",
    author_url="https://github.com/Zac-Kyoti",
    doc="A clip launcher: load any pattern's sequence for one track (with its sound or alone) while "
        "the pattern plays, and put back originals, temp saves, the card's copy or the last load. "
        "[PTN]+[BANK] opens it; DIRECT JUMP KYOTI comes with it.",
    linked=(_unit(DEFSYMS, REFERENCE),),
    dram_regions=(DramRegion("cl_bss", BSS_SIZE),),
    detours=tuple(
        Detour(site, bytes.fromhex(stock), "clyps", sym, f"{sym} (tools/build_clyps.py)",
               kind="jsr" if (op and op[0] == "4eb9") else "jmp", pad_to=n if n > 6 else None)
        for site, sym, stock, n, *op in _DETOURS
    ) + (
        Detour(NEWPROJ_NEXT[0], bytes.fromhex(NEWPROJ_NEXT[1]), "clyps", "cl_np",
               "a new project, after its bank reset: a clean slate (no names, no temp saves), the originals, then stock's call", kind="jsr"),
    ),
    symbol_refs=tuple(
        SymbolRef(rec + off, stock_h, "clyps", sym,
                  f"[TRACK]-held layer, key 0x{code:02x} {'press' if off == 2 else 'release'}: {sym}")
        for rec, code, fields, sym in _SUBMAP for off, stock_h in sorted(fields.items())
    ),
    overrides=_OVERRIDES,
    select=_select,
    requires=("STORE", "DIRECT_JUMP_KYOTI"),
    conflicts=(
        ("RELOAD_FROM_PROJECT", "eight shared sites; CLYPS reloads tracks and patterns from the card itself"),
        ("DIRECT JUMP", "a second DIRECT JUMP: CLYPS carries DIRECT JUMP KYOTI, and both change when a "
                        "cued pattern lands"),
        ("FREE LOOP", "both hold the UI task's 1/60 s tick 0x40056c28, and FREE LOOP replaces the "
                      "[TRACK]-held key table"),
        ("KITS", "both take PTN+FUNC+TRIG (CLYPS's layer answers it first, so KITS's pattern copy never runs), and "
                 "KITS stages each pattern's Kit into a free Part slot, where CLYPS's loads with sound, originals "
                 "and card reloads read and restore a pattern's own Part"),
        ("TRACK PATTERNS", "both make one track play another pattern: TRACK PATTERNS by the pattern each track "
                           "reads, CLYPS by loading into the playing pattern, which a track on its own pattern "
                           "does not play; Direct Jump's landing and both modules' trig LEDs assume their own"),
    ),
)
