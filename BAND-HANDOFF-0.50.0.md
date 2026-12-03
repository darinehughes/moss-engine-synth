# Your turn, the band's turn — 0.50.0

In Basic, **Follow me** and **Take the lead** sit beneath GET MESI.

1. Choose **Hearth Unfolding**, **Moss Moon Waltz**, or another Song Garden.
2. Play a short phrase. Repeating it helps the band recognize your theme.
3. Press **Take the lead**. The cue says **Next bar...**, then **Band leads**.
4. Play over the band's two-bar turn, or leave room and listen.
5. The band returns to following after two bars. **Follow me** returns sooner;
   a clearly repeated riff from your keys can also reclaim the lead.

The first bar carries your note contour; the second varies its ending.
The drum foundation stays under the turn, including during the garden's Breathe
stage. Held lead notes remain playable. The band keeps its existing voice,
key and levels, and the notes stay inside the selected parent scale.

The two-bar turn follows the selected meter: 3/4 really gets two waltz bars.
Tempo changes preserve the turn's bar count. A meter or sound change cancels it.
The existing continuation limit can end a turn sooner; it is never silently
extended. Zero Companion amount, STOP / fade and Esc also clear the turn.

## What the controls mean

Take the lead is available once a growing band is running and has at least two
separate input gestures. One chord counts as one gesture. It does not open an
audio device, start an idle song or enable another instrument. Repeated clicks
do not extend a solo indefinitely. The next-bar request is handled by the
existing bounded audio command queue; Stop discards a pending request.

Sparse accents over the band do not cancel its turn. Several repetitions of a
note shape signal a new lead, using the same bounded riff recognizer. If the
companion follows a running sequencer, the continuing sequence does not pretend
to be a new human asking for control; use Follow me or wait for the two bars.

This is a live performance gesture, not a preset parameter. Save my sound
preserves the underlying setup without arming a solo on reload. Keep That!
captures the actual generated notes and mixed audio through the existing path.
Generated notes never become new observations for the learner.

## Recovery and checks

Checkpoint: `checkpoint/pre-band-handoff-0.50.0`.
The 0.49.0 portable folder and user data are preserved.

Regression coverage includes all five meters, buffer partition independence,
tempo changes, manual and automatic return, sequencer isolation, muted drums,
continuation expiry, queued Stop and the next MIDI note after Stop.
The actual UI is exercised on a private, never-activated Windows desktop with
devices blocked. See `VERIFICATION-0.50.0.json` for completed results.

The native VST3 preview is unchanged. No physical MIDI/audio device tests or
listening review were performed. The two new listening examples are silent
offline renders included with the portable candidate.
