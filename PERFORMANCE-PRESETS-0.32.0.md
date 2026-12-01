# Start inside the sound

The six First Light presets now recall complete performance setups. You do not
need to add a Soundscape or turn up Companion to hear their intended character.

| Preset | Already active when you play |
| --- | --- |
| Hearth First Light | Keys, supporting pad and bass, cascading echoes, reverse/octave halo |
| Moss Velvet | Pad, glass counterline, long Bloom, orbit echoes and stereo tremolo |
| Fallen Chime Starlight | Predictive two-octave glass arp, scattered echoes and octave fragments |
| Drowned Horizon Blue Hour | Predictive string arp, warm drive, dark dub echoes and reverse swells |
| Voyager Afterimage | Reed, answering strings, circling delay and reverse atmosphere |
| Hearth Kindred | Wood, developing keys/bass accompaniment, warm drive and a pulsing space |

All six include parallel compression, tailored fuzz, rhythmic stereo tremolo,
reverb, delay, Bloom, Drift, Mist, reverse trails and octave fragments. Amounts
and timings differ by preset. Adaptive and predictive FX are enabled; original
hand-authored interval/rhythm contours give prediction a starting personality
that your playing can change. This is local statistical modeling, not a remote
AI service or a recording of another musician.

**Hearth First Light** still opens by default. Play in C major for the four
companion setups. The two arpeggiator presets use your held notes and octaves;
try holding one key, then a chord. Arp latch is off. Companion replies last up
to one bar after release. STOP clears all parts and tails, leaving MIDI ready.
Selection itself never plays. Every setting remains editable and saves with
the complete sound. The previous factory sounds and approved marimba survive.

The listening folder contains matched full-preset and bare-lead WAVs, with the
same source notes, velocities and instrument level. There is no normalization
or external mastering. Full versions exercise the arp/companion and update the
adaptive/predictive model offline every 50 ms; live worker timing can differ.
Matching JSON files load the entire setup. WAVs are 48 kHz / 24-bit stereo.

This is a local 0.32 listening candidate. Numerical checks establish signal
differences, bounded audio, velocity response, recall, silent startup and Stop;
they do not establish musical beauty. No audio was played or hardware MIDI
used during development. Both withdrawn UI sizes and the packaged regression
suite are recorded in VERIFICATION-0.32.0.json. The broader UI redesign and full
MESI VST3 remain separate work.

0.31 remains in its own folder. Recovery checkpoint:
`checkpoint/pre-performance-presets-0.32.0`. Copy the complete user_presets
folder when updating; keep your previous version and a backup. Source code and
numeric presets are MIT; Pantheon artwork and branding have separate terms.
