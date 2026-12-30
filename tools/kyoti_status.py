#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
The build gate: everything is WORK IN PROGRESS until the author promotes it.

A WIP build refuses to run unless KYOTI_ALLOW_WIP=1 is set, so nobody flashes an
unfinished image by accident.  A builder is FINAL only while it still builds exactly the
image that was promoted: FINAL below pins each promoted builder to the sha256 of that
image (the patched MAIN OS section, before it is wrapped into a .syx).  Change the
builder or anything it assembles and the image changes, so the build is WIP again until
the author promotes the new one -- which then replaces the old.  A diagnostic variant of
a final builder builds a different image, so it is WIP too.

Two calls in every builder:

    gate(__file__)           first thing: a builder not on the FINAL list is WIP
    seal(__file__, image)    after writing the image, before wrapping it: a FINAL
                             builder whose image no longer matches is WIP

PROMOTION happens only on the author's explicit instruction: build it, put the sha256
that seal() prints into FINAL, and give the feature its entry in README.md.  When the
promoted build is a new builder rather than an update in place, it takes the old one's
FINAL entry and the old builder is deleted.

FEATURE IMAGES (the author, 2026-11-15): every feature ships WITH the three bug fixes. A feature
builder run on its own hands off from gate() to tools/feature_image.py, which builds the feature
as a UNIT (KYOTI_UNIT=1: the feature alone, pinned under its builder, never wrapped for flashing)
and composes the fixes onto it (pinned under "feature_image.py"). build_kyoti.py runs units with
KYOTI_PLACE set, which also means unit.

