# Shakers, shells and a keyboard that helps — MESI 0.42.0

Some patches now bring a different kind of drummer:

- **Moss Moon Waltz:** Hearth Shakers, seed rattles, wooden taps and hand drum.
- **Lanterns Below** and **Unlit Crown Stillwater:** Voyager Shells, hollow shell
  knocks, scattered shell clusters and soft sand shakers.
- **Broken Choir Aurora:** Hearth Shakers beneath the growing arrangement.
- **Moss Cathedral Afterglow** has Hearth Shakers ready for manual drums;
  **Angler's Lanterns** has Voyager Shells ready. These two retain their shorter
  companion replies and do not start growing drums automatically.

**Hearth Unfolding** keeps the original Broken Choir kit. Its opening sound and
groove remain unchanged. Saved older sounds also retain the original kit.

Open **Pedalboard / Drums / Percussion kit** to change the hands playing your
groove without changing the steps. Pad names update to match. Undo and Redo work
on kit changes. Three new rhythm recipes include 4/4, 3/4 and 6/8 patterns.

Both new kits are original Python/NumPy synthesis: no sample downloads or game
assets. Four prepared articulations per pad give repeated strokes small changes
in texture. Changing kits preserves already-ringing hits; preparation never runs
inside a hit or live kit-change callback. The existing shared clock, growing
rhythm, velocity response, mute controls, Stop fade and voice limit remain.

The virtual keyboard now marks the loaded sound's key and scale. Bright green
keys and dots are in the scale; out-of-key notes are gray and dimmed. Diamonds
mark its home note. Gold still identifies the
selected or played key. The short legend names the harmony, and changing Key or
Scale updates the guide, including black keys and different octave ranges.
Every note remains playable. This follows the sound's declared harmony, rather
than attempting to infer a key from imported audio or arbitrary MIDI passages.

Save my sound, Keep That and song backups preserve the selected kit. Drum state
version 3 adds the kit name; versions 1 and 2 load as Broken Choir. New sounds
need this version to recall organic kits. MIDI uses approximate General MIDI
percussion notes; WAV and captured moments preserve the exact MESI sound.

Windows standalone update only; the native VST3 preview is unchanged. Quiet DSP,
export, persistence and private-desktop UI checks do not replace listening or
MIDI hardware acceptance on the owner's system. Previous builds remain intact;
the recovery checkpoint is `checkpoint/pre-organic-percussion-0.42.0`.
