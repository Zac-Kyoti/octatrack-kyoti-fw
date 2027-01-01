#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
#
# BLACKPYRAMIDS_303's voice in its Modwerk-base form: one DSP engine for both cores, placed by the base on the per-track
# source site's hook chain (Modwerk sdk/machines/octatrack/dsp-sites.json, site 5), instead of being written over
# SPRING REV's words by the card build (hwprobe_image.py, host=True). The card form's voice (the lite voice by default,
# OT303_HEAVY=1 the 4x; hwprobe_image.source's switches) and host.asm, with these changes made here, so the card FINAL's
# words stay as they are:
#   * no RELOC: run 1 (the engine's X block and the wrapper's words, 216 words at X:$7c24) is the X claim's initial
#     words, so nothing is copied from SPRING's records and XD is 0 on both cores;
#   * the X block sits XSHIFT ($100) above the card form's: the Modwerk base keeps its effect dispatch tables
#     (init[128], proc[128]) at X:$7a92-$7b91 (Modwerk sdk/machines/octatrack/elekloader/dsp_loader.py TABLE_HOME), and
#     the card form's block ($7b04-$7bfb) covered every proc entry: picking the machine stopped the core's frames
#     (MKI, 30 November 2026). A whole $100 keeps every modulo buffer's alignment;
#   * the raw-path test (payload A's RAWCHK, folded out of payload B at build time) reads RAWF, X:$7c05, at run time:
#     the claim starts it at 1 on core 0 (payload A) and 0 on core 1 (B);
#   * the exit is a long BRA at bp_exit with a zero displacement: the base writes each core's (dsp-sites.json's exit);
#   * the lite table is in X, above run 1 (LTX, X:$7cfc-$7fef; its two reads are X moves, LTBASE starts at LTX), so the
#     Y claims are TH ($7a5-$ba6) and the state block ($f40-$feb), clear of Output Matrix's Y $c00-$cc0 on core 0. The
#     claims' initial words are the card form's image, and the X claim's say the tables are complete (D_STG 2): the base
#     writes every claim at every placement, so no chunk is streamed;
#   * its first word branches to the seam's entry (sg_entry): a chain member is entered at its word 0.
# And its own ColdFire runtime, bp_base_runtime.s: octabam_module.py's unit with OT303_BASE_RUNTIME (cf/record.c: the
# accent sweep's 64-bit products without __muldi3 and skipped while idle, the steady frame resending the last words;
# all bit-exact, steady_check.sh; no table chunks, so no copy of the Y image in the unit). Over the base every render pays
# the controller's write lease first (~20 % of a frame on an MKI), so the voice's own share has to shrink there; the
# card builds keep their runtime and bytes. Its pin, RUNTIME_SHA256, is in bp_base_data.py.
# The chain's contract is the card seam's: the engine replays `move a,x:>$20e` itself, returns (rts) for a track that
# is not its own and drops the seam's return (move ssh,x0) before its exit.
#
#   python3 tools/ot303/base_engine.py            write octabam-modules/blackpyramids-303/bp_base_*.{asm,py,s}
#   build(tag)                                    the form assembled at payload `tag`'s own org (host_check.py's
#                                                 OT303_BASE=1): its words, syms, X at run-time addresses, Y
import hashlib, os, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tools' / 'ot303'))
import asm_macros  # noqa: E402
import dsp_xasm  # noqa: E402
import hwprobe_image as H  # noqa: E402

