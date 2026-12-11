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
playable: OCTA303 and WAVE CF allow two machines in a Part (every kind together beside each other or CX OSC,
HOOKS' MC_LIMIT), CX OSC its own count (ml_limits). Before every load with sound CLYPS counts the signatures
the Part will hold (Part + 0x3c + 30 * track, HOOKS' MACHINE_SIGS) and refuses the load whole, with the
message the machine lists show (MACHINE LIMIT), when its own tracks bring a machine past a limit. Which machines the remix has is read from weak references to
their globals (o3_validate, wc_validate, fm_validate, ml_limits), so one unit serves every selection.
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
REFERENCE = (0x40A955E0, "80d1783d4c8c7e1b9a5c959b335cd82bcc4d6fe52500e67a59425d7cbbf8ee1a")
REFERENCE_BP = (0x40A955E0, "27616618f739166cdac00ce37dcb9edabf6324e858101918406d82dbae49d621")
BSS_SIZE = 0xA1A188                            # CL_BSS_SIZE (reference.py checks it)


# ---- THE MACHINES CLYPS HAS BEEN CHECKED AGAINST (a build guard; TEMPORARY, the author 2026-12-04)
# A load with its sound skips the machine list, so CLYPS must keep every machine's prohibitions itself (cl_mcgate,
# cl_bpq). A machine module is one that takes the kind table's FLEX renderer or voice start (every machine does);
# beside CLYPS, one not listed here is refused at build time until CLYPS has been checked against it.
# REMOVE THIS GUARD once MACHINES has an admit hook that CLYPS asks on every load with its sound (each machine then
# answers for itself): the author's rule; see the octabam issue on machine limits and the handoff's section 5a.
KIND_ENTRIES = (0x400D6438, 0x400D6458)        # the kind table's FLEX renderer and FLEX voice start
CHECKED_MACHINES = {
    "OCTA303": "MACHINE LIMIT (HOOKS' MC_LIMIT): cl_mcgate; its count asks cl_mc_after",
    "WAVE CF": "MACHINE LIMIT (HOOKS' MC_LIMIT): cl_mcgate; its count asks cl_mc_after",
    "CX OSC": "MACHINE LIMIT (ml_limits; SY DRUM is off in octabam): cl_mcgate; its guard asks cl_mc_after",
    "BLACKPYRAMIDS_303": "one per DSP core: bp_refuse_load at the press, cl_bpq in the tick",
    "ANALOG BD": "no limit (a MACHINES client; MACHINES refuses nothing)",
    "DRUMMER": "no limit (a MACHINES client; MACHINES refuses nothing)",
    "DRUMMER PROBE": "no limit (a measurement probe)",
    "SYNTH MACHINE": "no limit (chosen by its sample's name)",
    "USB MIDI TRACKS": "no limit (not a machine: trigs out over USB MIDI)",
}


def _machine_guard(modules):
    seq = modules.values() if isinstance(modules, dict) else modules
    for m in seq:
        key = getattr(m, "key", m)
        refs = getattr(m, "symbol_refs", ()) or ()
        if key not in CHECKED_MACHINES and any(r.addr in KIND_ENTRIES for r in refs):
            raise ValueError(f"CLYPS beside {key}: a machine CLYPS has not been checked against. A load with its "
                             f"sound skips the machine list, so CLYPS keeps each machine's limits itself; add {key} "
                             f"to CHECKED_MACHINES (octabam-modules/clyps/manifest.py) once its limits are kept")


def _remix_inc(modules, remix):
    _machine_guard(modules)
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
