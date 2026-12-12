#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
#
# OT-303 on the DSP: one payload's words and addresses (no image I/O), for either wrapper:
#   the hardware probe (tools/ot303/hwprobe.asm; tools/build_ot303_hwprobe.py, bench hwprobe_check.py)
#   the machine's host (tools/ot303/host.asm, host=True; tools/build_blackpyramids_303.py, bench host_check.py)
#
# Placement (both payloads; reference/handoffs/OT303_SCOPE.md §11-12, REPITCH Session 112's census):
#   P  SPRING REV's module, its first 1,028 words (engine + wrapper, one piece); the builder moves
#      DARK REV's 35-word helper from inside it to its last 35 words (octabam ANALOG BD's layout)
#   X  SPRING's five X records, unread by stock at runtime: run 1 (3 x 72) = the engine's X block
#      and the wrapper's words, loaded ready; run 2 (116 + 384) = b0 and kp (the slopes are built)
#   Y  $7a5..$feb, never touched by stock: the tanh table at the bottom (cleared: the square is
#      cost-only in this probe), the coefficient table above $800 (octabam: absolute scratch at
#      $800 or above), the Y state block
import os, pathlib, re, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'ot303'))
import dsp_xasm  # noqa: E402
import asm_macros  # noqa: E402

# the private toolchain (octabam's 4 Oct 2026 dsp_asm: ALU + two parallel moves, X:R / R:Y)
NEW = ROOT / 'out' / 'ot303' / 'dsp56300_new'
dsp_xasm.DSP_ASM = NEW / 'build/source/dsp_host/dsp_asm'
dsp_xasm.DSP_DIS = NEW / 'build/source/disassemble/dsp56kDisassemble'

PAYLOAD = {
    # xd: the run-time X block sits xd words BELOW the loader's copy (hq_reloc moves it on the first
    # call). Payload A = core 0, the only core running ESAI DMA (X:$8000-$833f, boot P:$3001d); its
    # engine block moves out of that memory block to X:$3224.. (Analog BD's free region $2840-$3940).
    # DIAG13: run 1 (the engine's X working set, 216 words) runs at X:$7b24 on both cores, in stock's
    # unreferenced X:$7a92-$7fff (a partition no DMA touches); run 2 (b0/kp, read only while the
    # tables build) stays in SPRING's records. xd = the loader's copy minus the run-time address.
    'A': dict(org=0x1252, djeq_proc=0x1d7d, xd=0x0e80, seam=0x39c, cont=0x426, rawp=1,
              xrun1=((0x89a4, 72), (0x89ec, 72), (0x8a34, 72)), xrun2=((0x8afc, 116), (0x8b70, 384))),
    'B': dict(org=0x1012, djeq_proc=0x1b3d, xd=0x0940, seam=0x1a2, cont=0x221, rawp=0,
              xrun1=((0x8464, 72), (0x84ac, 72), (0x84f4, 72)), xrun2=((0x85bc, 116), (0x8630, 384))),
}
SPRING_N, DARK_N = 1063, 35     # SPRING's P module; DARK REV's helper (moved to its end)
CODE_N = SPRING_N - DARK_N
YS, TH, LT = 0xf40, 0x7a5, 0xba7  # Y: TH $7a5..$ba6 (the square's, cleared), LT $ba7..$f02, state $f40..$feb

# the riff: the Hot scene (voice_study `twin hot`), its host words at the first bar's events
HOST = dict(CS=0x000c62, C2=0x7fce80, L0_16=0x08c434, ES8=0x4e4ffe, RS=0x7fffff, AG_8=0x000000,
            BG=0x787878, SC=0x4026e7)
# the machine's level: SC (Open303's volume, the ampScaler) 0.89 = +5 dB over the riff's 0.501 -- every
# twin scene peaks below full scale (Hot -0.8 dBFS; the user found DIAG14's -6 dBFS too quiet)
SC_HOST = 0x71eb85
# MT9 (listening pack round 9, the user's picks): the soft attack, the main envelope smoothed with
# tau 1 ms (Open303's rc1), and the output drive tanh(1.68 y) (+4.5 dB into the soft clip). Since MT10
# only start values: the record rewrites both every frame (from RES and VOL, tools/ot303/cf/params.c)
import math
FB_HZ = 350.0                       # the machine's feedback high-pass (MT14; Open303 150)
# the voice's DSP constants (tools/ot303/cf/body_dsp.json, from tools/ot303/body/gen_body.py; use_body() sets them at
# import, for the machine's host payloads; None = the twin's own constants, as the hardware-probe payloads keep)
HP1_HZ = None                       # the pre-filter high-pass (twin: 44.486 Hz)
DECL_HZ = None                      # Open303's amp declicker low-pass (twin: 200 Hz)
HP2_HZ = None                       # the post-filter high-pass (twin: 24.167 Hz)
C2_MS = None                        # the accent RC's time constant, ms (twin: C2 0x7fce80)
KP_PTS = None                       # the resonance law: the kp table x m(fc), m linear in log fc between (Hz, m) points
LT_CFG = None                       # the cutoff table: (floor Hz, entries an octave) (twin: 200 Hz, 32; twin.h set_lt)


