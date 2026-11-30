# MES 0.13.0 — a backing band and a graphical sequencer

Load **Factory: Lantern Ensemble** for marimba, sustained pad chords and warm bass,
or **Factory: Midnight Ensemble** for reed, minor soft-key chords and bass pickups.
Play a melody; the backing starts only after your first note. Both use C by default.
Open **Duet**, choose **Chords & bass**, and set your own key and scale. Your played
notes remain direct. Countermelody mode and all 25 previous factory sounds remain.

The chord choice weighs a bounded recent melody history, held notes and the learned
interval forecast. It favors continuity and uses compact inversions to limit jumps.
Chords change once per four-beat bar; the bass plays roots and fifths. Higher
**How busy** adds bass pickups and leaves them out during busy melody passages;
zero mutes the backing. **Adventure** controls how much the forecast influences
harmony. Partner / chord level and Bass level are separate; main Level scales both.
Pentatonic choices use their parent major/minor scale for full three-note chords.
This is local statistical prediction and musical rules, not automatic key detection.

After all keys and sustain are released, accompaniment stops scheduling within two
beats of the last human onset and releases its notes; effect/release tails can fade.
**Stop / Esc** clears the lead, chords, bass and effects, while keeping MIDI ready.
Turning Duet off leaves held lead notes intact. Generated notes never train the model.

## Draw a sequence

Open **Sequence**. Click an empty grid cell to add a note. Drag a note to change
pitch or step (one note per step, replacing a destination note). Right-click or
Delete erases. Drag the velocity bars to shape accents. Select a step to use the
note and velocity inspector; arrow keys move selection or transpose its note.
Undo / Redo (Ctrl+Z / Ctrl+Y on the grid) groups each drag into one action, keeping
32 actions. Fit notes, octave buttons or the mouse wheel change the visible range.
Out-of-range notes get edge indicators; they remain in the pattern.

The moving playhead shows the current step. Edits take effect next loop; the display
shows the edited pattern immediately. Main BPM, division, gate and swing retain the
existing timing. Play Sequence starts playback. Loading and editing never audition.
The sequence remains monophonic with 16 steps; this is not a multitrack piano roll.

## Save, export and recovery

Save Sound includes mode, chord/bass levels, sequencer pattern, FX and learned model.
New complete sounds use pipeline format 7. MES 0.13 accepts versions 1–6; version 6
migrates to Countermelody unchanged. Older MES releases cannot read format 7.
WAV preview includes the backing and shared FX. MIDI preview remains a melody guide;
chord/bass MIDI tracks and live performance capture are not implemented. Sequence
WAV/MIDI export saves one cycle of its pattern, independently of live duet playing.

The approved original marimba and all seven synth voices remain recoverable. The
source checkpoint is `checkpoint/pre-graphical-backing-0.13.0`; the 0.12.0 portable
folder is left intact. Close your running MES, then launch the new version's EXE.
Personal JSON sounds/preferences are carried into the local extracted release only;
the shareable ZIP excludes them. Keep older saved sounds if you need to roll back.

## Verification and remaining checks

Device-free regression tests cover chord/bass isolation, forecast response, exact
sample scheduling across block sizes, gain, phrase limits, sustain, Stop/restart,
legacy state migration, piano-roll editing and undo/redo. A withdrawn real Tk root
checks navigation, gestures, themes, sound recall and export without visible windows.
All 27 factory sounds are rendered offline at 48 kHz and checked for finite samples
and conservative peaks. The packaged private Python runtime and native EXE are
checked without loading audio devices. See VERIFICATION-0.13.0.json for results.

No visible GUI or subjective listening test was performed, and no hardware audio or
MIDI device was accessed. Live timing on the owner's interface still needs a listening
check. NumPy remains the buffered standalone engine, not a hard realtime callback.
The separate limited VST prototype is unchanged; it does not include these features.
No Pantheon source/assets were modified. No publishing or pushing was performed.