The gate is a courtesy, not a lock -- this is a public repo.  Read FLASHING.md before you
flash anything, whatever the gate says.
"""
import hashlib
import os
import sys

ALLOW_ENV = "KYOTI_ALLOW_WIP"

# builder -> sha256 of the image it built when the author promoted it.  A builder that
# writes several images maps to {image file name: sha256}, one per promoted image.
FINAL = {
    "build_mute_modes.py":                 "2ab1d82c7454d07d86b6156c63e91e31bb9a855b159cc817d319a2d51a63ce4f",
    "build_direct_jump_kyoti.py":          "7b48fdd6b6144f78e4f4966c8e6ef8c6912b3d83f0fd5f1f01730c1a9f4cd093",
    "build_sidechain_compressor.py":       "b38e3904919012dcb30d6ce9fbb7a6e89cc76495f1281ce828479833cef9be52",   # KEY RANGE (count 128, KEY > 8 = OFF; sc_norm + sc_key127 gone), the author 2026-12-28 (V1.9BC + octabam BUILD 87 flashed OK)
    "build_reload_from_project.py":        "0c799ca6dab99a6fedec26ea61ae3edb99bc610f75d2f22b2502555b0954c9c2",
    "build_quantize_live_rec_toggle.py":   "2012abd83f75336ddc73925f0a3ebb8de16ed3ea24b4c28d226e35ef99c2a6f4",
    "build_erase_empty_trigless_locks.py": "3d60c73153771bbab8920bc0be0a31bbd72286eca5e7293c2859d1436fc4b740",
    "build_midi_plays_free_fix.py":        "672158c18630703cc1aadc635d45aeb68549a3237830d5c4a0aeb2d113afad35",
    "build_empty_pattern_led_fix.py":      "074315c20d4c1c2073fc9ee324cf31dcd92f6c639a664d661cf88e542ef5e1a5",
    "build_rec_trig_mute.py":              "60e97fb35e255f2a1f19eac84dd463058788b7fcdb481110459aa8b9f8f1cffc",
    "feature_image.py": {                         # each feature + the three bug fixes (out/<FEATURE>/)
        "mainos_mute_modes.bin":                             "a37072c6b0feef0d50312b3267470ad493cf96d1b374900082f38b6f50dcb7e5",
        "mainos_quantize_live_rec_toggle.bin":               "9b51ad03846acd3f3be2d286ce6f33eea948b2e37dd6c037dbe3bdda6466fa57",
        "mainos_sidechain_compressor.bin":                   "2c78dd2f7712339c594c85d3253c399a6e1108830b4471f0a436520623b43394",   # KEY RANGE, the author 2026-12-28
        "mainos_erase_empty_trigless_locks.bin":               "0f9f1f6f1b34b87ecf7f5fba74c23af2b734932540d968b1095554dc8eb61d4a",
        "mainos_reload_from_project.bin":                    "086c7ee9e16ba454e231a89cba40560f905cb626d1543a321bf1ba380963c369",
        "mainos_direct_jump_kyoti.bin":                      "79b422fdb3bcf62c42395c7fab775d95e81113bd64fb6c65ff0ea44e3475f872",
        "mainos_rec_trig_mute.bin":                          "f8ee2d55ac6d253699b5c4bc2a35a02c587badc3fb43353d17bfc605f47d1c10",
        "mainos_blackpyramids_303.bin":                      "a25b05cca93b5683ef1f11d26ac4c52440c7109f37dbaa8903a1ec796a4b113c",   # the lite voice, the author 2026-12-11; ColdFire words per knob group 2026-12-13; a trig takes the note queued for the playing step, flashed OK by the author 2026-12-15
        "mainos_blackpyramids_303_heavy.bin":                "3814a6cc8644eaf1eb57caa7c27cf4a98050727d6e9e9b33d5165c172176a8a1",   # the studio heavy voice (OT303_HEAVY=1), the author 2026-12-29: flashed OK (.bin 276ed96d...)
        "mainos_varispeed.bin":                              "26d2d744f07a36d63fe2d730ceb38ba87bcab4080e283409bb4caf80ad5dfbfb",   # vf_adopt poll (#9) + octabam #1509 + per-voice trims, the author 2026-12-28 (BC_VARI1 flashed OK); ui_switch.s +10 B (SC KEY RANGE sw9_widget) shifts sw9_draw/sw3_draw, 2026-12-28
        "mainos_varispeed_emus.bin":                         "b870bccc2e77ad2318846bebcb25a7a645f57ffb505bb47d501953f1c5b68880",   # the same round, the author 2026-12-28; ui_switch.s shift (SC KEY RANGE)
        "mainos_batch_bugfixes.bin":                         "fa374dd80125aea37d2f2ab858b94af7f618e75b080718dfb4f9f23d9c95c1ca",
    },
    "build_kyoti.py": {                           # CLYPS 2 (C2-AE) + PURGE SAMPLES fix + VARISPEED #1337 + rp_bpm (#7) + MUTE_MODES 0.2.5c (2026-12-02) + CLYPS C2-AG..AI (2026-12-03) + machine limits / refused loads / Multi re-entry, the author 2026-12-05 + SIDECHAIN idle gate / MON only-3 / MUTED SC KEY DUCKS in V1.8 + V1.8C, the author 2026-12-10 (V1.8BC pin left for the BLACKPYRAMIDS_303 promotion)
        "mainos_kyoti_v1.9.bin":                             "00038e4ff2d815a4b40011eb334aef5a2f5bf3f2989adbfe3a342392f9076325",   # + MUTED SC KEY = ACTIVE/INACTIVE + sc_key127, the author 2026-12-13 (V1.9BC flashed OK); + VARISPEED 2026-12-28 round (vf_adopt, #1509, trims; ui_switch in DRAM): the author 2026-12-28, BC_VARI1 (= this V1.9BC) flashed OK; + SC KEY RANGE + MUTED SC KEY keeps MON: the author 2026-12-28 (V1.9BC flashed OK)
        "mainos_kyoti_v1.9c.bin":                            "cb612c1dfb0d0e6aa256cb235f9c2991a3ea7bb17de745004793ac4027d894cb",   # + MUTED SC KEY = ACTIVE/INACTIVE + sc_key127, the author 2026-12-13 (V1.9BC flashed OK); + VARISPEED 2026-12-28 round (vf_adopt, #1509, trims; ui_switch in DRAM): the author 2026-12-28, BC_VARI1 (= this V1.9BC) flashed OK; + SC KEY RANGE + MUTED SC KEY keeps MON: the author 2026-12-28 (V1.9BC flashed OK)
        "mainos_clyps.bin":                                  "590c59cc1efea7da3774ca5122a383b2ebc95357f4e7383b5cee16284a96464c",
        "mainos_kyoti_v1.9bc.bin":                           "067b34dec6bfe6c53353a840d3b551945e6524f1190708ae0d526310b97907ec",   # + MUTED SC KEY = ACTIVE/INACTIVE + BP's ColdFire words per knob group + sc_key127: flashed OK by the author, 2026-12-13; + BP's trig pairing by the playing step (the author 2026-12-15, flashed in the standalone); + VARISPEED 2026-12-28 round (vf_adopt, #1509, trims; ui_switch in DRAM): the author 2026-12-28, BC_VARI1 (= this V1.9BC) flashed OK; + SC KEY RANGE + MUTED SC KEY keeps MON: the author 2026-12-28 (V1.9BC flashed OK)
    },
    "build_blackpyramids_303.py": {               # the lite voice (default) and the studio heavy voice (OT303_HEAVY=1)
        "mainos_blackpyramids_303.bin":                      "33bb34c4f34f1a7aaa973bf90d400b57181e7938550633d67c442a0b252c83bf",   # the lite voice, the author 2026-12-11; ColdFire words per knob group 2026-12-13; trig pairing by the playing step 2026-12-15
        "mainos_blackpyramids_303_heavy.bin":                "2b495c1fa82075473fd1a9c008272a94d222f38a14ba10178067b79a4164548a",   # the heavy voice, the author 2026-12-29 (flashed: core 1 any 8 effects; core 0 7, 8 only at pure saw and not 8 DJ EQs)
    },
    "build_part_change_carryover_fix.py":  "dd2a7e2ba3328364caa560e431195fd248cbb5d83dce1759de1e7e3effc5febd",
    "build_varispeed.py":                  "e760186b5439d6b9878487a3e766180499ac5eb56ffcaa70285bb76db4ffdf7b",   # the 2026-12-28 round (vf_adopt, #1509, trims); + the ui_switch.s shift (SC KEY RANGE)
    "build_varispeed_emus.py":             "55bf5d7c88102a4395d5bd364ef8ec2dd5adf47392e42be7b1873cdc4c0af8e9",   # the 2026-12-28 round; + the ui_switch.s shift (SC KEY RANGE)
}

_RULE = "  " + "-" * 72


def _allowed():
    return os.environ.get(ALLOW_ENV) == "1"


def _banner(lines, out):
    print(_RULE, file=out)
    for line in lines:
        print(f"  {line}", file=out)
    print(_RULE, file=out)
    out.flush()   # a builder's child processes write straight to the terminal; without
                  # this, a piped run prints the banner after their output instead of first


def _refuse(why, builder):
    print(f"\n  Refusing to build: {why}.\n"
          f"  If you meant it, set {ALLOW_ENV}=1:\n\n"
          f"      {ALLOW_ENV}=1 python3 {os.path.relpath(builder)}\n", file=sys.stderr)
    sys.exit(2)


def unit_mode():
    """True when a composer (feature_image.py, build_kyoti.py) drives this builder."""
    return os.environ.get("KYOTI_UNIT") == "1" or "KYOTI_PLACE" in os.environ


def gate(builder, note=""):
    """Say whether `builder` is FINAL or WIP; refuse a WIP build without the opt-in.

    `note` is free text shown with a WIP banner -- what is unfinished, specifically.
    Call it at the top of a builder, before it reads the stock image or writes anything.
    A feature builder run on its own hands off here to its feature image (feature_image.py).
    """
    name = os.path.basename(builder)
    # Hand off only when the builder IS the program being run. A test that imports a builder for its tables
    # (varispeed_test.py, varispeed_emus_dsp_check.py, ... import build_sidechain_compressor) must not be
    # replaced by that feature's image build: feature_image.standalone() exits 0, so from 2026-11-15 to
    # 2026-12-27 those tests reported success having checked nothing.
    as_script = bool(sys.argv and sys.argv[0]) and \
        os.path.realpath(sys.argv[0]) == os.path.realpath(builder)
    if not unit_mode() and as_script:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import feature_image
        if name in feature_image.BUILDERS or name in feature_image.ELSEWHERE:
            feature_image.standalone(name)          # exits
    if name in FINAL:
        _banner([f"{name}  --  FINAL"], sys.stdout)
        print()
        return
    out = sys.stdout if _allowed() else sys.stderr
    _banner([f"{name}  --  WIP, not promoted to final"]
            + [l.strip() for l in note.strip().splitlines()], out)
    if not _allowed():
        _refuse("this build is work in progress, and an image built from it is not\n"
                "  something to flash", builder)
    print()


# On-chip SRAM that stock code owns at runtime: a patch must not keep state there, however
# quiet a static scan says it is. 0x80006924..0x80007873 is the stock timestretch task's
# (prio 1, entry 0x40098a5c): per-track splice results at 0x80006924, then the splice
# search's windows and the transient detector's samples, refilled with audio on every
# grain whenever a track plays. It explains the "0x80006a40+ is overwritten on hardware"
# losses of Sessions 95 and 98, and MUTE_MODES' SHADOW lived there until 2026-10-25.
STOCK_SRAM = ((0x80006924, 0x80007874, "the stock timestretch task's work area"),)
STOCK_SRAM_ENV = "KYOTI_ALLOW_STOCK_SRAM"
_STOCK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "out", "raw", "section_3_MAIN_OS.bin")


_IMG_BASE = 0x40000400
_LOADER_AT = 0x4010FDF0            # tools/dram/dram.py: the append starts at the byte after the stock image
_ARENA_BASE = 0x40A955E0           # ... and every DRAM runtime is linked there
_PACKED = b"OCTA" + b"GKA3"        # dram.SIGNATURE + pack.PACKED_MAGIC


def packed_payloads(img):
    """The DRAM payloads tools/dram/ appends after the stock image: [(start, end, runtime)] -- the image
    offsets of each packed blob ('OCTA' + GKA3 stream) and the runtime it depacks to (linked at the
    arena base). Its length comes from the loader's own payload table (blob address, blob length), so
    a coincidental 'OCTAGKA3' is not taken for one. [] for an image with no append."""
    if len(img) <= _LOADER_AT - _IMG_BASE:
        return []
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dram"))
    import depack
    out, i = [], _LOADER_AT - _IMG_BASE
    while True:
        p = img.find(_PACKED, i)
        if p < 0:
            return out
        t = img.find((_IMG_BASE + p).to_bytes(4, "big"), _LOADER_AT - _IMG_BASE, p)
        n = int.from_bytes(img[t + 4:t + 8], "big") if t >= 0 else 0
        if t < 0 or t % 2 or not 8 < n <= len(img) - p:
            i = p + 1
            continue
        out.append((p, p + n, depack.depack(img[p + 4:p + n])))
        i = p + n


def stock_sram_refs(img):
    """Every 32-bit word the build changed or appended (vs stock) that points into
    STOCK_SRAM: [(address, value, what)]. Stock's own references are left alone.

    A DRAM payload travels packed: its bytes are a compressed bit stream, not code, so a match
    there is a coincidence (KYOTI V1.8BC, 2026-11-19: 0x800076cd at 0x40119664, inside the packed
    stream). The scan skips each packed blob and reads the runtime it depacks to instead (the
    code that actually runs, at its DRAM address) -- stricter than before, not looser: the
    packed bytes used to hide whatever the runtime held."""
    import re
    with open(_STOCK, "rb") as f:
        stock = f.read()
    blobs = packed_payloads(img)

    def scan(buf, base, ref, skip=()):
        for m in re.finditer(rb"\x80\x00[\x69-\x78]", buf):
            i = m.start()
            if i % 2 or i + 4 > len(buf) or any(a - 3 <= i < b for a, b in skip):
                continue
            v = int.from_bytes(buf[i:i + 4], "big")
            for lo, hi, what in STOCK_SRAM:
                if lo <= v < hi and buf[i:i + 4] != ref[i:i + 4]:
                    hits.append((base + i, v, what))
    hits = []
    scan(img, _IMG_BASE, stock, [(a, b) for a, b, _ in blobs])
    for _, _, raw in blobs:
        scan(raw, _ARENA_BASE, b"")
    return hits


def _check_stock_sram(builder, image):
    if not os.path.exists(_STOCK):
        print(f"  (stock SRAM check skipped: {os.path.relpath(_STOCK)} missing)")
        return
    with open(image, "rb") as f:
        hits = stock_sram_refs(f.read())
    if not hits:
        return
    lines = [f"0x{a:08x}: 0x{v:08x}  ({what})" for a, v, what in hits[:12]]
    out = sys.stdout if os.environ.get(STOCK_SRAM_ENV) == "1" else sys.stderr
    _banner([f"{os.path.basename(builder)}  --  points into stock-owned SRAM"] + lines, out)
    if os.environ.get(STOCK_SRAM_ENV) != "1":
        print(f"\n  Refusing to build: patch code references SRAM that stock code overwrites at\n"
              f"  runtime (CLAUDE.md, the scratch-RAM rule). Keep the state in the patch's own\n"
              f"  unit (cave or DRAM .data). If a hit is only a coincidental byte pattern, set\n"
              f"  {STOCK_SRAM_ENV}=1.\n", file=sys.stderr)
        sys.exit(2)


# Stock data that LOOKS free and is read at runtime: an image may not change a byte of it.
#   0x400d24d0..0x400d2ce0 = entries 508..1023 of the stock DELAY's one-pole coefficient table at
#   0x400d1ce0 (FX2 DELAY, 0x400031a0: LP pole = table[(BASE+WDTH)>>6], HP = table[BASE>>6]); stock 0 =
#   filter open. KYOTI V1.1-V1.6 kept ~2 KB of code there ("SAFE"): every DELAY with BASE+WDTH >= 127
#   (the default included) read a code word as its LP pole -> darker repeats (NOTES 2026-11-01,
#   reference/kb/caves.md §5).
#   0x400254f8..0x400254fe = `cmpal #0x40a955e0,%a2`, the end of PURGE SAMPLES' walk over the 16 sample
#   banks. It holds the arena's base literal by coincidence; a DRAM loader that moved it with the base
#   made the walk run off the end of RAM and freeze (every DRAM FINAL until 2026-12-01; octabam a49a38de,
#   Modwerk #802; tools/dram/dram.py BANKS_END_SITE).
STOCK_TABLES = [(0x400d24d0, 0x400d2ce0, "DELAY's coefficient table, entries 508..1023 (0x400d1ce0)"),
                (0x400254f8, 0x400254fe, "PURGE SAMPLES' bank-walk end (cmpal #0x40a955e0,%a2)")]


def _check_stock_tables(builder, image):
    if not os.path.exists(_STOCK):
        print(f"  (stock table check skipped: {os.path.relpath(_STOCK)} missing)")
        return
    with open(_STOCK, "rb") as f:
        stock = f.read()
    with open(image, "rb") as f:
        img = f.read()
    for lo, hi, what in STOCK_TABLES:
        a, b = lo - 0x40000400, hi - 0x40000400
        if img[a:b] != stock[a:b]:
            first = next(i for i in range(a, b) if img[i] != stock[i])
            _banner([f"{os.path.basename(builder)}  --  changes live stock bytes",
                     f"0x{lo:08x}..0x{hi:08x}: {what}",
                     f"first changed byte 0x{0x40000400 + first:08x}"], sys.stderr)
            print("\n  Refusing to build: stock reads that range at runtime (it may look free or look like the arena base).\n",
                  file=sys.stderr)
            sys.exit(2)


def seal(builder, image):
    """After a builder writes its image: refuse references into stock-owned SRAM and changes
    to live stock tables (every builder), then, for a FINAL builder, is it still the promoted one?

    A build placed at other addresses for the combined image (KYOTI_PLACE set, see
    tools/kyoti_place.py) cannot match its standalone promotion, so it is not checked
    here; the combined builder is gated on its own.
    """
    _check_stock_sram(builder, image)
    _check_stock_tables(builder, image)
    name = os.path.basename(builder)
    if name not in FINAL or os.environ.get("KYOTI_PLACE"):
        return
    with open(image, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    want = FINAL[name]
    if isinstance(want, dict):
        want = want.get(os.path.basename(image), "(not one of the promoted images)")
    if sha == want:
        print(f"  image matches the promoted FINAL build (sha256 {sha[:16]}...)")
        return
    out = sys.stdout if _allowed() else sys.stderr
    _banner([f"{name}  --  WIP: this is not the promoted build",
             "The builder, or something it assembles, has changed since it was",
             "promoted. It stays WIP until the author promotes it.",
             f"  this build  {sha}",
             f"  promoted    {want}"], out)
    if not _allowed():
        _refuse("the build no longer matches its promoted image", builder)