def use_body(path=None):
    """the voice's DSP constants (tools/ot303/body/gen_body.py writes tools/ot303/cf/body_dsp.json)"""
    global FB_HZ, HP1_HZ, HP2_HZ, C2_MS, KP_PTS, LT_CFG
    import json
    j = json.load(open(path or ROOT / 'tools' / 'ot303' / 'cf' / 'body_dsp.json'))
    FB_HZ, HP1_HZ, HP2_HZ, C2_MS, KP_PTS = j['fb_hz'], j['hp1_hz'], j['hp2_hz'], j['c2_ms'], [tuple(p) for p in j['kp_pts']]
    LT_CFG = (j['lt_base'], j['lt_spo']) if 'lt_base' in j else None
    return j


def kp_mult(hz):
    """tools/ot303/body/bp_render.cpp kpMult: m(fc), held outside the points"""
    l = math.log(hz)
    if l <= math.log(KP_PTS[0][0]):
        return KP_PTS[0][1]
    if l >= math.log(KP_PTS[-1][0]):
        return KP_PTS[-1][1]
    for (f0, m0), (f1, m1) in zip(KP_PTS, KP_PTS[1:]):
        if l <= math.log(f1):
            a, b = math.log(f0), math.log(f1)
            return m0 + (m1 - m0) * (l - a) / (b - a)
    return 1.0


def lround(v):
    """C's lround (half away from zero), saturated to a word"""
    v = max(-8388608.0, min(8388607.0, v))
    return int(math.floor(abs(v) + 0.5)) * (1 if v >= 0 else -1)


def q23f(v):
    """twin.h q23: round to 2^-23, saturate"""
    return max(-0x800000, min(0x7fffff, int(round(v * 8388608.0)))) & 0xffffff


GLDW = q23f(1.0 - math.exp(-1.0 / 44.1))   # MT15: the glide's gain a sample (tau 1 ms)
# The voice (FINAL 2026-12-11, the author): the lite voice (tools/ot303/lite/: the 2x ladder, the control path every 8
# samples, the block oscillator; twin tools/ot303/lite/twin_lite.h) with its settled options: the soft attack 0.5 ms
# following the note (OT303_ATK05), no resonance guard (OT303_NO_RESGUARD), the control path every 8 (OT303_LITE_N=8).
# OT303_HEAVY=1 builds the studio "heavy" voice instead (WIP, reference/BLACKPYRAMIDS_303_HEAVY_VOICE_ROADMAP.md): the
# 4x voice (the 4x ladder, the tanh square, every sample) with the best of the lite work, OT303_BEST: the soft attack
# following the note (ATK05), no resonance guard, the square's falling edge after the shaper and the round-4 words
# (R4F: the blends' level, the top-note tamer), the C6 range and the minimum gate (cf/). OT303_BEST=0 leaves the earlier
# 4x voice (the Modwerk form's, tools/ot303/base_engine.py). Each switch below can still be set to 0 / 1 by hand (A/B
# images); unset, it takes the default of the voice being built.
HEAVY = os.environ.get('OT303_HEAVY') == '1'
# OT303_MIXED=1 (an A/B test image only, the author's: no load guard or Part logic needed): payload A (tracks 5-8) the
# lite voice, payload B (tracks 1-4) the 4x voice (with OT303_BEST, the heavy voice); the ColdFire picks its words and
# tables per track (OT303_MIXED in cf/)
MIXED = os.environ.get('OT303_MIXED') == '1'
BEST = (HEAVY or MIXED) and os.environ.get('OT303_BEST', '1') == '1'


def _sw(name, lite_default):
    return os.environ.get(name, '1' if lite_default and (BEST or not HEAVY) else '0') == '1'


LITE = os.environ.get('OT303_LITE', '0' if HEAVY else '1') == '1'
# OT303_R4F=1 (WIP, round 4 on the 4x voice): its square's falling edge BLEP'd after the shaper (r4f_engine), and the
# ColdFire's round-4 words for its tracks too (params.c ot_params_lite_pitch: the top-note tamer, the blends' level)
R4F = os.environ.get('OT303_R4F', '1' if BEST else '0') == '1'
LITE_ASM = ROOT / 'tools' / 'ot303' / 'lite' / 'ot303_engine_lite.asm'
# OT303_ATK05: the soft attack 0.5 ms (following the note on the lite voice, params.c); OT303_NO_RESGUARD: RES above 100
# no longer eased as CUT rises past the knee (record.c). ColdFire only.
ATK05, NO_RESGUARD = _sw('OT303_ATK05', True), _sw('OT303_NO_RESGUARD', True)
LITE_N8 = os.environ.get('OT303_LITE_N', '4' if HEAVY else '8') == '8'
CF_DEFS = ((['-DOT303_LITE'] if LITE and not MIXED else []) + (['-DOT303_MIXED'] if MIXED else []) + (['-DOT303_ATK05'] if ATK05 else [])
           + (['-DOT303_NO_RESGUARD'] if NO_RESGUARD else [])
           + (['-DOT303_LITE_LOG2N=3'] if LITE_N8 else [])
           + (['-DOT303_R4F'] if R4F else []) + (['-DOT303_BEST'] if BEST else [])
           + (['-DOT303_TIEDIAG'] if os.environ.get('OT303_TIEDIAG') == '1' else []))   # the 2026-12-14 tie diagnostic (control.c)


