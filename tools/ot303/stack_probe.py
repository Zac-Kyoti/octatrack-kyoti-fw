#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2027 Zac Kyoti
"""stack_probe.py [FRAMES]: how deep each stock task's stack gets with BlackPyramids playing (backlog 59), under ot_emu.

The frame interrupt runs on the stack of whatever task it interrupts, so its depth (stock's frame work + BP's render)
lands on every task's stack in turn. The task stacks start zeroed; after the run, the lowest written word of each is
its high-water mark. Two runs of OT303_IMAGE (default: the standalone card form): no BP track (the Part as loaded),
and verify_ot303's src-seq scene (BP on T2 and T6 playing the test lines, locks and slides). Prints each stack's
deepest use in both and the difference: what BP's render adds at its deepest. An emulator figure: the task mix and
the interrupt timing are ot_emu's, so it is a lower bound of the unit's worst case, not the unit's."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_ot303 as v  # noqa: E402

# the stock tasks (their create calls, 0x400005fc: TCB, entry, priority, stack, size)
TASKS = [('UI tick 0x40056c40 p3', 0x460d51d4, 0x800), ('0x4005593c p4', 0x460d4780, 0x800),
         ('0x4001ee30 p5', 0x460bc42c, 0x800), ('0x40005540 p6', 0x46c7ea20, 0x1000),
         ('0x4008445c p1', 0x460d9de4, 0x4000), ('0x4009203c p2', 0x460dee38, 0x2000),
         ('0x40061a94 p1', 0x460d6de4, 0x2000), ('0x40091d18 p2', 0x460fabd4, 0x2000),
         ('0x400921c4 p2', 0x460fdd44, 0x2000), ('timestretch 0x40098a5c p1', 0x4610555c, 0x2000)]


def deepest(b):
    for i in range(0, len(b), 4):
        if b[i:i + 4] != b'\0\0\0\0': return len(b) - i
    return 0


def probe(pokes, frames):
    dump = {'s%d' % i: (base, size) for i, (_, base, size) in enumerate(TASKS)}
    _, rc, _, got, out = v.run(v.IMAGE, 1, v.SRC[1], pokes, None, None, None, dump, frames, None)
    if rc != 0 or len(got) != len(TASKS): raise SystemExit('ot_emu failed (rc %d, %d dumps):\n%s' % (rc, len(got), out[-2000:]))
    return [deepest(got['s%d' % i]) for i in range(len(TASKS))]


def main():
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else v.SEQ_FRAMES
    bp = v.ot303_pokes((1, 5)) + v.line_pokes((5,)) + v.line_pokes((1,), v.LINE2, v.LOCKS2, v.CONDS2)
    print('image %s, %d frames' % (v.IMAGE, frames))
    a, b = probe([], frames), probe(bp, frames)
    for (name, base, size), x, y in zip(TASKS, a, b):
        print('  %-27s stack 0x%08x+0x%04x: no BP %5d B, BP playing %5d B (%+d), free %5d B' % (name, base, size, x, y, y - x, size - y))


if __name__ == '__main__':
    main()
