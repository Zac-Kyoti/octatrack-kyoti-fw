#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
#
# BLACKPYRAMIDS_303 lite voice (WIP): the A/B listening packs. Each scene rendered twice through the machine's path
# (tools/ot303/lite/lite_render.cpp): "cur" = the voice on the unit (BC_SCIDLE3, twin.h Engine, the ColdFire words as
# built), "lite" = tools/ot303/lite/twin_lite.h with the ColdFire words built -DOT303_LITE (bit-exact to the lite DSP
# engine on the bench). Both versions of a scene share one gain (the current one at -20 dBFS RMS), so levels are as
# they are. 16-bit WAVs with TPDF dither into out/bplite/pack/{a,b}/clips/, plus manifest_{a,b}.json.
#   python3 tools/ot303/lite/lite_pack.py
import json, os, subprocess, sys, wave
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, 'out', 'bplite', 'pack'); B = os.path.join(ROOT, 'out', 'bplite', 'bin'); CF = os.path.join(ROOT, 'tools/ot303/cf')
FS = 44100
PACKS = {
 'a': ('Filter, top end and resonance', [
  ('sweep_res_saw', 'Resonant sweep, saw', 'One held C2 note, RES 127, ENV 0; CUT sweeps 0 to 127 and back over 10 s. Listen to the whistle as it climbs into the top octaves.', 'sweep'),
  ('sweep_res_sq', 'Resonant sweep, square', 'The same sweep on the square wave.', 'sweep'),
  ('sweep_mid_saw', 'Sweep at RES 96', 'The same sweep at RES 96, below self-ringing.', 'sweep'),
  ('cut_sweep_line', 'Acid line, cutoff rising', 'The acid line with CUT rising 0 to 127 over 9 s at RES 100: every cutoff, with notes moving it.', 'sweep'),
  ('res_sweep_line', 'Acid line, resonance rising', 'The acid line with RES rising 0 to 127 at CUT 60: the resonance law across the range.', 'sweep'),
  ('squelch_top', 'Squelch into the top', 'CUT 70, RES 118, ENV 110, ACCENT 127: the envelope throws the cutoff into the top octaves at high resonance.', 'top'),
  ('open_saw', 'Open filter, saw', 'CUT 127: RES 0 for the first half, then RES 64. The oscillator\'s top octave and the open filter.', 'top'),
  ('open_sq', 'Open filter, square', 'The same on the square wave.', 'top'),
  ('high_notes_saw', 'High notes, saw', 'C4 and C5 lines, CUT 110: where a lower internal rate would alias first.', 'high'),
  ('high_notes_sq', 'High notes, square', 'The same on the square wave (the square aliases more than the saw at the very top).', 'high'),
 ]),
 'b': ('Movement, bass and drive', [
  ('acid_classic', 'Acid line', 'C2 line with accents and slides, CUT 45, RES 100, ENV 80, DEC 50, VOL 99 (the soft drive on).', 'move'),
  ('acid_square', 'Acid line, square', 'The same line on the square wave, CUT 50, RES 105, ENV 85.', 'move'),
  ('fast_env', 'Fast envelope, accents', 'Shortest DEC, ENV 127, ACCENT 127 on alternate notes: the fastest cutoff moves.', 'move'),
  ('slides', 'Long slides', 'SLIDE 127, slides across octaves on nearly every step, 100 BPM.', 'move'),
  ('knob_jumps', 'Cutoff and env jumps', 'CUT and ENV jumping every step (as p-locks do), RES 100: the cutoff glide.', 'move'),
  ('bass_res', 'Low bass, resonance up', 'C1 line, CUT 15, RES 120, ENV 40, VOL 99: the bottom end and the low-cutoff resonance.', 'bass'),
  ('driven', 'Driven hard', 'The acid line at VOL 127 (full soft drive), RES 110, ENV 90.', 'move'),
 ]),
}
WHAT = {
 'sweep': 'Lite: the filter runs at 88.2 kHz instead of 176.4 kHz, with coefficients refitted so its response matches: within 0.1 dB below a 3 kHz cutoff; above about 6 kHz at full RES the resonant peak sits up to about 1.4 dB lower (peak pitch within 10 cents).',
 'top': 'Lite: the 2x filter (refitted) and a 2x oscillator: the open filter\'s top octave and the BLEP edge are where it can differ (fractions of a dB above 10 kHz).',
 'high': 'Lite: the oscillator runs at 2x: for fundamentals above about 2 kHz a little more aliasing (about +1 dB at 2 kHz, +4.6 dB at 4 kHz, from a very low level).',
 'move': 'Lite: envelopes, accent, soft attack, glide, slide and the filter\'s coefficients step every 4 samples (11 kHz) instead of every sample (the amp envelope still every sample); a note\'s pitch and cutoff reach the filter up to 3 samples (68 us) after its start.',
 'bass': 'Lite: as above, and the 7.5 Hz notch computed as two simpler filters (the same response); the 0.7 Hz DC blocker in front of the filter is gone.',
}
def build():
    os.makedirs(B, exist_ok=True)
    def run(*a): subprocess.run(a, check=True)
    for d, o in (('', 'params.o'), ('-DOT303_LITE', 'params_lite.o')):
        run('cc', '-std=c99', '-O2', *( [d] if d else []), f'-I{CF}', '-c', os.path.join(CF, 'params.c'), '-o', os.path.join(B, o))
    run('cc', '-std=c99', '-O2', f'-I{CF}', '-c', os.path.join(CF, 'record.c'), '-o', os.path.join(B, 'record.o'))
    yt = os.path.join(ROOT, 'out/ot303/host/ytab.c')
    run('cc', '-std=c99', '-O2', '-c', yt, '-o', os.path.join(B, 'ytab.o'))
    for exe, po in (('lite_render', 'params.o'), ('lite_render_lite', 'params_lite.o')):
        run('c++', '-std=c++17', '-O2', '-w', f'-I{ROOT}/tools/ot303', f'-I{ROOT}/tools/ot303/lite', f'-I{CF}',
            os.path.join(ROOT, 'tools/ot303/lite/lite_render.cpp'), os.path.join(B, po), os.path.join(B, 'record.o'), os.path.join(B, 'ytab.o'), '-o', os.path.join(B, exe))