def _sx(v):
    v &= 0xffffff
    return v - 0x1000000 if v & 0x800000 else v


def _mpyr(a, b):
    """twin.h str(mpy(a, b)): the fractional product, convergent rounding, the store's limit"""
    acc = (_sx(a) * _sx(b)) << 1
    lo, hi = acc & 0xffffff, acc >> 24
    if lo > 0x800000 or (lo == 0x800000 and hi & 1):
        hi += 1
    return max(-0x800000, min(0x7fffff, hi))


LITE_LOG2N = 3 if LITE_N8 else 2   # the control path every 8 samples (OT303_LITE_N=4: every 4)


def lite_pow4(c):
    """twin_lite.h pow4: c^N, each product rounded"""
    for _ in range(LITE_LOG2N):
        c = _mpyr(c, c)
    return c & 0xffffff


def lite_ctl4(g):
    """twin_lite.h ctl4: 1 - (1 - g)^4, both differences stored (limited)"""
    om = min(0x800000 - _sx(g), 0x7fffff)
    return min(0x800000 - _sx(lite_pow4(om)), 0x7fffff) & 0xffffff


LITE_EDGE_G = 0.7                       # the lite square's hard clip: th = sat(0.7 x), x the tanh's argument (twin_lite.h)


def lite_square_words(T):
    """S70H, KC (twin_lite.h initLite): the hard clip's u / 2^8 = S70H (s + KC), u = 0.7 x = 0.7 * 128 (S70 s + C437) at the
    lower notes; KC = C437 / S70 (the edge's place). Above ~A5 the ColdFire sends a smaller S70H per note (params.c lite_s70h)"""
    h = LITE_EDGE_G / 2.0
    s70h, c437h = q23f(h * (_sx(T['S70']) / 8388608.0)), q23f(h * (_sx(T['C437']) / 8388608.0))
    return s70h, round(c437h * 8388608 / s70h) & 0xffffff


def lite_tune():
    """tools/ot303/cf/lite_tune.h's square words (tools/ot303/lite/gen_lite_tune.py): S70H, S70HMIN, KC"""
    src = (ROOT / 'tools/ot303/cf/lite_tune.h').read_text()
    return tuple(int(re.search(rf'#define {n} \((-?\d+)\)', src).group(1)) for n in ('OT_LITE_S70H', 'OT_LITE_S70HMIN', 'OT_LITE_KC'))


def lite_square_clamps(T):
    """the square's clamps (twin_lite.h usat: u = st((S70H s + C437H) << 8)): the least s with u $7fffff, the greatest with
    u -$800000, and th at each (the clamp itself) -- the lite engine's clamped fast path"""
    s70h, kc = (_sx(v) for v in lite_square_words(T))
    t70, s70h, tkc = lite_tune()
    assert (t70, tkc) == (_sx(lite_square_words(T)[0]), kc), 'lite_tune.h is stale: OT303_LITE=1 python3 tools/ot303/lite/gen_lite_tune.py'
    # the widest edge (the highest note's S70H): every note's clip is saturated outside it

    def u(sv):
        acc = ((s70h * sv) << 1) + ((s70h * kc) << 1)
        hi = (acc << 8) >> 24
        return max(-0x800000, min(0x7fffff, hi))

    def bsearch(pred):                  # the least s in [-2^23, 2^23) with pred(s) (pred monotonic, false then true)
        lo, hi = -0x800000, 0x7fffff
        while lo < hi:
            mid = (lo + hi) // 2
            if pred(mid):
                hi = mid
            else:
                lo = mid + 1
        return lo
    shi = bsearch(lambda sv: u(sv) == 0x7fffff)
    slo = bsearch(lambda sv: u(sv) > -0x800000) - 1
    assert u(shi) == 0x7fffff and u(shi - 1) < 0x7fffff and u(slo) == -0x800000 and u(slo + 1) > -0x800000
    return shi & 0xffffff, slo & 0xffffff, 0x7fffff, 0x800000


