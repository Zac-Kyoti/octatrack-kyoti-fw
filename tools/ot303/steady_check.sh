#!/bin/bash
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
#
# steady_check.sh [REV] [FRAMES]: the Modwerk-base form's ot_record (cf/record.c, OT303_BASE_RUNTIME) at REV (default
# HEAD~1) against the working tree, on the host, in both input mixes (busy: QUIET_EXIT 300; long quiet: 40) and four
# seeds, FRAMES frames each (default 50,000,000) x two voices. Every record word and voice byte must match: the
# record.c speed-ups for the base form (the steady frame, the idle sweep) change nothing the DSP is sent.
set -e
cd "$(dirname "$0")"
REV=${1:-HEAD~1}; N=${2:-50000000}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/old"
for f in $(git ls-tree --name-only "$REV" cf/); do git show "$REV:tools/ot303/$f" > "$T/old/$(basename "$f")"; done
LT="-DOT303_LITE -DOT303_ATK05 -DOT303_NO_RESGUARD -DOT303_LITE_LOG2N=3 -DOT303_BASE_RUNTIME"
bad=0
for q in 300 40; do
  cc -O2 -w $LT -DQUIET_EXIT=$q -I"$T/old" steady_check.c "$T/old/record.c" "$T/old/params.c" -o "$T/a"
  cc -O2 -w $LT -DQUIET_EXIT=$q -DCOUNT_STEADY -Icf steady_check.c cf/record.c cf/params.c -o "$T/b"
  for seed in 1 2 3 4; do
    "$T/a" "$N" $seed > "$T/a.txt" 2>/dev/null; "$T/b" "$N" $seed > "$T/b.txt" 2> "$T/b.err"
    if cmp -s "$T/a.txt" "$T/b.txt"; then r=IDENTICAL; else r=DIFFER; bad=1; fi
    echo "mix $q seed $seed: $r ($(cat "$T/b.err"))"
  done
done
exit $bad
