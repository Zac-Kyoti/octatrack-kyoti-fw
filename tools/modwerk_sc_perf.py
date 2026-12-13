#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""Sidechain Compressor's performance measurements for evidence/performance.json. Not hardware.

    cd <modwerk>/sdk/octabam && python3 <this repo>/tools/modwerk_sc_perf.py bench  <outdir>
    cd <modwerk>/sdk/octabam && python3 <this repo>/tools/modwerk_sc_perf.py stress <outdir> [--seconds 32] [--stock]

After RINGMOD SC's modules/ring-sc/perf.py (itself after LOFI2's and E-Verb's). Both build a private native image
(remix SIDECHAIN_COMPRESSOR + eleven stock effects, static stock, PLATE and SPRING given up), restore 18 bytes of
each payload's dispatch record that the static-stock build writes past its 64-word table (null stubs for ids
0x20-0x22, which a 32-id table does not have; the third write lands on the next record's header, so the dump
would stop there; the restored bytes are stock's: NONE's, ids 0-2's proc entries), dump both payloads, write the
key bus seed mark and counter (Y:$33dfe/$3bdfe, as the tap leaves them) into the dumps and put the user's
out/mainos_bus.bin back. They need the OS 1.40C extraction (out/raw/section_3_MAIN_OS.bin) and the patched
DSP56300 tools. Output is JSON in <outdir>; no image, dump or audio is kept.

SIDECHAIN COMPRESSOR is stock COMPRESSOR (fx id 0x18) with hooks: scdet at proc+0 (the detector reads the KEY
track), scinit at init, and two in the dispatcher, sctap (every track's audio to the key bus) and moncommit (MON).
benchmark_reverbs calls an effect's init and proc directly, so these figures hold COMPRESSOR + scdet + scinit and
not the dispatcher's two hooks (see the record's method).