def lite_table():
    """the lite voice's Y table (tools/ot303/lite/lite_tables.h): 54 entries x 7 (value, slope) pairs, row by row"""
    t = (ROOT / 'tools' / 'ot303' / 'lite' / 'lite_tables.h').read_text()
    body = t[t.index('LITE_T['):]
    rows = re.findall(r'\{([^{}]*)\}', body)
    words = [int(v) for r in rows for v in r.split(',') if v.strip()]
    assert len(words) == 54 * 14, len(words)
    return words
RC1W = round(math.exp(-1.0 / (0.001 * 44100.0)) * 8388608)
GD8 = round(1.68 / 8.0 * 8388608)
VARS = [  # C_MEG M_AMP AG8 AGFM K8
    (0x7ffc49, 0x7fff65, 0x100000, 0xffffff, 0x473333),   # accent, gate on
    (0x7ffc49, 0x7ff125, 0x100000, 0xffffff, 0x000000),   # accent, gate off
    (0x7fff81, 0x7fff65, 0x000000, 0x000000, 0x073333),   # normal, gate on
    (0x7fff81, 0x7d2153, 0x000000, 0x000000, 0x000000),   # normal, gate off
]
TRIG = (0x4001db, 0x925661, 0x40003f, 0x680c27)            # M48 hi, lo: accent, normal
AMPT = 0x40004e
SAW = (0xc00000, 0x000000, 0x000000, 0x000000)            # W1 W2 W3 SQ
SQUARE = (0x000000, 0x200000, 0xfe0078, 0x000001)
REST, ACC = 1 << 23, 1 << 22
PATTERN = [ACC | 0x184d, REST, 0x3099, REST, ACC | 0x1ce6, 0x184d, 0x2469, 0x184d,
           ACC | 0x184d, 0x2b4c, 0x184d, 0x15a6, ACC | 0x184d, REST, 0x184d, ACC | 0x2070]
STEP, GATE = 5088, 2544          # samples: a 16th at 130 BPM, 50 % gate (EVC reload is GATE)


# the machine's continuous X words, in the record's order (host.asm CDST; tools/ot303/cf/record.c)
CONT_X = ('CS', 'ES8T', 'RS', 'BG', 'SC', 'SQ', 'W1', 'W1A', 'W2', 'W3', 'RC1W', 'GD8')


def yimage(T, S):
    """the machine's Y image, YBEG..YEND (host.asm): what the ColdFire streams to the DSP. The tanh
    table (value, slope pairs), the coefficient table (b0, its slope, kp/64, its slope), the state
    block (zero but the 15-tap's odd taps, twice); the rest zero. The twin's tables word for word."""
    beg, end = S['YBEG'], S['YEND']
    y = [0] * (end - beg)

    def put(a, v):
        y[a - beg] = v & 0xffffff
    th = [((v ^ 0x800000) - 0x800000) for v in T['TH']]
    assert len(th) == 513
    for i in range(513):
        put(S['TH'] + 2 * i, th[i]); put(S['TH'] + 2 * i + 1, th[i + 1] - th[i] if i < 512 else 0)
    if LITE:
        for i, v in enumerate(lite_table()):
            put(S['LT'] + i, v)
        return y
    b0 = [((v ^ 0x800000) - 0x800000) for v in T['B0']]
    kp = [((v ^ 0x800000) - 0x800000) for v in T['KP']]
    for i in range(215):
        put(S['LT'] + 4 * i, b0[i]); put(S['LT'] + 4 * i + 1, b0[i + 1] - b0[i] if i < 214 else 0)
        put(S['LT'] + 4 * i + 2, kp[i]); put(S['LT'] + 4 * i + 3, kp[i + 1] - kp[i] if i < 214 else 0)
    for i, v in enumerate(T['HB1C'] + T['HB1C']):
        put(S['HB1C'] + i, v)
    return y


def write_ytab(path):
    """the Y image as C (tools/ot303/cf/record.h: ot_ybeg, ot_ylen, ot_ytab_pk), for the ColdFire runtime
    and the bench; both payloads' images are the same. Each word is stored as the record long that
    carries it (record.c pk(): bits 23-8 to the high half, 7-0 to the low byte), so the runtime copies
    a table chunk instead of packing every word of it every frame."""
    a, b = build('A', host=True), build('B', host=True)

    def table(sfx, d):
        y = d['y']
        pk = [((v & 0xffff00) << 8) | (v & 0xff) for v in (w & 0xffffff for w in y)]
        rows = ',\n'.join('    ' + ', '.join(f'0x{v:08x}' for v in pk[i:i + 8]) for i in range(0, len(pk), 8))
        return (f'const uint32_t ot_ybeg{sfx} = 0x{d["syms"]["YBEG"]:x}, ot_ylen{sfx} = {len(y)};\n'
                f'const uint32_t ot_ytab_pk{sfx}[{len(y)}] = {{\n{rows}\n}};\n')
    head = ('/* generated by tools/ot303/hwprobe_image.py write_ytab: the OT-303 voice\'s Y image, packed */\n'
            '#include <stdint.h>\n')
    if MIXED:                           # the A/B test image: B's (the voice) and A's (the lite voice, _l)
        pathlib.Path(path).write_text(head + table('', b) + table('_l', a))
        return b['y']
    assert a['y'] == b['y'] and a['syms']['YBEG'] == b['syms']['YBEG']
    pathlib.Path(path).write_text(head + table('', a))
    return a['y']


