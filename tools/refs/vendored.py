#!/usr/bin/env python3
"""What we copied from octabam (and how far our Modwerk clones lag): keep it current.

Why. tools/dram/ copied octabam's loader and its arena facts on 2026-10-06 (36a056c5). Nine days
later octabam fixed a fact we had copied (a49a38de: PURGE SAMPLES' bank-walk end is not the arena
base) and nothing told us: every DRAM FINAL froze on PURGE SAMPLES until 2026-12-01. The daily
refresh reported "new commits", hundreds of them, not "a file you copied changed".

What. VENDORED lists each file of ours that copies (or restates facts from) an upstream file, and
the upstream commit we last REVIEWED it at. Any upstream commit after that which touches the
upstream file is drift: read it, port what applies, then move `reviewed` to the commit you read up
to (even when nothing applied -- say so in the commit). MODWERK_CLONES are the local Modwerk
checkouts we build modules in; they are reported when behind origin/main.

    python3 tools/refs/vendored.py            # fetch, then report; exit 1 on drift
    python3 tools/refs/vendored.py --offline  # no fetch (what the builders run)

tools/dram/dram.py refuses to build a DRAM image while a row has drift (KYOTI_ALLOW_VENDOR_DRIFT=1
overrides, for a diagnostic only); tools/refs/refresh.sh runs this daily and notifies.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLONES = {"octabam": ROOT / "refs" / "octabam"}
BRANCH = "origin/main"

# (our file, upstream, upstream path, reviewed-up-to commit, what we take)
VENDORED = [
    ("tools/dram/loader.S", "octabam", "tools/remix/loader.S", "47e69fea",
     "copy (its early.inc / preboot units are REMIX SWITCH's: not used)"),
    ("tools/dram/pack.py", "octabam", "tools/remix/pack.py", "47e69fea", "copy"),
    ("tools/dram/depack.py", "octabam", "tools/ghidra/depack.py", "47e69fea", "copy"),
    ("tools/dram/dram.py", "octabam", "tools/remix/arena.py", "47e69fea",
     "the arena's sites and geometry (a49a38de applied 2026-12-01; the per-remix sizing is ours)"),
    ("tools/ot303/dram.py", "octabam", "tools/remix/arena.py", "47e69fea",
     "the arena's sites and geometry (a49a38de applied 2026-12-01)"),
    ("tools/ot303/cf/loader.S", "octabam", "tools/remix/loader.S", "47e69fea",
     "derived (OT-303's own loader on octabam's design)"),
]

MODWERK_CLONES = [Path.home() / "Documents" / "modwerk"]


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def drift(fetch=False):
    """[(our file, upstream path, [commit lines])] for every row with unreviewed upstream commits."""
    if fetch:
        for repo in {CLONES[r[1]] for r in VENDORED}:
            _git(repo, "fetch", "-q", "origin")
    out = []
    for ours, up, path, reviewed, _ in VENDORED:
        repo = CLONES[up]
        r = _git(repo, "log", "--format=%h %ad %s", "--date=short", f"{reviewed}..{BRANCH}", "--", path)
        if r.returncode:
            out.append((ours, f"{up}:{path}", [f"(cannot read {repo}: {r.stderr.strip()[:120]})"]))
        elif r.stdout.strip():
            out.append((ours, f"{up}:{path}", r.stdout.strip().splitlines()))
    return out


def modwerk_lag(fetch=False):
    out = []
    for d in MODWERK_CLONES:
        if not (d / ".git").exists():
            continue
        if fetch:
            _git(d, "fetch", "-q", "origin")
        n = _git(d, "rev-list", "--count", f"HEAD..{BRANCH}").stdout.strip()
        if n and n != "0":
            when = _git(d, "log", "-1", "--format=%ad", "--date=short").stdout.strip()
            out.append((d, int(n), when))
    return out


def main():
    fetch = "--offline" not in sys.argv
    bad = drift(fetch)
    for ours, up, commits in bad:
        print(f"DRIFT  {ours}  <-  {up}: {len(commits)} unreviewed commit(s)")
        for c in commits[:10]:
            print(f"         {c}")
    for d, n, when in modwerk_lag(fetch):
        print(f"BEHIND {d}: {n} commit(s) behind origin/main (checked out {when}); "
              f"build Modwerk modules from a fresh worktree of origin/main")
    if not bad:
        print(f"vendored: {len(VENDORED)} copied files current with their upstream")
    return 1 if bad else 0


def refuse_on_drift(who):
    """Called by builders that use the copies: refuse while a copied upstream file has moved."""
    if os.environ.get("KYOTI_ALLOW_VENDOR_DRIFT") == "1":
        return
    bad = drift(fetch=False)
    if not bad:
        return
    print(f"\n  {who}: refusing to build -- an upstream file we copied has changed since we last read it:",
          file=sys.stderr)
    for ours, up, commits in bad:
        print(f"    {ours}  <-  {up}  ({len(commits)}: {commits[0]})", file=sys.stderr)
    print("  Read those commits, port what applies, move `reviewed` in tools/refs/vendored.py.\n"
          "  KYOTI_ALLOW_VENDOR_DRIFT=1 builds anyway (diagnostics only).\n", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    sys.exit(main())
