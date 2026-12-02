# A wider instrument palette - 0.47.0

Choose **New instruments** above the presets. Twelve complete performances bring
the browser to 72, with six new underlying voices: MESI now has 13 instruments.
All 60 earlier performances, the default Hearth Unfolding, and the approved
wooden marimba retain their settings and sound.

| Instrument | What to listen for | Start here |
| --- | --- | --- |
| Bram's electric tines | Soft rounded strikes become brighter FM hammer attacks as you play harder | Bram's Velvet Voltage |
| Sacred Riddim organ | Sub-octave, fifth and upper drawbars that sustain while you hold a key | Dr. Barely's Drawbar Supper |
| Broken Choir vowels | A harmonic voice shaped by broad vowel resonances | The Choir Learns to Breathe |
| Voyager bowed strings | A raspy bow onset and a gently detuned held ensemble | Voyager's Bow and Tide |
| Utgrad brass | A tongued harmonic sweep, with brighter bite on stronger attacks | Utgrad's Golden Entrance |
| Night Lens pulse | A hollow, nasal pulse that changes width as it sustains | Night Lens Rubber Moon |

Each also has a more adventurous performance: Nella's Electric Lagoon, Sable's
Midnight Chapel, Mamalosa's Dreaming Mouth, Fen's Singing Rigging, Great Bloodclatt
Brassworks, and Free Willies Signal Garden. Each rack includes compression,
authored effects, a complementary new partner voice, and growing percussion.
The closer presets use less ambient processing so you can hear the instrument.
Loading is silent; play a key to begin. The band continues until STOP.

## Play and shape

The new instruments appear in both your instrument menu and the companion's
voice menu. Hold organ, choir, strings, brass or pulse to sustain them. Tines
decay after the strike. MIDI pitch wheel, sustain, safe keys, arp, sequencer,
Keep That!, saved sounds, and WAV rendering use the same voice implementations.

In Advanced, **Character** replaces the old Mallet body label. It still controls
the approved marimba's mallet. For the new voices it changes tine bite, drawbar
color, vowel shape, bow ensemble width, brass attack, or pulse movement.
Brightness opens the harmonics; Attack softens the beginning. Decay sets the
tine's decay, or the articulation/movement time of a held voice. Held voices
allow attacks up to five seconds. Tone edits apply on the next note, as before.

## Compatibility and verification

These are original synthetic models, not recordings or sample-library emulations.
No downloads, external samples, or new dependencies are needed. Shared bounded
NumPy DSP feeds both live standalone notes and offline export at 48 kHz. The
existing output guard and level controls remain in place. MIDI exports carry
approximate General MIDI program choices and editable notes, not MESI timbre.

Preset schema stays at 1, pipeline at 18 and FX at 9: no existing fields change.
Sounds using the new instrument identifiers need MESI 0.47.0 or newer. Older
sounds remain readable. The 0.46.0 folder is preserved; checkpoint tag:
`checkpoint/pre-expanded-instruments-0.47.0`.

Native VST3 is unchanged. These instruments are currently standalone-only; the
Python live engine is a buffered desktop renderer, not a hard-real-time plugin
callback. Device-free tests cover block invariance, live/offline agreement,
velocity/tone differences, pitch bend, held notes, release, panic, persistence,
and earlier sound compatibility. Quiet WAV examples include dry comparisons
and complete performances. No physical MIDI or listening acceptance is claimed.
See VERIFICATION-0.47.0.json for final results and local rendering measurements.