def twin_constants(host=False):
    exe = ROOT / 'out' / 'ot303' / 'twin_dump'
    src = ROOT / 'tools' / 'ot303' / 'twin_dump.cpp'
    if not exe.exists() or exe.stat().st_mtime < max(src.stat().st_mtime, (ROOT / 'tools/ot303/twin.h').stat().st_mtime):
        subprocess.run(['c++', '-std=c++17', '-O1', '-w', f'-I{ROOT}/tools/ot303', str(src), '-o', str(exe)], check=True)
    out = {}
    env = dict(os.environ, OT_LT='%r %r' % LT_CFG) if (host and LT_CFG) else None   # the voice's cutoff table: host only
    for line in subprocess.run([str(exe)], capture_output=True, text=True, check=True, env=env).stdout.splitlines():
        f = line.split()
        v = [int(x, 16) for x in f[1:]]
        out[f[0]] = v if len(v) > 1 else v[0]
    return out


def source(tag, host=False, wrap=None, lay=None):
    """`wrap`, `lay`: the wrapper's text and layout instead of host.asm's / the payload's (tools/ot303/base_engine.py, the
    Modwerk-base form); the card builds pass neither"""
    d = PAYLOAD[tag]
    xd = d['xd']
    xb = d['xrun1'][0][0] + 0x1c - xd
    assert xb % 64 == 0 and xd % 64 == 0, f'payload {tag}: X block {xb:x} not 64-aligned'
    if xd:
        assert 0x7b08 <= xb - 0x1c and xb - 0x1c + 216 <= 0x8000, 'run 1 outside X:$7b00-$7fff'
    eng = (LITE_ASM if LITE else ROOT / 'tools/ot303/ot303_engine.asm').read_text()
    if R4F and not LITE:
        eng = r4f_engine(eng)
    if LITE and not host:
        raise ValueError('OT303_LITE: the machine\'s host payloads only')
    if not host:                        # the hardware probe: without MT9's soft attack and drive, MT15's glide
        eng = re.sub(r'^(SOFTATK|ODRIVE|GLIDE)(\s+)macro\n.*?^\s+endm\n', r'\1\2macro\n        endm\n', eng, flags=re.M | re.S)
        eng = re.sub(r'^(MLIN)(\s+)macro\n.*?^\s+endm\n', 'MLIN macro\n' + ''.join(f'        move    #>$ffffff,m{i}\n' for i in range(8))
                     + '        endm\n', eng, flags=re.M | re.S)
    if wrap is None:
        wrap = (ROOT / 'tools/ot303' / ('host.asm' if host else 'hwprobe.asm')).read_text()
    if LITE:                            # the lite engine's X walker starts with M_AMP, K8; its Y walker with AMP2
        for name, old, new in (('N_MAMP', '$34', '$40'), ('N_K8', '$33', '$3f'), ('E_AMP2', '8', '$10')):
            wrap, n = re.subn(rf'^({name}\s+equ\s+){re.escape(old)}\b', rf'\g<1>{new}', wrap, flags=re.M)
            assert n == 1, name
        # and its Y control block in the control step's order (L0_16 first)
        for name, old, new in (('E_INCT', '0', '1'), ('E_S48H', '1', '2'), ('E_S48L', '2', '3'), ('E_M48H', '3', '4'),
                               ('E_M48L', '4', '5')):
            wrap, n = re.subn(rf'^({name}\s+equ\s+){re.escape(old)}\b', rf'\g<1>{new}', wrap, flags=re.M)
            assert n == 1, name
    if not d['rawp']:                   # host.asm's raw-path test is payload A's alone
        wrap = re.sub(r'^(RAWCHK)(\s+)macro\n.*?^\s+endm\n', r'\1\2macro\n        endm\n', wrap, flags=re.M | re.S)
    lay = dict(XD=xd, NXD=(-xd) & 0xffffff, CONT=d['cont'], RAWP=d['rawp']) if lay is None else lay
    if not host:
        lay['R2'] = d['xrun2'][0][0]
    if LITE:                            # the square's clamps as immediates (twin constants)
        T0 = twin_constants(host)
        sq = dict(zip(('SQHIV', 'SQLOV', 'SQTPV', 'SQTNV'), lite_square_clamps(T0)))
        sq.update(LITEM=(1 << LITE_LOG2N) - 1, LITEL=LITE_LOG2N, LITEA=LITE_LOG2N + 1)   # the control block's length
        src = asm_macros.layout(eng, XB=xb, YS=YS, LT=LT, TH=TH, **sq) + asm_macros.layout(wrap, **lay)
    else:
        src = asm_macros.layout(eng, XB=xb, YS=YS, LT=LT, TH=TH) + asm_macros.layout(wrap, **lay)
    return src, asm_macros.yspace(eng)


