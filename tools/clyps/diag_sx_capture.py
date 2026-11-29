#!/usr/bin/env python3
"""DIAGNOSTIC C2-Z (CLYPS 2, 2026-11-29): record the unit's T1 engine-state snapshots from MIDI OUT.

The C2-Z image sends one SysEx per pattern change: F0 7D 43 5A, then 5 x CZ_SZ bytes as nibble pairs, F7. Five
snapshots: the tick before the change, the change's tick, +1, +4, +24 ticks. Each: a 16-byte header (cl_T, SCLK,
PLAY_BANK, ACT_PAT, PEND_BANK, PEND_PAT, cl_fdirty, cl_spd[0]) then the regions of cz_tab (patch_clyps.s).

  python3 tools/clyps/diag_sx_capture.py --list
  python3 tools/clyps/diag_sx_capture.py --port "Midihub MH-xxxx Port A" --out out/c2z/live_full.sxbin
      (Ctrl-C when done; every complete message is appended; a .txt beside it is human-readable)

Needs mido + python-rtmidi (pip install mido python-rtmidi).
"""
import argparse, struct, sys, time
import mido

HDR = (0x7d, 0x43, 0x5a)
CZ_SZ = 800
TAB = [(0x80000100, 64), (0x80000300, 64), (0x80000810, 72), (0x80000a50, 64), (0x80000c50, 16), (0x80000c94, 16),
       (0x80000db4, 32), (0x80000eb4, 48), (0x800010d4, 20), (0x80001100, 32), (0x80001388, 16), (0x80001508, 16),
       (0x80001558, 16), (0x80001828, 40), (0x80001900, 8), (0x80003c00, 112),
       ('cz_cnt', 32), ('cl_spd', 32), ('cl_spp', 16), ('cl_spb', 16), ('cl_cue', 32), ('cl_noskip..cl_spat', 20)]
NAMES = ["tick before", "change tick", "+1 tick", "+4 ticks", "+24 ticks"]


def decode(data):
    """data = the SysEx payload after the 3 header bytes -> 5 snapshots of CZ_SZ bytes (or None if short)."""
    nib = [b & 15 for b in data if b < 0x80]
    if len(nib) < 2 * 5 * CZ_SZ:
        return None
    raw = bytes((nib[2 * i] << 4) | nib[2 * i + 1] for i in range(5 * CZ_SZ))
    return [raw[i * CZ_SZ:(i + 1) * CZ_SZ] for i in range(5)]


def describe(snaps):
    out = []
    for name, s in zip(NAMES, snaps):
        T, sclk = struct.unpack(">II", s[:8])
        pb, ap, qb, qp = s[8:12]
        fd, spd = struct.unpack(">HH", s[12:16])
        out.append(f"  {name:12s} cl_T {T} SCLK {sclk} playing {chr(65 + pb)}{ap + 1:02d} cued {qb:#x}/{qp:#x} cl_fdirty {fd:#06x} cl_spd[0] {spd:#06x}")
    return "\n".join(out)


def regions(s):
    o = 16
    for a, n in TAB:
        yield a, s[o:o + n]
        o += n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--port")
    ap.add_argument("--out", default="capture.sxbin")
    a = ap.parse_args()
    if a.list or not a.port:
        print("MIDI inputs:", *mido.get_input_names(), sep="\n  ")
        return
    n = 0
    with mido.open_input(a.port) as port, open(a.out, "ab") as f, open(a.out + ".txt", "a") as t:
        print(f"listening on {a.port}; writing {a.out} (Ctrl-C to stop)")
        try:
            for msg in port:
                if msg.type != "sysex" or tuple(msg.data[:3]) != HDR:
                    continue
                snaps = decode(msg.data[3:])
                if snaps is None:
                    print(f"short message ({len(msg.data)} bytes), skipped")
                    continue
                n += 1
                f.write(b"".join(snaps))
                f.flush()
                t.write(f"== capture {n} {time.strftime('%H:%M:%S')}\n{describe(snaps)}\n")
                t.flush()
                print(f"capture {n}:\n{describe(snaps)}")
        except KeyboardInterrupt:
            pass
    print(f"{n} capture(s) in {a.out}")


if __name__ == "__main__":
    main()
