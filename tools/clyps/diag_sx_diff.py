#!/usr/bin/env python3
"""DIAGNOSTIC C2-Z: compare captures (tools/clyps/diag_sx_capture.py's .sxbin files).

  python3 tools/clyps/diag_sx_diff.py A.sxbin [B.sxbin]
     one file: for each capture in it, what changed between its five snapshots (per region, with addresses)
     two files: capture i of A against capture i of B, snapshot by snapshot (the live-FULL case against the saved copy)
"""
import sys, struct
from diag_sx_capture import CZ_SZ, TAB, NAMES, describe

def caps(path):
    b = open(path, "rb").read(); n = len(b) // (5 * CZ_SZ)
    return [[b[(c * 5 + i) * CZ_SZ:(c * 5 + i + 1) * CZ_SZ] for i in range(5)] for c in range(n)]

def regdiff(x, y):
    o = 16; out = []
    for a, n in TAB:
        d = [i for i in range(n) if x[o + i] != y[o + i]]
        if d:
            runs = []
            for i in d:
                if runs and i <= runs[-1][1] + 2: runs[-1][1] = i
                else: runs.append([i, i])
            out.append((a, [((hex(a + s) if isinstance(a, int) else f"{a}+{s}"), x[o + s:o + e + 1].hex(), y[o + s:o + e + 1].hex()) for s, e in runs]))
        o += n
    return out

def show(out):
    for a, runs in out:
        for addr, xv, yv in runs:
            print(f"    {addr}: {xv}  ->  {yv}")

A = caps(sys.argv[1])
if len(sys.argv) == 2:
    for ci, snaps in enumerate(A):
        print(f"== capture {ci + 1}\n{describe(snaps)}")
        for i in range(1, 5):
            print(f"  {NAMES[i - 1]} -> {NAMES[i]}:")
            show(regdiff(snaps[i - 1], snaps[i]))
else:
    B = caps(sys.argv[2])
    for ci, (sa, sb) in enumerate(zip(A, B)):
        print(f"== capture {ci + 1}: {sys.argv[1]} vs {sys.argv[2]}")
        for i in range(5):
            print(f"  [{NAMES[i]}] A: {describe([sa[i]]).strip()}\n  {' ' * len(NAMES[i])}   B: {describe([sb[i]]).strip()}")
            show(regdiff(sa[i], sb[i]))