OUT = ROOT / 'octabam-modules' / 'blackpyramids-303'
XSHIFT = 0x100                      # the base form's X block, above the card form's (the header)
RUN1_N = 0xf8                       # SIGA .. run 1's end ($7c04-$7cfb)
LT_N = 54 * 14                      # the lite table (H.LITE): 54 entries of 14 words
X_LO = 0x7b04 + XSHIFT
LTX = X_LO + RUN1_N                 # the lite table in X, right above run 1 ($7cfc-$7fef)
X_N = RUN1_N + LT_N                 # the X claim: run 1 and the lite table ($7c04-$7fef)
# the Y claims: TH ($7a5-$ba6) and the state block ($f40-$feb). The card form's lite table (Y $ba7-$e9a) is in X here:
# Output Matrix owns Y $c00-$cc0 on core 0, and stock-free Y ($795-$fef, below the MON words) has no room for the voice's
# three Y blocks beside it (1,026 + 756 + 172 words, $7a5-$feb, against 1,946 free)
TH_LO, TH_N = 0x7a5, 1026
YS_LO, YS_N = 0xf40, 0xac
Y_LO, Y_END = TH_LO, YS_LO + YS_N   # the card form's Y image: TH .. the state block's end ($7a5-$feb)
RAWF = X_LO + 1
TABLES_END = 0x7a92 + 2 * 128       # past the Modwerk base's dispatch tables (128 effect ids)
assert X_LO >= TABLES_END and X_LO + X_N <= 0x8000, 'the X claim is not between the dispatch tables and $8000'
assert not (TH_LO + TH_N > 0xc00 and TH_LO < 0xcc1) and not (YS_LO + YS_N > 0xc00 and YS_LO < 0xcc1), \
    'a Y claim meets Output Matrix\'s Y $c00-$cc0'


class _moved:
    """hwprobe_image's payloads with the X block XSHIFT higher (xd lower: the loader's copy stays where it was),
    for the base form's builds only; the card form is built with the payloads as they are."""
    def __enter__(self):
        self.saved = H.PAYLOAD
        H.PAYLOAD = {t: dict(d, xd=d['xd'] - XSHIFT) for t, d in self.saved.items()}

    def __exit__(self, *exc):
        H.PAYLOAD = self.saved


# the base form's hold (_wrap): host.asm's words it replaces, and its own
HOLD_OLD_STOCK = """        eor     x0,b
        bne     sg_sret
        clr     b
        move    b1,x:>OWN
        move    b1,x:>LIVE
sg_sret:
        rts
"""
HOLD_NEW_STOCK = """        eor     x0,b
        bne     sg_sret
        move    x:>HOLD,b                       ; the base form: a dropped render (stock's silent source in its
        add     #<$1,b                          ;  place) or a machine change: the voice plays on, two frames
        move    b1,x:>HOLD
        cmp     #<$2,b
        ble     sg_hold
        clr     b
        move    b1,x:>OWN
        move    b1,x:>LIVE
        move    b1,x:>HOLD
sg_sret:
        rts
sg_hold:
        move    #>$40,b                         ; TRF bit 6: held (no record taken, the last words kept)
        bra     sg_ourt
"""
# a record the DSP has taken already, or the one before it, on the voice's own track: a frame the DSP skipped (the
# base's late-entry wait) left it in place. The voice plays on through it on its last words, two frames at most with
# the stock records' (HOLD), then goes silent as before. On another track, or past that: silence, as before.
HOLD_REP = """sg_rep:
        move    x:>$418,b
        add     #<$1,b
        move    x:>OWN,x0
        eor     x0,b
        bne     sg_silent
        move    x:>HOLD,b
        add     #<$1,b
        move    b1,x:>HOLD
        cmp     #<$2,b
        bgt     sg_silent
        move    #>$40,b                         ; TRF bit 6: held
        move    b1,x:>TRF
        bra     sg_hseq
"""
# a note's record again (record.h OT_EV_NREP, TRF bit 4; its number in bits 15-8): started only if its number is not the
# last one started (NSER), at the frame's start; a note's own record starts it as before and notes its number
NOTE_OLD = """sg_noff:
        jclr    #0,b1,sg_notrig
        move    #>11,x1                         ; r1 = NB
        bsr     hq_unp
        move    x:>$20c,a                       ; the note's sample in this frame
sg_notrig:
"""
NOTE_NEW = """sg_noff:
        jclr    #0,b1,sg_notrig
        jset    #4,b1,sg_nrep
        and     #>$ff00,b                       ; its number
        move    b1,x:>NSER
        move    #>11,x1                         ; r1 = NB
        bsr     hq_unp
        move    x:>$20c,a                       ; the note's sample in this frame
        bra     sg_notrig
sg_nrep:
        jclr    #5,b1,sg_notrig                 ; no record missed before this one: its own came
        and     #>$ff00,b
        move    x:>NSER,x0
        cmp     x0,b
        beq     sg_notrig                       ; its own record came: it plays already
        move    b1,x:>NSER
        move    #>11,x1                         ; r1 = NB
        bsr     hq_unp
        clr     a                               ; a frame late, at the frame's start
sg_notrig:
"""
HOLD_OLD_CLAIM = """        move    x1,x:(r1+n1)
; the claim: this track when the voice is free or already ours
"""
HOLD_NEW_CLAIM = """        move    x1,x:(r1+n1)
; a release (OT_EV_FREE): the voice is freed now if it is this track's, and the track is silent
        move    x:>TRF,b
        jclr    #3,b1,sg_hseq
        move    x:>$418,b
        add     #<$1,b
        move    x:>OWN,x0
        eor     x0,b
        bne     sg_silent
        clr     b
        move    b1,x:>OWN
        move    b1,x:>LIVE
        move    b1,x:>HOLD
        bra     sg_silent
sg_hseq:
; the claim: this track when the voice is free or already ours
"""
HOLD_OLD_CONT = """        move    x0,x:(r5+D_OUTA)
; the record's words: the continuous ones, then the note's (they follow) when a note starts here.
; r4 still holds the record's address (sg_sig).
        move    #>CB,r1
        lua     (r4+W_CONT),r4
        move    #>14,x1
        bsr     hq_unp
"""
HOLD_NEW_CONT = """        move    x0,x:(r5+D_OUTA)
; the record's words: the continuous ones, then the note's (they follow) when a note starts here.
; r4 still holds the record's address (sg_sig). A held frame keeps the last ones (CB); a record taken restarts the hold.
        move    x:>TRF,b
        jset    #6,b1,sg_hunp
        move    x0,x:>HOLD                      ; x0 = 0
        move    #>CB,r1
        lua     (r4+W_CONT),r4
        move    #>14,x1
        bsr     hq_unp
sg_hunp:
"""


