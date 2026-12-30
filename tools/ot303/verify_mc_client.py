#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
BLACKPYRAMIDS_303 as a MACHINES client in a built octabam image: verify_ot303's machine list and SRC SETUP jobs
(ui, park), driven by the panel's keys, so every choice goes through MACHINES' commits (mc_commit: its admit
question, then BLKPYRAMD's change hook) and its page publishing. The image and its platform runtime's symbols come
from the octabam clone that built it (`make bus REMIX=test/blackpyramids-303`).

  ui T2 / T6    STATIC -> BLKPYRAMD on either core: signed in both Part copies, the defaults, the page as its
                row's (bp_mc_row, as MACHINES gives it, in mc_pb_table)
  ui T3         a second one on T2's core: refused (bp_mc_admit, ONE 303 PER CORE!), nothing changed
  flex round trip   BLKPYRAMD -> FLEX: the Part as stock left it, outside NEIGHBOR's twelve bytes (MACHINES' new-track
                init skipped: the change hook owns the switch), the defaults parked
  park away / return / pokes   its knobs kept while the track is another machine and back when it returns -- the
                parked mark and PTCH / CUT, which MACHINES signs over before the change hook enters, included
  park edit     the client's SRC SETUP row on a FLEX track edits nothing (octabam #1635): the Part as stock left it

    python3 tools/ot303/verify_mc_client.py OCTABAM_CLONE [IMAGE]      (IMAGE: the clone's out/mainos_bus.bin)
"""
import os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent


def main(argv):
    if len(argv) not in (1, 2):
        sys.exit(__doc__)
    clone = pathlib.Path(argv[0]).resolve()
    image = pathlib.Path(argv[1]).resolve() if len(argv) == 2 else clone / 'out/mainos_bus.bin'
    os.environ['OT303_UI_ONLY'] = '1'
    os.environ['OT303_MC_CLIENT'] = '1'
    sys.path.insert(0, str(HERE))
    import verify_ot303 as V
    V.IMAGE = str(image)
    V.ELF = str(clone / 'out/platform/runtime/runtime.elf')
    plain = V.syms

    def syms():
        """the platform link's symbols; the generated unit's file-statics are `<unit>__name` (octabam_module.split):
        each also under its plain name, as the standalone runtime's ELF names it"""
        out = plain()
        for k, v in list(out.items()):
            for u in ('control', 'record', 'params', 'ytab'):
                if k.startswith(u + '__') and k[len(u) + 2:] not in out:
                    out[k[len(u) + 2:]] = v
        return out
    V.syms = syms
    print(f'image {image}\nruntime symbols {V.ELF}')
    return V.main()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