bench   benchmark_reverbs.run as benchmark_stock_dsp.py runs it (one instance per core at positions 0 and 4,
        audio at X:0, 4,096 blocks of 16 frames, the null stub's peak subtracted), for SIDECHAIN COMPRESSOR on the
        private image and COMPRESSOR, SPRING REV, DARK REV and DJ EQ on the original one, through the same cases:
        fixed knobs, the moving-knob pattern and a trig split at every position 1..15. SIDECHAIN COMPRESSOR adds
        every MON (OFF, ON) x KEY (OFF, T1, T5) x key filter (off; KBAS 64 and KWID 40) setting with KGN 127, split
        and unsplit. Slots 0-6 are stock COMPRESSOR's and take its knobs (MIX 127 fixed, moving in the pattern).

stress  the load stress_project.py describes, driven straight into dsp_host: SIDECHAIN COMPRESSOR on FX1 and FX2
        of all eight tracks (eight a core); per block three LFOs (sine, triangle, square) on THRS, KGN and KWID
        and a new random value on every slot each sixteenth at 120 BPM (KEY and MON included, so keys and
        monitors switch under load); trig splits on six tracks; eight different stems; dsp_host -guard 0x4000
        -guard-shared -dirty 0x5a.
"""
import argparse
import array
import hashlib
import json
import math
import os
import pathlib
import random
import re
import struct
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace

ROOT = pathlib.Path.cwd()
os.environ.update(OCTABAM_STATIC_STOCK='1')
sys.path.insert(0, str(ROOT / 'tools'))
import toolpath  # noqa: E402,F401
import benchmark_reverbs as br  # noqa: E402
import send_probe  # noqa: E402
from remix import audition, registry, stock  # noqa: E402

SC = registry.by_key('SIDECHAIN_COMPRESSOR')
COMP = registry.by_key('COMPRESSOR')
FR, SR = 16, 44100
STOCK_EFFECTS = ('COMPRESSOR', 'SPRING REV', 'DARK REV', 'DJ EQ')
SPLITS = range(1, 16)
KEEP = ('FILTER', 'EQUALIZER', 'DJ EQ', 'PHASER', 'FLANGER', 'CHORUS', 'SPATIALIZER', 'COMB FILTER',
        'LO-FI', 'DELAY', 'DARK REV')
# The 64-word dispatch record's file offsets in each payload (stock: X:0x215, init 0..31 then proc 0..31), and
# the static-stock build's stray writes: init[32..34] and the 9 bytes after the record (proc[32..34]).
PAYLOAD = {'A': 0x400e2324, 'B': 0x400f59ef}
XTAB = {'A': 0x400e2345, 'B': 0x400f5a10}
BASE = 0x40000400


def sc_params():
    """SIDECHAIN COMPRESSOR's twelve slots as a bench sees them: COMPRESSOR's 0-6, the module's 7-11."""
    return list(COMP.params[:7]) + list(SC.params[7:12])


MOD = SimpleNamespace(key='SIDECHAIN COMPRESSOR', name='sidechain-compressor', menu=SC.menu, params=sc_params())
NAMES = [(p.name.decode() if p.name else '') for p in MOD.params]


def repair(img):
    """The image with the 18 bytes the static-stock build wrote past each dispatch table put back to stock's."""
    st = stock.STOCK_IMAGE.read_bytes()
    out = bytearray(img)
    fixed = []
    for tag, x in XTAB.items():
        for a, n in ((x + 32 * 3 - BASE, 9), (x + 64 * 3 - BASE, 9)):
            if out[a:a + n] != st[a:a + n]:
                fixed.append((tag, hex(a + BASE), out[a:a + n].hex(), st[a:a + n].hex()))
                out[a:a + n] = st[a:a + n]
    return bytes(out), fixed


def image(work):
    """(image SHA-256, {core: dump}, repaired bytes): SIDECHAIN COMPRESSOR beside eleven stock effects."""
    scratch = ROOT / 'remixes/_scperf.py'
    scratch.parent.mkdir(exist_ok=True)
    scratch.write_text('from remix.schema import Remix\n'
                       'REMIX = Remix(name="_scperf", doc="perf scratch", modules=%r,\n'
                       '              fallback="NONE", static_stock=True)\n' % ((SC.key,) + KEEP,))
    built = audition.IMAGE
    keep = built.read_bytes() if built.exists() else None
    try:
        audition._build({'REMIX': '_scperf', 'XBUS': '1', 'SPEC': '1'})
        img, fixed = repair(built.read_bytes())
        sha = hashlib.sha256(img).hexdigest()
        fixed_img = work / 'scperf.bin'
        fixed_img.write_bytes(img)
        mems = {c: live_bus(send_probe.dump_mem(fixed_img, work / f'mem_{t}.mem', t)) for c, t in ((0, 'A'), (1, 'B'))}
        for c in (0, 1):
            assert send_probe.entry_points(mems[c], 0x18) != send_probe.entry_points(mems[c], 0)
    finally:
        scratch.unlink(missing_ok=True)
        for junk in (ROOT / 'remixes/__pycache__').glob('_scperf*'):
            junk.unlink(missing_ok=True)
        if keep is not None:
            built.write_bytes(keep)
        else:
            built.unlink(missing_ok=True)
    return sha, mems, fixed


def live_bus(mem):
    """The dump with both cores' key bus seed mark ($10000) and counter (0) in Y, as the tap leaves them."""
    mem = pathlib.Path(mem)
    data = mem.read_bytes()
    end = struct.pack('<BII', 0xff, 0, 0)
    assert data.endswith(end), 'unexpected dump format'
    marks = b''.join(struct.pack('<BII', 2, a, 2) + struct.pack('<II', 0x10000, 0) for a in (0x33dfe, 0x3bdfe))
    mem.write_bytes(data[:-len(end)] + marks + end)
    return mem


def sc_knobs(stock_knobs):
    """benchmark_reverbs' knobs for MOD: COMPRESSOR's for slots 0-6, the module's for 7-11."""
    def k(mm, block=None, instance=0):
        if mm is not MOD:
            return stock_knobs(mm, block, instance)
        a = stock_knobs(COMP, block, instance)
        b = stock_knobs(SC, block, instance)
        return list(a[:7]) + list(b[7:12])
    return k


# ---- bench --------------------------------------------------------------------------------------
def bench(out):
    blocks = 4096
    with tempfile.TemporaryDirectory(prefix='sc-perf.') as tmp:
        work = pathlib.Path(tmp)
        image_sha, mems, fixed = image(work)
        stock_mems = {c: send_probe.dump_mem(stock.STOCK_IMAGE, work / f'stock_{t}.mem', t) for c, t in ((0, 'A'), (1, 'B'))}
        br.OUT = work
        inputs = [br.source(blocks, k) for k in range(2)]
        null = SimpleNamespace(key='NULL STUB', name='null', menu=SimpleNamespace(fx2_id=0),
                               params=[SimpleNamespace(default=0, active=False, name=b'', count=128)] * 12)
        stock_knobs = br.knobs
        mine = sc_knobs(stock_knobs)

        def peak(row):
            return max(c['peak_block'] for c in row['cores'])

        def mean(row):
            return max(c['mean_block'] for c in row['cores'])

        def run(m, image_mems, tag, auto=False, split=None, **kw):
            def k(mm, block=None, instance=0):
                vals = mine(mm, block, instance)
                if mm is MOD:
                    for name, v in kw.items():
                        vals[NAMES.index(name)] = v
                return vals
            br.knobs = k
            try:
                row, _ = br.run(m, [image_mems[0], image_mems[1]], tag, blocks, 2, auto, split=split, inputs=inputs,
                                positions=[0, 4], extra=('-audio', '0'))
            finally:
                br.knobs = stock_knobs
            return row

        nulls = {'sc': peak(run(null, mems, 'null_sc')), 'stock': peak(run(null, stock_mems, 'null_stock'))}
        table = []

        def case(effect, key, m, tag, auto=False, split=None, **kw):
            row = run(m, mems if key == 'sc' else stock_mems, f'{effect}_{tag}'.replace(' ', '_'), auto, split, **kw)
            table.append(dict(effect=effect, case=tag, split=split[0] if split else 0, peakBlock=peak(row),
                              perSamplePeak=round((peak(row) - nulls[key]) / 16, 2),
                              perSampleMean=round((mean(row) - nulls[key]) / 16, 2), clippedSamples=row['clipped_samples']))

        for effect in ('SIDECHAIN COMPRESSOR',) + STOCK_EFFECTS:
            m, key = (MOD, 'sc') if effect == 'SIDECHAIN COMPRESSOR' else (registry.by_key(effect), 'stock')
            case(effect, key, m, 'fixed')
            case(effect, key, m, 'moving', auto=True)
            for k in SPLITS:
                case(effect, key, m, f'moving_split{k}', auto=True, split=[k, k])
        settings = []
        for mon in (2, 3):
            for keyv in (0, 1, 5):
                for filt, kb, kw_ in (('flat', 0, 127), ('filtered', 64, 40)):
                    settings.append((f'MON{mon}_KEY{keyv}_{filt}', dict(MON=mon, KEY=keyv, KGN=127, KBAS=kb, KWID=kw_)))
        for name, kw in settings:
            case('SIDECHAIN COMPRESSOR', 'sc', MOD, name, **kw)
            for k in SPLITS:
                case('SIDECHAIN COMPRESSOR', 'sc', MOD, f'{name}_split{k}', split=[k, k], **kw)
        stock_sha = hashlib.sha256(stock.STOCK_IMAGE.read_bytes()).hexdigest()
    summary = {}
    for effect in ('SIDECHAIN COMPRESSOR',) + STOCK_EFFECTS:
        rows = [r for r in table if r['effect'] == effect]
        unsplit = [r for r in rows if not r['split']]
        summary[effect] = dict(worstUnsplit=max(r['perSamplePeak'] for r in unsplit),
                               worstWithSplits=max(r['perSamplePeak'] for r in rows),
                               worstCase=max(rows, key=lambda r: r['perSamplePeak'])['case'])
    record = dict(method=__doc__.split('bench   ')[1].split('\n\nstress')[0].replace('\n        ', ' '),
                  units='executed instructions/sample, not chip cycles', imageSha256=image_sha, stockSha256=stock_sha,
                  repairedBytes=fixed, nullPeakBlock=nulls, summary=summary, table=table)
    (out / 'bench.json').write_text(json.dumps(record, indent=1) + '\n')
    for effect, row in summary.items():
        print('%-22s worst unsplit %7.2f  with splits %7.2f %s' % (effect, row['worstUnsplit'], row['worstWithSplits'],
                                                                   row.get('worstCase', '')))
    return 0


# ---- stress -------------------------------------------------------------------------------------
STEP_BLOCKS = 345                     # a sixteenth at 120 BPM: 5,512.5 frames
TRACKS = [5, 6, 7, 8, 1, 2, 3, 4]     # dispatch order: core 0 (T5-8) first
CORE_OF = {t: (0 if t >= 5 else 1) for t in range(1, 9)}
POS_OF = {t: (t - 1) % 4 for t in range(1, 9)}
SPLIT = {1: 0, 2: 3, 3: 8, 4: 15, 5: 1, 6: 7, 7: 12, 8: 0}   # frames before the trig; 0 = no trig


def stems(n, seed):
    """Eight deterministic stereo stems of n frames (RINGMOD SC's perf.py)."""
    rnd = random.Random(seed)
    out = {}
    for t in range(1, 9):
        L, R = [0.0] * n, [0.0] * n
        kind, ph, amp, f0 = t % 8, 0.0, 0.0, 110.0
        for i in range(n):
            s = i / SR
            if kind == 0:
                beat = i % 11025
                v = (0.95 * math.sin(2 * math.pi * 55 * beat / SR) * math.exp(-beat / 2500.0)
                     + 0.6 * (rnd.random() * 2 - 1) * math.exp(-((i + 5512) % 11025) / 1200.0))
                L[i] = R[i] = 0.999 if i % 22050 == 0 else v
            elif kind == 1:
                v = sum(0.3 * math.sin(2 * math.pi * f * s) for f in (220.0, 277.18, 329.63))
                L[i], R[i] = v, -v
            elif kind == 2:
                on = (i // 4410) % 3 == 0
                L[i] = (rnd.random() * 2 - 1) * 0.9 if on else 0.0
                R[i] = (rnd.random() * 2 - 1) * 0.9 if on else 0.0
            elif kind == 3:
                ph += 2 * math.pi * 20.0 * (1000.0 ** ((s % 4.0) / 4.0)) / SR
                L[i] = R[i] = 0.8 * math.sin(ph)
            elif kind == 4:
                L[i] = 0.999 if (i // 50) % 2 else -0.999
                R[i] = -L[i]
            elif kind == 5:
                L[i] = R[i] = 0.999 if i % 16317 == 0 and s < 20 else 0.0
            elif kind == 6:
                L[i] = 0.5 * (1 if (i // 30000) % 2 else -1) + 0.2 * math.sin(2 * math.pi * 40 * s)
                R[i] = 0.2 * math.sin(2 * math.pi * 41 * s)
            else:
                k = i % 5512
                if k == 0:
                    amp, f0 = rnd.random(), 110 * 2 ** (rnd.randrange(24) / 12)
                L[i] = R[i] = amp * math.sin(2 * math.pi * f0 * k / SR) * math.exp(-k / 3000.0)
        out[t] = (L, R)
    return out


def automation(blocks, rnd, lfo_slots):
    """Per-block rows: every named slot redrawn each step, three LFOs (sine, triangle and a square) on top."""
    counts = [((p.count or 128) if p.name else 1) for p in MOD.params]
    named = [k for k, p in enumerate(MOD.params) if p.name]
    lfos = [(slot, shape, rnd.uniform(0.2, 6.0), rnd.uniform(20, 63)) for slot, shape in zip(lfo_slots, ('sine', 'tri', 'square'))]
    rows, lock = [], [p.default or 0 for p in MOD.params]
    for b in range(blocks):
        if b % STEP_BLOCKS == 0:
            for k in named:
                lock[k] = rnd.randrange(counts[k])
        v = list(lock)
        t = b * FR / SR
        for slot, shape, hz, depth in lfos:
            x = (t * hz) % 1.0
            w = (math.sin(2 * math.pi * x) if shape == 'sine' else (4 * x - 1 if x < 0.5 else 3 - 4 * x) if shape == 'tri'
                 else (1.0 if x < 0.5 else -1.0))
            v[slot] = max(0, min(counts[slot] - 1, int(round(v[slot] + depth * w))))
        rows.append(v[:12])
    return rows, len(named), lfos


def stress(out, seconds, tail=2.0, seed=20261212, on_stock=False):
    """on_stock: the same load on the original image, stock COMPRESSOR in every slot (the control for its writes)."""
    with tempfile.TemporaryDirectory(prefix='sc-stress.') as tmp:
        work = pathlib.Path(tmp)
        if on_stock:
            image_sha, fixed = hashlib.sha256(stock.STOCK_IMAGE.read_bytes()).hexdigest(), []
            mems = {c: send_probe.dump_mem(stock.STOCK_IMAGE, work / f'stock_{t}.mem', t) for c, t in ((0, 'A'), (1, 'B'))}
        else:
            image_sha, mems, fixed = image(work)
        ep = {c: send_probe.entry_points(mems[c], 0x18) for c in (0, 1)}
        pad = send_probe.WARMUP_BLOCKS * FR
        n_src = int(seconds * SR)
        blocks = -(-(pad + n_src + int(tail * SR)) // FR)
        rnd = random.Random(seed)
        audio = stems(n_src, seed)
        lfo_slots = (NAMES.index('THRS'), NAMES.index('KGN'), NAMES.index('KWID'))
        inst, raws = [], {}
        for t in TRACKS:
            L, R = audio[t]
            buf = array.array('i', [0] * (2 * blocks * FR))
            for i in range(n_src):
                buf[2 * (pad + i)] = max(-8388608, min(8388607, int(L[i] * 8388607)))
                buf[2 * (pad + i) + 1] = max(-8388608, min(8388607, int(R[i] * 8388607)))
            raws[t] = work / f'in_T{t}.raw'
            raws[t].write_bytes(buf.tobytes())
            for fx in (1, 2):
                rows, nlocked, lfos = automation(blocks, rnd, lfo_slots)
                pf = work / f'auto_T{t}_FX{fx}.csv'
                pf.write_text('\n'.join(','.join(map(str, [b, *r])) for b, r in enumerate(rows)) + '\n')
                pos, core = POS_OF[t], CORE_OF[t]
                inst.append(dict(track=t, fx=fx, core=core, alloc=2 * pos + (fx - 1), r7=1 + 3 * pos + (fx - 1),
                                 ep=ep[core], paramfile=pf, locked=nlocked,
                                 lfos=[dict(slot=NAMES[s], shape=sh, hz=round(hz, 3), depth=round(d, 1)) for s, sh, hz, d in lfos]))
        host_out = work / 'out.raw'
        cmd = [str(send_probe.HOST), '-mem', str(mems[0]), '-memB', str(mems[1]),
               '-init', ','.join('%x' % i['ep'][0] for i in inst), '-proc', ','.join('%x' % i['ep'][1] for i in inst),
               '-inst', str(len(inst)), '-core', ','.join(str(i['core']) for i in inst),
               '-alloc', ','.join(str(i['alloc']) for i in inst), '-r7', ','.join(str(i['r7']) for i in inst),
               '-audioidx', ','.join(str(i['track'] - 1) for i in inst), '-audio', '9000',
               '-in', ','.join(str(raws[i['track']]) for i in inst), '-split', ','.join(str(SPLIT[i['track']]) for i in inst),
               '-frames', str(FR), '-blocks', str(blocks), '-stereo',
               '-guard', '0x4000', '-guard-shared', '-dirty', '0x5a', '-out', str(host_out), '-meter', str(work / 'meter.txt')]
        for i in inst:
            cmd += ['-paramfile', str(i['paramfile'])]
        t0 = time.time()
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        wall = time.time() - t0
        text = r.stdout + r.stderr
        (out / ('stress_stock_host.log' if on_stock else 'stress_host.log')).write_text(text)
        strays = sorted({(sp, int(a, 16), int(b, 16)) for sp, a, b in re.findall(r'stray +inst \d+ \w+ block \d+ wrote (\w):0x([0-9a-f]+)\.\.0x([0-9a-f]+)', text)})
        guard = {int(k): (int(s), int(c)) for k, s, c in
                 re.findall(r'instance (\d+): \d+ non-zero output samples, (\d+) stray write regions, (\d+) CLOBBERING', text)}
        meter = [list(map(int, l.split())) for l in (work / 'meter.txt').read_text().split('\n') if l.strip() and not l.startswith('#')]
        per_core = {c: max(row[1 + c] for row in meter[send_probe.WARMUP_BLOCKS:]) for c in (0, 1)}
    record = dict(
        imageSha256=image_sha, onStock=on_stock, repairedBytes=fixed,
        strayRanges=sorted({'%s:$%x..$%x' % s for s in strays}) if len(strays) < 400 else ['%d ranges, Y:$%x..$%x' % (len(strays), min(s[1] for s in strays), max(s[2] for s in strays))], seconds=seconds, tailSeconds=tail, blocks=blocks, framesPerBlock=FR,
        seed=seed, layout=[{k: v for k, v in i.items() if k not in ('paramfile', 'ep')} for i in inst],
        scPerCore={str(c): sum(1 for i in inst if i['core'] == c) for c in (0, 1)},
        splits={f'T{t}': s for t, s in SPLIT.items()}, lfosPerTrack=3,
        slotsChangedPerStep=min(sum(i['locked'] for i in inst if i['track'] == t) for t in TRACKS),
        stepBlocks=STEP_BLOCKS, guard='-guard 0x4000 -guard-shared', dirty='0x5a',
        hostExit=r.returncode, hangs=text.count('HANG'),
        strayRegions=sum(s for s, _ in guard.values()), clobbers=sum(c for _, c in guard.values()),
        guardedInstances=len(guard),
        peakPerCorePerSample={str(c): round(v / FR, 1) for c, v in per_core.items()}, wallSeconds=round(wall, 1))
    (out / ('stress_stock.json' if on_stock else 'stress.json')).write_text(json.dumps(record, indent=1) + '\n')
    print(json.dumps({k: v for k, v in record.items() if k != 'layout'}, indent=1))
    if r.returncode:
        print(text[-2000:])
    return 1 if (r.returncode or record['hangs'] or record['clobbers'] or record['guardedInstances'] != 16) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', choices=('bench', 'stress'))
    ap.add_argument('out', type=pathlib.Path)
    ap.add_argument('--seconds', type=float, default=32.0)
    ap.add_argument('--stock', action='store_true', help='stress: the same load with stock COMPRESSOR on the original image')
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    return bench(out) if a.what == 'bench' else stress(out, a.seconds, on_stock=a.stock)


if __name__ == '__main__':
    sys.exit(main())
