#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
BLACKPYRAMIDS_303's DSP section in a built octabam image: reads both DSP payloads' load records out of the image
(octabam's tools/build/dsp_modmap.py), finds where the build put the table and the code (its own report: the
"PTABLE" and "BLACKPYRAMIDS_303 P:" lines of `make bus`'s log), and requires
  * the code to be octabam_module.section_build's words at that org, table in P or X as placed;
  * the table words to be bp_sect_data.PTABLE;
  * the seam (A P:0x39c / B P:0x1a2) to be `jsr >sg_entry`.

    python3 tools/ot303/octabam_image_check.py OCTABAM_CLONE BUS_LOG [IMAGE]   (IMAGE: out/mainos_bus.bin)
"""
import importlib.util, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools" / "ot303")]
import octabam_module as M  # noqa: E402

MOD = ROOT / "octabam-modules/blackpyramids-303"
SEAM = {"A": 0x39C, "B": 0x1A2}


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    clone, log = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2]).read_text()
    img_path = pathlib.Path(sys.argv[3]) if len(sys.argv) == 4 else clone / "out/mainos_bus.bin"
    sys.path.insert(0, str(clone / "tools/build"))
    import dsp_modmap
    img = img_path.read_bytes()
    spec = importlib.util.spec_from_file_location("bp_sect_data", MOD / "bp_sect_data.py")
    D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)
    text = (MOD / "bp_sect.asm").read_text()
    # the build's report, per payload in order A then B
    code = [(int(a, 16), int(b, 16)) for a, b in re.findall(r"BLACKPYRAMIDS_303 P:0x([0-9a-f]+)\.\.0x([0-9a-f]+) \(", log)]
    ptab = re.findall(r"PTABLE\s+([PX]):0x([0-9a-f]+)\.\.0x([0-9a-f]+) \(\s*\d+ words\)\s+BLACKPYRAMIDS_303", log)
    if len(code) != 2 or len(ptab) != 2:
        sys.exit(f"the log names {len(code)} code and {len(ptab)} table placements (want 2 and 2)")
    fails = 0
    for (tag, va, ln), (c0, c1), (sp, t0, _t1) in zip(dsp_modmap.payloads_of(img), code, ptab):
        mods, blob = dsp_modmap.modules(img, va, ln)
        mem = {"P": {}, "X": {}}
        for space, addr, cnt, off in mods:
            name = {0: "P", 1: "X"}.get(space)            # the loader's spaces: 0 P, 1 X, 2 Y (ab_records)
            if name:
                for i in range(cnt):
                    mem[name][addr + i] = dsp_modmap.w24(blob, off + i * 3)
        table, t0 = sp, int(t0, 16)
        s = (M.section_build(tag, text, D.SUBST, D.PTABLE, t0, "P") if table == "P"
             else M.section_build(tag, text, D.SUBST, D.PTABLE, c0, "X", at=t0))
        if table == "P" and s["code"] != c0:
            sys.exit(f"payload {tag}: the build put the code at P:{c0:x}, not straight after its P table")
        want_code = s["words"][s["code"] - s["org"]:]
        got_code = [mem["P"].get(c0 + i) for i in range(c1 - c0)]
        got_tab = [mem[table].get(t0 + i) for i in range(len(D.PTABLE))]
        seam = [mem["P"].get(SEAM[tag]), mem["P"].get(SEAM[tag] + 1)]
        ok_code, ok_tab = got_code == want_code, got_tab == list(D.PTABLE)
        ok_seam = seam == [0x0BF080, s["syms"]["sg_entry"]]
        print(f"  payload {tag}: code P:{c0:05x}..{c1:05x} {'= ours' if ok_code else 'DIFFERS'}; table {table}:{t0:05x} "
              f"{'= PTABLE' if ok_tab else 'DIFFERS'}; seam P:{SEAM[tag]:x} "
              f"{'jsr >sg_entry P:%x' % s['syms']['sg_entry'] if ok_seam else 'WRONG %s' % seam}")
        if not ok_code:
            n = next((i for i, (a, b) in enumerate(zip(got_code, want_code)) if a != b), min(len(got_code), len(want_code)))
            print(f"    first difference at P:{c0 + n:05x} (image {got_code[n] if n < len(got_code) else None}, "
                  f"ours {want_code[n] if n < len(want_code) else None})")
        fails += not (ok_code and ok_tab and ok_seam)
    print("ALL GOOD" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
