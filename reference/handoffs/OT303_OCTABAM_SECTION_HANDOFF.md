# BLACKPYRAMIDS_303 in octabam as an ordinary DSP section (handoff, 2026-12-14)

From the SC session (worktree `sc-mon3`) to the BP session (kyoti-m4-22). The author asked for this.

**Goal (the author's words):** make BP303 as flexible about being part of a remix as OCTA303 is. Today
BLACKPYRAMIDS_303 can be in an octabam remix only with stock effects. OCTA303 sits in
`remixes/community/acidtrack` beside DEVILISH, DISTORX, VCA160, FET76, MODULATION, VERBERATION, KEYBUS
and LOAD METER.

Scope: BP's **octabam form only** (`octabam-modules/blackpyramids-303/`, and octabam's wrapper
`modules/blackpyramids-303/`). The standalone, the KYOTI images (V1.9BC) and the Modwerk port do not change.
The voice must stay bit-exact. If anything audible changes, it goes through an A/B pack first.

## 1. Why BP is refused today

All line numbers are in octabam main `8d59e910`. A scratch clone is at `sc-mon3/out/octabam-sc`.

1. **BP is a DSP source machine (`Module.dsp_source`), not a `DspSection`.**
   - `bp_image.integrate()` runs last, after every DSP pass. It does all of the following:
     - writes the voice (1,027 words) over SPRING REV's P module (org P:$1252 / B $1012, fixed in the generated `bp_dsp_A/B.asm`);
     - moves DARK REV's 35-word helper;
     - patches the source seam `move a,x:>$20e` (A P:$39C, B P:$1A2) to `jsr` the host;
     - rewrites SPRING's five X records (716 words);
     - points SPRING's dispatch at the passthrough stub.
   - None of this takes part in placement, and none of BP's memory is declared as claims.
   - So the builder can only allow it with stock effects:
     - `tools/build/build_bus.py` ~4392 refuses any module with a `dsp` (schema.py 1742-1748 says so too);
     - ~4226 refuses a source machine beside tail records or window records.
2. **The clash is concrete, not hypothetical.** BP needs SPRING REV left out of the remix. Leaving SPRING out puts
   its P words into the donor region (`_harvest_listed()`, build_bus.py ~319). The builder packs every
   other DSP effect's code into that region, and BP then writes over it.
3. **The declared conflict.** BP's manifest lists SIDECHAIN_COMPRESSOR with two reasons:
   - "both take SPRING REV's program words": true in KYOTI only. In octabam, SC loads on demand into the window.
   - "the SC key bus is in the voice's Y": still true (§3).

## 2. The model to copy: OCTA303 SEAM (`modules/octa303-seam/manifest.py`)

- `kind=Kind.HYBRID` with an ordinary `dsp=DspSection(...)`. The builder packs `o3h.asm` into the donor
  region like any effect's code.
- **The same seam as BP:** `DspHook({"A": 0x39C, "B": 0x1A2}, (0x567000, 0x00020E), "oh01s", …)`.
  - A track whose source record carries the signature ($a303 / $0303) is rendered into X:0, and the stock code continues after the source (A P:$426, B P:$221).
  - Any other record returns into the stock source untouched.
  - BP's host does the same (`CONT` A $426 / B $221).
- Its tables are its `ptable`.
- Its state is a claim: `DspRange("x", 0x7C00, 0x100, …)`, which the overlap check enforces.
- No `dsp_source`, no `pressure_blocker`, no SPRING requirement.

## 3. BP's memory today, against what octabam already claims

| BP's | Where | What octabam already claims there |
| --- | --- | --- |
| Voice P code | 1,027 words over SPRING (fixed org) | none once it is packed by the builder |
| X block + constants | first-frame copy to X:$7b24 (bp_image docstring); `bp_dsp_A.asm` XB=$7b40, $70 words; source = SPRING's X records (716 words) | OCTA303 SEAM X:$7C00-$7CFF (adjacent, not overlapping; the two conflict on the ColdFire anyway) |
| Y: tanh $7a5 (1,026 words), lite table $ba7 (756), state $f40 ($ab) -> **Y:$7a5-$feb**, streamed from the ColdFire, never uploaded | both cores | **SIDECHAIN_COMPRESSOR Y:$7f0-$9ff** (key bus + MON); single private words the ledger finds in source: DELAY SERVER (B) $903, $907-$90A, $90D, REVERB SERVER (A) $905, $906, $9F0-$9F6; words the ledger does NOT see (§3a): SEND $900, $9C1, $9C2, CHARACTER / CHARACTER TXTR $990, $991; VARISPEED_EMUS Y:$a00-$fff (not an octabam module today) |

BUSDELAY's Y:$0-$7fff and BUSVERB's Y:$800-$57ff claims are `half_relative`: they resolve into the shared
window, not low Y, so they do not reach BP's Y (correction from the BP session's recon, octabam `1720744b`).

**3a. The ledger's blind spot.** Its source scan matches only four-digit literals such as `y:>$09xx`, so
it misses SEND's writes (`send_client.asm` 179-246) and CHARACTER's reads (`character.asm` 296-342). When
BP declares its Y as a claim, grep the module sources as well; a clean ledger is not proof on its own.

