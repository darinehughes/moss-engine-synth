# Growing drums and listening level / MESI 0.36.0

**Return your audio system to its normal listening level before trying this
build. The 21 performance presets now start with 12 dB more final output gain.**
MESI does not change Windows, interface, speaker or headphone settings.

## One key becomes a band

The three Song Gardens now include their Broken Choir rhythm. Play a key or
press Hear preset; loading remains silent. Rhythm follows the same clock as
the chords and bass:

- **Seed:** a little hat texture, leaving the opening sound exposed.
- **Roots:** kick and pulse arrive, followed by a soft backbeat.
- **Bloom:** the full programmed groove opens up, with a short pickup at its end.
- **Breathe:** fewer hits, softer touches, then a bar without kick or backbeat.

The eight-bar cycle repeats while your notes steer the companion. Busy playing
thins the extra percussion. Hearth Unfolding uses 4/4, Moss Moon Waltz uses 3/4,
and Lanterns Below uses 6/8. No new samples or downloads are required.

**Drums grow / On** on Play switches this rhythm on or off without restarting
the song. Edit its pattern, lane mutes, swing and level in Pedalboard / Broken
Choir. Empty patterns stay silent, including fills. Fills use an already populated,
unmuted lane. If pattern and companion meters differ, the pattern cycles against
the companion's eight-bar growth cycle.

**Play drums** or **Play Together** hands rhythm to the manual drum machine and
switches growing drums off. Switching Drums grow back on stops the manual loop
and rejoins the current growth stage. It never starts a melody by itself.
STOP / Esc clears both; the next key starts a fresh Seed. Four-bar and shorter
replies also stop new drum hits when the companion ends.

## Volume that raises what you hear

The front-page **Volume** now sits after the compressor and all effects. Raising
it no longer simply drives the compressor harder. All 21 performance presets
start at 100% (+12 dB listening gain); quieter notes below the peak guard are
exactly 12 dB louder. A stereo-linked soft guard keeps boosted peaks below
-6 dBFS, with no added lookahead latency. This is fixed gain, not automatic
loudness normalization; actual loudness still depends on your playing and sound.

Volume changes ramp over 20 ms. The lower-level voice setting remains in the
instrument editor for tone and gain staging. Volume is saved with a complete
sound and is included in Keep That audio and normal WAV previews/exports.
Replaying a captured moment does not apply the gain twice. Existing recordings
retain their recorded levels.

Saved sounds from older versions retain their original level and have growing
drums off. Raise Volume in MESI and Save my sound if you want to update one.
The approved original marimba DSP and its -3 dB performance trim remain intact.

## Recovery and validation

Pipeline format 16 adds final listening gain; drum pattern format 2 adds the
growth switch. Older complete sounds and drum patterns migrate with neutral
gain and growth off. Use 0.36 or later to reopen newly saved sounds.

Keep That records actual generated drum events on the percussion MIDI channel,
along with post-effects, post-Volume audio and the complete sound. Offline
Until Stop previews remain finite; Keep That captures longer live development.
The native VST3 preview is unchanged by this standalone update.

Checkpoint: `checkpoint/pre-growing-drums-0.36.0`. The previous executable stays
available. Tests cover rhythmic development, timing across buffer sizes, edited
patterns, transport handoff, capture, persistence and output peak control.
No audio devices were opened or played during development; musical listening
and hardware acceptance remain for the owner. See VERIFICATION-0.36.0.json.
