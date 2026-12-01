# MESI 0.34 — Hearth to the depths

MESI opens on a Pantheon atlas: midnight blue, engraved gold, Hearth and Moss
above the luminous sea. Choose a preset, touch a key, and make music.

## The front panel

- **Presets** comes first. Previous/next arrows step through six First Light
  performances and twelve other complete scenes. Selection never starts audio.
- **Tone, Space, Motion, Companion** keep the four musical controls at hand.
  Readouts use short numbers rather than floating-point decimals.
- **Atmosphere & companion** opens the soundscapes, partner role, key, scale,
  and listening choices. **Playing tools** opens chords, setup examples,
  instrument selection, Awesome comparison, save/load sound, and connection help.
- **Pedalboard** opens the complete scrolling workshop. The piano, **STOP / Esc**,
  **MAKE AWESOME**, and **KEEP THAT!** remain available in the fixed transport.
- The first-song guide opens and scrolls to its playing controls. Collapsing
  Playing tools also closes its help panel; opening either panel preserves sound.

## Built like an instrument

Effects have raised enamel enclosures, beveled nameplates, embossed lettering,
metal screws and machined brass knobs with shaded caps. Rack headers and the
main pedal enclosure share the raised treatment. Controls retain their keyboard
bindings, real buttons and direct numeric inputs. High contrast hides the banner
illustration so the title stays easy to read. Larger labels remain available.

The new [banner](art/hearth-to-depths.png) was generated with the built-in image
tool, using Pantheon's *The Waters off Hearth* atlas as the illustration reference
and the companions art as Moss's identity reference. The
[provenance and prompt brief](art/hearth-to-depths-provenance.json) record its
hash and sources. Artwork and branding retain their separate terms; code is MIT.
Pantheon's source assets were only read, never changed.

## Recovery and validation

This is a presentation update. DSP, First Light sounds, saved sound formats,
audio/MIDI devices and the VST3 preview are unchanged. The previous 0.33 portable
folder remains available; the source checkpoint is
`checkpoint/pre-pantheon-skin-0.34.0`. Local user data is copied into the separate
0.34 candidate, and never included in a public release archive.

Validation uses device-free regression tests, real withdrawn Tk layout checks at
normal and larger text scales, and actual window rendering on a private Win32
desktop that is never activated. No owner-desktop interaction or audio playback
is involved. This does not replace hands-on MIDI, listening, clean-machine or
Cakewalk acceptance. See `VERIFICATION-0.34.0.json` for completed checks.