The SC session moves SC's key bus out of $7f0-$9ff (§5).

## 4. Proposed work (BP session)

1. **Make the voice a `DspSection`.**
   - Make the asm relocatable; `tools/ot303/octabam_module.py` generates it at a fixed org today.
   - Enter it from a `DspHook` at the seam, exactly as OCTA303 SEAM does.
   - Drop the integrate step's SPRING-specific work: the P overwrite, the DARK REV move, the X-record rewrite and the dispatch stub.
   - SPRING REV becomes optional for the remix. The builder harvests it only when the remix leaves it out.
2. **Move the X data into a builder-placed table.**
   - The 716 X words become `ptable` / `ptable2`. The build puts them in the curve bank X:$4840 when DJ EQ is gone, otherwise in P before the code, otherwise in a given-up effect's exclusive X data (schema.py ~770-790).
   - Constraint: once a module has a table, every `p:(` in its code is the table.
   - Either the first-frame copy reads its source through the rewritten `$fab1e0` base, or the engine reads the table in place. That is your call.
3. **Declare every BP DSP word as a claim:** `Claims(dsp_ranges=(DspRange("y", 0x7a5, …), DspRange("x", …)))`. The ledger then checks BP against every module, instead of the blanket rules.
4. **Thin the conflict list.**
   - Keep: ANALOG BD, SYNTH MACHINE and OCTA303, for the seam, row 5/6 and the FLEX renderer entry.
   - Drop: SPRING REV, TAPE ECHO and SIDECHAIN_COMPRESSOR. Drop SC only once its key bus has moved and the claims agree.
5. **DSP load.**
   - `pressure_blocker` stays until BP can be priced. octabam's pressure check renders each DSP module at its declared dearest settings (`tools/verify/acceptance.py` ~191).
   - To be flexible, BP needs those settings and a way for the check to render a signed record. Your profiler numbers (item 31, one BP per core in a heavy FX set) are the evidence for that.
   - DEVILISH, VERBERATION and similar sit on the same cores as the voice. Measure them on the MKI.
6. **Size.** About 1,027 P words plus 716 X words have to fit the donor region beside the remix's other effects.
   - A remix leaving SPRING out still frees its 1,063 P words.
   - A rich remix may not have room. The build will say so, and that is a fair answer.

## 5. What the SC session does (ours)

- Move SC's octabam key bus and MON words ($210 words, both cores) out of Y:$7f0-$9ff:
  - The octabam form already substitutes the addresses (`@KEYB@`, `@KEYB1@`, `@MONB@`, sidechain-compressor manifest ~116).
  - We first survey free Y in octabam with the ledger and a grep of every module's source (§3a), avoiding BP's Y:$7a5-$feb (fixed: the ColdFire streams to it).
  - KYOTI's $7df0-$7fff spot breaks octabam's +$3DFD slot rule by 14 words, so it can't be reused as-is.
- This also clears SC's present overlap with DELAY SERVER / REVERB SERVER.
- We tell you the new range when it is chosen.

## 6. Proof, per the octabam checklist (memory `octabam-module-pr-checklist`)

- **Bit-exact voice:** the section form renders the same words as the current octabam form (the existing BP octabam gates and the dsp_host comparison).
- **Test remixes:**
  - `test/blackpyramids-303` builds byte-identically, or explains why not;
  - a new test remix with BP plus DSP effects (e.g. DEVILISH, MODULATION, VERBERATION, with SPRING kept);
  - after §5, BP plus SIDECHAIN_COMPRESSOR.
- **Gates:** `make bus`, `make docs` / `verify-docs`. Never `make reach`, refhash or a whole-remix check locally (octabam AGENTS.md).
- **On the MKI:**
  - the OCTABAM45 checklist (one BP per core on every path, cued Part switches, ties, project round trip);
  - BP's tone with each new effect running;
  - DSP load.
- **Order:** octabam #1422 (the lite-voice pin) is open and waits on Sam. This would be a later PR.
  - First an issue to Sam: the section form makes BP an ordinary hybrid, and his builder needs no change.
  - Ask the author before any push, PR or post, and post as Zac Kyoti.

## 7. Pointers

- octabam scratch clone: `~/Documents/octatrack-kyoti-fw-sc-mon3/out/octabam-sc` (main `8d59e910`, plus the SC pin branch `sc-key127`; don't build in it while the SC session uses it, make your own).
- BP octabam form: `octabam-modules/blackpyramids-303/{manifest.py,bp_image.py,bp_dsp_A.asm,bp_dsp_B.asm,bp_dsp_data.py,bp_runtime.s}`; generator `tools/ot303/octabam_module.py`.
- Model: octabam `modules/octa303-seam/{manifest.py,o3h.asm}`, `modules/keybus/manifest.py` (a small hook + X claims), `remixes/community/acidtrack/remix.py`.
- Builder: `tools/build/build_bus.py` ~296-330 (hooked sections, tail), ~523 (DSP placement), ~4219-4230 and ~4385-4400 (the source-machine refusals); `tools/remix/schema.py` `DspSection` (~746), `pressure_blocker` / `dsp_source` (~1739).
- Add this item to `reference/BLACKPYRAMIDS_303_BACKLOG.md` (yours).
