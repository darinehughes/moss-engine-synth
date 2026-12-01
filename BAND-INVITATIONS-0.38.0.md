# A band that invites you back / MESI 0.38.0

Choose a Song Garden and play a short riff. Bass and chords join as your phrase
gets going. Leave the keys, and the companion offers a new idea, then leaves a
bar for you to answer. Return with a different phrase and it follows your lead.

## Playing together

- Four distinct gestures can bring the ensemble in before the next scheduled
  garden section. A chord counts as one gesture, not several.
- The programmed backbeat keeps its full arrangement level under active playing,
  including loose or syncopated riffs that the timing predictor cannot yet follow.
  Extra programmed percussion joins as energy rises. Muted/empty lanes stay silent.
- A sustained key after a phrase keeps the band engaged. A single-key garden keeps
  its original gradual development.
- After a released phrase of at least four gestures and at least two beats of
  space, the companion can offer a short motif at the next bar boundary. Slow
  repeating phrases get a longer wait so their natural spacing is respected.
- Three rhythm/contour variations rotate, using the recent melody and current
  harmony. Each offer lasts a bar, followed by a bar without new upper figures.
  Bass, chords and the developing rhythm continue underneath.
- Further offers are at least four bars apart. Playing again releases the
  invitation voice immediately and returns to supporting you. Continuation
  settings still decide when the whole performance ends; offers never extend it.
- The Play status shows **Band: joining your theme**, **Band: offering a new
  idea**, and **Band: your turn**. There are no new controls to learn.

These are bounded local musical rules, not a new trained AI model. Existing
prediction still helps optional responses. Tempo stays at the selected BPM;
MESI does not yet follow a freely changing live tempo or recognize song form.
Invitation notes never feed back into the human performance history.

## Ending a performance

**STOP / fade** eases the entire mix to silence over 1.2 seconds, including
effects, growing/manual drums, the sequencer, and saved-moment/song replay.
Reverb is included in the fade rather than cut off at its beginning.

A new MIDI or on-screen note during the fade smoothly resumes the performance.
After it finishes, MIDI stays connected and your next note starts fresh. A second
click does not restart the fade. **Esc** is always immediate silence. Loading,
disconnecting and error recovery retain their immediate stop behavior.

The fade runs on the existing audio worker with complete sample frames, no UI
timers or device reconnection. Live Keep That WAV capture includes the audible
fade; its MIDI remains an editable note guide and does not encode the master
envelope. Saved replay is faded once without a second gain/effects pass.
Offline preview playback now uses the same stream as live playing so it can fade.

## Recovery and verification

Previous working version: 0.37.0, checkpoint
`checkpoint/pre-band-invitations-0.38.0`. Preset formats, the approved marimba,
listening Volume calibration and the native VST3 preview are unchanged.

Tests cover all three garden meters, varying invitations, held notes, reply
deadlines, event partitioning, band entrance, loose timing, fade envelopes,
MIDI during/after fade and a note queued at the exact completion boundary.
Offline examples and an isolated-desktop UI check supplement packaged tests.
No owner desktop interaction, device playback or listening acceptance is claimed.
