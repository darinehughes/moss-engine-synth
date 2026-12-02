# More places to begin â€” MESI 0.43.0

Basic mode now has **Safe keys**: bright piano keys play, gray keys rest.
This applies to the screen keyboard and incoming USB MIDI notes, and follows
the Key and Scale of the current sound. It blocks a note rather than moving it
to a different pitch. The keyboard legend shows the active harmony.

**Advanced** opens the detailed pedalboard and allows every note. Returning to
**Basic** restores the guard and the compact playing surface. Songs, moments,
and other navigation preserve your chosen mode. The explicit Basic/Advanced
choice lasts for the session. From the 0.43.1 startup fix, every launch opens
in Basic with safe keys enabled, ignoring older saved Advanced preferences.
Selecting a preset never changes the current mode.

Note releases, sustain, MIDI channel selection, Stop, and reconnect remain
available. Changing harmony or enabling Basic releases newly excluded held
notes and clears them from arp latch; remaining notes stay available. The
guard applies before live input reaches capture or the improvising band.
Existing sequencer arrangements, recorded moments, and imported MIDI retain
their authored notes. Safe keys follows the declared scale, not automatic
audio analysis, and cannot promise every possible chord combination will fit.

## Fourteen complete opening performances

The main preset browser now has **39 complete performances**. The first eight new
ones include a lead voice, companion chords and bass, growing rhythm, an
atmospheric effects rack, compressor, tempo, and harmony. Select one and play
a bright key; it continues until Stop. No preset plays automatically.

| Preset | Character | Harmony / meter | Percussion |
| --- | --- | --- | --- |
| Bram's Ember Circle | Plucked embers and warm pad | D Dorian / 6/8 | Hand drums |
| Moss Velvet Waltz | Velvet keys and floating pad | F major / 3/4 | Brushes |
| Unlit Crown Procession | Breathing reed and dark chords | A minor / 5/4 | Ritual drums |
| Night Lens Fireflies | Glass sparks and answering strings | C major / 4/4 | Circuit |
| Voyager Copper Tide | Warm wood and glass tide | D minor / 6/8 | Hand drums |
| Hearth Paper Moon | Gentle reed and lantern keys | G major / 3/4 | Brushes |
| PitGoat Moon Engine | Rounded bass and rising pad | C minor / 4/4 | Circuit |
| Broken Choir Stargarden | Luminous keys and drifting glass | E minor / 6/8 | Ritual drums |

Hearth Unfolding remains the opening sound. Existing sounds and the approved
dry wooden marimba factory preset retain their settings.

## Six further-out performances

These are additions, with every previous sound retained. Each includes its own
lead, effects, companion, growing drums, harmony, tempo, and preview seed.

| Preset | What makes it different |
| --- | --- |
| Night Lens Clockwork Comet | F# minor, 7/8 at 126 BPM; ring-modulated glass, scattered echoes and octave trails |
| PitGoat Rift Machine | Eb minor, 132 BPM; heavily fuzzed bass, chopped tremolo and electric percussion |
| Angler's Pressure Dub | D Dorian, 84 BPM; submerged bass, shell percussion and long crossing dub echoes |
| Unlit Crown Ghost Radio | Ab minor, 5/4 at 60 BPM; ring-modulated reed, reversed transmissions, mist and ritual drums |
| Moss Spore Cloud | B major pentatonic, 3/4 at 60 BPM; slow pad, wide chorus, octave clouds and quiet brushes |
| Bram's Gravity Breakfast | G Dorian, 5/4 at 118 BPM; rubbery strings, strong stereo tremolo and hand drums |

The strongest ring modulation deliberately creates inharmonic textures: Basic
mode guards the played notes, while the selected effects still shape their
overtones. Every rack remains editable and keeps the existing output peak guard.

## Four percussion families

**Bram's Hand Drums**, **Moss Brushwork**, **Unlit Crown Ritual**, and
**Night Lens Circuit** add 28 pad sounds. MESI now has seven kits, 49 named
pads, and 13 rhythm recipes. Each new pad has four deterministic articulations
prepared before playback. All samples are original Python/NumPy synthesis.
The hand and brush families emphasize soft, woody gestures; the ritual family
adds low frames, stones and rain; Circuit adds short electronic percussion.

Changing Percussion kit preserves the rhythm. WAV captures MESI's exact sounds;
drum MIDI uses approximate General MIDI percussion pitches. Existing drum
and pipeline JSON formats remain compatible; older builds do not recognize
the new kit names.

## Delivery and recovery

The separate portable build leaves previous executables and their user data
in place. This update is for the Python standalone application; the native
VST3 preview has not been updated. Output remains 48 kHz with complete sample
frames, the existing listening gain, and final peak guard.

Validation uses device-free runtime tests, offline renders, and a private
never-activated Windows desktop with audio/MIDI access mocked. No audio was
played and no owner desktop was controlled. Physical-controller latency,
listening, and clean-machine acceptance remain unverified. The accompanying
VERIFICATION-0.43.0.json records the measured results.
