# A more confident improv band / MESI 0.37.0

Play a steady riff in a Song Garden. The band now supports repeated rhythmic
playing instead of treating it as a reason to remove drum hits. Play faster or
with more touch, and its accents and activity build with you.

## What you should hear

- Your first key establishes the downbeat. The old sixteenth-note delay before
  the band started is removed for Song Gardens.
- Programmed kick, snare and hat hits survive busy playing. This also corrects
  the missing off-quarter backbeat in 6/8.
- After roughly six or more repeated rhythmic gestures, the band holds the
  groove through the quieter garden stages. A chord counts as one gesture.
- Stronger or faster playing smoothly increases drum, bass and chord accents.
  It also makes the bass more active. The final listening level and peak guard
  remain exactly as in 0.36; this is musical dynamics, not another master boost.
- Short gaps leave a dependable beat underneath you. Energy eases down over
  several beats; after about two bars without a confident riff, the normal
  Seed / Roots / Bloom / Breathe arrangement takes over again.
- With Prediction enabled, optional pickups use repeated onset timing to look
  for an opening. An excited band can answer at more phrase endings. Prediction
  never deletes the programmed kick or hats or changes the clock's tempo.

Play shows **Band: holding your groove**, **Band: leaning in**, or **Band:
answering your phrase** when the corresponding response is active. There are
no extra knobs to configure. Drums grow, manual drums, Volume and Keep That
work as before. Stop clears performance confidence and starts the next idea fresh.

## What this models

A bounded local timing estimator looks for repeated patterns of one to four
inter-onset intervals, using at most 32 recent gestures. It groups chord notes
within 30 ms, measures recent velocity and pace, and estimates openings for
ornaments. It is separate from the existing learned pitch/rhythm prediction
plan. The band listens to the selected input (your playing or the sequencer),
never its own generated notes.

This is a step toward an improv engine, not mind-reading or automatic tempo
following. Set the song BPM as usual. The foundation stays on that clock;
prediction influences optional responses around it. It can mistake an unfamiliar
or irregular phrase, so uncertainty leaves the basic groove in place.

The single-key journey still grows and pulls back naturally when you let it play
alone. Timing confidence is temporary performance state; Stop and sound recall
clear it. Existing saved formats remain pipeline 16 / drums 2, with no migration
or changes to saved parameters. Old instruments, effects and non-Garden roles
retain their DSP. The native VST3 preview remains unchanged.

Checkpoint: `checkpoint/pre-confident-band-0.37.0`. The previous executable is
preserved. Tests cover riff confidence, chord grouping, syncopation, busy riffs
in all three garden meters, real generated accents, prediction on/off, clock
partitioning, Stop and conservative full-mix output. Offline A/B examples compare
0.36 with this build using identical MIDI input and final listening gain.
No device playback or musician listening acceptance was performed during development.
