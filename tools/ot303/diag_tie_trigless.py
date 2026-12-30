#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""Ties and slide holds in ot_emu --dsp (the author, 2026-12-14: on the unit a note's ties / slide hold dropped now and
then, always the note after the pattern's first -- a trig / queue pairing shift at the pattern wrap, fixed by pairing
each trig with the note queued for the playing step, control.c take()). BOTLI, one BLKPYRAMD track (T2 core A or T6
core B), every other track silent, playing a 16-step line. Reads
  * the ColdFire's side: every note's event and gate as sent (ot_evlog, dumped every EVERY frames), the queue counters,
    the pairing's own (stale notes dropped, wrap trigs rescued);
  * the mains (--audio-out): any stretch quieter than OT303_SIL_DB (-50) for OT303_GAP_MS or more after the first note.
    python3 tools/ot303/diag_tie_trigless.py IMAGE TRACK [FRAMES]     (the runtime's symbols: out/ot303/cf's ELF; T1-T4)
    python3 tools/ot303/diag_tie_trigless.py --audio RUN_DIR          (judge a run's capture again, with its OT303_LINE)
A gap is a release (expected) when it starts in a held note's last step and ends at the next untied note (N); any
other gap is a drop, and the exit status is 1.
Switches: OT303_LINE (N note, S note + slide trig, G trigless trig, T trigless lock, . empty), OT303_BPM, OT303_GATE,
OT303_SEQ=1 (print every event), OT303_TRACE=1 (the step handler / trig flag trace), OT303_POKE_AT='FRAME:addr=v;..|..'
(mid-run pokes: e.g. 0x800065b8 = 0 at a wrap trig forces a stray), OT_EMU_EXTRA (more ot_emu options), OT_EMU (the
emulator, default out/otemu/ot_emu: an octabam clone's out/emu/ot_emu)."""
import os, re, shutil, subprocess, sys, tempfile, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import verify_ot303 as V          # noqa: E402

EMU = os.environ.get('OT_EMU', os.path.join(ROOT, 'out', 'otemu', 'ot_emu'))
PART, B0 = V.PART, V.BANK0
# OT303_LINE: steps 0..15, N note, S note with a slide trig, G trigless trig, T trigless lock, . empty; the default
# sounds without a break (every note tied or slid into the next)
EVERY = 4000                       # frames between event-log dumps (32 entries; 10 notes a bar at 120 BPM = 5512 frames)
LINE = os.environ.get('OT303_LINE', 'NGGGNGGGNGGGNGGG')


def line(t, text=''):
    at = lambda cs: sum(1 << i for i, c in enumerate(text) if c in cs)
    out = []
    for off, val in ((0x04, at('NS')), (0x0c, at('G')), (0x14, at('T')), (0x4c, at('S'))):
        out += [f'{B0 + t * 0x91a + off + i:#x}={b:#x}' for i, b in enumerate(val.to_bytes(4, 'big'))]
    return out


def bp(t):
    D = bytearray(V.DEFAULTS)
    if os.environ.get('OT303_GATE'):                       # SETUP's GATE (knob 9)
        D[9] = int(os.environ['OT303_GATE'])
    out = [f'{PART + 0x22 + t:#x}=1'] + [f'{PART + 60 + 30 * t + i:#x}={c:#x}' for i, c in enumerate(b'OT\x01')]
    out += [f'{PART + (0x2a if k < 6 else 0x1da) + 30 * t + 6 + k % 6:#x}={v:#x}' for k, v in enumerate(D)]
    out += [f'{0x80000810 + 72 * t + 0x20 + k - 6:#x}={v:#x}' for k, v in enumerate(D) if k >= 6]
    return out


def main():
    if sys.argv[1:2] == ['--audio']:                       # judge an earlier run's capture again (its dir; OT303_LINE)
        return audio_verdict(sys.argv[2], open(os.path.join(sys.argv[2], 'emu.log')).read())
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    image, t = os.path.abspath(sys.argv[1]), int(sys.argv[2]) - 1
    if t >= 4:                                             # audio_core0.wav's mains carry tracks 1-4 only
        sys.exit('diag_tie_trigless: T5-T8 are not in the capture this reads (audio_core0.wav, tracks 1-4 only); use T1-T4')
    frames = int(sys.argv[3]) if len(sys.argv) > 3 else 30000
    S = V.syms()
    out = os.path.join(ROOT, 'out', 'ot303', 'ties', f'{os.path.basename(image)}_T{t + 1}_{LINE.replace(".", "_")}_g{os.environ.get("OT303_GATE", "")}' + os.environ.get('OT_EMU_EXTRA', '').replace(' ', '').replace('-', '_'))
    os.makedirs(out, exist_ok=True)
    pokes = bp(t) + line(t, LINE)
    for o in range(8):                                     # every other track silent: the mains are the voice
        if o != t:
            pokes += line(o)
    dumps = ';'.join(f'{S[n]:#x},{ln}={out}/{n}.bin' for n, ln in
                     (('ot_evlog', 128), ('ot_evn', 4), ('ot_strayflags', 4), ('ot_qdrops', 4), ('ot_qclears', 4),
                      ('ot_trigs', 4), ('ot_steps', 4), ('ot_trace', 512), ('ot_tracet', 512), ('ot_tracen', 4))
                     + tuple((n, 4) for n in ('ot_qskips', 'ot_rescues') if n in S))
    with tempfile.TemporaryDirectory() as td:
        card = os.path.join(td, 'card.img'); shutil.copyfile(V.CARD, card)
        args = [EMU, '--image', image, '--card', card, '--set', 'OCTABAM', '--project', 'BOTLI', '--load-ms', '20000', '--dsp', '--main-level', '64',
                '--sequencer', '--internal-clock', '--frames', str(frames), '--audio-out', os.path.join(out, 'audio'),
                '--step', '-:poke:' + ';'.join(pokes), '--mem-dump', dumps]
        if os.environ.get('OT303_POKE_AT'):
            for spec in os.environ['OT303_POKE_AT'].split('|'):
                fr, _, pk = spec.partition(':')
                args += ['--step', f'{fr}:poke:{pk}']
        args += os.environ.get('OT_EMU_EXTRA', '').split()       # e.g. '--dsp-ratio 0.5 --frame-timer'
        if os.environ.get('OT303_BPM'):                    # stock's tempo setter (tools/varispeed_emus_harness.py)
            args += ['--step', f"-:call:0x4009c708,{int(float(os.environ['OT303_BPM']) * 24)}"]
        for k in range(1, frames // EVERY + 1):            # the event log, every EVERY frames: each note's gate
            args += ['--step', f'{k * EVERY}:dump:{S["ot_evlog"]:#x},128={out}/evlog_{k}.bin;{S["ot_evn"]:#x},4={out}/evn_{k}.bin']
        p = subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=4 * 3600)
    open(os.path.join(out, 'emu.log'), 'w').write(p.stdout + p.stderr)
    if p.returncode:
        sys.exit(f'ot_emu exited {p.returncode}; log {out}/emu.log')
    rd = lambda n: open(os.path.join(out, f'{n}.bin'), 'rb').read()
    w32 = lambda b, i=0: int.from_bytes(b[4 * i:4 * i + 4], 'big')
    evn = w32(rd('ot_evn')); log = rd('ot_evlog')
    print(f'{os.path.basename(image)} T{t + 1} {LINE}: {frames} frames; notes sent {evn}, trigs {w32(rd("ot_trigs"))}, '
          f'steps {w32(rd("ot_steps"))}, stray flags {w32(rd("ot_strayflags"))}, queue drops {w32(rd("ot_qdrops"))}, '
          f'queue clears {w32(rd("ot_qclears"))}')
    if 'ot_qskips' in S:
        print(f'  step pairing: stale notes dropped {w32(rd("ot_qskips"))}, wrap trigs rescued {w32(rd("ot_rescues"))}')
    seen = {}                                              # every event by its number, from the dumps
    for k in range(1, frames // EVERY + 1):
        try:
            n, lg = w32(open(f'{out}/evn_{k}.bin', 'rb').read()), open(f'{out}/evlog_{k}.bin', 'rb').read()
        except FileNotFoundError:
            continue
        for i in range(max(0, n - 32), n):
            seen[i] = w32(lg, i & 31)
    for i in range(max(0, evn - 32), evn):
        seen[i] = w32(log, i & 31)
    missing = [i for i in range(evn) if i not in seen]
    seq = [(i, seen[i] >> 24 & 15, seen[i] & 0xffffff) for i in sorted(seen) if (seen[i] >> 28) == t]
    from collections import Counter
    print(f'  ColdFire events: {len(seq)} logged ({len(missing)} not caught by a dump); (ev, gate) counts: '
          f'{sorted(Counter((e, g) for _, e, g in seq).items())}')
    if os.environ.get('OT303_TRACE'):                      # the last 128 step-handler calls / trig flags, by frame
        tr, tt, tn = rd('ot_trace'), rd('ot_tracet'), w32(rd('ot_tracen'))
        for i in range(max(0, tn - 128), tn):
            e, f = w32(tr, i & 127), w32(tt, i & 127)
            kind, trk, a, b = e >> 28, e >> 24 & 15, e >> 16 & 255, e & 0xffff
            if trk != t: continue
            print(f'  frame {f:7d}  ' + (f'step handler: step {a:2d}{" note queued" if b & 1 else ""}' if kind == 1 else
                                         f'trig flag: took step {a if a < 0xfd else {0xff: "none (stray)", 0xfe: "none (seq not stepping)", 0xfd: "Trig Count hit"}[a]}, queue {b & 255}'))
    if os.environ.get('OT303_SEQ'):
        print('  ' + ' '.join(f'{e}:{g}' for _, e, g in seq))
    return audio_verdict(out, p.stdout + p.stderr)


def audio_verdict(out, log):
    """the mains, as tools/emu_mm_dtt_renders.py reads them: out/audio_core0.wav after the transport start"""
    m = re.search(r'transport start at frame (\d+)', log)
    wv = wave.open(os.path.join(out, 'audio_core0.wav'))
    n, ch, sw = wv.getnframes(), wv.getnchannels(), wv.getsampwidth()
    b = np.frombuffer(wv.readframes(n), dtype=np.uint8).reshape(n, ch, sw)
    x = b[:, :, 0].astype(np.int32) | (b[:, :, 1].astype(np.int32) << 8) | (b[:, :, 2].astype(np.int32) << 16)
    x = np.where(x >= 1 << 23, x - (1 << 24), x).astype(np.float64) / (1 << 23)
    start = int(m.group(1)) if m else 0
    y = np.abs(x[start:, 2:6]).max(axis=1)
    win = 88                                                   # 2 ms
    lev = np.array([y[i:i + win].max() for i in range(0, len(y) - win, win)])
    loud = np.nonzero(lev > 10 ** (-30 / 20))[0]
    if not len(loud):
        print('  audio: the voice never sounded'); return 1
    first = loud[0]
    quiet = np.nonzero(lev[first:] < 10 ** (float(os.environ.get('OT303_SIL_DB', '-50')) / 20))[0]
    runs, cur = [], None
    for q in quiet:
        if cur and q == cur[1] + 1: cur[1] = q
        else:
            if cur: runs.append(cur)
            cur = [q, q]
    if cur: runs.append(cur)
    tail = len(lev) - first
    runs = [r for r in runs if r[1] < tail - 1]                # not the run that reaches the capture's end
    runs = [r for r in runs if (r[1] - r[0] + 1) * 2 >= float(os.environ.get('OT303_GAP_MS', '0'))]
    # Which gaps are faults: a note held by ties / slides (its span, up to the next N) sounds until its LAST step,
    # then releases with that step's gate; the release may stay silent until the next N. A gap that starts before
    # the span's last step, or one that ends before the next note, is a drop. The step length comes from the audio:
    # the level pattern repeats every p steps, p the line's own period (no tempo is read from the emulator).
    drops, releases = list(runs), []
    starts = [i for i, c in enumerate(LINE) if c == 'N']
    if runs and starts:
        p = next(k for k in range(1, 17) if 16 % k == 0 and LINE == (LINE[:k] * (16 // k))[:16])
        on = (lev[first:] > 10 ** (-30 / 20)).astype(np.float64)
        on -= on.mean()
        lags = range(int(0.05 * p * 500), min(len(on) // 2, int(1.0 * p * 500) + 1))   # 2 ms windows: 50..1000 ms a step
        best = max(lags, key=lambda L: float(np.dot(on[:-L], on[L:])))
        step = best / p                                            # windows a step
        n0 = starts[0]                                             # the first sound is the line's first N
        spans = []                                                 # (first step, last held step, next N) per N
        for k in range(len(on) // max(1, int(16 * step)) + 2):
            for j, s in enumerate(starts):
                nxt = starts[j + 1] if j + 1 < len(starts) else starts[0] + 16
                last = s
                for q in range(s + 1, nxt):
                    if LINE[q % 16] in 'TGS':
                        last = q
                    else:
                        break
                spans.append((16 * k + s - n0, 16 * k + last - n0, 16 * k + nxt - n0))
        tol = 2                                                    # windows (4 ms)
        drops = []
        for a, c in runs:
            sp = next((x for x in spans if x[0] * step - tol <= a < x[2] * step - tol), None)
            ok = sp is not None and a >= sp[1] * step - tol and abs((c + 1) - sp[2] * step) <= tol + 1
            (releases if ok else drops).append((a, c))
        print(f'  audio: step {step * 2:.1f} ms (the level repeats every {p} steps)')
    print(f'  audio: first sound {(start + first * win) / 44100:.3f} s; {len(runs)} gap(s) after it: '
          f'{len(releases)} release(s) before an untied note (expected), {len(drops)} drop(s)'
          + ''.join(f'\n    DROP at {(start + (first + a) * win) / 44100:.3f} s, {(c - a + 1) * 2} ms' for a, c in drops[:20]))
    return 1 if drops else 0


if __name__ == '__main__':
    sys.exit(main())
