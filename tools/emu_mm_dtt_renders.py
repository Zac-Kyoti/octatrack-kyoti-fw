#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2026 Zac Kyoti
"""
MUTE_MODES DT-T, rendered (octabam's C++ port `ot_emu --dsp`, the DSP's own audio), on the factory
OT DEMO as the author exported it (~/Desktop/OT Backup/KYOTI/OT DEMO + its 25 AUDIO/ELEKTRON
samples, staged here). T8 is the demo's master track, so it is never muted; the track under test
plays alone: every other track is muted in OT before the start, which MUTE_MODES then holds
(stock's cut) after the switch to DT-T.

  locks  (Modwerk #2502)  pattern A12, T2: PTCH locks 124/4/64/39 on steps 1/5/9/13. Muted in DT-T
         right after its first trig, its sound rides on; its pitch must stay that of the last step it
         played. Checked as the dominant frequency every 200 ms while the tail is above -50 dBFS.
         (Stock 0x4009d1e8 copied each later step's locks into the riding voice: 0.2.4 and earlier
         cycle through all four pitches.)
  unmute pattern A12, T2, muted after its first trig and unmuted in the sixteenth before step 9's
         trig (the sequencer prepares a step a whole step ahead): step 9 sounds with its own PTCH
         lock (~673 Hz), not the one from before the mute (~950 Hz).
  edge   pattern A12, T2 muted in the sixteenth before step 9's trig: the note ringing from step 5
         (~474 Hz) keeps its pitch through step 9 (the trig was prepared while the track played).
  tail   (Modwerk #2504)  pattern A05 (the project's own), T3: HEAVEN, one trig a bar, muted in DT-T
         right after its first trig: it rings to its end, then no later trig may sound (no 100 ms
         window above -60 dBFS once it has fallen below -80).

    python3 tools/emu_mm_dtt_renders.py [--image out/mainos_mute_modes.bin] [--cases locks,tail]
    ot_emu: $MM_OT_EMU, else out/otemu/ot_emu (copy any octabam clone's out/emu/ot_emu, or build it
    with that clone's tools/emu/ot_emu/CMakeLists.txt). Each render ~2 min; both run at once.
"""
import argparse, os, pathlib, re, subprocess, sys, wave
import numpy as np
sys.stdout.reconfigure(line_buffering=True)
ROOT = pathlib.Path(__file__).resolve().parent.parent
OCTABAM = ROOT / "refs" / "octabam"
KYOTI = pathlib.Path.home() / "Desktop" / "OT Backup" / "KYOTI"
DEMO = KYOTI / "OT DEMO"
OUT = ROOT / "out" / "mm_dtt"
EMU = pathlib.Path(os.environ.get("MM_OT_EMU", ROOT / "out" / "otemu" / "ot_emu"))
SEQ_SELECT = 0x400a1030          # the sequencer's own (bank, pattern) select
GATE_LO, MUTE_BYTE = 0x800000df, 0x8000000a
CASES = {   # name: (pattern or None, track 0-based, [(frame, every track muted?)], frames)
    "locks": (11, 1, [(150, True)], 24000),
    "unmute": (11, 1, [(150, True), (2700, False)], 6000),
    "edge": (11, 1, [(2700, True)], 6000),
    "tail": (None, 2, [(200, True)], 24000),
}
WIN_AFTER_STEP9 = (2950, 3300)        # frames: past step 9's trig (~2850), before step 13's
fails = []


def check(ok, what):
    print(f"  {'PASS' if ok else 'FAIL'}  {what}")
    if not ok:
        fails.append(what)


def stage():
    card = OUT / "otdemo_card.img"
    if card.exists():
        return card
    os.chdir(OCTABAM)
    sys.path.insert(0, str(OCTABAM / "tools"))
    import toolpath  # noqa: F401
    import emu_rtos as er
    audio = [f"{p}:AUDIO/ELEKTRON/{p.name}" for p in sorted((KYOTI / "AUDIO" / "ELEKTRON").iterdir())
             if p.suffix.lower() == ".wav" and not p.name.startswith("._")]
    assert len(audio) == 25, f"expected the demo's 25 samples, found {len(audio)}"
    img, _ = er.stage_project(str(DEMO), "OCTABAM", "RIG", tree=str(OUT / "_tree"), audio=audio)
    OUT.mkdir(parents=True, exist_ok=True)
    card.write_bytes(img)
    os.chdir(ROOT)
    return card