def r4f_engine(eng):
    """OT303_R4F: the 4x engine's square shaped from its plain phase, its BLEP added after the tanh (twin.h, OT303_R4F):
    the steep shaper no longer sharpens the BLEP'd falling edge back into a naive step. zblep returns the correction
    alone (b; 0 when none) and keeps a; the saw's callers add it"""
    def sub(old, new, n=1):
        nonlocal eng
        assert eng.count(old) == n, (old[:60], eng.count(old))
        eng = eng.replace(old, new)
    sub("""        cmp     x0,b
        ble     zblb
        rts
""", """        cmp     x0,b
        ble     zblb
        clr     b
        rts
""")
    for sign in ('', '-'):
        sub(f"""        mpy     {sign}y0,y0,b
        add     a,b
        move    b,x1
        move    x1,a
        rts
""", f"""        mpy     {sign}y0,y0,b
        rts
""")
    sub("""        bsr     zblep
        move    a,y0
        mpy     y1,y0,b""", """        bsr     zblep
        add     b,a
        move    a,y0
        mpy     y1,y0,b""")
    sub("""        bsr     zblep
        move    a1,n6                                           ; the saw""", """        bsr     zblep
        add     b,a
        move    a1,n6                                           ; the saw""")
    sub("""        bsr     zblep
        move    a1,y0
        move    x:>S70,x1""", """        bsr     zblep                   ; b: the square's BLEP (a: its plain phase, kept)
        move    b,y1
        move    a1,y0
        move    x:>S70,x1""")
    sub("""        mpy     y0,x0,a
        add     x1,a
        move    a,y0                    ; tanh""", """        mpy     y0,x0,a
        add     x1,a
        add     y1,a
        move    a,y0                    ; tanh + the BLEP""")
    return eng


def labels_ok(src):
    """dsp_asm substitutes a label inside a longer one: refuse any label that prefixes another"""
    labs = re.findall(r'^([A-Za-z_][A-Za-z0-9_]*):', src, flags=re.M)
    bad = [(a, b) for a in labs for b in labs if a != b and b.startswith(a)]
    if bad:
        raise ValueError(f'label prefixes another: {bad[:5]}')


def build(tag, host=False, org=None):
    """OT303_MIXED: payload A built as the lite voice, B as the voice"""
    global LITE
    if not MIXED:
        return _build(tag, host, org)
    keep, LITE = LITE, tag == 'A'
    try:
        return _build(tag, host, org)
    finally:
        LITE = keep