def main():
    build()
    rng = np.random.default_rng(3303)
    for pk, (title, scenes) in PACKS.items():
        cd = os.path.join(OUT, pk, 'clips'); os.makedirs(cd, exist_ok=True)
        procs = []
        for key, *_ in scenes:
            for v, exe in (('cur', 'lite_render'), ('lite', 'lite_render_lite')):
                procs.append(subprocess.Popen([os.path.join(B, exe), key, v, os.path.join(OUT, f'{key}.{v}.f32')], stderr=subprocess.DEVNULL))
        for p in procs:
            if p.wait(): sys.exit('render failed')
        picks = []
        for key, name, text, what in scenes:
            cur = np.fromfile(os.path.join(OUT, f'{key}.cur.f32'), np.float32).astype(np.float64)
            lite = np.fromfile(os.path.join(OUT, f'{key}.lite.f32'), np.float32).astype(np.float64)
            g = 10 ** (-20 / 20) / np.sqrt(np.mean(cur ** 2))
            g = min(g, 10 ** (-1 / 20) / max(np.max(np.abs(cur)), np.max(np.abs(lite))))
            for v, x in (('cur', cur), ('lite', lite)):
                x = x * g; k = int(0.01 * FS); x[-k:] *= np.linspace(1, 0, k)
                pcm = np.clip(np.round(x * 32767 + (rng.random(len(x)) - rng.random(len(x)))), -32768, 32767).astype('<i2')
                with wave.open(os.path.join(cd, f'{key}-{v}.wav'), 'wb') as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes(pcm.tobytes())
            picks.append({'key': key, 'group': title, 'scene': name, 'sceneText': text, 'seconds': round(len(cur) / FS, 1),
                          'items': [{'key': 'cur', 'name': 'Current (the voice on your unit)', 'file': f'clips/{key}-cur.wav'},
                                    {'key': 'lite', 'name': 'Lite', 'file': f'clips/{key}-lite.wav'}],
                          'settings': ['Current: BlackPyramids as on your unit (BC_SCIDLE3).', WHAT[what]], 'note': ''})
            print(f'{pk} {key}: gain {20*np.log10(g):+.1f} dB')
        json.dump(picks, open(os.path.join(OUT, f'manifest_{pk}.json'), 'w'), indent=1)
if __name__ == '__main__':
    main()