def _one(text, old, new, what):
    if text.count(old) != 1:
        raise ValueError(f'host.asm: {what} no longer matches exactly once')
    return text.replace(old, new)


def _wrap():
    wrap = (ROOT / 'tools/ot303/host.asm').read_text()
    start = wrap.index('        move    x:>SIGA,a\n')
    end = wrap.index('hq_rldone:\n') + len('hq_rldone:\n')
    if wrap.count('hq_rldone:\n') != 1 or 'hq_rl' in wrap[:start] + wrap[end:].replace('hq_rldone', ''):
        raise ValueError('host.asm: RELOC is no longer one block')
    wrap = wrap[:start] + '; (the base form: run 1 is the X claim\'s initial words, nothing is copied)\n' + wrap[end:]
    wrap = _one(wrap, 'SIGA    equ     XB-$3c', f'RAWF    equ     XB-$3b          ; X:${RAWF:x}: 1 on core 0 (the raw '
                'path\'s test), 0 on core 1 (the claim\'s initial words)\nSIGA    equ     XB-$3c', 'SIGA')
    body = re.search(r'^RAWCHK\s+macro\n(.*?)^\s+endm\n', wrap, flags=re.M | re.S)
    if not body:
        raise ValueError('host.asm: RAWCHK macro not found')
    wrap = wrap.replace(body.group(1), '        move    x:>RAWF,b\n        tst     b\n        beq     sg_ring\n' + body.group(1))
    wrap = _one(wrap, '        dc      $0c0000+CONT                    ; jmp <CONT: CONT is below $1000 (checked by disassembly)\n',
                'bp_exit:\n        dc      $0d10c0,0                       ; the site\'s exit, a long BRA: the base writes its '
                'displacement per core\n', 'the exit')
    # The frame guard (Modwerk machine_registry.c guarded_as): a render it drops is stock's silent source on the track, so
    # the DSP saw its own track's stock record and freed the voice: a 16-sample hole, the next record claiming it again (an
    # MKI with two voices, 2026-12-30: before most of T1's notes). Here the voice plays on through such frames on its last
    # words with no event, two at most (the longest run the unit showed), then is freed as before. BlackPyramids' own
    # releases (a track no longer one, or yielding its voice: control.c render_free) say so in their record (OT_EV_FREE,
    # TRF bit 3) and free it at once, as the stock record did. HOLD is SIGA's word (the base form copies nothing); TRF bit 6
    # marks a held frame (no record number taken, the last words kept).
    wrap = _one(wrap, 'SIGA    equ     XB-$3c', 'HOLD    equ     XB-$3c          ; the base form: frames the voice has '
                "been held through its own track's stock record\nSIGA    equ     XB-$3c", 'SIGA (HOLD)')
    wrap = _one(wrap, HOLD_OLD_STOCK, HOLD_NEW_STOCK, "the voice's own stock record")
    wrap = _one(wrap, '        and     #>$ffff,b\n        move    b1,x:>TRF\n',
                '        and     #>$ffff,b\nsg_ourt:\n        move    b1,x:>TRF\n', 'the event bits')
    wrap = _one(wrap, "; the record's number: new, or an old record (silence, no claim)\n",
                "; the record's number: new, or an old record (silence, no claim); a held frame takes none\n"
                '        move    x:>TRF,b\n        jset    #6,b1,sg_hseq\n', 'the record number')
    wrap = _one(wrap, HOLD_OLD_CLAIM, HOLD_NEW_CLAIM, 'the claim')
    wrap = _one(wrap, HOLD_OLD_CONT, HOLD_NEW_CONT, 'the continuous words')
    # The base's late-entry wait makes the DSP skip a frame (an MKI, 2026-12-31, recorded over USB): the voice's record
    # stayed in place, was old at the next frame and silenced the voice for one or two frames (stock tracks play on), and
    # a note whose record fell in the skipped frame was never started (step 1's accent, twice in 75 s). Now an old record
    # on the voice's own track holds the voice as a stock one does, and a note is sent again in the two frames after it
    # (record.c) and started from a repeat when its own record never came. NSER, the last note number started, is a word
    # of the X claim nothing else uses (zero at each placement).
    wrap = _one(wrap, 'HOLD    equ     XB-$3c', 'NSER    equ     XB-$3a          ; the base form: the last note number '
                'started (TRF bits 15-8)\nHOLD    equ     XB-$3c', 'NSER')
    wrap = _one(wrap, '        beq     sg_silent                       ; the same\n',
                '        beq     sg_rep                          ; the same\n', 'the same record')
    wrap = _one(wrap, '        beq     sg_silent                       ; the one before\n',
                '        beq     sg_rep                          ; the one before\n', 'the record before')
    wrap = _one(wrap, '        bra     sg_ourt\n', '        bra     sg_ourt\n' + HOLD_REP, 'the old record\'s hold')
    wrap = _one(wrap, NOTE_OLD, NOTE_NEW, "the note's repeat")
    # a record number more than one past the last taken: a record never came (TRF bit 5), the only case a repeat starts
    # its note (a track that takes the voice over has taken its records all along: no gap, no late start)
    wrap = _one(wrap, '        beq     sg_rep                          ; the one before\n        move    x1,x:(r1+n1)\n',
                '        beq     sg_rep                          ; the one before\n'
                '        move    x1,b\n        sub     x0,b\n        sub     #<$1,b\n        and     #>$ffff,b\n'
                '        beq     sg_ngap\n        move    x:>TRF,b\n        or      #>$20,b\n        move    b1,x:>TRF\n'
                'sg_ngap:\n        move    x1,x:(r1+n1)\n', 'the missed record')
    # host.asm's comments name the card form's X addresses ($7b04 .. $7bfb): name the base form's
    wrap = re.sub(r'\$7b([0-9a-f]{2})\b', lambda m: f'${0x7b00 + int(m.group(1), 16) + XSHIFT:x}', wrap)
    return wrap