def _build(tag, host=False, org=None):
    """-> dict(org, words, syms, ysyms, p2=(addr, words), x={addr: word}). `org`: another first P word
    (a combined image's placement, tools/build_kyoti.py --clyps-bp); None = the payload's own"""
    d = PAYLOAD[tag] if org is None else dict(PAYLOAD[tag], org=org)
    src, ysyms = source(tag, host)
    src = asm_macros.expand(src)
    labels_ok(src)
    words, syms = dsp_xasm.assemble(src, d['org'], short_branches=dsp_xasm.STOCK_SHORT)  # one-word branches where they reach (stock's ops only)
    if len(words) > CODE_N:
        raise ValueError(f'payload {tag}: {len(words)} words; SPRING\'s module leaves {CODE_N} beside DARK REV\'s helper')
    consts = {}
    for line in src.splitlines():
        m = re.match(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+equ\s+(.+)$', line.split(';', 1)[0].rstrip())
        if m:
            consts[m.group(1)] = int(eval(m.group(2).replace('$', '0x'), {}, dict(consts)))
    S = dict(consts); S.update(syms)
    # the probe's exit branch -> DJ EQ's stock proc
    bra = S.get('hq_djeq')
    if bra is not None:
        assert words[bra - d['org']] == 0x0d10c0 and words[bra - d['org'] + 1] == 0, 'bra placeholder moved'
        words[bra - d['org'] + 1] = (d['djeq_proc'] - bra) & 0xffffff
    dis = dsp_xasm.disassemble(words, d['org'])
    # no REP: stock never uses one (a REP holds off interrupts, and the host-port handlers must
    # answer at once: DIAG2-4 on the unit tore the ColdFire transfers whenever ours ran early)
    reps = [f'P:{a:x}' for a, l in dis.items() if l[0].split()[:1] == ['rep']]
    if reps:
        raise ValueError(f'payload {tag}: REP at {reps[:6]}')
    jm = [a for a, l in dis.items() if l[0].startswith('jmp') and not l[0].startswith('jmp     (r')]   # (the lite voice's oscillator dispatch: jmp (r0))
    if [dis[a][0] for a in jm] != [f'jmp     func_{d["cont"]:06x}'] * len(jm) or len(jm) != 1:
        raise ValueError(f'payload {tag}: the continuation jmp disassembles as {[dis[a][0] for a in jm]}')
    line = dis.get(bra, ('',))[0] if bra is not None else None
    if line is not None and f'bra     func_{d["djeq_proc"]:06x}' not in line:
        raise ValueError(f'payload {tag}: exit branch disassembles as {line!r}')

    T = twin_constants(host)
    if host:
        # MT14 (listening round 13, the user's pick): the resonance feedback's high-pass 150 -> 350 Hz, so
        # less bass is fed back and cancelled as RES rises (about -5 dB at the top instead of -10); RES 0
        # is unchanged (no feedback). The hardware-probe build keeps Open303's 150 Hz.
        fo = 88200.0 if LITE else 176400.0    # the ladder's rate
        fx = math.exp(-2.0 * math.pi * FB_HZ / fo)
        T = dict(T, FBB=q23f(0.5 * (1 + fx)), FBA=q23f(fx))
        if HP1_HZ is not None:
            hx = math.exp(-2.0 * math.pi * HP1_HZ / fo)
            T = dict(T, HP1B=q23f(0.5 * (1 + hx)), HP1A=q23f(hx))
        if DECL_HZ is not None:                    # twin.h SVF::design(f, 44100, 1/sqrt(0.5), 0, 8, 1)
            g = math.tan(math.pi * DECL_HZ / 44100.0); k = 1.0 / math.sqrt(0.5)
            a1 = 1.0 / (1.0 + g * (g + k)); a2 = g * a1; a3 = g * a2
            assert a3 * 256 < 1.0, f'declicker {DECL_HZ} Hz: a3 x 2^8 = {a3 * 256:.3f} overflows the stored word'
            T = dict(T, DA1=q23f(a1), DA2=q23f(a2), DA3=q23f(a3 * 256), DA2B=q23f(a2))
        if HP2_HZ is not None:                     # fs 44100 (twin.h HP2)
            hx = math.exp(-2.0 * math.pi * HP2_HZ / 44100.0)
            T = dict(T, HP2B=q23f(0.5 * (1 + hx)), HP2A=q23f(hx))
        if KP_PTS is not None:                     # the kp table (the Y image) x m(fc), 32 entries an octave from 200 Hz
            kp = [((v ^ 0x800000) - 0x800000) for v in T['KP']]
            base, spo = LT_CFG or (200.0, 32.0)
            T = dict(T, KP=[lround(v * kp_mult(base * 2.0 ** (i / spo))) & 0xffffff for i, v in enumerate(kp)])
    x = {}

    def X(name, v):
        a = S[name] if isinstance(name, str) else name
        assert a not in x or x[a] == v & 0xffffff, f'X:{a:x} written twice'
        x[a] = v & 0xffffff
    # the engine's X block: constants (engine_probe.cpp's list) and the Hot patch's host words
    for n in ('LMAX', 'FBB', 'FBA', 'APB', 'APA', 'HP2B', 'HP2A', 'TOPA',
              'NKK', 'DA1', 'DA2', 'DA3', 'DA2B') + (() if LITE else ('S70', 'C437', 'NA1', 'NA2', 'NA3', 'HP1B', 'HP1A')):
        X(n, T[n])
    if LITE:                            # the square's hard clip: S70 = the record's SQ word (S70H per note, 0 the saw), C437 = KC
        X('S70', 0); X('C437', lite_square_words(T)[1])
    if LITE:                            # the notch's band as two real one-poles (twin_lite.h notchPoles)
        fb, f0 = 44100.0, 7.5164
        w = 2 * math.pi * f0 / fb
        k = 2.0 * math.sinh(0.5 * math.log(2.0) * 4.7 * w / math.sin(w)); g = math.tan(math.pi * f0 / fb)
        r = math.sqrt(k * k - 4.0); p1, p2 = 0.5 * (k + r), 0.5 * (k - r)
        X('NHB', q23f(1.0 / (1.0 + g * p2))); X('NHA', q23f((1.0 - g * p2) / (1.0 + g * p2)))
        X('NLC', q23f(g / (1.0 + g * p1))); X('NLA', q23f((1.0 - g * p1) / (1.0 + g * p1)))
    if LITE:
        X('LTBASE', S['LT'])
        if 'BOFF' in S:
            X('BOFF', S['BLK'])                                     # the fast block's pair
        if 'SEVENF' in S:
            X('SEVENF', 0x7fffff)                                   # (the first lite engine's walker)
        c2w = q23f(math.exp(-1.0 / (C2_MS * 44.1))) if (host and C2_MS is not None) else HOST['C2']
        X('GL4', lite_ctl4(GLDW)); X('C24', lite_pow4(c2w))      # the control step's constant coefficients
    else:
        X('MASK4', 0xfffffc); X('LTBASE', S['LT']); X('MASKF', 0x7fffff); X('SEVENF', 0x7fffff)
    X('MASKE', 0xfffffe); X('THMW', S['THM'])
    if host:
        X('RC1W', RC1W); X('GD8', GD8)
        X('ES8T', HOST['ES8']); X('L016T', HOST['L0_16']); X('GLD', GLDW)   # MT15: the glide
    for i, v in enumerate(T['HB2C']):
        X(S['HB2C'] + i, v)
    for n in ('CS', 'C2', 'ES8', 'RS', 'BG', 'SC'):
        if host and n == 'C2' and C2_MS is not None:
            X(n, q23f(math.exp(-1.0 / (C2_MS * 44.1))))
            continue
        X(n, SC_HOST if host and n == 'SC' else HOST[n])
    for n, v in zip(('C_MEG', 'M_AMP', 'AG8', 'AGFM', 'K8'), VARS[3]):
        X(n, v)
    for n, v in zip(('W1', 'W2', 'W3', 'SQ'), SAW):
        X(n, v)
    X('W1A', SAW[0])
    if LITE:
        X('P_R7', S['HB2A']); X('P_N7', S['HB2B'])
    else:
        X('P_R3', S['HB1A']); X('P_R7', S['HB2A']); X('P_N2', S['HB1B']); X('P_N7', S['HB2B'])
    y = None
    if host:
        # the machine: the record's words go to the engine through two address lists; the tables
        # arrive from the ColdFire (yimage, streamed in the record), run 2 is not used
        for i, n in enumerate(CONT_X):
            X(S['CDST'] + i, S['S70' if LITE and n == 'SQ' else n])     # (lite: the SQ word is the square's S70H)
        for i, n in enumerate(('C_MEG', 'AG8', 'AGFM', 'K8')):
            X(S['NDST'] + i, S[n])
        X(S['NDST'] + 4, S['XM'] + S['D_MOFF']); X(S['NDST'] + 5, S['XM'] + S['D_EVC'])
        X(S['XM'] + S['D_EXP'], S['YBEG'])
        X(S['XM'] + S['D_EVC'], 0x7fffff)
        y = yimage(T, S)
    else:
        # the wrapper's words
        for i, v in enumerate(SAW + SQUARE):
            X(S['SAWW'] + i, v)
        X('L0C', HOST['L0_16']); X('AG8C', HOST['AG_8']); X('AMPT', AMPT)
        if 'TINC' in S:
            X('TINC', S['T110'])                                           # the probe's tone: 110 Hz
        for i, v in enumerate(T['HB1C'] + T['HB1C']):
            X(S['HB1I'] + i, v)
        for i, v in enumerate(PATTERN):
            X(S['PAT'] + i, v)
        for i, v in enumerate(w for row in VARS for w in row):
            X(S['VARS'] + i, v)
        for i, v in enumerate(TRIG):
            X(S['TRIG'] + i, v)
        # b0 and kp/64 in run 2 (one entry more each: the last slope is 0)
        b0, kp = T['B0'], T['KP']
        assert len(b0) == len(kp) == 215
        for i, v in enumerate(b0 + [b0[-1]]):
            X(S['BX'] + i, v)
        for i, v in enumerate(kp + [kp[-1]]):
            X(S['KX'] + i, v)
    # the loader's copy: run 1's words xd above their run-time addresses; run 2 in place
    r1lo = S['PB']
    x = {(a + d['xd'] if r1lo <= a < r1lo + 216 else a): v for a, v in x.items()}
    # every X word inside SPRING's five records, the rest of them zero
    runs = d['xrun1'] + d['xrun2']
    for a in x:
        assert any(r <= a < r + n for r, n in runs), f'X:{a:x} outside SPRING\'s records'
    for r, n in runs:
        for a in range(r, r + n):
            x.setdefault(a, 0)
    # the Y footprint stays in the free region
    assert TH + 1026 <= LT and LT >= 0x800 and LT + 860 <= YS and S['YS'] + 0xab <= 0x1000 and TH >= 0x7a5
    assert not LITE or LT + 54 * 14 <= YS
    return dict(org=d['org'], words=words, syms=S, ysyms=ysyms, x=x, y=y, xd=d['xd'], djeq_proc=d['djeq_proc'],
                entry=S.get('hq_entry'), seam_entry=S['sg_entry'], seam=d['seam'], cont=d['cont'], rawp=d['rawp'])


use_body()                          # the machine's voice (the host payloads read it; the hardware probe's keep the twin's)


if __name__ == '__main__':
    for tag in ('A', 'B'):
      for host in (False, True):
        b = build(tag, host)
        print('host' if host else 'probe', end=' ')
        print(f'payload {tag}: {len(b["words"])} of {CODE_N} words at P:{b["org"]:x} (to {b["org"] + len(b["words"]) - 1:x}); '
              f'DJ EQ entry P:{b["entry"] or 0:x}, seam entry P:{b["seam_entry"]:x}; X {len(b["x"])} words')
