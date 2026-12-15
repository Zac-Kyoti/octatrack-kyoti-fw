#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
#
# OT-303 machine host (tools/ot303/host.asm) on the bench: both payloads' placements
# (tools/ot303/hwprobe_image.py, host=True) run on dsp56kEmu as the firmware enters the source seam
# (tools/ot303/host_probe.cpp: four tracks, two OT-303 tracks on one core playing lines with ties,
# slides and accents under moving knobs), against the integer twin. The records come from the
# ColdFire's own record.c + params.c, compiled natively. Needs the private toolchain
# (out/ot303/dsp56300_new).
#   python3 tools/ot303/host_check.py [FRAMES]
#   OT303_BASE=1 ...   the Modwerk-base form (tools/ot303/base_engine.py: no RELOC, RAWF at run time) at each org
#                      and its runtime's record.c (OT303_BASE_RUNTIME)
import os, pathlib, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools' / 'ot303'))
import hwprobe_image as H  # noqa: E402

OUT = ROOT / 'out' / 'ot303' / 'host'
VEND = H.NEW


def section(tag, how):
    """the octabam section form (octabam-modules/blackpyramids-303/bp_sect.asm, octabam_module.section_build) as the
    builder may place it: OT303_SECT = X | P (the table in X at the curve bank / in P before the code), optionally
    X:ORG / P:ORG (hex) for the first P word, ORG = A_ORG,B_ORG for a per-payload org (a built image's), and for X
    @AT (hex) for the table's X address; no SPRING records anywhere: RELOC's copy reads the table"""
    import importlib.util, octabam_module as M
    how, _, at = how.partition('@')
    table, _, org = how.partition(':')
    if ',' in org:
        org = org.split(',')['AB'.index(tag)]
    mod = ROOT / 'octabam-modules/blackpyramids-303'
    spec = importlib.util.spec_from_file_location('bp_sect_data', mod / 'bp_sect_data.py')
    D = importlib.util.module_from_spec(spec); spec.loader.exec_module(D)
    s = M.section_build(tag, (mod / 'bp_sect.asm').read_text(), D.SUBST, D.PTABLE, int(org, 16) if org else None, table,
                        at=int(at, 16) if at else None)
    where = f'X:{min(s["x"]):x}' if s['x'] else 'P'
    print(f'payload {tag}: section, table in {where}, P:{s["org"]:x} (code P:{s["code"]:x}), {len(s["words"])} P words')
    return dict(s, words=s['words'], org=s['org'])


def w24(words):
    return b''.join((w & 0xffffff).to_bytes(3, 'little') for w in words)


def main():
    global OUT
    frames = sys.argv[1] if len(sys.argv) > 1 else '20352'
    lite = H.LITE                            # the lite voice (the default): its engine against tools/ot303/lite/twin_lite.h
    psrc = ROOT / ('tools/ot303/lite/host_probe_lite.cpp' if lite else 'tools/ot303/host_probe.cpp')
    if lite:
        OUT = ROOT / 'out' / 'ot303' / 'host_lite'
    OUT.mkdir(parents=True, exist_ok=True)
    probe = OUT / 'host_probe'
    inc = [f'-I{VEND}/source', f'-I{VEND}/source/asmjit/src', f'-I{ROOT}/tools/ot303', f'-I{ROOT}/tools/ot303/lite', '-DDSP56300_DEBUGGER=0', '-DASMJIT_STATIC']
    libs = [f'{VEND}/build/source/dsp56kEmu/libdsp56kEmu.a', f'{VEND}/build/source/dsp56kBase/libdsp56kBase.a',
            f'{VEND}/build/source/asmjit/libasmjit.a']
    cf = ROOT / 'tools/ot303/cf'
    body = []                                   # (the voice's DSP constants: hwprobe_image reads them at import)
    if os.environ.get('OT303_BASE'):
        body.append('-DOT303_BASE_RUNTIME')         # the base form's record.c (base_engine.py's runtime)
    body += H.CF_DEFS                               # params.c: the lite voice's 4-sample coefficients (+ its listening switches)
    H.write_ytab(OUT / 'ytab.c')
    objs = []
    for src in (cf / 'params.c', cf / 'record.c', OUT / 'ytab.c'):
        obj = OUT / (src.stem + '.o')
        r = subprocess.run(['cc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', *body, f'-I{cf}', '-c', str(src), '-o', str(obj)],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f'{src.name} build failed:\n' + r.stderr[-3000:])
        objs.append(str(obj))
    r = subprocess.run(['c++', '-std=c++17', '-O2', '-w', *body, *inc, f'-I{cf}', str(psrc), *objs, *libs,
                        '-o', str(probe)], capture_output=True, text=True)
    if r.returncode:
        sys.exit('probe build failed:\n' + r.stderr[-3000:])
    fails = 0
    for tag in ('A', 'B'):
        if os.environ.get('OT303_BASE'):
            import base_engine
            b = base_engine.build(tag)
        elif os.environ.get('OT303_SECT'):
            b = section(tag, os.environ['OT303_SECT'])
        else:
            b = H.build(tag, host=True)
        d = OUT / tag
        d.mkdir(exist_ok=True)
        (d / 'base.txt').unlink(missing_ok=True); (d / 'y.txt').unlink(missing_ok=True)
        if os.environ.get('OT303_BASE'):
            (d / 'base.txt').write_text('1\n')
            (d / 'y.txt').write_text(''.join(f'{a:x} {v:x}\n' for a, v in sorted(b['y'].items())))   # the Y claim
        (d / 'p1.bin').write_bytes(w24(b['words'])); (d / 'p1.org').write_text(f'{b["org"]:x}\n')
        (d / 'cont.txt').write_text(f'{b["cont"]:x}\n'); (d / 'rawp.txt').write_text(f'{b["rawp"]:x}\n')
        (d / 'kp.txt').write_text(''.join(f'{f!r} {m!r}\n' for f, m in (H.KP_PTS or [])))
        (d / 'lt.txt').write_text('%r %r\n' % H.LT_CFG if H.LT_CFG else '')
        (d / 'x.txt').write_text(''.join(f'{a:x} {v:x}\n' for a, v in sorted(b['x'].items())))
        (d / 'syms.txt').write_text(''.join(f'{k} {v & 0xffffff:x} {"Y" if k in b["ysyms"] else "X"}\n'
                                            for k, v in sorted(b['syms'].items())))
        env = dict(os.environ)
        if os.environ.get('OT_PCPROF'):                 # a profile per payload: FILE.A / FILE.B
            env['OT_PCPROF'] = f"{os.environ['OT_PCPROF']}.{tag}"
        p = subprocess.run([str(probe), str(d), frames], capture_output=True, text=True, errors='replace', env=env)
        lines = [l for l in p.stdout.strip().splitlines() if '@' not in l.split(':')[0]]
        print(f'payload {tag}:\n' + ''.join(f'    {l}\n' for l in lines), end='')
        fails += p.returncode != 0
    print('ALL GOOD' if not fails else f'{fails} FAILED')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
