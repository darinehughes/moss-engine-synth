# Find the groove again / MESI 0.40.0

This is a focused follow-up to the positively received 0.39 jam behavior.
Play a groove, leave a few bars for the band, then return to the same rhythm.
The band can now recognize that return and recover some of its developed
rhythmic activity after a few matching gestures, rather than starting over.

- A simple pulse can be recognized after three gestures. Longer syncopated
  patterns need more evidence and can resume at a different point in the cycle.
- A pause is separated from the played intervals, so it does not confuse the
  rhythm estimate. Loose playing retains the previous supporting behavior.
- A different rhythm earns its own confidence. The band never assumes one new
  note, or a chord, means you are returning to the old groove.
- Recall restores at most 60% of the remembered development immediately; further
  playing builds it again. Your current touch controls accents, not the old velocity.
- Play briefly shows **Band: back in your groove**. No additional controls.

Memory is temporary: at most four interval lengths, expiring after eight bars
without source input. Stop, sound recall and a newly armed transport clear it.
Continuation deadlines still apply. Generated notes never train this memory.
This recognizes rhythmic similarity, not a song title or harmonic intention;
the band still uses the selected BPM and responds to your new notes normally.

The 0.39 presets, drum-development patterns, experimental effects, invitation
phrases, listening level and musical Stop remain intact. The A/B listening
example checks that the established first phrase and gap are sample-identical
before the musician returns. The approved marimba and native VST3 are unchanged.

Recovery checkpoints: `checkpoint/good-jam-0.39.0` and
`checkpoint/pre-groove-return-0.40.0`. The 0.39 executable remains available.
Verification covers matching and different returns, syncopation, chord grouping,
expiry, held notes, Stop, all three garden meters, and audio-block partitioning.
No hardware listening or owner-desktop interaction was performed.