def source():
    """The engine text, the same on both cores (the card form's own engine and wrapper switches, hwprobe_image.source,
    with the base form's wrapper). -> (text with macros expanded, ysyms)"""
    with _moved():
        d = H.PAYLOAD['A']
        xb = d['xrun1'][0][0] + 0x1c - d['xd']
        assert xb == H.PAYLOAD['B']['xrun1'][0][0] + 0x1c - H.PAYLOAD['B']['xd'], 'the X block differs between the cores'
        assert xb - 0x3c == X_LO, f'the X block {xb:x} is not the claim\'s'
        text, ysyms = H.source('A', host=True, wrap=_wrap(), lay=dict(XD=0, NXD=0, CONT=0, RAWP=1))
    text = _one(text, '\not303:\n', '\n        bra     sg_entry                        ; a chain member is entered at its '
                'word 0\not303:\n', 'the engine\'s first label')
    # the lite table in X (the header): its two reads become X moves (the same words' cost), and LTBASE starts at LTX
    if not H.LITE:
        raise ValueError('the base form moves the lite table: build it with the lite voice')
    lt = re.search(r'^LT\s+equ\s+\$([0-9a-f]+)\s.*$', text, flags=re.M)
    if not lt or text.count(lt.group(0)) != 1:
        raise ValueError('the engine: LT\'s equ no longer matches exactly once')
    text = text.replace(lt.group(0), lt.group(0) + f'\nLTX     equ     ${LTX:x}          ; the base form: the lite table in X '
                        f'(X:${LTX:x}-${LTX + LT_N - 1:x}), LTBASE\'s initial word', 1)
    text = _one(text, '        do      #7,zlrp\n        move    y:(r6)+,a\n        move    y:(r6)+,x0\n',
                '        do      #7,zlrp\n        move    x:(r6)+,a                       ; the base form: the table is in X\n'
                '        move    x:(r6)+,x0\n', 'the lite table\'s reads')
    return asm_macros.expand(text), ysyms


