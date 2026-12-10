#!/bin/bash
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
#
# A private dsp_host with -pxword off=val (raw param words, written after -params' 7-bit ones),
# built into out/dsp_host_px/ from the vendored source and libraries. The vendored binary is
# shared by every worktree (vendor/ is a symlink) and other sessions' runs use it, so it is
# never rebuilt in place. emu_sc_dsp3.py's MUTED SC KEY checks need it:
#   tools/build_dsp_host_pxword.sh && SC_DSP_HOST=out/dsp_host_px/dsp_host python3 tools/emu_sc_dsp3.py
set -euo pipefail
cd "$(dirname "$0")/.."
V="$PWD/vendor/dsp56300"; B="$V/build/source"; O=out/dsp_host_px
mkdir -p "$O"
python3 - "$V/source/dsp_host/dsp_host.cpp" "$O/dsp_host.cpp" <<'PY'
import sys
s = open(sys.argv[1]).read()
def sub(o, n):
    global s
    assert s.count(o) == 1, o
    s = s.replace(o, n)
sub("    std::vector<std::pair<TWord, TWord>> pokeY;\n",
    "    std::vector<std::pair<TWord, TWord>> pokeY;\n    std::vector<std::pair<TWord, TWord>> pokeP;   // -pxword off=val\n")
sub('        else if (k == "-pokey") {', '''        else if (k == "-pxword") {
            std::string t(argv[++i]);
            for (char* p = strtok(&t[0], ","); p; p = strtok(nullptr, ",")) {
                char* eq = std::strchr(p, '=');
                if (!eq) continue;
                *eq = 0;
                a.pokeP.emplace_back(strtoul(p, nullptr, 16), strtoul(eq + 1, nullptr, 16));
            }
        }
        else if (k == "-pokey") {''')
sub("        setParams(inst[k].pv);\n",
    "        setParams(inst[k].pv);\n        for (auto& pw : a.pokeP) mem.set(MemArea_X, pblock + pw.first, pw.second);\n")
sub("            setParams(I.pv);\n",
    "            setParams(I.pv);\n            for (auto& pw : a.pokeP) mem.set(MemArea_X, pblock + pw.first, pw.second);\n")
open(sys.argv[2], "w").write(s)
PY
c++ -O3 -DNDEBUG -funroll-loops -Ofast -flto -std=gnu++17 -arch arm64 -DASMJIT_STATIC -DDSP56300_DEBUGGER=0 \
    -I"$V/source" -I"$V/source/dsp56kEmu/.." -I"$V/source/dsp56kBase/.." -I"$V/source/asmjit/src" \
    "$O/dsp_host.cpp" -o "$O/dsp_host" \
    "$B/dsp56kEmu/libdsp56kEmu.a" "$B/dsp56kBase/libdsp56kBase.a" "$B/asmjit/libasmjit.a" -lpthread -w
echo "built $O/dsp_host"
