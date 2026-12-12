#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
#
# BLACKPYRAMIDS_303 lite voice (WIP): the A/B listening pack for LITE2. Each scene rendered through the machine's path
# (tools/ot303/lite/lite_render.cpp): "cur" = the voice on the unit (BC_SCIDLE3, twin.h Engine, the ColdFire words as
# built), "lite2" = tools/ot303/lite/twin_lite.h as BC_LITE2 runs it (control path every 8 samples, the block oscillator
# with the square's edge linear inside a block, the soft attack 0.5 ms, no resonance guard: bit-exact to the DSP on the
# bench), and on the attack / guard cards "lite2_old" = LITE2 with the 1 ms attack and the guard back (the two
# listening switches off). One gain per card (the current one at -20 dBFS RMS). Clipping counts (output samples at
# full scale) for each variant print at the end. 16-bit WAVs with TPDF dither into out/bplite2/pack/clips/.
#   python3 tools/ot303/lite/lite_pack.py
import json, os, subprocess, sys, wave
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, 'out', 'bplite2', 'pack'); B = os.path.join(ROOT, 'out', 'bplite2', 'bin'); CF = os.path.join(ROOT, 'tools/ot303/cf')
FS = 44100
N8 = ['-DOT303_LITE_LOG2N=3']
VARIANTS = {            # name: (lite?, ColdFire defines)
    'cur': (False, []),
    'lite2': (True, ['-DOT303_LITE'] + N8 + ['-DOT303_ATK05', '-DOT303_NO_RESGUARD']),
    'lite2_old': (True, ['-DOT303_LITE'] + N8),
    'lite2_atk': (True, ['-DOT303_LITE'] + N8 + ['-DOT303_ATK05']),
    'lite2_nog': (True, ['-DOT303_LITE'] + N8 + ['-DOT303_NO_RESGUARD']),
}
NAMES = {'cur': 'Current (the voice on your unit)', 'lite2': 'LITE2',
         'lite2_old': 'LITE2 with the 1 ms attack and the resonance guard (as before)'}
SW = 'This card also has LITE2 with the two listening changes undone (1 ms attack, resonance guard on), so you can hear those two alone.'
EDGE = ('LITE2: the square\'s rising edge is drawn as a straight line inside each 8-sample block (16 points at 88.2 kHz) '
        'instead of through the shaper at every point; the flat parts and the falling edge are exact.')
CTL = ('LITE2: envelopes, accent, soft attack, glide, slide and the filter\'s coefficients step every 8 samples (5.5 kHz) '
       'instead of every 4 (LITE1) or every sample (current); a note\'s pitch and cutoff reach the filter up to 7 samples '
       '(0.16 ms) after its start.')
CARDS = [
 ('acid_square', 'Acid line, square', 'C2 line with accents and slides on the square wave, CUT 50, RES 105, ENV 85, VOL 99.', [EDGE, CTL], False),
 ('open_sq', 'Open filter, square', 'CUT 127 on the square wave: RES 0 for the first half, then RES 64. The open filter shows the edge most.', [EDGE], False),
 ('high_notes_sq', 'High notes, square', 'C4 and C5 lines on the square wave, CUT 110: the edge is shortest here, so the straight line matters most.', [EDGE], False),
 ('fast_env', 'Fast envelope, accents', 'Shortest DEC, ENV 127, ACCENT 127 on alternate notes, RES 110: the fastest cutoff moves.', [CTL], False),
 ('squelch_top', 'Squelch into the top', 'CUT 70, RES 118, ENV 110, ACCENT 127: the envelope throws a resonant cutoff into the top octaves.', [CTL], False),
 ('knob_jumps', 'Cutoff and env jumps', 'CUT and ENV jumping every step (as p-locks do), RES 100.', [CTL], False),
 ('slides', 'Long slides', 'SLIDE 127, slides across octaves on nearly every step, 100 BPM.', [CTL], False),
 ('stabs_attack', 'Plucked notes: the attack', 'Short eighths, CUT 45, ENV 95, DEC 25: RES 90 for the first half (the soft attack in full), then RES 108 (it fades out above 100).',
  ['LITE2: the soft attack is 0.5 ms instead of 1 ms (your listening request).', CTL], True),
 ('top_res', 'High CUT, high RES', 'The acid line at CUT 118, RES 125, ENV 30: deep in the range where the resonance guard eased RES.',
  ['LITE2: no resonance guard (your listening request): RES above 100 is no longer eased as CUT rises past the knee.'], True),
 ('sweep_res_saw', 'Resonant sweep to the top', 'One held C2 note, RES 127, ENV 0; CUT sweeps 0 to 127 and back over 10 s. The guard used to ease RES in the top part of the sweep.',
  ['LITE2: no resonance guard, so the top of the sweep rings at full RES.', CTL], True),
]
CLIP_SCENES = ['top_res', 'sweep_res_saw', 'squelch_top', 'stabs_attack', 'fast_env', 'acid_square', 'driven', 'extreme_saw', 'extreme_sq']


