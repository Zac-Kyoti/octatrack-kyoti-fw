# Clyps — user manual

*Draft for review. Outline and voice approved by the author, 2026-11-15. This is a living document: it changes
whenever Clyps does. It covers both firmware images that carry Clyps, KYOTI with Clyps and the standalone Clyps image (§11); both
include Direct Jump Kyoti.*

1. [What Clyps is](#1-what-clyps-is)
2. [The big ideas](#2-the-big-ideas)
3. [The controls' grammar](#3-the-controls-grammar)
4. [Opening Clyps and reading the view](#4-opening-clyps-and-reading-the-view)
5. [Loads](#5-loads)
6. [Aiming and flipping](#6-aiming-and-flipping)
7. [Multi: several tracks at once](#7-multi-several-tracks-at-once)
8. [Banks, patterns and Direct Jump Kyoti](#8-banks-patterns-and-direct-jump-kyoti)
9. [Peeking at a parameter page](#9-peeking-at-a-parameter-page)
10. [Naming sequences](#10-naming-sequences)
11. [Saving, memory and the two builds](#11-saving-memory-and-the-two-builds)
12. [Best practices](#12-best-practices)
13. [Quick reference](#13-quick-reference)

---

## 1. What Clyps is

Clyps brings two things to the Octatrack: a performance-oriented **clip launcher** in the style of Ableton Live's Session view, and a
complete **reload suite** around it. Clyps is best learned using a project that contains lots of patterns and track
sequences. The factory OT DEMO project is a good starting point for your explorations.

**The clip launcher.** In Live's session view each track is a column of clips, and you can launch any clip on any track
while everything else keeps playing. Clyps reads an Octatrack bank the same way. Each of the 16 patterns holds a
sequence for every track, and each of those sequences is a clip. Pick a track, pick a pattern, and that track
plays the other pattern's sequence on the pattern you're on. The other tracks don't change.

![Bank A as Clyps sees it: columns are tracks, rows are the 16 patterns, a load drops one track's clip from another row onto the active pattern](clip-grid.svg)

**The reload suite.** However you mix, match, or edit your track sequences, there's always a way to get back to where
you were before. Clyps offers four ways back:

- the **originals** (ORIG): track sequences and patterns as they were when you turned on the Octatrack, saved a
  bank or Part, or loaded/reloaded a project. In the latter case, the originals are identical to the reloads from
  project (see below);
- the **card** (PROJ): track sequences and patterns as saved to the project on the CF card;
- your **temp saves** (TEMP): one snapshot per track, taken with a key combo;
- **undo** ([FUNC] + [NO]): takes back the last load, and redoes it on the next press.

The analogy holds closely:

| Ableton Session view | Clyps |
|---|---|
| a track column | an Octatrack track (audio or MIDI) |
| a clip slot | that track's sequence in one of the bank's 16 patterns: a **slot** |
| launching a clip | **loading** a slot onto the track |
| a clip with its device chain | a **FULL** load: the sequence plus the track's sound |
| launch quantization | CHAIN AFTER: Stock's own **cued** launch |
| Legato launch mode | **Direct Jump Kyoti**: **legato** launch |
| launching several tracks at once | a **Multi** |
| a Live scene (a whole row) | a whole pattern: the current one (CURRENT), the original (ORIGINAL), or from the project (PROJECT) |
| — | Reloads: originals, the card, temp saves, undo |

## 2. The big ideas

**The active pattern and the library.** The pattern you're on is the **active pattern**, and you can improvise freely without ever
needing to leave it.
Every pattern in every bank comprises a library you load clips from, one track at a time, or in a group as part of a
Multi. A load replaces that one track's sequence in the active pattern. The pattern number, its Part link and the
other tracks stay as they were.

**The active track.** Everything happens to the active track (the one picked with the TRACK keys), or to every
member of a Multi. The Clyps view shows one column of the library: the sequences available to the active track; one from each of
the 16 patterns in the currently active bank. Sequences can be loaded from any bank, and the Clyps view will be
updated accordingly (a total of 256 sequences are available per track per project).

**SEQ or FULL.** A load comes in two sizes:
- **SEQ** brings the sequence. Your track keeps its own sound.
- **FULL** (hold [FUNC]) also brings the sound the sequence was made with: that track's machine, sample, levels,
  FX and settings from the source pattern's Part.

**Cued or legato.** This decides *when* you hear a change.
- **Cued** is stock's own timing. Bringing in something new works like a stock pattern change: it respects the
  CHAIN AFTER settings.
- **Legato** comes with **Direct Jump Kyoti**. The new clip takes over on the track's very next step, exactly
  where it would be had it been playing all along. Nothing waits and nothing restarts, so you can swap clips as
  fast as you can press trigs: a quick, musical, fluid way to make a lot of sequence variation on the fly.
- **Reloads** to the active pattern (whether an original, the card's project version, or a temp save) are always legato,
  with or without Direct Jump Kyoti.

Direct Jump Kyoti is built into Clyps. It is off at power-on, so Clyps starts with stock timing (cued);
[PTN] + [YES] switches between cued and legato at any time.

**More than one way to do it.** Most actions in Clyps can be done at least two ways, usually a trig or [YES] under
the same modifiers. Use whichever suits how you play and wherever your hands already are (§3).

**It's all editing.** A load changes the active pattern in memory, exactly like editing trigs by hand. Save your project to permanently save your edits.
Changed your mind? [FUNC] + [NO] cancels a load still waiting to land, or else undoes the last load (§5.7).

## 3. The controls' grammar

Clyps uses a small set of conventions. Once you know them, most gestures explain themselves.

| Convention | Meaning |
|---|---|
| **trigs = slots** | A trig loads that slot of the shown bank. The active pattern's trig puts the original back. |
| **arrows aim, [YES] fires** | The arrow keys move a pair of arrows over the slots. [YES] loads what they point at. |
| **[FUNC] = full** | Adds the sound to a slot load or an ORIG: [FUNC] + trig, [FUNC] + [YES]. |
| **[CUE] = Multi** | [CUE] + TRACK builds a Multi; [CUE] + trig or arrows gives every member the same slot. |
| **pattern modifiers = whole patterns** | [PTN]: the pattern as it is (CURRENT). [FUNC] + [PTN]: as originally loaded (ORIGINAL). [PTN] + [BANK]: as saved on the card (PROJECT). Add a trig for that pattern of the shown bank, or [YES] for the pattern you're on (§5.5). |
| **[PTN] or [BANK] + TRACK = the card** | [PTN] + TRACK: that track's sequence from the card. [BANK] + TRACK: its sequence and sound. |
| **TRACK + [YES] / [NO] = temp save / temp reload** | Works inside and outside Clyps. |
| **[FUNC] + [NO] = cancel, else undo / redo** | Cancels what is still cued; otherwise takes back the last load, and redoes it on the next press. |
| **[PTN] + [YES] = legato on/off** | Turns Direct Jump Kyoti on or off. |
| **[NO] = back out** | Hides the Multi if it's showing; otherwise closes Clyps. |
| **page keys = peek** | Hold PLAYBACK, AMP, LFO, FX1 or FX2 to see and tweak that page. |
| **everything else is stock** | Transport, [FUNC] + TRACK mutes, scenes and crossfader, [MIDI], [FUNC] + [MIDI] (Parts menu), [TEMPO]. |

**Two ways, same result.** Clyps usually gives you at least two ways to do the same thing. This lets you work the
way you prefer, and do what you mean from wherever your hands happen to be:

| To… | press… | or… |
|---|---|---|
| load a slot (FULL with [FUNC]) | its trig | aim the arrows at it, then [YES] |
| put the track's original back | the active pattern's trig | aim at the active pattern's slot, then [YES] |
| reload the pattern you're on, original or from the card | [FUNC] + [PTN] or [PTN] + [BANK], then its trig | the same, then [YES] (from any bank) |
| give every Multi member the same slot | [CUE] + that trig | [CUE] + arrows to it, then [YES] |
| cancel a waiting load | the trig of what's playing now | [FUNC] + [NO] |
| hide the Multi | a [CUE] tap | [NO] |
| flip between two clips | [YES] and the active pattern's trig | a load, then [FUNC] + [NO] (§6) |

Trigs are quick, and you can play them by feel. The arrows and [YES] let you choose by reading the screen: a slot's
name is often a better cue than a trig LED, and you can aim ahead, then fire on time (§6).

**Key order can matter, depending on the function.** Hold the first key, then press the second. Ex.: TRACK then [YES] is a temp save, while
[YES] then TRACK would execute a sequence load, then a track change.

**Not used in Clyps:** [PAGE] and [FUNC] + [CUE] (Part reload, see §5.6); on an MKII, also [ARR] and
[FUNC] + [ARR]. The knobs only work during a peek.

## 4. Opening Clyps and reading the view

**Open:** press [PTN] and [BANK] together, in either order. Clyps opens over whatever was on screen, showing the
bank of the pattern that's playing. Clyps won't open while the arranger is running or a dialog is waiting for an
answer. The chord works straight away: while you still hold it, a trig or [YES] reloads a pattern from the card
(§5.5), and the arrow keys move the arrows. Releasing the keys changes nothing.

**Close:** [NO]. With a Multi showing, the first [NO] only hides it; press [NO] again to close Clyps. Loading a
project also closes it. Pattern and bank changes don't, and the view stays on the bank you're looking at: it moves
only when you page ([BANK] + arrows) or pick a pattern in another bank with [BANK] + bank + pattern (§8).

### The view

![The Clyps view on T1, pattern A01, annotated with six numbered marks](clyps-view.svg)

*T1 on pattern A01, rendered from the firmware.* (1) What [YES] would load. (2) The shown bank. (3) The active pattern:
highlighted, changed (x), its sequence loaded from A05. (4) Slot 3, named BASS1, with the arrows on it.
(5) The box: where T1's sequence came from. (6) A summary: track 1, pattern A16 has 5 trigs.

**The header** shows the track (`T6` for an audio track, `M6` on the MIDI side), what [YES] would do, and the shown
bank (it gets a box while [BANK] is held):

| When | Header |
|---|---|
| arrows on another slot | `T6 LOAD: TRK SEQ   BNK A`; with [FUNC]: `TRK FULL` |
| arrows on the active pattern's slot | `ORIG TRK SEQ` / `ORIG TRK FULL` |
| a Multi | `MULTI LOAD: TRK SEQS`, `TRKS FULL`, `ORIG SEQS`, `ORIGS FULL`; no members yet: `ADD TRKS` |
| [PTN] / [FUNC] + [PTN] / [PTN] + [BANK] held | `PTN LOAD: CURRENT` / `ORIGINAL` / `PROJECT` |

After an action, the header names it for as long as its message shows (about a second when there's no message):
`ORIG TRK SEQ`, `T1 LOAD: TEMP TRK`, `T1 SAVE: TEMP TRK`, `T3 LOAD: PROJ TRK SEQ` / `PROJ TRK FULL` (naming the
track you pressed), `PTN LOAD: CURRENT` / `PROJECT`; with several tracks or a Multi, `MULTI LOAD:` / `MULTI SAVE:`
and the plural (`TEMP TRKS`). Letting go of the keys you did it with, the next action, or a [PTN], [BANK], [FUNC] or
[CUE] press ends it early.

**The slots**: 1–8 on the left, 9–16 on the right. Each shows the active track's sequence in that pattern:
- its **name**, if it has one (§10);
- otherwise a summary: `A03 15 TR` (15 steps with trigs: sample trigs, or notes on a MIDI track),
  `A03 07 LK` (no trigs, only locks or trigless trigs, on 7 steps), or `---` (empty).
- The active pattern's slot shows where the track's sequence came from while it is unchanged: `B14 06 TR`, or
  `TEMP TRK` after a temp reload. Once you edit it, it shows its own summary again; cleared with stock's CLEAR, it
  reads `---` at once.

**The marks:**
- **highlight bar**: the pattern you're on (only in its own bank);
- **box**: the slot the active track's sequence was loaded from. There's no box when the track plays its own
  pattern's sequence; the highlight stands for it. Each pattern keeps its own box for each track: leave a pattern
  and come back, and its box is where you left it. A reload of that track (ORIG, temp or card) removes that
  pattern's box, a card reload of the whole pattern removes all of them, and a project load or power-off removes
  every box. An undo brings a box back with the load it undoes;
- **arrows**: your aim (§6), always on screen;
- **a blinking slot**: while a load or a pattern change waits to land, that slot's text (name, summary or `---`)
  blinks; its number and x stay steady. You see the active track's cue and any pending pattern change. A cue in
  another bank blinks when you page there;
- **x**: that slot's sequence differs from its original (edited). Editing its Part does not create an "x".

**Flashes:** every action flashes the slot it acts on once, even when nothing changes. Actions on the active
pattern's tracks (temp saves and reloads, card track reloads, undo and redo) flash it only when the track on view is
one of those they touch.

### The grid

While Clyps is open, the trig LEDs show the active track's 16 slots in the shown bank:

| LED | Meaning |
|---|---|
| solid red | the active pattern |
| dim red | the box: where the track's sequence came from |
| red, with a short yellow flick | the arrows, on the active pattern or on the box |
| solid yellow | the arrows, anywhere else |
| flashing yellow | a load is cued for that slot (the active track's) and waiting to land |
| bright green | the slot has trigs |
| dim green | the slot has only locks or trigless trigs |
| off | empty |

The blinks and flicks run in time with stock's flashing locked trigs. While [PTN] or [PTN] + [BANK] is held, the
grid switches to stock's pattern view of the bank you're looking at; while [FUNC] + [PTN] is held, it shows that
bank as originally loaded. While [BANK] alone is held you see stock's bank LEDs. The page LEDs are always stock's.
With a Multi, every member's TRACK LED shows the active colours; the active track's tab is filled and the other
members' tabs are outlined.

## 5. Loads

Every load brings material from one of four places (a slot as it is now, the originals, the card, or a temp
save) to one of three targets:

| From | onto a track | the pattern you're on | another pattern (then a change to it) |
|---|---|---|---|
| **a slot**, as it is | trig, or [YES] (§5.2) | — | [PTN] + trig: a pattern pick |
| **the originals** | the active pattern's trig, or [YES] on it | [FUNC] + [PTN] + [YES], or + its trig | [FUNC] + [PTN] + trig |
| **the card** | [PTN] + TRACK (SEQ), [BANK] + TRACK (FULL) | [PTN] + [BANK] + [YES], or + its trig | [PTN] + [BANK] + trig |
| **a temp save** | hold TRACK, press [NO] | — | — |
| **lands** | slot loads: cued, or legato; reloads: legato | legato, all tracks together | a pattern change: cued, or legato |

Wherever a load is cued, Direct Jump Kyoti makes it legato instead.

### 5.1 When you hear it: cued or legato

![Timeline: a cued load waits for the CHAIN AFTER point; a legato load or a reload to the active pattern lands on the next step at its running position; a FULL load's sound waits for the first trig that sounds](landing-timeline.svg)

- **Cued** (Direct Jump Kyoti off, bringing in): the load waits for the point where a pattern change would land,
  which is your CHAIN AFTER setting or else the end of the pattern. Meanwhile the slot's LED flashes yellow and its
  text blinks in the view. It lands in step with the pattern: at the pattern's end that's the new sequence's step 1.
  Trig conditions start fresh, as after a pattern change.
- **Legato** (Direct Jump Kyoti on, bringing in): the load lands on the track's very next step, at the position it
  would have reached had it been playing all along. Trig conditions carry on as if the sequence had been there
  since you pressed PLAY or last changed pattern; PRE starts as "true", and a held FILL carries over.
- **Reloads** to the active pattern are always legato. A whole pattern lands on the next step that all its tracks
  share.
- **Stopped:** everything lands at once.

**FULL's sound** never lands on the old sequence. The new sound arrives with the new sequence's first trig that
actually plays, so micro-timing and trig conditions are respected. Until then the old sound plays on. A sequence
without trigs brings its sound at the landing.

**Length and scale.** A loaded sequence keeps its own length and scale. If the active pattern is in NORMAL scale mode
and a load needs a different length or scale, Clyps switches the pattern to PER TRACK. When every track is back
to its original, Clyps undoes that switch, and only that switch: master edits you made yourself are never touched.

**Changing your mind.** Each track holds one cued load; a new pick replaces it. To cancel:
- **press what's already playing:** the track's playing slot (the active pattern's trig, the slot with the box, or
  [YES] with the arrows on it) cancels its cue and loads nothing; in a Multi, every member's cue goes. Picking the
  pattern you're on cancels a cued pattern change the same way.
- **[FUNC] + [NO]** cancels everything still waiting at once: every track, the Multi, and a cued pattern change.

Either shows `CUE CANCELLED` (several: `CUES CANCELLED`). A pattern that a card or original load had already
rewritten goes back to how it was. With Direct Jump Kyoti on, everything lands legato, so there's nothing to cancel
and [FUNC] + [NO] is always undo. Changing track, closing Clyps or [NO] doesn't cancel anything; switch to a track to
see its cue. A pattern change, a Direct Jump Kyoti jump, a card reload of that track and a whole-pattern reload all
drop pending cues.

### 5.2 Slot loads

A trig, or [YES] on the arrows, loads that slot of the shown bank onto the active track as it is now, edits included.
Loading exactly what the track already plays changes nothing, but the slot still flashes.

- **SEQ** brings everything that belongs to the track's sequence: trigs, trigless trigs, locks, trig conditions,
  micro-timing, swing and slide trigs, recorder trigs, length and scale, and the sequence's name. Locks play
  through your track's own sound, so a sample lock picks the same slot number in your sample list.
- **FULL** also brings the track's share of the source pattern's Part.
  - **Audio tracks:** the machine and sample, levels, FX1/FX2 and their settings, every page including SETUP,
    scene locks, the LFO designer, and the recorder setup.
  - **MIDI tracks:** the page values (arpeggiator included), the channel/bank/program setup and the LFO designer.
  - Anything that belongs to the Part as a whole stays as it is.
- **Shared Parts.** A FULL load writes into the Part of the pattern you're on, so other patterns linked to that
  Part hear the new sound too, just as with any Part edit. Clyps keeps track of what each track sounded like
  before, so FULL loads from patterns sharing that Part, and ORIG FULL, still get the right sound.
- **Machine limits.** Some machines allow only so many per Part: in KYOTI V1.8BC, one BLKPYRAMD per DSP core (T1–4
  and T5–8), and in octabam builds the machine modules' own limits. A FULL load, or any reload with a sound, that
  would go past one is refused with that machine's own message (`ONE 303 PER CORE!`, `MAX 2 MACHINES`, …), and
  nothing changes. If a load is waiting for its cue and you pick a machine in the meantime that leaves no room for
  it, the waiting load is cancelled: `T3 LOAD CANCELLED` (several: `2 LOADS CANCELLED`) over the machine's message.
  The machine you picked stays.

### 5.3 Where reloads come from

- **The originals.** Clyps keeps every bank as it was when it was last loaded or saved; the x marks compare against
  them. They are taken again at power-on; LOAD PROJECT, RELOAD PROJECT, RELOAD BANK and a new project; SAVE PROJECT
  and SAVE AS NEW (every bank) and SAVE BANK (that bank). SAVE PART retakes only that Part's sound. Copy/paste,
  CLEAR, and Clyps' own loads never change the originals. Bringing a pattern back as original needs a bank with
  originals.
- **The card.** The project as last saved with SAVE PROJECT or SAVE BANK. A bank that was never saved shows stock's
  `THIS BANK HAS NEVER BEEN SAVED!`, and nothing changes. Card reloads work inside Clyps only.
- **Temp saves.** One per track (8 audio, 8 MIDI), holding only what you saved yourself with TRACK + [YES]
  (`T3 TEMP SAVED`, `M3` on the MIDI side; several tracks: `TEMP TRKS SAVED`). Until you have, a temp reload shows
  `SAVE FIRST!` and changes nothing. Temp saves are cleared at power-on, when a project is loaded or reloaded, by a
  new project, by SAVE PROJECT and SAVE AS NEW, and by SAVE BANK or RELOAD BANK of the bank you're on. TRACK +
  [YES] / [NO] work inside and outside Clyps, taking over stock's ARM / DISARM REC TRK shortcut (which still works
  while the Recording Setup menu is open).

### 5.4 Reloading a track

A track reload puts one track of the pattern you're on back to an earlier version. Every kind lands legato, in
place, removes that track's box and brings its name back, and can be undone. Each is done its own way:

- **ORIG:** the active pattern's trig, or [YES] with the arrows on the active pattern's slot. The track's original
  sequence, hand edits since the originals were taken included. **ORIG FULL** ([FUNC] + the same) also brings the
  original sound.
- **TEMP:** hold TRACK and press [NO]. The track's temp save, sequence and sound (`T3 TEMP RELOADED`; several
  tracks: `TEMP TRKS RELOADED`). The slot then reads `TEMP TRK`.
- **PROJ:** [PTN] + TRACK for the track's sequence as saved (`T3 SEQ` / `RELOADED FROM PROJ`), [BANK] + TRACK for
  its sequence and sound (`T3 FULL`). The TRACK you press is reloaded, whichever track is active and whichever bank
  you're looking at; the active track stays as it was, however long you hold the key.

TEMP and PROJ act on the TRACK keys you press. Hold several TRACK keys for a temp save or reload, or keep [PTN] or
[BANK] held and press several TRACK keys for card reloads (each press its own reload and message). With a Multi, a
member's TRACK key acts on every member (`TEMP TRKS`, `TRK SEQS`, `TRKS FULL`); a non-member's does nothing.

A temp message (or `SAVE FIRST!`) stays while you hold the TRACK key; a card message stays while you hold [PTN] or
[BANK]. A card track reload confirms with its message even when nothing differed from the card. The message
appears when you press the keys (in a build with machine limits, just after the card has been read; a refused
reload shows only the machine's message). Several card
reloads pressed before a landing all land; the same track twice means the later one wins.

### 5.5 Whole patterns: CURRENT, ORIGINAL, PROJECT

Hold a pattern modifier and press [YES] or a trig:

| Modifier | Pattern |
|---|---|
| [PTN] | **CURRENT**: as it is now |
| [FUNC] + [PTN] | **ORIGINAL**: as originally loaded |
| [PTN] + [BANK] | **PROJECT**: as saved on the card |

Either key order works. While the modifier is held, the grid shows the patterns of the bank you're looking at
(as originally loaded, for ORIGINAL).

**On the pattern you're on** ([YES], from any bank; or the active pattern's trig, with its bank in view):
- **ORIGINAL** (ORIG PTN) and **PROJECT** bring back the whole pattern in place: every track's sequence and sound,
  the whole Part, and the pattern's length, scale, CHAIN AFTER and Part link. It lands legato on the next step all
  its tracks share; there's no pattern change. The view stays where it is.
- **CURRENT** has nothing to bring back: its trig cancels a cued pattern change. ([PTN] + [YES] toggles Direct Jump
  Kyoti.)

**On another pattern** (its trig, in the shown bank): the pattern is loaded first, then Clyps changes to it like a
pattern pick: cued by CHAIN AFTER, or legato with Direct Jump Kyoti. A pattern in another bank changes like a bank
change.
- **CURRENT** is a plain pattern pick: the pattern as it is.
- **ORIGINAL** first puts that pattern, its Part link and its Part back as originally loaded.
- **PROJECT** first reads that pattern and its Part from the card; its Part goes into the Part that pattern links to.

Until the change lands, the slot's text blinks. Cancel it (pick the pattern you're on, press [FUNC] + [NO], or pick
another pattern instead) and a pattern ORIGINAL or PROJECT had rewritten goes back as it was. Once it lands, it can
be undone (§5.7).

The slot flashes; the header reads `PTN LOAD: CURRENT`, `ORIGINAL` or `PROJECT` for a moment. Whole-pattern loads
have no message. A PROJECT reload replaces any pending card track reloads.

### 5.6 Part reload is off in Clyps

Inside Clyps, [FUNC] means FULL and [CUE] means Multi, and you hold both a lot. Stock's Part reload
([FUNC] + [CUE]) would make one slip of the fingers throw away every sound you've FULL-loaded on that Part, so
Clyps disables it. Outside Clyps it's stock: it puts the saved Part back over the working one, undoing FULL-loaded
sounds on that Part's tracks while leaving sequences alone. To get a track's sound back inside Clyps, use ORIG FULL,
a temp reload, [BANK] + TRACK, or undo.

### 5.7 Undo and redo

**[FUNC] + [NO]** takes back the last load (`UNDO LOAD`); press it again to redo the load (`REDO LOAD`), and so on.

- It covers every load: slot and Multi loads (SEQ or FULL), track reloads (ORIG, TEMP, PROJ) and whole patterns.
- A track or same-pattern undo lands legato, in place.
- **Another pattern:** undo takes you back to the pattern you came from (cued, or with a Direct Jump Kyoti jump)
  and puts the pattern you loaded, and the Part it overwrote, back as it was. Redo switches to it again, as loaded.
  This works while you're still on that pattern (redo: on the one you came back to).
- A cued load becomes the undo only once it lands; while it waits, [FUNC] + [NO] cancels it instead (§5.1).
- Only a load that changed something counts: re-firing what already plays leaves the earlier undo in place.
- Undo takes back loads only, never hand edits: edits you make after a load stay.
- `NOTHING TO UNDO` when nothing has been loaded since Clyps opened, after any other pattern change, after
  closing and reopening Clyps, or after a stock paste, clear or their undo.

## 6. Aiming and flipping

The rule is **"[YES] loads the targeted slot"**, in the bank you're looking at. Aiming is another way to do what a
trig does: choose on screen, by name, then fire when you're ready.

- **UP/DOWN** step through slots 1–16, wrapping and repeating while held. **LEFT/RIGHT** jump to the same row in
  the other column (1↔9), without wrapping. [PTN] + [BANK] + arrows move them too; [BANK] alone pages banks.
- The arrows are **always on screen**, and only the arrow keys move them. Until you move them, a track's arrows
  start on its box (or the highlight). Their LED is solid yellow, or red with a short yellow flick on the box or
  the highlight.
- **Per track:** each track keeps its own arrows for the session. Changing track shows that track's arrows (and
  cue) in the bank you're looking at; the view doesn't move. A project load clears them.
- **Across banks:** when you page to another bank, the arrows show on the same slot number there. Come back and
  they're as you left them.
- **The box belongs to the pattern:** each pattern remembers, for each track, the slot last loaded while it was
  playing, and shows that box again when you come back to it.

### Flipping between two clips

There are several ways to go back and forth between a clip and what was there before:

- **[YES] and the active pattern's trig.** Aim at a slot and press [YES] to play it; the active pattern's trig
  brings the original back. The arrows stay put, so [YES] plays the slot again.

  ![Aim at slot 5; [YES] plays it and its box appears under the arrows; the active pattern's trig brings the original back and the arrows stay on 5; [YES] plays 5 again](aiming.svg)

- **A load and undo.** Load anything (a slot, a Multi, a whole pattern), then press [FUNC] + [NO] to undo it and again
  to redo it. Undo goes back to what played just before, not to the original, so it also flips between two clips
  you loaded one after the other.
- **A temp save.** Temp save a track (TRACK + [YES]), load freely, and TRACK + [NO] brings the saved version back
  whenever you like.

## 7. Multi: several tracks at once

A Multi group lets one gesture load several tracks, each with its own clip or all with the same slot.

- **Build it:** hold [CUE] and press TRACK keys to add or remove tracks, audio or MIDI (switch sides with [MIDI]
  to add MIDI tracks). The header reads `MULTI`, or `MULTI LOAD: ADD TRKS` until the first member is added. The
  active track follows the last member you add. Members' TRACK LEDs light, the active member's tab is filled and
  the others are outlined.

  ![The Clyps view with a Multi of T1 to T4 and [FUNC] held: T1's tab filled, T2 to T4 outlined, the header reads MULTI LOAD: TRKS FULL](clyps-group.png)

  *A Multi of T1–T4 with [FUNC] held. T1 is the active member (filled tab), T2–T4 are the other members
  (outlined tabs); [YES] would load every member FULL.*

- **Aim each member on its own:** press a member's TRACK key to make it active, then move its arrows. Every member
  keeps its own aim. A non-member's TRACK key does nothing while the Multi exists.
- **Aim them all at one slot:** hold [CUE] and move the arrows. Every member's arrows go to that slot.
- **Fire:**
  - **[YES]** (or [CUE] + [YES]): every member loads its own aimed slot. With [FUNC], all FULL.
  - **a trig:** the active track loads that slot, and every other member loads its own aimed slot.
  - **[CUE] + a trig:** every member loads that slot, each from its own track. [CUE] + the active pattern's trig
    puts every member back to its original.
- **Track actions** through a member's TRACK key (temp save and reload, card reloads) act on every member (§5.4).
- **Timing:** each member lands by the usual rules (§5.1). When one press brings in new material on some members
  and puts back on others, they all land together, like a load. Each member keeps its own cue; the view blinks
  the active member's.
- **Hide it:** tap [CUE] (a quick press, no other key) or press [NO] to hide the Multi; Clyps stays open. Press
  [CUE] again to bring it back. Holding [CUE], or using it with another key, never hides it. A hidden Multi is
  remembered for the next time you open Clyps; a project load or power-off forgets it.
- **Bringing it back:** the active track stays where you are when you're on a member, even one you moved to while
  the Multi was hidden or Clyps was closed. If you're on a track outside the Multi, it goes back to the member you
  last had it on. The active track only moves by itself while you build a Multi, or in that one case.
- **Note:** [CUE] held with no members loads nothing.

## 8. Banks, patterns and Direct Jump Kyoti

- **Browse another bank:** hold [BANK] alone and press any arrow key; the view pages through banks A–P and wraps.
  Nothing loads until you press a trig or [YES], but from then on the grid and every pattern gesture act on the
  bank you're looking at, until you page again.
- **Change bank or pattern:** [PTN] + trig (or a [PTN] tap, then a trig) picks that pattern of the bank you're
  looking at. A [BANK] tap opens stock's SELECT BANK (on release, inside and outside Clyps); [BANK] + bank +
  pattern picks it as stock, and the view pages to that bank. A pick is a CURRENT pattern load (§5.5): it flashes,
  blinks until it lands, can be cancelled and undone. Clyps stays open, and the view doesn't follow the landing.
- **Direct Jump Kyoti on/off:** [PTN] + [YES], inside or outside Clyps. On, clip launches are legato; off,
  they're cued (§5.1). Its own pattern jumps work as usual alongside Clyps.
- **Change track:** the TRACK keys; the view stays on the bank you're looking at. [MIDI] switches between audio and
  MIDI tracks.

## 9. Peeking at a parameter page

Hold PLAYBACK, AMP, LFO, FX1 or FX2: that page replaces the Clyps view and the knobs work. It shows page 1 or
SETUP, whichever you left it on. Release, and the Clyps view comes back exactly as it was.

- A quick double tap, or [FUNC] + the page key, flips that page between page 1 and SETUP, as in stock, and the
  choice sticks. Keep [FUNC] held and press the page key again to flip it back; Clyps comes back each time you let
  go of the page key.
- Holding two page keys shows the latest one; Clyps returns when both are released.
- The grid keeps showing the Clyps LEDs during a peek, and a cued load still lands (its blink shows again when the
  view comes back).

## 10. Naming sequences

**[FUNC] + [BANK]** opens `RENAME SEQUENCE` for the slot the arrows aim at. It is stock's name editor, up to 9
characters; [YES] keeps the name, [NO] cancels. The name replaces the slot's summary in the view.

- A name belongs to one track in one pattern.
- It travels with the sequence: load a named sequence and the active pattern's slot shows that name; a rename
  shows at once wherever that sequence plays. Reloads bring their names back too.
- Names are saved with the project, kept by SAVE PROJECT / SAVE BANK, carried along by SAVE AS NEW, restored by
  RELOAD, and deleted with the project. A new project starts with none. They follow stock's track and pattern
  COPY, PASTE and CLEAR, and their undo.

## 11. Saving, memory and the two builds

- **Saving.** Loads are ordinary edits: SAVE PROJECT or SAVE BANK keeps them, and the saved state becomes the new
  originals (the x marks clear). SAVE AS NEW does the same for the new project. Saving also clears temp saves
  (§5.3).
- **Power-off.** Like any unsaved edit, loads are still there after a power cycle, and because power-on retakes
  the originals, they become your originals. The card still holds your last save. Temp saves, arrows, boxes, undo
  and Multis are gone.
- **Memory.** Clyps keeps the originals and its working copies in sample memory, so about 10 MB less is free for
  samples.
- **Outside Clyps** these things differ from stock: [PTN] + [BANK] opens Clyps; TRACK + [YES] / [NO] does temp save
  / reload; [BANK] acts on release; SAVE PART updates the originals' sound.
- **The two builds.** Clyps comes in two firmware images, and both work exactly as this manual describes:
  - **KYOTI with Clyps:** Clyps and Direct Jump Kyoti, plus KYOTI's other features. (The plain KYOTI image has
    RELOAD FROM PROJECT instead of Clyps.)
  - **The standalone Clyps image:** Clyps and Direct Jump Kyoti, plus three small stock bug fixes.
  - Direct Jump Kyoti is part of Clyps, so there is nothing to add. Clyps can't be combined with a separate Direct
    Jump build or with RELOAD FROM PROJECT; Clyps carries its own card reloads.

## 12. Best practices

- **Save before you play.** The originals and the card are then your starting point and your safety net.
- **Treat a bank as a library.** Put variations of each part in the patterns of one bank and name them. The view
  then reads like a clip list, and the arrows let you pick by name.
- **SEQ to keep the sound, FULL to bring it.** Try a rhythm with SEQ; reach for FULL when you want the part as it
  was made.
- **Temp save before you experiment.** TRACK + [YES] first, and TRACK + [NO] takes you back whenever you like.
- **Pick the way that's under your hands.** Trig or [YES], cancel by pressing what plays or with [FUNC] + [NO],
  flip with the arrows or with undo (§3, §6).
- **Play legato.** With Direct Jump Kyoti on, every trig is a clip launch that lands on the next step without
  breaking the groove. Tap through slots on a track, or fire a Multi, to build variations in real time.
- **Or launch cued.** With Direct Jump Kyoti off, launches wait for CHAIN AFTER: pick ahead and let the change land
  with the phrase.
- **Mind shared Parts.** A FULL load changes the Part, and other patterns using that Part hear it too.
- **Hold modifiers first.** [FUNC], [CUE], [PTN], [BANK] and TRACK go down before the key they modify.

## 13. Quick reference

| Gesture | In Clyps |
|---|---|
| [PTN] + [BANK] | open Clyps |
| [NO] | hide the Multi if it's showing; else close Clyps |
| trig / [YES] | load that slot / the aimed slot (SEQ); on the active pattern = ORIG |
| [FUNC] + trig / [FUNC] + [YES] | the same, FULL |
| arrows | aim (UP/DOWN through 1–16, LEFT/RIGHT between columns) |
| hold TRACK + [YES] / [NO] | temp save / temp reload (outside Clyps too) |
| [PTN] + TRACK / [BANK] + TRACK | reload the track from the card: sequence / sequence and sound |
| [PTN] + trig | CURRENT: pick that pattern of the shown bank |
| [FUNC] + [PTN] + [YES] / + trig | ORIGINAL: the pattern you're on / that pattern, as originally loaded |
| [PTN] + [BANK] + [YES] / + trig | PROJECT: the pattern you're on / that pattern, from the card |
| [FUNC] + [NO] | cancel what is cued; else undo / redo the last load |
| [CUE] + TRACK | add/remove a Multi member |
| [CUE] tap | hide the Multi / bring it back |
| [CUE] + arrows / [CUE] + trig | aim every member at one slot / every member loads that slot |
| [CUE] + [YES] | every member loads its aimed slot (as [YES]) |
| [BANK] + arrows | browse banks |
| [BANK] / [BANK] + bank + pattern | stock bank and pattern picks; the view pages to the picked bank |
| [PTN] + [YES] | Direct Jump Kyoti on/off: legato or cued launching (off at power-on) |
| hold a page key | peek; double tap or [FUNC] + it flips page 1 / SETUP |
| [FUNC] + [BANK] | name the aimed sequence |
| [FUNC] + TRACK, [FUNC] + [MIDI], [MIDI], scenes, transport | stock |
| [PAGE], [FUNC] + [CUE] (Part reload), knobs outside a peek; MKII: [ARR], [FUNC] + [ARR] | nothing |