def launch(image, card, name, case):
    pattern, t, events, frames = CASES[case]
    others = 0x7f & ~(1 << t)            # every track but T8 (master) and the one under test
    steps = []
    if pattern is not None:
        steps += ["--step", f"-:call:{SEQ_SELECT:#x},0,{pattern}"]
    steps += ["--step", f"-:poke:{GATE_LO:#x}=0x0;{MUTE_BYTE:#x}={others:#x}",
              "--step", f"20:poke:{GATE_LO:#x}=0x2"]
    for f, all_muted in events:
        steps += ["--step", f"{f}:poke:{MUTE_BYTE:#x}={0x7f if all_muted else others:#x}"]
    args = [str(EMU), "--image", str(image), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
            "--load-ms", "20000", "--dsp", "--main-level", "64", "--sequencer", "--internal-clock",
            "--frames", str(frames), "--audio-out", str(OUT / name)] + steps
    return subprocess.Popen(args, stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)


def render(name):
    log = (OUT / f"{name}.log").read_text()
    start = int(re.search(r"transport start at frame (\d+)", log).group(1))
    w = wave.open(str(OUT / f"{name}_core0.wav"))
    n, ch, sw = w.getnframes(), w.getnchannels(), w.getsampwidth()
    b = np.frombuffer(w.readframes(n), dtype=np.uint8).reshape(n, ch, sw)
    x = b[:, :, 0].astype(np.int32) | (b[:, :, 1].astype(np.int32) << 8) | (b[:, :, 2].astype(np.int32) << 16)
    x = np.where(x >= 1 << 23, x - (1 << 24), x)
    return x[start:, 2:6].astype(np.float64) / (1 << 23)    # TX slots 2-5: the mains


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default=str(ROOT / "out" / "MUTE_MODES" / "mainos_mute_modes.bin"))
    ap.add_argument("--cases", default="locks,unmute,edge,tail")
    a = ap.parse_args()
    image = pathlib.Path(a.image).resolve()
    card = stage()
    tag = image.stem
    cases = a.cases.split(",")
    procs = {c: launch(image, card, f"{tag}_{c}", c) for c in cases}
    for p in procs.values():
        p.wait()
    print(f"=== {image.name} ===")
    for c in cases:
        y = render(f"{tag}_{c}")
        mono = y.sum(axis=1)
        win = 4410
        lev = [20 * np.log10(np.sqrt((y[i:i + win] ** 2).mean()) + 1e-12) for i in range(0, len(y) - win, win)]
        if c == "locks":
            W, f = 8192, []
            mutes = CASES[c][2][0][0] * 16 + 8192   # past the mute, and a window's length
            for i in range(mutes, len(mono) - W, 2 * win):
                if 20 * np.log10(np.sqrt((y[i:i + W] ** 2).mean()) + 1e-12) < -50:
                    break
                s = np.abs(np.fft.rfft(mono[i:i + W] * np.hanning(W)))
                f.append(round((np.argmax(s[20:]) + 20) * 44100 / W))
            print(f"  T2's pitch after the mute, every 200 ms (Hz): {f[:24]}")
            check(len(f) >= 5 and max(f) <= min(f) * 1.02,
                  "locks: a muted DT-T tail keeps the pitch of the step it played")
        elif c in ("unmute", "edge"):
            W = 8192
            lo, hi = (f * 16 for f in WIN_AFTER_STEP9)
            f = []
            for i in range(lo, hi - W // 2, 1102):
                sp = np.abs(np.fft.rfft(mono[i:i + W] * np.hanning(W)))
                f.append(round((np.argmax(sp[20:]) + 20) * 44100 / W))
            want = 673 if c == "unmute" else 474
            print(f"  {c}: T2's pitch after step 9's trig (Hz): {f}")
            check(f and all(abs(v - want) <= want * 0.02 for v in f),
                  f"{c}: {'the first trig after the unmute has its own lock' if c == 'unmute' else 'a trig prepared before the mute leaves the tail alone'} (~{want} Hz)")
        else:
            gone = next((i for i, v in enumerate(lev) if i > 5 and v < -80), None)
            late = [round(v) for v in lev[gone:]] if gone is not None else []
            print(f"  T3's level every 100 ms (dBFS): {[round(v) for v in lev[:gone + 5 if gone else 60]]}")
            check(gone is not None and max(lev[:gone]) > -40, "tail: the muted DT-T tail is heard, then rings to its end")
            check(gone is not None and max(late) < -60, "tail: no later trig sounds once it has ended")
    print(f"\n{'ALL PASS' if not fails else f'{len(fails)} FAIL'}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
