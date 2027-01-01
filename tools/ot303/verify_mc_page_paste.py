#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""SRC page copy / paste with BLKPYRAMD as a MACHINES client, in a built octabam image (backlog 56): the client
form has no page hooks of its own, and octabam's HOOKS paste_guard carries the page (the copy keeps the signature,
the paste asks every admit routine, then MACHINES' commit switches the track with bp_mc_change). ot_emu, BOTLI,
stock's own routines through call steps, as tools/ot303/verify_page_paste.py (the standalone's): the page copy
0x40027d38(part, track, page, midi), the undo save 0x40027d64(0x2d, ...), the paste 0x40028fc4(part, track, page,
midi), the page UNDO 0x40028f40(0x2d, ...). T2 / T6 as a WAVE track are poked (FLEX, 'W','V',1 in both copies).

  bp_third      T1 BLKPYRAMD, T2 WAVE (the Part's two): T1's page onto T5 (the other core) -> refused (0), T5 unchanged,
                one toast -- the case the client form's own hooks let through
  bp_on_flex    T1 BLKPYRAMD: its page onto T5 -> a BLKPYRAMD with T1's knobs; onto T3 (T1's core) -> refused, one toast
  flex_on_bp    T2 BLKPYRAMD: T4's FLEX page onto it -> a plain FLEX with T4's values; UNDO -> a BLKPYRAMD with its knobs
  static_on_bp  T2 BLKPYRAMD: T4's STATIC page onto it -> STATIC, no signature, its FLEX values the pre-303 ones
  undo_third    T1 BLKPYRAMD, T5 WAVE: T4's FLEX page onto T5 -> FLEX; T6 made a WAVE; UNDO on T5 (WAVE again, a third)
                -> refused (0), T5 still FLEX, one toast, HOOKS' hk_pg_refused marked for the key's guard

    python3 tools/ot303/verify_mc_page_paste.py OCTABAM_CLONE [IMAGE]   (IMAGE: the clone's out/mainos_bus.bin, a
    remix with BLACKPYRAMIDS_303 and WAVE CF beside MACHINES: remixes/test/bp-machines)"""
import os, pathlib, re, sys, tempfile, concurrent.futures as cf

HERE = pathlib.Path(__file__).resolve().parent
if len(sys.argv) not in (2, 3):
    sys.exit(__doc__)
CLONE = pathlib.Path(sys.argv[1]).resolve()
IMAGE = str(pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else CLONE / 'out/mainos_bus.bin')
os.environ['OT303_MC_CLIENT'] = '1'
sys.path.insert(0, str(HERE))
import verify_ot303 as V          # noqa: E402
import verify_one_per_core as O   # noqa: E402
V.IMAGE, V.ELF = IMAGE, str(CLONE / 'out/platform/runtime/runtime.elf')


def syms():
    """the platform link's symbols, each generated unit's file-static also under its plain name (verify_mc_client)"""
    out = V.syms()
    for k, v in list(out.items()):
        for u in ('control', 'record', 'params', 'ytab'):
            if k.startswith(u + '__') and k[len(u) + 2:] not in out:
                out[k[len(u) + 2:]] = v
    return out


S = syms()
PART, SHADOW, STRIDE = O.PART, O.SHADOW, O.STRIDE
PCOPY, PSAVE, PPASTE, PUNDO, NOTIFY = 0x40027d38, 0x40027d64, 0x40028fc4, 0x40028f40, O.NOTIFY
mk, machine = O.mk, O.machine


def wave(t):
    return [f'poke:{b + 0x22 + t:#x}=1;{b + 60 + 30 * t:#x}=0x57;{b + 61 + 30 * t:#x}=0x56;{b + 62 + 30 * t:#x}=1'
            for b in (PART, SHADOW)]


def c(a, *args):
    return f'call:{a:#x},' + ','.join(str(x) for x in args)


def dump(name):
    return f'dump:{PART:#x},{STRIDE}=@/{name}.bin;{SHADOW:#x},{STRIDE}=@/{name}_sh.bin'


SC = {
    'bp_third': [('-', mk(S, 0) + wave(1) + machine(4, 1)), (40, [dump('pre')]),
                 (50, [c(PCOPY, 0, 0, 0, 0)]), (60, [c(PSAVE, 0x2d, 0, 4, 0, 0)]), (70, [c(PPASTE, 0, 4, 0, 0)])],
    'bp_on_flex': [('-', mk(S, 0) + machine(2, 1) + machine(4, 1)), (40, [dump('pre')]),
                   (50, [c(PCOPY, 0, 0, 0, 0)]), (60, [c(PSAVE, 0x2d, 0, 4, 0, 0)]), (70, [c(PPASTE, 0, 4, 0, 0)]),
                   (200, [dump('mid')]), (250, [c(PSAVE, 0x2d, 0, 2, 0, 0)]), (260, [c(PPASTE, 0, 2, 0, 0)])],
    'flex_on_bp': [('-', [dump('pre0')] + mk(S, 1) + machine(3, 1)), (40, [dump('pre')]),
                   (50, [c(PCOPY, 0, 3, 0, 0)]), (60, [c(PSAVE, 0x2d, 0, 1, 0, 0)]), (70, [c(PPASTE, 0, 1, 0, 0)]),
                   (200, [dump('mid')]), (300, [c(PUNDO, 0x2d, 0, 1, 0, 0)])],
    'static_on_bp': [('-', [dump('pre0')] + mk(S, 1) + machine(3, 0)), (40, [dump('pre')]),
                     (50, [c(PCOPY, 0, 3, 0, 0)]), (60, [c(PSAVE, 0x2d, 0, 1, 0, 0)]), (70, [c(PPASTE, 0, 1, 0, 0)])],
    'undo_third': [('-', mk(S, 0) + wave(4) + machine(3, 1)), (40, [dump('pre')]),
                   (50, [c(PCOPY, 0, 3, 0, 0)]), (60, [c(PSAVE, 0x2d, 0, 4, 0, 0)]), (70, [c(PPASTE, 0, 4, 0, 0)]),
                   (200, [dump('mid')] + wave(5)), (300, [c(PUNDO, 0x2d, 0, 4, 0, 0)])],
}


def run(steps, frames=700):
    with tempfile.TemporaryDirectory() as td:
        args = ['--sequencer', '--internal-clock', '--frames', str(frames), '--main-level', '64']
        for fr, acts in steps:
            pk = []
            for a in acts:
                if a.startswith('poke:'):
                    pk.append(a[5:]); continue
                if pk:
                    args += ['--step', f'{fr}:poke:' + ';'.join(pk)]; pk = []
                args += ['--step', f'{fr}:' + a.replace('@', td)]
            if pk:
                args += ['--step', f'{fr}:poke:' + ';'.join(pk)]
        args += ['--watch-pc', f'{NOTIFY:#x}']
        args += ['--mem-dump', f'{PART:#x},{STRIDE}={td}/post.bin;{SHADOW:#x},{STRIDE}={td}/post_sh.bin'
                 + (f';{S["hk_pg_refused"]:#x},1={td}/refused.bin' if "hk_pg_refused" in S else '')]
        p = V.emu(IMAGE, args, td)
        got = {f[:-4]: open(os.path.join(td, f), 'rb').read() for f in os.listdir(td) if f.endswith('.bin')}
    calls = re.findall(r'call\s+: (0x[0-9a-f]+)\(\d+ args\) returned, d0 = (0x[0-9a-f]+|\d+)', p.stdout)
    hits = re.findall(r'\[\s*(\d+)\] at (0x[0-9a-f]+) ', p.stdout)
    return p, got, calls, hits


def sig(b, t, s=b'OT\x01'):
    return b[0x22 + t] == 1 and b[60 + 30 * t:63 + 30 * t] == s


def slot(b, t, m):                                   # machine m's twelve bytes (page 1 then SETUP)
    return bytes(b[0x2a + 30 * t + 6 * m:0x2a + 30 * t + 6 * m + 6]) + bytes(b[0x1da + 30 * t + 6 * m:0x1da + 30 * t + 6 * m + 6])


def track(b, t):                                     # every byte of the Part that is track t's (machine, PLAYBACK, SETUP)
    return bytes([b[0x22 + t]]) + bytes(b[0x2a + 30 * t:0x2a + 30 * t + 30]) + bytes(b[0x1da + 30 * t:0x1da + 30 * t + 30])


with cf.ThreadPoolExecutor(len(SC)) as ex:
    res = {k: f.result() for k, f in {k: ex.submit(run, v) for k, v in SC.items()}.items()}
ok = True


def check(cond, what):
    global ok
    print(f'   {"ok  " if cond else "FAIL"} {what}')
    ok &= bool(cond)


print(f'image {IMAGE}\nruntime {V.ELF}')
for k, (p, g, calls, hits) in res.items():
    toasts = len(hits)
    print(f'{k}: rc {p.returncode}; calls {calls}; toasts {toasts}')
    check(p.returncode == 0 and 'ILLEGAL' not in p.stdout, 'the run ends cleanly')
    pre, post, post_sh = g.get('pre', b''), g.get('post', b''), g.get('post_sh', b'')
    pastes = [int(r, 0) for a, r in calls if a == f'{PPASTE:#x}']
    undos = [int(r, 0) for a, r in calls if a == f'{PUNDO:#x}']
    if k == 'bp_third':
        check(sig(pre, 0) and sig(pre, 1, b'WV\x01') and not sig(pre, 4), 'set up: T1 a BLKPYRAMD, T2 a WAVE, T5 FLEX')
        check(pastes == [0], 'the paste of T1\'s page onto T5 refused (0)')
        check(track(post, 4) == track(pre, 4) and track(post_sh, 4) == track(g.get('pre_sh', b''), 4),
              'T5 unchanged, in both copies (no BLKPYRAMD signed before the store)')
        check(sig(post, 0) and sig(post, 1, b'WV\x01'), 'T1 and T2 as they were')
        check(toasts == 1, 'one toast')
    elif k == 'bp_on_flex':
        mid = g.get('mid', b'')
        check(pastes[:1] == [1] and sig(mid, 4) and slot(mid, 4, 1) == slot(pre, 0, 1),
              f'T5 (the other core) a BLKPYRAMD with T1\'s knobs {list(slot(pre, 0, 1))}')
        check(sig(g.get('mid_sh', b''), 4), '... in the SRAM copy too')
        check(pastes == [1, 0], 'the paste onto T3 (T1\'s core) refused (0)')
        check(not sig(post, 2) and slot(post, 2, 1) == slot(pre, 2, 1) and post[0x22 + 2] == pre[0x22 + 2], 'T3 unchanged')
        check(sig(post, 0) and sig(post, 4), 'T1 and T5 still BLKPYRAMD')
        check(toasts == 1, 'one toast')
    elif k == 'flex_on_bp':
        mid = g.get('mid', b'')
        check(sig(pre, 1) and not sig(pre, 3), 'set up: T2 a BLKPYRAMD, T4 not')
        check(pastes == [1], 'the paste went through (1)')
        check(not sig(mid, 1) and mid[0x22 + 1] == 1, 'after the paste T2 is a plain FLEX')
        check(slot(mid, 1, 1) == slot(pre, 3, 1), f'... with T4\'s FLEX values {list(slot(pre, 3, 1))} (got {list(slot(mid, 1, 1))})')
        check(not sig(g.get('mid_sh', b''), 1), '... in the SRAM copy too')
        check(undos and undos[-1] != 0, 'UNDO went through')
        check(sig(post, 1) and slot(post, 1, 1) == slot(pre, 1, 1), f'after UNDO T2 is a BLKPYRAMD with its own knobs {list(slot(pre, 1, 1))}')
        check(toasts == 0, 'no toast')
    elif k == 'static_on_bp':
        pre0 = g.get('pre0', b'')
        check(pastes == [1], 'the paste went through')
        check(post[0x22 + 1] == 0 and not (post[60 + 30] == ord('O') and post[61 + 30] == ord('T')), 'T2 STATIC, no signature')
        check(slot(post, 1, 0) == slot(pre, 3, 0), 'T2 has T4\'s STATIC values')
        check(slot(post, 1, 1) == slot(pre0, 1, 1), f'T2\'s FLEX values are its pre-303 ones {list(slot(pre0, 1, 1))}')
        check(toasts == 0, 'no toast')
    elif k == 'undo_third':
        mid = g.get('mid', b'')
        check(sig(pre, 0) and sig(pre, 4, b'WV\x01'), 'set up: T1 a BLKPYRAMD, T5 a WAVE')
        check(pastes == [1] and not sig(mid, 4, b'WV\x01') and mid[0x22 + 4] == 1, 'T4\'s FLEX page made T5 a plain FLEX')
        check(undos == [0], 'with T6 a WAVE since, UNDO on T5 (WAVE again: a third) refused (0)')
        check(track(post, 4) == track(mid, 4) and sig(post, 5, b'WV\x01'), 'T5 still the FLEX of the paste, T6 still a WAVE')
        check(toasts == 1, 'one toast')
        check(g.get('refused', b'\0') == b'\1', 'hk_pg_refused marked: the key would end, not paste instead')
print('ALL GOOD' if ok else 'FAILED')
sys.exit(0 if ok else 1)