def build():
    os.makedirs(B, exist_ok=True)
    def run(*a): subprocess.run(a, check=True)
    yt = os.path.join(ROOT, 'out/ot303/host/ytab.c')
    run('cc', '-std=c99', '-O2', '-c', yt, '-o', os.path.join(B, 'ytab.o'))
    for v, (lite, defs) in VARIANTS.items():
        for src in ('params', 'record'):
            run('cc', '-std=c99', '-O2', *defs, f'-I{CF}', '-c', os.path.join(CF, src + '.c'), '-o', os.path.join(B, f'{src}_{v}.o'))
        run('c++', '-std=c++17', '-O2', '-w', *[d for d in defs if 'LOG2N' in d], f'-I{ROOT}/tools/ot303', f'-I{ROOT}/tools/ot303/lite', f'-I{CF}',
            os.path.join(ROOT, 'tools/ot303/lite/lite_render.cpp'), os.path.join(B, f'params_{v}.o'), os.path.join(B, f'record_{v}.o'),
            os.path.join(B, 'ytab.o'), '-o', os.path.join(B, f'render_{v}'))


def render(key, v):
    path = os.path.join(OUT, 'raw', f'{key}.{v}.f32')
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        subprocess.run([os.path.join(B, f'render_{v}'), key, 'lite' if VARIANTS[v][0] else 'cur', path], check=True, stderr=subprocess.DEVNULL)
    return np.fromfile(path, np.float32).astype(np.float64)


def main():
    build()
    import shutil; shutil.rmtree(os.path.join(OUT, 'raw'), ignore_errors=True)
    rng = np.random.default_rng(3303)
    cd = os.path.join(OUT, 'clips'); os.makedirs(cd, exist_ok=True)
    picks = []
    for key, name, text, notes, sw in CARDS:
        vs = ['cur', 'lite2'] + (['lite2_old'] if sw else [])
        xs = {v: render(key, v) for v in vs}
        g = 10 ** (-20 / 20) / np.sqrt(np.mean(xs['cur'] ** 2))
        g = min(g, 10 ** (-1 / 20) / max(np.max(np.abs(x)) for x in xs.values()))
        for v, x in xs.items():
            x = x * g; k = int(0.01 * FS); x[-k:] *= np.linspace(1, 0, k)
            pcm = np.clip(np.round(x * 32767 + (rng.random(len(x)) - rng.random(len(x)))), -32768, 32767).astype('<i2')
            with wave.open(os.path.join(cd, f'{key}-{v}.wav'), 'wb') as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes(pcm.tobytes())
        picks.append({'key': key, 'group': 'LITE2 against the current voice', 'scene': name, 'sceneText': text,
                      'seconds': round(len(xs['cur']) / FS, 1),
                      'items': [{'key': v, 'name': NAMES[v], 'file': f'clips/{key}-{v}.wav'} for v in vs],
                      'settings': ['Current: BlackPyramids as on your unit (BC_SCIDLE3).'] + notes + ([SW] if sw else []), 'note': ''})
        print(f'{key}: gain {20 * np.log10(g):+.1f} dB')
    json.dump(picks, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1)
    # clipping: output samples at full scale (|word| >= $7fff00 of $7fffff), per variant
    full = 0x7fff00 / 8388608.0
    print('\nclipping (samples at full scale, of all samples):')
    rows = {}
    for key in CLIP_SCENES:
        rows[key] = {v: int(np.sum(np.abs(render(key, v)) >= full)) for v in VARIANTS}
        print(f'  {key:14s} ' + '  '.join(f'{v} {n}' for v, n in rows[key].items()), f'(of {len(render(key, "cur"))})')
    json.dump(rows, open(os.path.join(OUT, 'clipping.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
