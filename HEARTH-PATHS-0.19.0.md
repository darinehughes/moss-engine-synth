# Hearth Paths — MESI 0.19.0

Moss Engine Synthetic Instrument (MESI, “messy”) now has a clearer way in.
The executable remains **Moss Engine Synth.exe** for continuity with earlier
portable builds. The stomp board and all existing sound features remain.

## Start Here

Click **Start** or press **F1**. The supplied Pantheon ensemble artwork sits
beside three setup buttons:

- **Play an instrument** prepares the approved warm marimba.
- **Build a groove** prepares a C-major 3/4 melody and matching drums at 104 BPM.
  Press **Play Together** separately to start it.
- **Improvise with a partner** prepares Bram and Pip: Duet follows your MIDI or
  screen-key melody with C-major-pentatonic accompaniment. Leave gaps and compare
  Lead only / Partner only / Together in Duet.

Preparing a path changes settings and stops old notes; it never presses Play.
**Restore previous sound** brings back the complete setup from before a path or
full-sound load. Restoring again swaps back. **Keep restore point** manually
remembers your current complete sound before experimenting. These restore points
are in memory for this session; Save sound is the permanent copy.

## Understand the performance

The fixed strip above the piano reports drums and sequence running/stopped, arp
off/waiting/running, and Duet off/waiting/responding plus its selected source.
Start also reports note prediction's target and influence, model readiness,
learning on/off/paused, FX bypass and MIDI connection. These are status reports,
not audio meters: tails may remain while a sequencer is stopped, and an enabled
player can be waiting for notes. Model readiness is an observation-count measure,
not a promise that the forecast is correct. Sequencer and drums do not train the
human-performance learner.

## Readability and keyboard controls

Choose **Text → Larger labels** for larger ordinary controls and instructions.
Choose **Finish → High contrast** for bright text on a near-black board. Branded
FX enclosures retain their established contrasting colors. The graphical grids
and knob geometry remain fixed; use the text editors for precise values.

- Tab / Shift+Tab moves focus; the board scrolls to reveal focused controls.
- Ctrl+1…9 jumps to Pedal, Start, Sound, FX, Drums, Sequence, Duet, Generative, MIDI.
- F1 opens Start. Ctrl+Shift+S saves a complete sound; Ctrl+O loads one.
- Piano: Left/Right selects silently; Enter or Space explicitly plays the
  selected note/chord/phrase. Escape stops every part and clears tails/latch.
- Knobs retain arrow-key adjustment and Home/End limits. **Start → Edit without
  the knobs** provides named numeric fields for every instrument and FX parameter.
  Type a number and press Enter or Apply value. Invalid values leave the sound
  unchanged. FX must be enabled to hear its changes.
- Sequence now has a step-number selector beside Note / rest and Velocity.
- Drums now has a text editor for lane, step and velocity (0 = off), lane mute,
  and explicit pad audition. Editing is silent and shares the grid's Undo/Redo.

These changes provide keyboard and text-control alternatives. **Narrator/NVDA
and other screen-reader interoperability have not been verified.** Tk's canvas
widgets are not claimed to have complete assistive-technology semantics. This
release is not an accessibility conformance certification.

## Save and recover

**Save sound** keeps instrument, full FX, arp, sequence, drums, Duet and learned
model. **Save instrument** keeps one voice. **Save FX** keeps the effect chain.
WAV/MIDI exports musical output or a note guide, rather than the editable setup.
Save formats and the approved original remain unchanged. Your saved files are
carried forward to the local portable copy; the shareable ZIP excludes them.

The previous 0.18.0 executable and archive remain available. Source checkpoint:
`checkpoint/pre-accessibility-0.19.0` at `ae3cce6`.

## Verification and scope

Tests cover silent setup, complete restore/swap behavior, validation before
numeric edits, text editing across all drum meters, piano selection without
playback, status distinctions, existing DSP and portable-runtime behavior.
Withdrawn Tk checks cover normal/larger labels, High contrast, focus bindings,
the owner-supplied artwork, factory recall and panel bounds. No visible windows,
MIDI/audio devices or audio playback were used. Hardware listening, assistive
technology and visible GUI acceptance remain unverified. The separate native
marimba VST3 preview is unchanged.

See VERIFICATION-0.19.0.json and WINDOWS-INSTALL.md for results and setup.