def claims(tag):
    """The X and Y claims' initial words on payload `tag`'s core, from the card form's own placement."""
    with _moved():
        card = H.build(tag, host=True)
    pb = card['syms']['PB']
    x = [0] * X_N
    for a, v in card['x'].items():
        if pb + card['xd'] <= a < pb + card['xd'] + 216:
            x[a - card['xd'] - X_LO] = v
        elif v:
            raise ValueError(f'payload {tag}: X:{a:x} = {v:x} is outside run 1')
    x[RAWF - X_LO] = card['rawp']
    # the tables are complete from the start: the base writes the Y claim's initial words (the whole Y image) with the X
    # claim's at every placement, so the voice starts at once and the ColdFire sends no chunks (cf/record.c)
    s = card['syms']
    for name, v in (('D_STG', 2), ('D_EXP', s['YEND'])):
        a = s['XM'] + s[name] - X_LO
        if not 0 <= a < X_N or x[a] != (s['YBEG'] if name == 'D_EXP' else 0):
            raise ValueError(f'payload {tag}: {name} is not the card form\'s initial word')
        x[a] = v
    y = [v & 0xffffff for v in card['y']]          # yimage: YBEG ($7a5, TH) .. YEND
    if (s['YBEG'], s['YEND'], s['TH'], s['YS']) != (Y_LO, Y_END, TH_LO, YS_LO) or len(y) != Y_END - Y_LO:
        raise ValueError(f'payload {tag}: the Y image is not TH .. the state block\'s end')
    lt = s['LT'] - Y_LO
    if not (TH_N <= lt and lt + LT_N <= YS_LO - Y_LO):
        raise ValueError(f'payload {tag}: the lite table is not between TH and the state block')
    # the lite table goes to X; LTBASE (in run 1) points at it there
    x[RUN1_N:] = y[lt:lt + LT_N]
    a = s['LTBASE'] - X_LO
    if not 0 <= a < RUN1_N or x[a] != s['LT']:
        raise ValueError(f'payload {tag}: LTBASE is not the card form\'s initial word')
    x[a] = LTX
    if any(y[TH_N:lt]) or any(y[lt + LT_N:YS_LO - Y_LO]):
        raise ValueError(f'payload {tag}: Y words outside TH, the lite table and the state block are not zero')
    return x, ((TH_LO, y[:TH_N]), (YS_LO, y[YS_LO - Y_LO:]))


