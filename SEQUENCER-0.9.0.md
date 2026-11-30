# MES 0.9.0 — 16-step sequencer

Open **Sequence** in the top navigation, choose notes and velocities, then press
**Play Sequence**. The default demo is ready to edit. Choose **Rest** to leave a
step empty; Clear steps makes an empty pattern. Demo pattern restores the starter.

- Sixteen steps, one note per step, MIDI range 36–96 (C2–C7).
- Per-step velocity 1–127, quarter/eighth/sixteenth divisions, gate and swing.
- Tempo follows the main BPM control. Default sixteenths form a one-bar loop.
- Edits and tempo changes take effect at the next loop boundary. The status line
  reports pending edits. The step indicator is a UI approximation; musical timing
  uses the audio sample clock, not UI timers.
- MIDI and the arpeggiator can play alongside the sequence through the same
  selected instrument and FX rack. Sequence note-offs cannot release MIDI-held
  notes because the sequence has a separate eight-voice pool. The mixed signal
  retains the conservative peak ceiling.
- **STOP / Esc** clears sequence, held/latching notes and tails while keeping an
  existing MIDI connection ready. Play Sequence explicitly restarts at step one.
- **Save Sound** includes the pattern. Save instrument still stores only the
  base voice. Loading a sound restores steps but never starts the sequencer.
- Dedicated sequence WAV/MIDI buttons export one cycle. WAV uses the same sequence
  renderer and current FX, with release/tail allowance; MIDI includes rests through
  note timing, velocities, gate and swing, but cannot contain the MES sound itself.

The sequencer does not record incoming MIDI, generate chords per step, synchronize
to an external MIDI clock, or chain multiple patterns. Its generated notes do not
train the human-performance predictor. The existing predictive arp remains a
separate feature. The standard keyboard Play button retains its note/chord-preview
behavior; use Play Sequence for the loop.

Complete sounds now use pipeline format 5; older formats 1–4 still load. FX-only
files remain format 4. Older MES executables cannot read new complete sound files.
Existing files are not rewritten automatically. Recovery checkpoint:
`checkpoint/pre-sequencer-0.9.0`.

Tests cover exact sample-frame onsets/gates over repeated swung loops, rests,
velocity, buffer partitioning, deferred edits, Stop/start, MIDI coexistence,
non-learning of generated notes, file validation/migration and recall. Hidden Tk
checks exercise navigation, editing, Stop with incomplete input, and actual WAV
and MIDI export without opening devices or playing audio. Live listening and VST
integration remain deferred; this update is for the standalone application.
