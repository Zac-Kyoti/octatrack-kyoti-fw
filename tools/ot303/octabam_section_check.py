#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
octabam-modules/blackpyramids-303/bp_sect.asm through octabam's own assembler, as its build assembles a DspSection:
each payload's subst, the table literal pointed at the words (in X at the curve bank, `p:(` -> `x:(`, or in P before
the code), then build_bus.assemble_syms -- refuse_rep, refuse_label_prefix, dsp_asm, the disassemble-what-you-assemble
roundtrip and the mpysu audit, lifted from octabam's tools/build/build_bus.py as it is in the clone given, `-short`
when the manifest's DspSection asks for it (short_branches=True). Its words must be ours (octabam_module.section_build,
tools/dsp_xasm.py with STOCK_SHORT) at every org tried, which also proves every branch's displacement and form.

    python3 tools/ot303/octabam_section_check.py OCTABAM_CLONE

The clone needs its dsp_asm and dsp56kDisassemble built (scripts/vendor.sh dsp56300, then cmake, as octabam's
`make ci-dsp`). Nothing is written in either repository.
"""
import importlib.util, os, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools" / "ot303")]
import octabam_module as M  # noqa: E402

MOD = ROOT / "octabam-modules/blackpyramids-303"
ORGS = (None, 0x800, 0xc3a, 0x1700)          # None: the card build's org


def _short_branches():
    """the manifest's DspSection(short_branches=...), as octabam's registry would read it"""
    m = re.findall(r"^\s+short_branches=(True|False),$", (MOD / "manifest.py").read_text(), flags=re.M)
    if len(m) != 1:
        sys.exit("manifest.py: no single DspSection short_branches= line")
    return m[0] == "True"


class _Over:
    """an object with some attributes overridden"""
    def __init__(self, base, **kw):
        self._base, self.__dict__["_kw"] = base, kw

    def __getattr__(self, k):
        return self._kw[k] if k in self._kw else getattr(self._base, k)


class _Registry:
    """octabam's registry, with BLACKPYRAMIDS_303's DspSection as this tree's manifest has it: assemble_syms asks it
    whether the section wants -short (the clone's module may pin an older upstream)"""
    def __init__(self, real):
        self._real = real

    def modules(self):
        mods = dict(self._real.modules())
        bp = mods["BLACKPYRAMIDS_303"]
        mods["BLACKPYRAMIDS_303"] = _Over(bp, dsp=_Over(bp.dsp, short_branches=_short_branches()))
        return mods


def octabam_assembler(clone):
    """octabam's assemble_syms, executed from its own build_bus.py source (cwd = the clone)"""
    sys.path[:0] = [str(clone / "tools/build"), str(clone / "tools")]
    from norep import refuse_rep                      # noqa: E402
    from nolabelprefix import refuse_label_prefix     # noqa: E402
    from remix import registry as remix_registry      # noqa: E402
    bb = (clone / "tools/build/build_bus.py").read_text()
    chunk = bb[bb.index("_SCRATCH = None"):bb.index("\ndef assemble(src_text")]
    g = dict(re=re, os=os, subprocess=subprocess, pathlib=pathlib, sys=sys, refuse_rep=refuse_rep,
             refuse_label_prefix=refuse_label_prefix,
             remix_registry=_Registry(remix_registry),
             DIS=pathlib.Path("vendor/dsp56300/build/source/dsp_host/dsp_asm"),
             DISASM=pathlib.Path("vendor/dsp56300/build/source/disassemble/dsp56kDisassemble"))
    for p in (g["DIS"], g["DISASM"]):
        if not (clone / p).exists():
            sys.exit(f"{clone / p}: not built (octabam: scripts/vendor.sh dsp56300; cmake ... --target dsp_asm "
                     f"dsp56kDisassemble)")
    exec(compile(chunk, f"{clone}/tools/build/build_bus.py[assemble]", "exec"), g)
    return g["assemble_syms"]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    clone = pathlib.Path(sys.argv[1]).resolve()
    text = (MOD / "bp_sect.asm").read_text()
    spec = importlib.util.spec_from_file_location("bp_sect_data", MOD / "bp_sect_data.py")
    D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)
    body = "\n".join(l for l in text.splitlines() if not l.startswith(";")) + "\n"
    import hashlib
    if hashlib.sha256(body.encode()).hexdigest() != D.SOURCE_SHA256:
        sys.exit("bp_sect.asm is not the source bp_sect_data.py was generated with: regenerate")
    here = os.getcwd()
    os.chdir(clone)
    try:
        asm = octabam_assembler(clone)
        fails = 0
        for tag in ("A", "B"):
            for org in ORGS:
                for table in ("X", "P"):
                    ours = M.section_build(tag, text, D.SUBST, D.PTABLE, org, table)
                    src = M._subst(text, D.SUBST[tag])
                    if table == "X":
                        src = "\n".join(l.partition(";")[0].replace("p:(", "x:(") + "".join(l.partition(";")[1:])
                                        for l in src.split("\n")).replace("$fab1e0", f"${M.CURVE_BANK:x}")
                        at = ours["org"]
                    else:
                        src = src.replace("$fab1e0", f"${ours['org']:x}")
                        at = ours["code"]
                    try:
                        words, _ = asm(src, at, "BLACKPYRAMIDS_303")
                    except SystemExit as e:
                        print(f"  {tag} P:${at:x} table {table}: octabam REFUSED\n{e}")
                        fails += 1
                        continue
                    code = ours["words"][ours["code"] - ours["org"]:]
                    same = words == code
                    print(f"  {tag} P:${at:x} table {table}: octabam {len(words)} words, roundtrip + mpysu audit "
                          f"passed; {'= ours' if same else 'DIFFERS from ours'}")
                    if not same:
                        n = next(i for i in range(min(len(words), len(code))) if words[i] != code[i]) \
                            if any(a != b for a, b in zip(words, code)) else min(len(words), len(code))
                        print(f"    first difference at P:${at + n:x}")
                        fails += 1
    finally:
        os.chdir(here)
    print("ALL GOOD" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
