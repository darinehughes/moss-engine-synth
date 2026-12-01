# More pedals, lighter fingers

The opening presets now use **Feather Touch** compression to bring quieter
playing forward. Your MIDI velocities remain unchanged, and harder playing
still sounds louder. Load a saved personal sound to recover your own settings.
Feather Touch is also a button on **Mamajuloosa's Pressure Cooker**.

Two new stomp boxes live in **More controls > Effects**, below the existing rack:

- **Moss Twins**: stereo chorus. **Double** blends in a moving second image;
  **Sway** controls how quickly it moves. Try Moss Velvet for a broad, soft sound.
- **Night Lens Radio**: ring modulation. **Strange** blends in its altered tone;
  **Tune** moves from low growl to bell-like side tones. Try a held note, turn
  Strange up, and sweep Tune. This is deliberately capable of dissonant sounds.

Both have footswitch bypass and smooth controls. Chorus uses a short interpolated
delay with no feedback. Radio multiplies the signal by a sine carrier, so it
does not generate sound on its own. They sit after fuzz/tremolo and before the
shared space effects. The existing final peak guard remains in place.

The six opening setups include different chorus settings. Starlight, Blue Hour
and Afterimage also use a light Radio blend; the others leave it off so you can
introduce it yourself. **Save my sound** stores both pedals and the complete
performance setup; **Save FX** stores the whole effects rack.

New sounds use **sound format 15 / FX format 7**. Older formats load with both
pedals off and retain their prior settings. New files cannot be opened in older
builds: save new copies and keep the prior version/data for rollback. The
approved marimba and older factory catalog remain unchanged. No audio device
settings or MIDI velocity curves were changed.

The local listening collection includes full and bare-lead 48 kHz / 24-bit
examples, without normalization. Offline checks cover quiet-note lift, dynamics,
silence, clipping bounds, buffer partitioning, reset, migration and preset recall.
Hidden widgets check both pedal footswitches and Feather Touch at two text sizes.
Actual listening and physical MIDI/MOTU acceptance remain pending. The full
MESI VST3 is still separate work; this candidate is the Windows standalone.

Moss Twins borrows Moss's identity for the chorus's doubled image; Night Lens
Radio extends the existing Night Lens theme into unfamiliar sound. Original
DSP and presets are MIT; Pantheon artwork and branding keep separate terms.
Recovery: `checkpoint/pre-playful-pedals-0.33.0`.
