# Clyps — user manual

*Draft for review. Outline and voice approved by the author, 2026-11-15. This is a living document: it changes
whenever Clyps does. It covers both firmware images that carry Clyps, KYOTI with Clyps and the standalone Clyps image
(§14); both include Direct Jump Kyoti.*

1. [What Clyps is](#1-what-clyps-is)
2. [The big ideas](#2-the-big-ideas)
3. [The controls](#3-the-controls)
4. [Opening Clyps and reading the view](#4-opening-clyps-and-reading-the-view)
5. [Timing: cued or legato](#5-timing-cued-or-legato)
6. [Track loads](#6-track-loads)
7. [Pattern loads](#7-pattern-loads)
8. [Temp saves](#8-temp-saves)
9. [Undo and redo](#9-undo-and-redo)
10. [Aiming and flipping](#10-aiming-and-flipping)
11. [Multi: several tracks at once](#11-multi-several-tracks-at-once)
12. [Peeking at a parameter page](#12-peeking-at-a-parameter-page)
13. [Naming sequences](#13-naming-sequences)
14. [Saving, memory and the two builds](#14-saving-memory-and-the-two-builds)
15. [Best practices](#15-best-practices)

---

## 1. What Clyps is

Clyps brings two things to the Octatrack: a performance-oriented **clip launcher** in the style of Ableton Live's
Session view, and a complete **reload suite** around it. Clyps is best learned using a project that contains lots of
patterns and track sequences. The factory OT DEMO project is a good starting point for your explorations.

**The clip launcher.** In Live's Session view each track is a column of clips, and you can launch any clip on any
track while everything else keeps playing. Clyps reads an Octatrack bank the same way: each of the 16 patterns holds
a sequence for every track, and each of those sequences is a clip. Pick a track and a pattern, and that track plays
the other pattern's sequence inside the pattern you're on. The other tracks don't change.

![Bank A as Clyps sees it: columns are tracks, rows are the 16 patterns, a load drops one track's clip from another row onto the active pattern](clip-grid.svg)

**The reload suite.** However you mix, match or edit, you can always get back: to the originals, to what's saved on
the card, to your own temp saves, or to before your last load.

| Ableton Session view | Clyps |
|---|---|
| a track column | an Octatrack track (audio or MIDI) |
| a clip slot | that track's sequence in one of the bank's 16 patterns: a **slot** |
| launching a clip | a **track load** |
| a clip with its device chain | a **FULL** track load: the sequence and the track's sound |
| launching a scene | a **pattern load** |
| launching several tracks at once | a **Multi** |
| launch quantization | **cued** loads, timed by stock's CHAIN AFTER |
| Legato launch mode | **legato** loads, with Direct Jump Kyoti |

## 2. The big ideas

**The active pattern and the active track.** The pattern you're on is the **active pattern**; you can improvise
freely without ever leaving it. The track picked with the TRACK keys is the **active track**, and Clyps acts on it,
or on every member of a Multi. Every pattern of every bank is a library to load from: 256 sequences per track. The
Clyps view shows one column of it: the active track's sequence in each pattern of one bank.

**Two kinds of load.**
- A **track load** replaces one track's sequence in the active pattern. The pattern, its Part link and the other
  tracks stay as they are.
- A **pattern load** replaces a whole pattern: every track, and its Part.

**Three versions.** Every load takes one of three versions of its source:
- **CURRENT**: as it is right now, edits included;
- **ORIGINAL** (ORIG): as it was when last loaded or saved;
- **PROJECT** (PROJ): as saved on the card.

Two more ways back are your own: **temp saves** (§8) and **undo** (§9).

**Put back, or bring in.** What a load does depends on where you aim it:
- **At the pattern you're on** (for a track load, the active pattern's own slot), Clyps puts back an earlier version
  in place: ORIGINAL or PROJECT. This always lands legato, on the next step.
- **Anywhere else**, Clyps brings in something new: another slot's sequence, or another pattern, which Clyps then
  changes to. This lands **cued**, like a stock pattern change, or **legato** with Direct Jump Kyoti (§5).

**SEQ or FULL.** A track load changes only the sequence (**SEQ**), and the track keeps its sound. Add [FUNC] for
**FULL**: the sequence together with the sound it was made with.

**More than one way to do it.** Most actions can be done at least two ways, usually with a trig or with [YES] under
the same keys. Use whichever suits how you play and wherever your hands already are.

**It's all editing.** A load changes the active pattern in memory, just like editing trigs by hand. Save the project
to keep it.

### Where ORIGINAL and PROJECT come from

- **ORIGINAL.** Clyps keeps every bank as it was when last loaded or saved: at power-on; on LOAD PROJECT, RELOAD
  PROJECT, RELOAD BANK and a new project; on SAVE PROJECT, SAVE AS NEW and SAVE BANK (that bank). SAVE PART updates
  only that Part's sound. Copy, paste, CLEAR and Clyps' own loads never change the originals.
- **PROJECT** is the project as last saved with SAVE PROJECT or SAVE BANK. A bank that was never saved shows stock's
  `THIS BANK HAS NEVER BEEN SAVED!`. Card loads work only inside Clyps.

Right after a project load or a save, ORIGINAL and PROJECT are the same.

## 3. The controls

| To… | press |
|---|---|
| **Track loads** | SEQ; add [FUNC] for FULL |
| CURRENT: load a slot | its trig, or aim the arrows at it and press [YES] |
| ORIGINAL | the active pattern's trig, or aim at it and press [YES] |
| PROJECT | [PTN] + TRACK; [BANK] + TRACK for FULL |
| **Pattern loads** | hold CURRENT [PTN], ORIGINAL [FUNC] + [PTN] or PROJECT [PTN] + [BANK], then… |
| the pattern you're on | its trig, or [YES] from any bank |
| another pattern | its trig |
| **Temp saves** | |
| save / reload a track | TRACK + [YES] / TRACK + [NO] |
| **Cancel, undo, redo** | |
| cancel a waiting load | the trig of what's playing, or [FUNC] + [NO] |
| undo the last load, then redo it | [FUNC] + [NO] |
| **Multi** | |
| add or remove a track | [CUE] + TRACK |
| every member loads the same slot | [CUE] + its trig, or [CUE] + arrows to it, then [YES] |
| hide / show the Multi | a [CUE] tap; [NO] also hides it |
| **Everything else** | |
| open / close Clyps | [PTN] + [BANK] / [NO] |
| aim | the arrow keys |
| browse banks | [BANK] + arrows |
| Direct Jump Kyoti on/off (legato or cued) | [PTN] + [YES] |
| peek at a parameter page | hold PLAYBACK, AMP, LFO, FX1 or FX2 |
| name the aimed sequence | [FUNC] + [BANK] |
| stock, as always | transport, [FUNC] + TRACK mutes, scenes and crossfader, [MIDI], [FUNC] + [MIDI], [TEMPO] |
| not used | [PAGE], [FUNC] + [CUE], the knobs outside a peek; on an MKII, [ARR] and [FUNC] + [ARR] |

Trigs are quick and can be played by feel. The arrows and [YES] let you choose by the name on screen, and fire when
you're ready (§10).

**Hold the modifier first.** Key order can matter: TRACK, then [YES] is a temp save, while [YES], then TRACK loads the
aimed slot and then changes track.

**Why [FUNC] + [CUE] is off.** It's stock's Part reload. In Clyps you hold [FUNC] and [CUE] a lot, and one slip would
throw away every FULL-loaded sound on the Part, so Clyps turns it off. Outside Clyps it works as in stock.

## 4. Opening Clyps and reading the view

**Open** with [PTN] + [BANK], in either order. Clyps opens over whatever was on screen, on the bank that's playing. It
won't open while the arranger runs or a dialog waits for an answer. [PTN] + [BANK] is also the PROJECT pattern
modifier, so a trig or [YES] while you still hold it reloads a pattern from the card.

**Close** with [NO]. Loading a project also closes Clyps; pattern and bank changes don't.

**Browse** with [BANK] + an arrow key, paging through banks A–P. Trigs, aiming and pattern loads act on the bank
you're looking at, and the view stays there until you page again or pick a pattern in another bank. The TRACK keys
change track and [MIDI] switches between audio and MIDI tracks; the view stays where it is.

### The view

![The Clyps view on T1, pattern A01, annotated with six numbered marks](clyps-view.svg)

*T1 on pattern A01, rendered from the firmware.* (1) What [YES] would load. (2) The bank you're looking at. (3) The
active pattern: highlighted, changed (x), its sequence loaded from A05. (4) Slot 3, named BASS1, with the arrows on
it. (5) The box: where T1's sequence came from. (6) A summary: pattern A16 has trigs on 5 steps.

**The header** names the active track (`T6`, or `M6` on the MIDI side) and the bank you're looking at. In between:
- **before you press**, what [YES] would do. It follows the keys you hold: `LOAD: TRK SEQ` on another slot,
  `ORIG TRK SEQ` on the active pattern's slot, `FULL` in place of `SEQ` with [FUNC], `PTN LOAD:` with `CURRENT`,
  `ORIGINAL` or `PROJECT` under a pattern modifier, and `MULTI LOAD:` in a Multi;
- **after you press**, what you did, for a moment: `T1 LOAD: TEMP TRK`, `T1 SAVE: TEMP TRK`,
  `T3 LOAD: PROJ TRK SEQ`, and so on.

**Messages** confirm reloads, temp saves, undo, redo and cancels, or say why nothing happened (`SAVE FIRST!`,
`NOTHING TO UNDO`, a machine's limit).

**The slots**, 1–8 on the left and 9–16 on the right, show the active track's sequence in each pattern: its name
(§13), or a summary: `A03 15 TR` (trigs on 15 steps), `A03 07 LK` (only locks or trigless trigs, on 7 steps), or
`---` (empty). Until you edit it, the active pattern's slot shows where the track's sequence came from, such as
`B14 06 TR` or `TEMP TRK`.

**The marks:**
- **highlight bar**: the active pattern;
- **box**: the slot the track's sequence was loaded from. Each pattern remembers its own box for each track. A reload
  removes it; undo puts it back;
- **arrows**: your aim (§10);
- **blinking text**: a load or a pattern change waiting to land;
- **x**: the sequence differs from its original (Part edits don't count);
- **a flash**: the slot you just acted on.

### The grid

While Clyps is open, the trig LEDs show the active track's 16 slots in the bank you're looking at:

| LED | Meaning |
|---|---|
| solid red | the active pattern |
| dim red | the box |
| red, with a short yellow flick | the arrows, on the active pattern or the box |
| solid yellow | the arrows, anywhere else |
| flashing yellow | a load waiting to land |
| bright green | the slot has trigs |
| dim green | the slot has only locks or trigless trigs |
| off | empty |

Under a pattern modifier, the grid shows stock's pattern LEDs for the bank you're looking at (as originally loaded,
for ORIGINAL). [BANK] alone shows stock's bank LEDs.

## 5. Timing: cued or legato

**[PTN] + [YES]** turns Direct Jump Kyoti on and off, inside or outside Clyps. It's off at power-on. It decides how a
load of something new lands; putting back on the pattern you're on is always legato.

![Timeline: a cued load waits for the CHAIN AFTER point; a legato load or a reload to the active pattern lands on the next step at its running position; a FULL load's sound waits for the first trig that sounds](landing-timeline.svg)

- **Cued** (Direct Jump Kyoti off): the load waits for your CHAIN AFTER point, or else the end of the pattern, exactly
  like a stock pattern change. Trig conditions start fresh.
- **Legato** (on): the load lands on the track's next step, at the position it would have reached had it been playing
  all along. Trig conditions carry on; PRE starts as "true", and a held FILL carries over. You can swap clips as fast
  as you can press trigs.
- A whole pattern put back in place lands on the next step all its tracks share.
- With the sequencer stopped, everything lands at once.

**A FULL load's sound** arrives with the new sequence's first trig that actually plays, so the old sequence never
plays the new sound. A sequence without trigs takes its sound at the landing.

**Length and scale.** A loaded sequence keeps its own length and scale. When that needs it, Clyps switches a
NORMAL-scale pattern to PER TRACK, and switches it back once every track is back to its original. Master edits you
made yourself are never touched.

**Changing your mind.** Each track holds one waiting load; a new pick replaces it. To cancel:
- press what's playing: the trig (or [YES] with the arrows) on the slot the track plays now, or the pattern you're on
  for a waiting pattern change. In a Multi, every member's load is cancelled;
- or press [FUNC] + [NO], which cancels everything waiting at once.

A pattern that an ORIGINAL or PROJECT load had already rewritten goes back as it was. With Direct Jump Kyoti on,
nothing waits, so there's nothing to cancel. Changing track or closing Clyps doesn't cancel; a pattern change or a
reload of the track does.

## 6. Track loads

A track load replaces the active track's sequence in the active pattern; in a Multi, every member's.

| Version | Press | You get | Lands |
|---|---|---|---|
| **ORIGINAL** | the active pattern's trig, or aim at it and press [YES] | the track as originally loaded | legato, in place |
| **PROJECT** | [PTN] + TRACK | the track as saved on the card | legato, in place |
| **CURRENT** | another slot's trig, or aim at it and press [YES] | that slot's sequence as it is now, from any bank | cued, or legato |

For FULL, add [FUNC] to ORIGINAL or CURRENT; for PROJECT, use [BANK] + TRACK. Pressing the slot the track already
plays loads nothing (it cancels a waiting load, §5).

**PROJECT acts on the TRACK key you press**, whichever track is active, and doesn't change the active track. Keep
[PTN] or [BANK] held and press more TRACK keys to reload several tracks.

**What SEQ loads:** trigs, trigless trigs, locks, trig conditions, micro-timing, swing and slide trigs, recorder trigs,
length and scale, and the sequence's name. Locks play through your track's own sound, so a sample lock picks the same
slot number in your sample list.

**What FULL adds:** the track's share of the source pattern's Part.
- **Audio tracks:** machine and sample, levels, FX1/FX2 and their settings, every page including SETUP, scene locks,
  the LFO designer and the recorder setup.
- **MIDI tracks:** the page values (arpeggiator included), the channel/bank/program setup and the LFO designer.
- What belongs to the Part as a whole stays as it is.

**Shared Parts.** A FULL load writes into the active pattern's Part, so other patterns linked to that Part hear the new
sound too, as with any Part edit. Clyps remembers each track's earlier sound, so ORIGINAL FULL, and FULL loads from
patterns sharing the Part, still get the right one.

**Machine limits.** Some builds limit how many of a machine a Part can hold: KYOTI V1.8BC allows one BLKPYRAMD per DSP
core (T1–4 and T5–8), and octabam builds follow their machine modules' limits. A load that would go past one is refused
with that machine's message (`ONE 303 PER CORE!`, `MAX 2 MACHINES`, …), and nothing changes. If a load is waiting
when you pick a machine that leaves it no room, the load is cancelled (`T3 LOAD CANCELLED`) and the machine you picked
stays.

## 7. Pattern loads

Hold a pattern modifier, then press a trig or [YES]:

| Modifier | Version |
|---|---|
| [PTN] | **CURRENT**: the pattern as it is now |
| [FUNC] + [PTN] | **ORIGINAL**: as originally loaded |
| [PTN] + [BANK] | **PROJECT**: as saved on the card |

**The pattern you're on** (its trig, or [YES] from any bank): ORIGINAL and PROJECT put the whole pattern back in place:
every track's sequence and sound, the whole Part, and the pattern's length, scale, CHAIN AFTER and Part link. There's
no pattern change. CURRENT has nothing to put back: its trig cancels a waiting pattern change, and [PTN] + [YES] is
the Direct Jump Kyoti switch.

**Another pattern** (its trig, in the bank you're looking at): Clyps loads that pattern, then changes to it, cued or
legato (§5). A pattern in another bank changes like a bank change.
- CURRENT is a plain pattern pick. A [PTN] tap, then a trig, picks a pattern too.
- ORIGINAL first puts the pattern, its Part link and its Part back as originally loaded.
- PROJECT first reads the pattern and its Part from the card, into the Part the pattern links to.

## 8. Temp saves

**TRACK + [YES]** saves the track as it is now, sequence and sound. **TRACK + [NO]** puts it back, legato, in place;
the slot then reads `TEMP TRK`.

- Each track has one temp save (8 audio, 8 MIDI). Hold several TRACK keys to save or reload several tracks.
- Temp saves work inside and outside Clyps. They take over stock's ARM / DISARM REC TRK shortcut, which still works
  while the Recording Setup menu is open.
- They are cleared at power-on, by a project load, reload or new project, by SAVE PROJECT and SAVE AS NEW, and by SAVE
  BANK or RELOAD BANK of the bank you're on.

## 9. Undo and redo

**[FUNC] + [NO]** takes back the last load; press it again to redo the load, and so on. While a load is waiting, it
cancels instead (§5).

- Every load counts: track loads, temp reloads, Multi loads and pattern loads. A load that changed nothing doesn't
  count, and a waiting load counts once it lands.
- Undoing a load on the pattern you're on lands legato, in place.
- After a pattern load of another pattern, undo goes back to the pattern you came from and puts the loaded pattern,
  and the Part it overwrote, back as they were. Redo changes to it again.
- Undo never takes back hand edits: edits you make after a load stay.
- The history starts fresh when Clyps opens, on any other pattern change, and after a stock paste or clear.

## 10. Aiming and flipping

Aiming is the trig's on-screen twin: pick by name, then fire with [YES] when you're ready. [YES] loads the slot the
arrows point at, in the bank you're looking at.

- **UP/DOWN** step through slots 1–16, wrapping, and repeat while held. **LEFT/RIGHT** jump to the other column
  (1↔9).
- Each track keeps its own arrows for the session, starting on its box (or the highlight). Paging to another bank
  keeps them on the same slot number.

### Flipping between two clips

- **[YES] and the active pattern's trig.** Aim at a slot and press [YES] to play it; the active pattern's trig puts
  the original back. The arrows stay put, so [YES] plays the slot again.

  ![Aim at slot 5; [YES] plays it and its box appears under the arrows; the active pattern's trig brings the original back and the arrows stay on 5; [YES] plays 5 again](aiming.svg)

- **A load, then undo.** Load anything, then press [FUNC] + [NO] to undo it and again to redo it. Undo goes back to
  what played just before, so this also flips between two clips you loaded one after the other.
- **A temp save.** Temp save a track, load freely, and TRACK + [NO] puts the saved version back whenever you like.

## 11. Multi: several tracks at once

A Multi lets one press load several tracks, each its own slot or all the same one.

- **Build it:** hold [CUE] and press TRACK keys to add or remove tracks, audio or MIDI ([MIDI] switches sides). The
  active track follows the last member you add. Members' TRACK LEDs light; the active member's tab is filled and the
  others are outlined.

  ![The Clyps view with a Multi of T1 to T4 and [FUNC] held: T1's tab filled, T2 to T4 outlined, the header reads MULTI LOAD: TRKS FULL](clyps-group.png)

  *A Multi of T1–T4 with [FUNC] held: [YES] would load every member FULL.*

- **Aim:** press a member's TRACK key and move its arrows; every member keeps its own aim. Hold [CUE] and move the
  arrows to aim them all at one slot.
- **Fire:**
  - **[YES]:** every member loads its own aimed slot;
  - **a trig:** the active track loads that slot, every other member its own aimed slot;
  - **[CUE] + a trig:** every member loads that slot from its own track. On the active pattern's trig, every member
    goes back to its original.
- **Track keys:** temp saves and card reloads on a member's TRACK key act on every member. A non-member's TRACK key
  does nothing while the Multi shows.
- **Landing:** every member follows the rules in §5. When one press brings in new sequences on some members and puts
  back originals on others, they all land together.
- **Hide it** with a [CUE] tap or [NO]; tap [CUE] to show it again. Clyps keeps it until a project load or power-off.
  When it comes back you stay on the track you're on if it's a member, or else return to the member you last had.

## 12. Peeking at a parameter page

Hold PLAYBACK, AMP, LFO, FX1 or FX2: that page replaces the Clyps view and the knobs work. Release, and the view comes
back as it was. A double tap, or [FUNC] + the page key, flips the page between page 1 and SETUP, as in stock. Waiting
loads still land during a peek.

## 13. Naming sequences

**[FUNC] + [BANK]** opens `RENAME SEQUENCE` for the aimed slot: stock's name editor, up to 9 characters. The name
replaces the slot's summary in the view.

- A name belongs to one track's sequence in one pattern, and goes with it: a loaded sequence shows its name in the
  active pattern's slot, and a reload puts the old name back.
- Names are saved with the project and follow stock's track and pattern copy, paste and clear.

## 14. Saving, memory and the two builds

- **Saving.** SAVE PROJECT or SAVE BANK keeps your loads; the saved state becomes the new originals, and the x marks
  clear. Saving also clears temp saves (§8).
- **Power-off.** Like any unsaved edit, loads survive a power cycle, and since power-on retakes the originals, they
  become your originals. The card still holds your last save. Temp saves, arrows, boxes, undo and the Multi are gone.
- **Memory.** Clyps keeps the originals and its working copies in sample memory, leaving about 10 MB less for samples.
- **Outside Clyps,** these differ from stock: [PTN] + [BANK] opens Clyps; TRACK + [YES] / [NO] are temp saves;
  [BANK] acts on release; SAVE PART updates the originals' sound.
- **The two builds.** Both work exactly as this manual describes:
  - **KYOTI with Clyps:** Clyps and Direct Jump Kyoti, plus KYOTI's other features. (The plain KYOTI image has
    RELOAD FROM PROJECT instead of Clyps.)
  - **The standalone Clyps image:** Clyps and Direct Jump Kyoti, plus three small stock bug fixes.

  Clyps can't be combined with a separate Direct Jump build or with RELOAD FROM PROJECT; it has its own card reloads.

## 15. Best practices

- **Save before you play.** The originals and the card are then your starting point and your safety net.
- **Treat a bank as a library.** Put variations of each part in the patterns of one bank and name them. The view then
  reads like a clip list.
- **SEQ for the rhythm, FULL for the whole part.** Try a rhythm on your own sound with SEQ; use FULL when you want the
  part with the sound it was made with.
- **Temp save before you experiment.**
- **Play legato** to build variations in real time, one trig per clip, or **launch cued** to let changes land with the
  phrase.
- **Mind shared Parts.** A FULL load changes the Part, and every pattern using that Part hears it.
