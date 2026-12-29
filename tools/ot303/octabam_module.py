#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
Writes the generated half of octabam-modules/blackpyramids-303/ from the sources the standalone
build uses (tools/build_blackpyramids_303.py), and proves each piece is the standalone's bytes:

  bp_runtime.s     the ColdFire runtime as ONE GNU-as unit: cf/machine.s, the C (control, record,
                   params and the Y table) as `m68k-elf-gcc -S` output, and libgcc's __muldi3 (the
                   one routine the link pulls; octabam's DRAM link has no libgcc) as words. Laid out
                   as runtime.ld lays the objects out (.text, .rodata, .rodata.*, .data, in link
                   order), each file's local labels made unique. Linked alone at the standalone's
                   address it must be the standalone runtime byte for byte -- the module's
                   Linked.reference -- and this script refuses to write it otherwise.
  bp_sect.asm      the DSP voice as one octabam DspSection source for both payloads (the standalone's
                   source resolved to octabam's dialect, RELOC copying from the table); checked against
                   the standalone's instructions here, against octabam's assembler by
                   octabam_section_check.py, bit for bit by host_check.py (OT303_SECT)
  bp_sect_data.py  its table (DspSection.ptable) and per-payload text (DspSection.subst)

Usage:  python3 tools/ot303/octabam_module.py        (after tools/build_blackpyramids_303.py)
        python3 tools/ot303/octabam_module.py --section   (the DSP section alone)
"""
import hashlib, pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "ot303"))
import dram            # noqa: E402
import hwprobe_image   # noqa: E402
import asm_macros      # noqa: E402

CF = ROOT / "tools/ot303/cf"
WORK = ROOT / "out/ot303/cf"
OUT = ROOT / "octabam-modules/blackpyramids-303"
# the standalone builder's flags (tools/build_blackpyramids_303.py CFLAGS)
CFLAGS = ["-mcpu=5407", "-msoft-float", "-O2", "-ffreestanding", "-fno-builtin", "-fno-common", "-fno-jump-tables",
          "-fno-asynchronous-unwind-tables", "-fno-ident", "-fomit-frame-pointer", "-fno-zero-initialized-in-bss",
          "-Wall", "-Wextra", "-Werror"]
C_UNITS = ("control", "record", "params", "ytab")       # the standalone's link order, after machine.o
SUB = {"text": 0, "rodata": 1, "rodata.str": 2, "data": 3}


def run(*cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"{cmd[0]} failed:\n{r.stdout}{r.stderr}")
    return r.stdout


def sections_of(obj):
    """{section: alignment in bytes} of an object's non-empty alloc sections"""
    out = {}
    for line in run("m68k-elf-objdump", "-h", obj).splitlines():
        f = line.split()
        if len(f) == 7 and f[1].startswith(".") and int(f[2], 16):
            out[f[1]] = 1 << int(f[6].split("**")[1])
    return out


def split(asm, tag):
    """gcc -S text -> {kind: [lines]}, its local labels and file-static symbols renamed apart"""
    globs = set(re.findall(r"^\s*\.globl\s+(\S+)", asm, re.M))
    defined = set(re.findall(r"^([A-Za-z_.$][A-Za-z0-9_.$]*):", asm, re.M))
    local = sorted((d for d in defined if d not in globs), key=len, reverse=True)
    for name in local:
        new = (f".L{tag}_{name[2:]}" if name.startswith(".L") else f"{tag}__{name}")
        # a use may carry a size suffix (`core_frames.l`), never another identifier character
        asm = re.sub(rf"(?<![A-Za-z0-9_.$]){re.escape(name)}(?![A-Za-z0-9_$])(?!\.(?![bwls](?![A-Za-z0-9_.$])))", new, asm)
    parts = {k: [] for k in SUB}
    cur = "text"
    for line in asm.splitlines():
        s = line.strip()
        if s == ".text":
            cur = "text"; continue
        if s == ".data":
            cur = "data"; continue
        if s.startswith(".section"):
            name = s.split()[1].rstrip(",")
            cur = "rodata.str" if name.startswith(".rodata.") else "rodata" if name == ".rodata" else None
            if cur is None:
                sys.exit(f"{tag}: section {name} not handled")
            continue
        if s.startswith(".file") or s == "#NO_APP" or s == "#APP":
            continue
        parts[cur].append(line)
    parts["rodata.str"] = tail_merge(parts["rodata.str"])
    return parts


def tail_merge(lines):
    """ld's SEC_MERGE tail merging (bfd merge.c) of one `.rodata.str1.1` chunk: sorted by reversed
    content, a string that is a suffix of the next one is not stored -- its label points into that
    one's tail (here: "" lands on "ACC"'s NUL). The unit keeps it as a `.set`."""
    strs, label = [], None
    for line in lines:
        m = re.match(r"^(\S+):$", line.strip())
        if m:
            label = m.group(1); continue
        m = re.match(r'^\.string\s+"(.*)"$', line.strip())
        if m and label:
            strs.append((label, m.group(1).encode().decode("unicode_escape"))); label = None; continue
        if line.strip():
            sys.exit(f"rodata.str: unexpected {line!r}")
    order = sorted(strs, key=lambda t: t[1][::-1])
    into = {}
    for (la, a), (lb, b) in zip(order, order[1:]):
        if b.endswith(a):
            into[la] = (lb, len(b) - len(a))
    def root(l):
        off = 0
        while l in into:
            l, o = into[l]; off += o
        return l, off
    out = []
    for la, a in strs:
        if la in into:
            continue
        out += [f"{la}:", "\t.string\t\"" + a.encode("unicode_escape").decode().replace('"', '\\"') + "\""]
    for la, a in strs:
        if la in into:
            r, off = root(la)
            out.append(f"\t.set\t{la}, {r} + {off}")
    return out


LABEL = re.compile(r"^([A-Za-z_.$][A-Za-z0-9_.$]*):")
# gas's m68k pseudo-branches: to a symbol outside the file they assembled as Bcc.L (opcode
# 0x6cff | cc << 8, then the 32-bit displacement from the extension word). Written out as words:
# octabam assembles DRAM units for -mcpu=54455, whose gas table refuses Bcc.L although the chip
# runs it (the standalone does, on the unit) -- the words are the same bytes for either CPU.
_CC = dict(ra=0, sr=1, hi=2, ls=3, cc=4, hs=4, cs=5, lo=5, ne=6, eq=7, vc=8, vs=9, pl=10, mi=11,
           ge=12, lt=13, gt=14, le=15)
JBRANCH = {"jbsr": 1, "jra": 0, "jbra": 0, **{f"j{c}": v for c, v in _CC.items() if c not in ("ra", "sr")}}
PAREN = re.compile(r"^\(([A-Za-z_.$][A-Za-z0-9_.$]*)([+-](?:0x[0-9a-fA-F]+|\d+))?\)$")   # `(sym)` absolute
PREFIX = re.compile(r"^(?:[A-Za-z_.$][A-Za-z0-9_.$]*|\d+):")      # a label before an instruction
OPND = re.compile(r"^([A-Za-z_.$][A-Za-z0-9_.$]*)([+-](?:0x[0-9a-fA-F]+|\d+))?$")


def absolute(lines, here, every):
    """In one chunk (one file's one section), give every bare-symbol operand naming a symbol of
    ANOTHER chunk an explicit `.l`. Assembled apart, such a reference was another file's or another
    section's, so gas left it absolute long; in the one unit it would relax it (a `jsr` or `lea` to
    PC-relative) and every byte after it would move. References inside the chunk stay as written:
    the standalone's gas relaxed them, and this one relaxes them the same way."""
    out = []
    for line in lines:
        code, sep, comment = line.partition("|") if "|" in line else (line, "", "")
        body = code
        m = PREFIX.match(body.strip())
        lead = ""
        if m:
            i = code.index(m.group(0)) + len(m.group(0))
            lead, body = code[:i], code[i:]
        st = body.strip()
        if not st or st.startswith(".") or st.startswith("#"):
            out.append(line)
            continue
        mn, _, ops = st.partition(" ")
        ops = ops.strip()
        if not ops:
            out.append(line)
            continue
        parts, depth, cur = [], 0, ""
        for ch in ops:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            if ch == "," and depth == 0:
                parts.append(cur); cur = ""
            else:
                cur += ch
        parts.append(cur)
        new = []
        indent = body[:len(body) - len(body.lstrip())]
        mo = OPND.match(ops)
        if mn in JBRANCH and mo and mo.group(1) in every and mo.group(1) not in here:
            out.append(f"{lead}{indent}.short\t0x{0x60ff | JBRANCH[mn] << 8:04x}\t| {mn} {ops} (Bcc.L)")
            out.append(f"{indent}.long\t{ops} - .")
            continue
        for op in parts:
            mo = OPND.match(op.strip()) or PAREN.match(op.strip())
            if mo and mo.group(1) in every and mo.group(1) not in here:
                op = op.strip() + ".l"
            new.append(op)
        out.append(f"{lead}{indent}{mn}\t{','.join(new)}" + (f" {sep}{comment}" if sep else ""))
    return out


def runtime_source(defines=()):
    """the runtime as one unit; `defines` (e.g. ("OT303_BASE_RUNTIME",)) go to every C unit: base_engine.py's form"""
    hwprobe_image.write_ytab(WORK / "ytab.c")
    # the Modwerk-base form sends no table chunks (cf/record.c): no copy of the Y image in its unit
    C_UNITS = tuple(u for u in globals()["C_UNITS"] if not (u == "ytab" and "OT303_BASE_RUNTIME" in defines))
    pieces, aligns = {}, {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for u in C_UNITS:
            src = WORK / "ytab.c" if u == "ytab" else CF / f"{u}.c"
            s, o = tmp / f"{u}.s", tmp / f"{u}.o"
            run("m68k-elf-gcc", *CFLAGS, *hwprobe_image.CF_DEFS, *(f"-D{d}" for d in defines), f"-I{CF}", "-S", src, "-o", s)   # the voice's switches, as the standalone
            run("m68k-elf-as", "-mcpu=5407", "-o", o, s)
            pieces[u] = split(s.read_text(), u)
            aligns[u] = sections_of(o)
        # __muldi3, from the ColdFire multilib's libgcc (its .text carries no relocations)
        lib = run("m68k-elf-gcc", "-mcpu=5407", "-print-libgcc-file-name").strip()
        assert "m5407" in lib, lib
        run("m68k-elf-ar", "x", lib, "_muldi3.o", cwd=tmp)
        mo = tmp / "_muldi3.o"
        if ".text" in run("m68k-elf-objdump", "-r", "-j", ".text", mo):
            assert "RELOCATION RECORDS FOR [.text]" not in run("m68k-elf-objdump", "-r", "-j", ".text", mo)
        run("m68k-elf-objcopy", "-O", "binary", "-j", ".text", mo, tmp / "m.bin")
        mul = (tmp / "m.bin").read_bytes()
        mul_align = sections_of(mo)[".text"]
    mach = (CF / "machine.s").read_text()
    assert not re.search(r"^\s*\.(data|section|bss)\b", mach, re.M), "machine.s: .text only"
    if "OT303_MC_CLIENT" in defines:                  # machine.s's .ifdef sees the client form too
        mach = "        .set    OT303_MC_CLIENT, 1\n" + mach

    chunks = {("machine", "text"): mach.splitlines()}
    for u in C_UNITS:
        for k in SUB:
            if pieces[u][k]:
                chunks[(u, k)] = pieces[u][k]
    defs = {c: {LABEL.match(l.strip()).group(1) for l in ls if LABEL.match(l.strip())} for c, ls in chunks.items()}
    every = set().union(*defs.values()) | {"__muldi3"}
    for c in chunks:
        chunks[c] = absolute(chunks[c], defs[c], every)
    mach = "\n".join(chunks[("machine", "text")])
    for (u, k), ls in chunks.items():
        if u != "machine":
            pieces[u][k] = ls

    out = ["| BLACKPYRAMIDS_303's ColdFire runtime as one unit. GENERATED by tools/ot303/octabam_module.py",
           "| from tools/ot303/cf/{machine.s,control.c,record.c,params.c} and the Y table -- do not edit;",
           "| edit those and regenerate. Subsections keep the standalone link's layout: 0 .text, 1 .rodata,",
           "| 2 .rodata.*, 3 .data (tools/build_blackpyramids_303.py runtime.ld).",
           "        .text 0", "| ---- machine.s", mach]
    for k, sub in SUB.items():
        for u in C_UNITS:
            if not pieces[u][k]:
                continue
            sec = {"text": ".text", "rodata": ".rodata", "rodata.str": ".rodata.str1.1", "data": ".data"}[k]
            a = aligns[u].get(sec, 1)
            if k == "data" and not any(pieces[x][k] for x in C_UNITS[:C_UNITS.index(u)]):
                a = max(a, 4)                        # runtime.ld: .data : ALIGN(4)
            out += [f"        .text {sub}", f"| ---- {u}.c {sec}", f"        .balign {a},0"] + pieces[u][k]
        if k == "text":
            out += ["        .text 0", "| ---- libgcc __muldi3 (m5407 multilib), its bytes",
                    f"        .balign {mul_align},0", "        .globl __muldi3", "__muldi3:"]
            out += ["        .short " + ",".join(f"0x{int.from_bytes(mul[i:i + 2], 'big'):04x}" for i in range(j, min(j + 16, len(mul)), 2))
                    for j in range(0, len(mul), 16)]
    # ld aligns its location for every later input .data, empty ones included (4 in each file
    # after control.c, and libgcc's): the output .data ends on 4
    out += ["        .text 3", "        .balign 4,0"]
    return "\n".join(out) + "\n"


def link_alone(src_text, at, cpu):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "u.s").write_text(src_text)
        run("m68k-elf-as", f"-mcpu={cpu}", "-o", tmp / "u.o", tmp / "u.s")
        run("m68k-elf-ld", f"-Ttext=0x{at:x}", "-o", tmp / "u.elf", tmp / "u.o")
        run("m68k-elf-objcopy", "-O", "binary", tmp / "u.elf", tmp / "u.bin")
        und = run("m68k-elf-nm", "-u", tmp / "u.elf").replace("U _start", "").strip()   # ld's default entry
        assert not und, f"undefined: {und}"
        return (tmp / "u.bin").read_bytes()


# ---- the DSP as an octabam DspSection (backlog item 38) ----------------------------------------------------------
# One source for both payloads, assembled by octabam's dsp_asm wherever the builder places it, entered by a DspHook at
# the source seam (as octabam's OCTA303 SEAM). It is the card build's source (hwprobe_image.source, host=True) with
# three edits to host.asm, made here: RELOC copies run 1 from the module's table (DspSection.ptable, the source's one
# `$fab1e0`, which the build points at the words and turns into `x:(` when it puts them in X) instead of from SPRING's
# records; the exit is `jmp @SEAMRET@` and payload A's raw-path test is `@RAWCHK@` (DspSection.subst). octabam's dsp_asm
# has no equ, no expressions and no dc, so the text is resolved to numbers; it encodes a branch to a label only
# forward, so each backward one is written as its 24-bit displacement (relative: right at any org).
SECT_ORG = {"A": 0x1252, "B": 0x1012}       # the card build's orgs: where the checks assemble it (the builder picks)
CURVE_BANK = 0x4840                         # octabam's stock curve bank, one place the build may put the table
PTAB_N = 216                                # run 1: the engine's X block and the host's words (PB .. PB+215)
_NUM = r"(?:\$[0-9a-fA-F]+|\d+)"
_EXPR = re.compile(rf"(?<![\w$]){_NUM}(?:\s*[-+*/&|]\s*{_NUM})+(?![\w])")
_LBL = re.compile(r"^([A-Za-z_]\w*):\s*(.*)$")


def section_wrap():
    """host.asm with the section form's three edits"""
    w = (ROOT / "tools/ot303/host.asm").read_text()
    w, n1 = re.subn(r"^        move    #>NXD,n1\n        move    #>OLD1,r1\n        do      #216,hq_rla\n"
                    r"        move    x:\(r1\),a\n.*\n        move    a,x:\(r1\+n1\)\n        nop\n        move    \(r1\)\+\n",
                    "        move    #>$fab1e0,r1\n        move    #>PB,r0\n        do      #216,hq_rla\n"
                    "        move    p:(r1)+,a\n        nop\n        move    a,x:(r0)+\n        nop\n", w, flags=re.M)
    w, n2 = re.subn(r"^        RAWCHK\n", "@RAWCHK@\n", w, flags=re.M)
    w, n3 = re.subn(r"^        dc      \$0c0000\+CONT\b.*$", "        jmp     @SEAMRET@", w, flags=re.M)
    if (n1, n2, n3) != (1, 1, 1):
        sys.exit(f"section_wrap: host.asm changed shape (RELOC {n1}, RAWCHK {n2}, exit {n3})")
    m = re.search(r"^RAWCHK\s+macro\n(.*?)^\s+endm\n", w, flags=re.M | re.S)
    rawchk = "\n".join(l.split(";", 1)[0].rstrip() for l in m.group(1).splitlines() if l.split(";", 1)[0].strip())
    return w, rawchk


def resolve(src):
    """expanded source -> octabam's dialect: comments and equ gone, every name and expression a number"""
    consts, out = {}, []
    for raw in src.splitlines():
        line = raw.split(";", 1)[0].rstrip()
        m = re.match(r"^\s*([A-Za-z_]\w*)\s+equ\s+(.+)$", line)
        if m:
            consts[m.group(1)] = int(eval(m.group(2).replace("$", "0x"), {}, dict(consts)))
            continue
        if not line.strip():
            continue
        for n in sorted(consts, key=len, reverse=True):
            line = re.sub(rf"\b{n}\b", f"${consts[n] & 0xffffff:x}", line)
        line = _EXPR.sub(lambda m: f"${int(eval(m.group(0).replace('$', '0x'))) & 0xffffff:x}", line)
        body, lab = line.strip(), ""
        m = _LBL.match(body)
        if m:
            lab, body = m.group(1) + ":", m.group(2)
        if re.search(rf"(?<![\w$]){_NUM}\s*[-+*/]\s*{_NUM}", body) or body.startswith("dc "):
            sys.exit(f"resolve: left unresolved: {body!r}")
        if lab:
            out.append(lab)
        if body:
            out.append(body if body.startswith("@") else "        " + body)
    return "\n".join(out) + "\n"


def _subst(text, kv):
    for k, v in kv.items():
        assert k in text, k
        text = text.replace(k, v)
    return text


def section_source():
    """-> (the section's source, {payload: {key: text}} subst, the table): the source identical for both payloads"""
    import dsp_xasm
    wrap, rawchk = section_wrap()
    texts, ptab = {}, {}
    for tag in ("A", "B"):
        src, _ = hwprobe_image.source(tag, host=True, wrap=wrap)
        texts[tag] = resolve(asm_macros.expand(src))
        b = hwprobe_image.build(tag, host=True)                 # the card build: run 1's words (its X, xd above PB)
        pb = b["syms"]["PB"]
        ptab[tag] = tuple(b["x"][pb + b["xd"] + i] for i in range(PTAB_N))
    if texts["A"] != texts["B"]:
        sys.exit("section_source: the payloads' sources differ beyond CONT and RAWCHK")
    if ptab["A"] != ptab["B"]:
        sys.exit("section_source: run 1's words differ between the payloads")
    text = texts["A"]
    subst = {"A": {"@SEAMRET@": f"${hwprobe_image.PAYLOAD['A']['cont']:x}", "@RAWCHK@": rawchk},
             "B": {"@SEAMRET@": f"${hwprobe_image.PAYLOAD['B']['cont']:x}", "@RAWCHK@": ""}}
    assert hwprobe_image.PAYLOAD["A"]["rawp"] and not hwprobe_image.PAYLOAD["B"]["rawp"]
    # the backward branches: their displacements, from each payload's long-branch assembly (octabam's sizes)
    labels = {l[:-1] for l in text.splitlines() if l.endswith(":")}
    def is_br(l):
        p = l.split()
        return len(p) == 2 and p[0] in dsp_xasm.BRANCHES and p[1] in labels
    disp = {}
    for tag in ("A", "B"):
        found = []
        dsp_xasm._assemble(_subst(text, subst[tag]), SECT_ORG[tag], branches=found)
        disp[tag] = [t - a for a, t, _ in found]
    nbr = sum(map(is_br, text.splitlines()))
    if not (len(disp["A"]) == len(disp["B"]) == nbr):
        sys.exit(f"section_source: {nbr} label branches, assembled {len(disp['A'])} / {len(disp['B'])}")
    lines, k, back = text.splitlines(), 0, 0
    for i, l in enumerate(lines):
        if is_br(l):
            da, db = disp["A"][k], disp["B"][k]
            if da <= 0 or db <= 0:
                op, tgt = l.split()
                if da == db:
                    lines[i] = f"        {op:<7} >${da & 0xffffff:06x}  ; {tgt}"
                else:                           # it spans payload A's raw-path test: a displacement per payload
                    key = f"@BACK{back}@"
                    subst["A"][key], subst["B"][key] = f">${da & 0xffffff:06x}", f">${db & 0xffffff:06x}"
                    lines[i] = f"        {op:<7} {key}  ; {tgt}"
                back += 1
            k += 1
    return "\n".join(lines) + "\n", subst, ptab["A"], back


def section_build(tag, text, subst, ptab, org=None, table="X", at=None):
    """The section as the builder would place it, assembled by our dsp_xasm (every branch long, as octabam's dsp_asm):
    table "X": the words in X at the curve bank, the code at org (default: the card's); "P": the words in P at org, the
    code after them. -> dict(org, words (P from org), x {addr: word}, syms (the card's names, this code's labels))"""
    import dsp_xasm
    org = SECT_ORG[tag] if org is None else org
    t = _subst(text, subst[tag])
    assert t.count("$fab1e0") == 1 and t.count("p:(") == 1
    if table == "X":                            # `at`: the table's X address (default the curve bank)
        at = CURVE_BANK if at is None else at
        t, code, pre, x = t.replace("$fab1e0", f"${at:x}").replace("p:(", "x:("), org, [], \
            {at + i: v for i, v in enumerate(ptab)}
    else:
        t, code, pre, x = t.replace("$fab1e0", f"${org:x}"), org + len(ptab), list(ptab), {}
    # our assembler checks each branch against its label: the label back from the comment (octabam's dsp_asm takes the
    # displacement; octabam_section_check.py holds its words to these)
    t = re.sub(rf"^(\s+(?:{'|'.join(sorted(dsp_xasm.BRANCHES))})\s+)\S+\s*; (\w+)$", r"\1\2", t, flags=re.M)
    words, syms = dsp_xasm.assemble(t, code)
    card = hwprobe_image.build(tag, host=True)
    S = {k: v for k, v in card["syms"].items() if k not in card_labels(tag)}
    S.update(syms)
    return dict(org=org, code=code, words=pre + list(words), x=x, syms=S, ysyms=card["ysyms"], cont=card["cont"],
                rawp=card["rawp"], card=card)


def card_labels(tag):
    src, _ = hwprobe_image.source(tag, host=True)
    return set(re.findall(r"^([A-Za-z_]\w*):", asm_macros.expand(src), flags=re.M))


def decoded_same(card_words, card_org, words, org):
    """Decode both and align them by instruction text (every P-address operand masked); -> the differing stretches as
    (card lines, section lines), counting an aligned instruction whose address operand names a different instruction
    (by the alignment) as differing too"""
    import difflib, dsp_xasm
    ADDR = re.compile(r"\b(?:func_|label_|loc_)?\$?([0-9a-f]{4,6})\b|\$([0-9a-f]{3,6})\b")
    def seq(w, o):
        d = sorted(dsp_xasm.disassemble(w, o).items())
        idx = {a: i for i, (a, _) in enumerate(d)}
        txt, tgt = [], []
        for _a, (t, _n) in d:
            ts = []
            def sub(m):
                v = int(m.group(1) or m.group(2), 16)
                if v in idx:
                    ts.append(idx[v]); return "@"
                return m.group(0)
            txt.append(ADDR.sub(sub, t)); tgt.append(ts)
        return txt, tgt
    (a, at), (b, bt) = seq(card_words, card_org), seq(words, org)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    amap = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            amap[blk.a + k] = blk.b + k
    out = [(a[i1:i2], b[j1:j2]) for op, i1, i2, j1, j2 in sm.get_opcodes() if op != "equal"]
    for ia, ib in amap.items():
        if [amap.get(x) for x in at[ia]] != bt[ib]:
            out.append(([a[ia] + f" {at[ia]}"], [b[ib] + f" {bt[ib]}"]))
    return out


def write_section():
    text, subst, ptab, back = section_source()
    for tag in ("A", "B"):
        s = section_build(tag, text, subst, ptab)
        card = s["card"]
        diff = decoded_same(card["words"], card["org"], s["words"], s["org"])
        # the one intended difference: RELOC's copy (the card's from SPRING's records through n1, ours from the table)
        pb = card["syms"]["PB"]
        want_card = sorted([f"move    #>${(-card['xd']) & 0xffffff:x},n1", f"move    #>${pb + card['xd']:x},r1",
                            "move    x:(r1),a", "move    a,x:(r1+n1)", "move    (r1)+"])
        want_sect = sorted([f"move    #>${CURVE_BANK:x},r1", f"move    #>${pb:x},r0", "move    x:(r1)+,a",
                            "move    a,x:(r0)+"])
        got_card, got_sect = sorted(l for c, _ in diff for l in c), sorted(l for _, d in diff for l in d)
        if (got_card, got_sect) != (want_card, want_sect):
            sys.exit(f"payload {tag}: the section's instructions differ from the card build's beyond RELOC:\n"
                     + "\n".join(f"  card {c}\n  sect {d}" for c, d in diff))
        print(f"  section {tag}: {len(s['words'])} words (the card's {len(card['words'])}, every branch long); "
              f"decoded, the card's instructions and targets but RELOC's copy ({len(got_card)} -> {len(got_sect)} lines)")
    hdr = ["; BLACKPYRAMIDS_303's DSP voice as an octabam DspSection, both payloads. GENERATED by",
           "; tools/ot303/octabam_module.py from tools/ot303/{lite/ot303_engine_lite.asm,host.asm} (hwprobe_image.source,",
           "; the card build's source): numbers for names (octabam's dsp_asm has no equ), backward branches as",
           "; displacements, RELOC copying from the module's table. Do not edit; edit those and regenerate.",
           "; SPDX-License-Identifier: MIT",
           "; SPDX-FileCopyrightText: 2026 Zac Kyoti",
           "; SPDX-FileCopyrightText: 2009 Robin Schmidt (Open303, MIT: the algorithm and constants ported here)"]
    (OUT / "bp_sect.asm").write_text("\n".join(hdr) + "\n" + text)
    sha = hashlib.sha256(text.encode()).hexdigest()
    data = ["# BLACKPYRAMIDS_303's DSP section data. GENERATED by tools/ot303/octabam_module.py -- do not edit.",
            "# PTABLE: run 1 (the engine's X block and the host's words, PB .. PB+215), RELOC's source (DspSection.ptable).",
            "# SUBST: what differs per payload (DspSection.subst): the stock code after the source, payload A's raw-path test.",
            f"SOURCE_SHA256 = {sha!r}   # bp_sect.asm below its header",
            "PTABLE = (" + ",".join(f"0x{v:06x}" for v in ptab) + ")",
            "SUBST = {" + ", ".join(f"{t!r}: {{" + ", ".join(f"{k!r}: {v!r}" for k, v in kv.items()) + "}"
                                    for t, kv in subst.items()) + "}"]
    (OUT / "bp_sect_data.py").write_text("\n".join(data) + "\n")
    print(f"  bp_sect.asm: {sum(1 for l in text.splitlines() if not l.endswith(':'))} lines, {back} backward branches "
          f"as displacements, sha256 {sha[:16]}...; table {len(ptab)} words")


def main():
    if sys.argv[1:] == ["--section"]:            # the DSP section alone (no standalone build needed)
        return write_section()
    ref = (WORK / "ot303_runtime.bin").read_bytes()
    src = runtime_source()
    for cpu in ("5407", "54455"):             # the standalone's ISA, and octabam's DRAM units'
        got = link_alone(src, dram.RESERVE, cpu)
        if got != ref:
            n = next((i for i in range(min(len(got), len(ref))) if got[i] != ref[i]), min(len(got), len(ref)))
            sys.exit(f"the runtime unit (-mcpu={cpu}) is not the standalone runtime: {len(got)} vs {len(ref)} B, "
                     f"first difference at +0x{n:x}")
    print(f"  the runtime unit: {len(ref)} B linked alone at 0x{dram.RESERVE:08x} (5407 and 54455) = the standalone "
          f"runtime, sha256 {hashlib.sha256(ref).hexdigest()}")
    # octabam's form is the MACHINES client (OT303_MC_CLIENT: the same sources, MACHINES' sites left to MACHINES);
    # its pin is its own bytes, linked alone at the same address for either CPU
    src = runtime_source(("OT303_MC_CLIENT",))
    rb = {cpu: link_alone(src, dram.RESERVE, cpu) for cpu in ("5407", "54455")}
    if rb["5407"] != rb["54455"]:
        sys.exit("bp_runtime.s (the client form) links differently for 5407 and 54455")
    ref = rb["5407"]
    sha = hashlib.sha256(ref).hexdigest()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "bp_runtime.s").write_text(src)
    # the manifest's pin (its `reference`) follows the runtime it was just proved against
    man = OUT / "manifest.py"
    m = man.read_text()
    m2 = re.sub(r'^RUNTIME_SHA256 = "[0-9a-f]{64}"$', f'RUNTIME_SHA256 = "{sha}"', m, count=1, flags=re.M)
    m2 = re.sub(r'sha256\n[0-9a-f]{8}\.\.\., for -mcpu', f'sha256\n{sha[:8]}..., for -mcpu', m2, count=1)
    if 'RUNTIME_SHA256 = "' + sha + '"' not in m2:
        sys.exit("manifest.py: no RUNTIME_SHA256 line to pin")
    if m2 != m:
        man.write_text(m2)
        print(f"  manifest.py: RUNTIME_SHA256 pinned to {sha[:16]}...")
    print(f"  bp_runtime.s (the MACHINES client form): {len(ref)} B linked alone at 0x{dram.RESERVE:08x} (5407 and "
          f"54455), sha256 {sha}")

    write_section()


if __name__ == "__main__":
    main()