def build(tag):
    """The base form at payload `tag`'s own org, exit to its CONT: what host_check.py runs on the bench."""
    d = H.PAYLOAD[tag]
    text, ysyms = source()
    H.labels_ok(text)
    words, syms = dsp_xasm.assemble(text, d['org'], short_branches=dsp_xasm.STOCK_SHORT)
    at = syms['bp_exit'] - d['org']
    if words[at:at + 2] != [0x0d10c0, 0]:
        raise ValueError('the exit placeholder moved')
    words[at + 1] = (d['cont'] - syms['bp_exit']) & 0xffffff
    dis = dsp_xasm.disassemble(words, d['org'])
    if f'func_{d["cont"]:06x}' not in dis[syms['bp_exit']][0]:
        raise ValueError(f'the exit disassembles as {dis[syms["bp_exit"]][0]!r}')
    if [a for a, l in dis.items() if l[0].split()[:1] == ['rep']]:
        raise ValueError('a REP in the base form')
    consts = {}
    for line in text.splitlines():
        m = re.match(r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s+equ\s+(.+)$', line.split(';', 1)[0].rstrip())
        if m:
            consts[m.group(1)] = int(eval(m.group(2).replace('$', '0x'), {}, dict(consts)))
    S = dict(consts); S.update(syms)
    x, y = claims(tag)
    return dict(org=d['org'], words=words, syms=S, ysyms=ysyms, x={X_LO + i: v for i, v in enumerate(x)},
                y={lo + i: v for lo, w in y for i, v in enumerate(w)}, xd=0, seam_entry=S['sg_entry'], seam=d['seam'],
                cont=d['cont'], rawp=d['rawp'])


def main():
    text, _ = source()
    xa, ya = claims('A')
    xb, yb = claims('B')
    if ya != yb or [v for i, v in enumerate(xa) if i != RAWF - X_LO] != [v for i, v in enumerate(xb) if i != RAWF - X_LO]:
        raise ValueError('the claims differ between the cores beyond RAWF')
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'bp_base_engine.asm').write_text(
        '; BLACKPYRAMIDS_303\'s voice, the Modwerk-base form (one engine for both cores; bp_exit + 1: the exit\'s displacement).\n'
        '; GENERATED by tools/ot303/base_engine.py from tools/ot303/{ot303_engine.asm,host.asm}, macros expanded. Do not edit.\n'
        + text)
    import dram, octabam_module as M
    rt = M.runtime_source(("OT303_BASE_RUNTIME",))
    rb = {cpu: M.link_alone(rt, dram.RESERVE, cpu) for cpu in ('5407', '54455')}
    if rb['5407'] != rb['54455']:
        raise ValueError('bp_base_runtime.s links differently for 5407 and 54455')
    rsha = hashlib.sha256(rb['5407']).hexdigest()
    (OUT / 'bp_base_runtime.s').write_text(
        rt.replace("| BLACKPYRAMIDS_303's ColdFire runtime as one unit.",
                   "| BLACKPYRAMIDS_303's ColdFire runtime as one unit, the Modwerk-base form (OT303_BASE_RUNTIME, "
                   "tools/ot303/base_engine.py).\n|", 1))
    sha = lambda w: hashlib.sha256(b''.join(v.to_bytes(3, 'big') for v in w)).hexdigest()
    (OUT / 'bp_base_data.py').write_text('\n'.join([
        '# BLACKPYRAMIDS_303\'s voice, the Modwerk-base form: the claims\' initial words. GENERATED by',
        '# tools/ot303/base_engine.py from the card form\'s placement (hwprobe_image.py, host=True). Do not edit.',
        '# X: run 1 and the lite table, per core (RAWF differs); Y_CLAIMS: (start, words), the same on both cores',
        f'X_START, RAWF = 0x{X_LO:05x}, 0x{RAWF:05x}',
        'X = {',
        f'    "A": (' + ','.join(f'0x{v:06x}' for v in xa) + '),',
        f'    "B": (' + ','.join(f'0x{v:06x}' for v in xb) + '),',
        '}',
        'Y_CLAIMS = (',
        *(f'    (0x{lo:05x}, (' + ','.join(f'0x{v:06x}' for v in w) + ')),' for lo, w in ya),
        ')',
        f'X_SHA256 = {{"A": {sha(xa)!r}, "B": {sha(xb)!r}}}',
        f'Y_SHA256 = (' + ', '.join(repr(sha(w)) for _, w in ya) + ',)',
        '# bp_base_runtime.s linked alone at RUNTIME_ADDR (5407 and 54455 alike): its bytes\' sha256',
        f'RUNTIME_ADDR = 0x{dram.RESERVE:08x}',
        f'RUNTIME_SHA256 = {rsha!r}',
    ]) + '\n')
    print(f'  bp_base_runtime.s: {len(rb["5407"])} B linked alone at 0x{dram.RESERVE:08x} (5407 and 54455), sha256 {rsha}')
    for tag in ('A', 'B'):
        b = build(tag)
        print(f'  payload {tag}: {len(b["words"])} words at its own org P:{b["org"]:x} (card form '
              f'{len(H.build(tag, host=True)["words"])}), X claim {X_N} words, Y claims '
              + ', '.join(f'${lo:x}+{len(w)}' for lo, w in claims(tag)[1]))


if __name__ == '__main__':
    main()
