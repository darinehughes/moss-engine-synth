# Song Gardens / MESI 0.35.0

Start with **Hearth Unfolding**. Play a note, release it and listen as open chords,
a bassline and upper melodic figures develop around the warm keys. Add your own
melody to steer the harmony. The four stages on Play show where the music is:
**Seed, Roots, Bloom, Breathe**. The arrangement develops over eight bars and repeats
with continuing variation from the local predictor and your playing.

## Three complete starting points

| Preset | Character | Key and meter |
| --- | --- | --- |
| Hearth Unfolding | Warm keys, open pad chords, soft bass, chorus and blooming echoes | C major, 4/4, 84 BPM |
| Moss Moon Waltz | Wooden marimba, dancing keys, drifting echoes | C major, 3/4, 102 BPM |
| Lanterns Below | Glass, plucked figures, luminous deep reverb and octave reflections | C minor, 6/8, 78 BPM |

Each recalls the complete instrument, effects, companion, predictive/adaptive
settings and a matching drum pattern. Drums remain a separate, user-started part.
The new gardens use the **Grow a song** companion role. They are synthesized live;
there is no backing recording, sample download or cloud request.

## Play first

- **Hear preset** starts one note in these three gardens. Your MIDI keyboard or
  the screen piano starts the same engine. Loading and browsing stay silent.
- **Tone, Space, Motion, Companion** shape the performance. Volume now stays
  beside the piano, with Stop and Keep That always available.
- **Keeps growing / until Stop** allows music after you release the key. Click
  it for **Replies for 4 bars**, timed from the latest release. If that time has
  already passed, the reply ends immediately. Changing this option never starts music.
- **STOP / Esc** clears the performance and effects. Your next note starts a fresh Seed.
- **KEEP THAT! / Ctrl+K** saves up to 60 seconds of the actual performance: audio,
  multitrack MIDI, and the complete sound. Add that moment to a song as before.

The key is explicitly C major or C minor in these presets; there is no automatic
key detection. Change it under Atmosphere & companion if needed. The harmony
follows an authored progression, responds to your held/new notes and uses the
existing statistical predictor to shape figures. It does not know your intended
next note. Busy playing leaves less room for optional figures.

## Preservation and verification

The six First Light presets, twelve earlier performance scenes, all factory
instruments and the approved wooden marimba remain available. Existing modes
retain their DSP behavior. Pipeline format remains 15; older versions do not
understand the new Grow a song role, so use 0.35 or later for these sounds.
The checkpoint is `checkpoint/pre-song-gardens-0.35.0`.

One-shot offline performance exports retain their finite four-bar limit for
Until Stop. Use Keep That to capture a longer live growth cycle. This update is
for the standalone application; the earlier native VST3 preview is unchanged.

Bounded tests cover growth, harmonic response, buffer-size independence, saved
state, Stop/restart, capture and conservative finite audio. UI checks run on a
private, never-activated Windows desktop with audio/MIDI boundaries mocked.
Offline examples are 48 kHz / 24-bit stereo. No device playback or musician
listening acceptance was performed during development; see the verification
report for the packaged build's exact results.
